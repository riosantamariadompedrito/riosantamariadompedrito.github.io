import base64
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "coletor"))
import monta

SO_DA_EQUIPE = ("Baixar imagem", "function carta", "function estacoes", 'id="codigo"', "Área da Defesa Civil", "qrcode.js")

# a página do público não diz de onde vêm os números; a equipe vê
ORIGEM = ("De onde vêm os números", "sace.sgb.gov.br", "redehidrometeorologica", "Serviço Geológico", "medição oficial", "(Defesa Civil RS)")


def abre(tela, senha):
    pega = lambda n: re.search(r"%s:'([^']*)'" % n, tela).group(1)
    chave = hashlib.pbkdf2_hmac("sha256", senha.encode(), base64.b64decode(pega("sal")), monta.VOLTAS, 32)
    r = subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-K", chave.hex(), "-iv", base64.b64decode(pega("iv")).hex()],
                       input=base64.b64decode(pega("dado")), capture_output=True)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""


class Monta(unittest.TestCase):
    def paginas(self, senha):
        with tempfile.TemporaryDirectory() as d:
            monta.monta(os.path.join(d, "s"), "https://exemplo.org/rio", versao="abc", senha=senha)
            partes = []
            for nome in ("index.html", os.path.join("equipe", "index.html")):
                with open(os.path.join(d, "s", nome), encoding="utf-8") as f:
                    partes.append(f.read())
            return partes

    def test_publico_nao_leva_nada_da_equipe(self):
        for senha in ("", "senha só de teste"):
            publico, _ = self.paginas(senha)
            for parte in SO_DA_EQUIPE:
                self.assertNotIn(parte, publico)
            self.assertIn("Pedir ajuda no WhatsApp", publico)
            self.assertIn("não substitui as ordens da Defesa Civil", publico)
            self.assertNotIn("{{", publico)

    def test_so_a_equipe_ve_de_onde_vem(self):
        publico, equipe = self.paginas("")
        for parte in ORIGEM:
            self.assertNotIn(parte, publico)
        for parte in ORIGEM:
            self.assertIn(parte, equipe)

    def test_sem_senha_a_equipe_abre(self):
        _, equipe = self.paginas("")
        for parte in SO_DA_EQUIPE:
            self.assertIn(parte, equipe)
        self.assertIn('<base href="../">', equipe)

    def test_com_senha_so_abre_com_ela(self):
        _, tela = self.paginas("  senha só de teste ")
        for parte in SO_DA_EQUIPE:
            self.assertNotIn(parte, tela)
        self.assertNotIn("{{", tela)
        self.assertNotIn("senha só de teste", tela)
        aberta = abre(tela, "senha só de teste")
        self.assertTrue(aberta.startswith("RIO1"))
        for parte in SO_DA_EQUIPE:
            self.assertIn(parte, aberta)
        self.assertFalse(abre(tela, "senha so de teste").startswith("RIO1"))


if __name__ == "__main__":
    unittest.main()
