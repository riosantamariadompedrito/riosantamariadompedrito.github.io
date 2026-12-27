import json
import os
import sys
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(AQUI, "..", "coletor"), AQUI]
import coleta
import gera_amostra

gera_amostra.grava()
AGORA = coleta.epoch("2026-12-27 10:05:00")


def fonte(nome):
    txt = coleta.le(os.path.join(AQUI, "amostra", nome))
    return lambda: json.loads(txt) if nome.endswith("json") else txt


def quebra():
    raise OSError("fora do ar")


class Coleta(unittest.TestCase):
    def dados(self, cota=None, chuva=None, defesa=None, antes=None):
        return coleta.monta(AGORA, cota or fonte("cota.csv"), chuva or fonte("chuva.csv"),
                            defesa or fonte("defesa.json"), antes or {})

    def test_leitura_real(self):
        d = self.dados()
        self.assertEqual(d["sace"]["serie"][-1], [coleta.epoch("2026-12-27 09:30:00"), 1198])
        self.assertEqual(len(d["sace"]["serie"]), 72 * 4 + 1)
        self.assertEqual(d["defesa"]["altitude_m"], 128.39)
        self.assertLessEqual(abs(d["defesa"]["serie"][-1][1] - 1198), 1)
        self.assertLessEqual(abs(d["defesa"]["divergencia_cm"]), 3)

    def test_conversao_bate_com_sace(self):
        d = self.dados()
        oficial = dict(map(tuple, d["sace"]["serie"]))
        erros = [abs(v - oficial[t]) for t, v in d["defesa"]["serie"] if t in oficial]
        self.assertGreater(len(erros), 60)
        self.assertLessEqual(max(erros), 6)

    def test_sace_fora_mantem_ultima_boa(self):
        antes = self.dados()
        d = self.dados(cota=quebra, antes=antes)
        self.assertFalse(d["sace"]["ok"])
        self.assertEqual(d["sace"]["serie"], antes["sace"]["serie"])
        self.assertTrue(d["defesa"]["ok"])

    def test_defesa_fora_nao_derruba(self):
        d = self.dados(defesa=quebra)
        self.assertTrue(d["sace"]["ok"])
        self.assertEqual(d["defesa"], {"serie": [], "ok": False})
        erro = lambda: [{"errors": [{"message": "Erro interno"}]}]
        self.assertFalse(self.dados(defesa=erro)["defesa"]["ok"])

    def test_chuva_fora_nao_derruba(self):
        d = self.dados(chuva=quebra)
        self.assertTrue(d["sace"]["ok"])
        self.assertIsNone(d["sace"]["chuva24"])

    def test_tudo_fora_sem_historico(self):
        with self.assertRaises(SystemExit):
            self.dados(cota=quebra, defesa=quebra)

    def test_falha_de_sensor(self):
        base = [(i * 900, 1190.0) for i in range(6)]
        zero = base + [(6 * 900, 0.0)]
        self.assertEqual(coleta.limpa_nivel(zero, 1e9), base)
        pico = base[:3] + [(3 * 900, 1500.0)] + base[4:]
        self.assertNotIn(1500.0, [v for _, v in coleta.limpa_nivel(pico, 1e9)])
        novo = base + [(6 * 900, 1320.0)]
        self.assertEqual(coleta.limpa_nivel(novo, 1e9)[-1][1], 1190.0)
        confirmado = novo + [(7 * 900, 1325.0)]
        self.assertEqual(coleta.limpa_nivel(confirmado, 1e9)[-1][1], 1325.0)

    def test_estacoes_que_nao_batem_sao_marcadas(self):
        resp = fonte("defesa.json")()
        for r in resp:
            for i in r["data"]["historic"]["items"]:
                i["rio_nivel"] += 0.4
        d = self.dados(defesa=lambda: resp)
        self.assertEqual(d["defesa"]["situacao"], "diferem")
        self.assertAlmostEqual(d["defesa"]["divergencia_cm"], 40, delta=4)
        self.assertAlmostEqual(d["defesa"]["serie"][-1][1], 1237, delta=4)  # sem ajuste que esconda a diferença


class Comparacao(unittest.TestCase):
    """Rio subindo 10 cm por hora; as duas estações medem de 30 em 30 minutos."""
    HORA = 3600

    def setUp(self):
        self.sace = [(i * 1800, 1000 + 5 * i) for i in range(17)]            # 8 horas
        self.defesa = [(t, v + 3.0) for t, v in self.sace]                    # 3 cm a mais, sempre

    def trava(self, serie, horas):
        fim = serie[-1][0] - horas * self.HORA
        preso = dict(serie)[fim]
        return [(t, v if t <= fim else preso) for t, v in serie]

    def test_acerto_encosta_na_regua_do_sace(self):
        self.assertEqual(coleta.compara(self.defesa, self.sace), (3, 3, "ok"))

    def test_troca_de_estacao_nao_cria_degrau(self):
        # a diferença muda de 3 para 7 cm na última hora: o acerto acompanha
        defesa = [(t, v + (7.0 if t >= 7 * self.HORA else 3.0)) for t, v in self.sace]
        _, acerto, situacao = coleta.compara(defesa, self.sace)
        self.assertEqual(situacao, "ok")
        self.assertEqual(defesa[-1][1] - acerto, self.sace[-1][1])

    def test_defesa_travada_nao_vira_rio_parado(self):
        self.assertEqual(coleta.compara(self.trava(self.defesa, 3), self.sace)[2], "defesa_travou")

    def test_sace_travado_usa_o_acerto_de_antes(self):
        dif, acerto, situacao = coleta.compara(self.defesa, self.trava(self.sace, 3))
        self.assertEqual(situacao, "sace_travou")
        self.assertEqual(acerto, 3)
        self.assertGreater(dif, 15)

    def test_sace_travado_ha_muito_tempo_continua_marcado(self):
        sace = [(i * 1800, 1000 + i) for i in range(49)]                      # 24 h, 2 cm por hora
        defesa = [(t, v + 3.0) for t, v in sace]
        self.assertEqual(coleta.compara(defesa, self.trava(sace, 14))[1:], (3, "sace_travou"))

    def test_rio_parado_nas_duas_e_normal(self):
        parado = [(t, 1198) for t, _ in self.sace]
        self.assertEqual(coleta.compara([(t, v + 1.0) for t, v in parado], parado), (1, 1, "ok"))

    def test_sem_horario_em_comum(self):
        self.assertEqual(coleta.compara([(900, 1000.0)], self.sace[1:]), (None, 0, "ok"))


if __name__ == "__main__":
    unittest.main()
