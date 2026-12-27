#!/usr/bin/env python3
"""Coleta o nível do rio Santa Maria em Dom Pedrito e grava dados.json para o site.

Fonte oficial: SACE (Serviço Geológico do Brasil), nível em centímetros na régua.
Fonte de apoio: Defesa Civil RS, estação DCRS065, nível em metros de altitude.

Se uma fonte falhar, a última medição boa é mantida com a hora original. O site
calcula a idade de cada medição e avisa quando ela está velha.
Usa só a biblioteca padrão do Python.
"""
import argparse
import json
import os
import statistics
import sys
import time
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

FUSO = ZoneInfo("America/Sao_Paulo")
COTAS = {"atencao": 940, "alerta": 1020, "inundacao": 1100}  # cm, SACE

SACE = "https://sace.sgb.gov.br/niveis/api/dados/uruguai_68_{}.csv"
DEFESA = "https://redehidrometeorologica.defesacivil.rs.gov.br/graphql"
ESTACAO = "DCRS-00065"

JANELA_H = 72          # horas de histórico enviadas ao site
MAX_CM = 2000          # acima disso a leitura é descartada
SALTO_CM = 15          # salto entre duas leituras que precisa de confirmação:
SALTO_CM_HORA = 40     #   15 cm mais 40 cm por hora de intervalo (o rio subiu no máximo 16 cm/h)
MAX_DIVERGENCIA = 15   # cm; acima disso o site avisa que as duas estações não batem
MAX_VARIACAO = 12      # cm; quanto a diferença entre elas pode mudar em 6 h (na cheia de 12/2026 foi até 9)

# Diferença entre a altitude (Defesa Civil) e a régua (SACE), em metros, conforme o nível.
# Tirada de 175 leituras horárias das duas estações entre 20 e 27/12/2026.
# A diferença cresce na cheia, por isso não é um número só.
CURVA = [
    (120.45, 116.28), (121.60, 116.25), (122.50, 116.245), (124.00, 116.26),
    (125.60, 116.265), (126.20, 116.28), (126.70, 116.30), (127.30, 116.33),
    (127.80, 116.36), (128.10, 116.405), (128.30, 116.425), (128.39, 116.42),
]

CONSULTA = """query Historic($stationCode: String!, $startDate: String!, $endDate: String!, $interval: QueryInterval) {
  historic(
    system: Qualle_Hidrometeorologia
    client: "casa-militar-defesa-civil-rs"
    stationCode: $stationCode
    startDate: $startDate
    endDate: $endDate
    interval: $interval
    opts: {ordenacao: ASC}
  )
}"""


def epoch(texto):
    """'2026-12-27 09:30:00' ou '2026-12-27T09:00:00.000', hora local -> segundos."""
    limpo = texto.strip().replace("T", " ")[:19]
    return int(datetime.strptime(limpo, "%Y-%m-%d %H:%M:%S").replace(tzinfo=FUSO).timestamp())


def le_csv(texto):
    """CSV do SACE: data_hora_medicao;indice"""
    serie = []
    for linha in texto.splitlines()[1:]:
        partes = linha.split(";")
        if len(partes) != 2:
            continue
        try:
            serie.append((epoch(partes[0]), float(partes[1].replace(",", "."))))
        except ValueError:
            continue
    return sorted(set(serie))


def limpa_nivel(serie, agora):
    """Tira leituras impossíveis e saltos de uma leitura só (falha de sensor).

    Um salto na última leitura só entra quando a leitura seguinte confirmar.
    """
    serie = [(t, v) for t, v in serie if 0 < v <= MAX_CM and t <= agora + 600]
    salta = lambda a, b: abs(b[1] - a[1]) > SALTO_CM + SALTO_CM_HORA * abs(b[0] - a[0]) / 3600
    boa = []
    for i, p in enumerate(serie):
        if boa and salta(boa[-1], p) and (i + 1 == len(serie) or salta(p, serie[i + 1])):
            continue
        boa.append(p)
    return boa


def emparelha(defesa, sace):
    """[(hora, Defesa Civil, SACE)] em cada medição do SACE.

    As duas estações medem em minutos diferentes: o valor da Defesa Civil é o da reta entre
    a leitura de antes e a de depois, se elas estão a até 1 hora uma da outra.
    """
    pares, i = [], 0
    for t, s in sace:
        while i + 1 < len(defesa) and defesa[i + 1][0] < t:
            i += 1
        (t0, v0), (t1, v1) = defesa[i], defesa[min(i + 1, len(defesa) - 1)]
        if t0 <= t <= t1 and t1 - t0 <= 3600:
            pares.append((t, v0 + (v1 - v0) * (t - t0) / max(1, t1 - t0), s))
    return pares


def compara(defesa, sace):
    """Compara as duas estações no período em que as duas mediram.

    Devolve (diferença, acerto, situação). O acerto, em cm, encosta a leitura da Defesa Civil
    na régua do SACE pela última hora em comum: assim a troca de estação não cria degrau, e o
    rio não parece ter subido, baixado ou parado só porque a fonte mudou.

    Situação: "ok"; "diferem", quando a diferença é grande ou muda demais; "sace_travou" ou
    "defesa_travou", quando uma repete o mesmo número enquanto a outra anda.
    """
    pares = emparelha(defesa, sace)
    if not pares:
        return None, 0, "ok"
    fim = pares[-1][0]
    ultimas = lambda h: [p for p in pares if p[0] >= fim - h * 3600]
    meio = lambda ps: statistics.mean(v - s for _, v, s in ps)
    dif = meio(ultimas(1))

    def presa(i, j):
        """Desde quando a estação i repete o mesmo número (até 1 cm) enquanto a j anda; None se não."""
        desde, vistos = fim, []
        for p in reversed([p for p in pares if p[0] >= fim - 48 * 3600]):
            if abs(p[i] - pares[-1][i]) > 1:
                break
            desde = p[0]
            vistos.append(p[j])
        horas = (fim - desde) / 3600
        return desde if horas >= 1.5 and max(vistos) - min(vistos) >= (6 if horas >= 3 else 10) else None

    if presa(1, 2) is not None:
        return dif, 0, "defesa_travou"
    desde = presa(2, 1)
    if desde is not None:   # vale o acerto de antes de o SACE travar
        antes = meio([p for p in pares if desde - 3 * 3600 <= p[0] <= desde])
        return dif, antes if abs(antes) <= MAX_DIVERGENCIA else 0, "sace_travou"
    seis = [v - s for _, v, s in ultimas(6)]
    if abs(dif) > MAX_DIVERGENCIA or max(seis) - min(seis) > MAX_VARIACAO:
        return dif, 0, "diferem"
    return dif, dif, "ok"


def diferenca(alt):
    """Altitude -> diferença para a régua do SACE, em metros."""
    if alt <= CURVA[0][0]:
        return CURVA[0][1]
    for (a0, d0), (a1, d1) in zip(CURVA, CURVA[1:]):
        if alt <= a1:
            return d0 + (d1 - d0) * (alt - a0) / (a1 - a0)
    return CURVA[-1][1]


def converte(alt):
    """Altitude em metros -> centímetros na régua do SACE."""
    return (alt - diferenca(alt)) * 100


def baixa(url, corpo=None, tentativas=2, limite=25):
    cab = {"User-Agent": "nivel-do-rio-dom-pedrito/1.0 (app comunitario de enchente)"}
    dados = None
    if corpo is not None:
        cab["Content-Type"] = "application/json"
        dados = json.dumps(corpo).encode()
    for n in range(tentativas):
        try:
            pedido = urllib.request.Request(url, data=dados, headers=cab)
            with urllib.request.urlopen(pedido, timeout=limite) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if n + 1 == tentativas:
                raise
            time.sleep(4)


def bloco_sace(txt_cota, txt_chuva, agora):
    serie = limpa_nivel(le_csv(txt_cota), agora)
    if not serie:
        raise ValueError("SACE sem leituras válidas")
    fim = serie[-1][0]
    chuva = [(t, v) for t, v in le_csv(txt_chuva or "") if 0 <= v < 200 and t <= fim]
    soma = lambda h: round(sum(v for t, v in chuva if t > fim - h * 3600), 1) if chuva else None
    return {
        "ok": True,
        "serie": [[t, round(v)] for t, v in serie if t >= fim - JANELA_H * 3600],
        "chuva24": soma(24),
        "chuva72": soma(72),
    }


def bloco_defesa(respostas, sace, agora):
    pontos = {}
    for r in respostas:
        if r.get("errors"):
            raise ValueError(r["errors"][0].get("message", "erro da Defesa Civil"))
        for i in ((r.get("data") or {}).get("historic") or {}).get("items") or []:
            alt = i.get("rio_nivel")
            if isinstance(alt, (int, float)) and 100 < alt < 160:
                pontos[epoch(i["ts"])] = float(alt)
    limpos = limpa_nivel(sorted((t, converte(a)) for t, a in pontos.items()), agora)
    if not limpos:
        raise ValueError("Defesa Civil sem leituras")
    div, ajuste, situacao = compara(limpos, sace["serie"] if sace else [])
    fim = limpos[-1][0]
    return {
        "ok": True,
        "serie": [[t, round(v - ajuste)] for t, v in limpos if t >= fim - JANELA_H * 3600],
        "altitude_m": round(pontos[fim], 2),
        "medido_em": fim,
        "divergencia_cm": None if div is None else round(div),
        "situacao": situacao,
    }


def consulta_defesa(agora):
    fim = datetime.fromtimestamp(agora, FUSO)
    fmt = "%Y-%m-%d %H:%M:%S"

    def pede(horas, intervalo):
        corpo = {
            "operationName": "Historic",
            "variables": {
                "stationCode": ESTACAO,
                "startDate": (fim - timedelta(hours=horas)).strftime(fmt),
                "endDate": fim.strftime(fmt),
                "interval": intervalo,
            },
            "query": CONSULTA,
        }
        return json.loads(baixa(DEFESA, corpo, tentativas=1))

    respostas = [pede(JANELA_H, "HOUR_1")]
    try:
        curta = pede(4, "MIN_10")
        if not curta.get("errors"):
            respostas.append(curta)
    except Exception:
        pass  # a série horária sozinha já serve
    return respostas


def le(caminho):
    with open(caminho, encoding="utf-8") as f:
        return f.read()


def anterior(origem):
    if not origem:
        return {}
    try:
        return json.loads(baixa(origem, tentativas=1) if origem.startswith("http") else le(origem))
    except Exception as e:
        print(f"aviso: sem dados anteriores ({e})", file=sys.stderr)
        return {}


def monta(agora, cota, chuva, defesa, antes):
    """cota, chuva e defesa são funções que buscam cada fonte."""
    saida = {"v": 1, "gerado_em": agora, "cotas": COTAS}

    def tenta(nome, faz):
        try:
            saida[nome] = faz()
        except Exception as e:
            velho = antes.get(nome) or {"serie": []}
            saida[nome] = {**velho, "ok": False}
            print(f"aviso: {nome} falhou: {e}", file=sys.stderr)

    def faz_sace():
        try:
            txt_chuva = chuva()
        except Exception:
            txt_chuva = ""
        return bloco_sace(cota(), txt_chuva, agora)

    tenta("sace", faz_sace)
    tenta("defesa", lambda: bloco_defesa(defesa(), saida["sace"], agora))
    if not saida["sace"]["serie"] and not saida["defesa"]["serie"]:
        raise SystemExit("nenhuma fonte respondeu e não há dados anteriores")
    return saida


def principal():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--saida", required=True)
    p.add_argument("--anterior", help="dados.json já publicado (endereço ou arquivo)")
    p.add_argument("--versao", default="", help="versão do site, para a página aberta saber que mudou")
    p.add_argument("--agora", type=int, help="para testes: hora em segundos")
    p.add_argument("--arquivos", help="para testes: pasta com cota.csv, chuva.csv e defesa.json")
    a = p.parse_args()
    agora = a.agora or int(time.time())
    if a.arquivos:
        pasta = a.arquivos
        fontes = (
            lambda: le(os.path.join(pasta, "cota.csv")),
            lambda: le(os.path.join(pasta, "chuva.csv")),
            lambda: json.loads(le(os.path.join(pasta, "defesa.json"))),
        )
    else:
        fontes = (
            lambda: baixa(SACE.format("cota")),
            lambda: baixa(SACE.format("chuva")),
            lambda: consulta_defesa(agora),
        )
    dados = monta(agora, *fontes, anterior(a.anterior))
    if a.versao:
        dados["versao"] = a.versao
    with open(a.saida, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, separators=(",", ":"))
    for nome in ("sace", "defesa"):
        s = dados[nome]["serie"]
        ult = f"{s[-1][1]} cm em {datetime.fromtimestamp(s[-1][0], FUSO):%d/%m %H:%M}" if s else "sem dados"
        print(f"{nome}: ok={dados[nome]['ok']} {len(s)} leituras, última {ult}")


if __name__ == "__main__":
    principal()
