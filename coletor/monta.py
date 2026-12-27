#!/usr/bin/env python3
"""Prepara a pasta final do site: copia site/ e preenche o endereço público.

  monta.py --saida pronto --url https://exemplo.gov.br/rio/    site de verdade
  monta.py --saida previa --previa                             prévia com dados congelados

A página do público sai sem nada da área da equipe. A área da equipe fica em /equipe:
com a variável SENHA_EQUIPE, sai cifrada e pede a senha; sem ela, abre direto.
"""
import argparse
import base64
import hashlib
import os
import re
import shutil
import subprocess
import unicodedata

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.join(AQUI, "..", "site")
SAL = bytes.fromhex("9d299cfeb230b89fb7ab2aa017bff86b")   # não é segredo: só impede o uso de tabelas prontas
VOLTAS = 310_000


def sem_equipe(html):
    """Página do público: tira o HTML, o CSS e o código que são só da equipe."""
    html = re.sub(r"<!--equipe-->.*?<!--/equipe-->\n?", "", html, flags=re.S)
    return re.sub(r"/\*equipe\*/.*?/\*/equipe\*/\n?", "", html, flags=re.S)


def com_equipe(html):
    """Página da equipe, que mora em /equipe e usa os arquivos da pasta de cima."""
    for antes, depois in (
        ('<meta charset="utf-8">\n', '<meta charset="utf-8">\n<base href="../">\n<meta name="robots" content="noindex">\n'),
        ("  equipe: false,", "  equipe: true, "),
        ('<link rel="manifest" href="manifest.webmanifest">', '<link rel="manifest" href="equipe.webmanifest">'),
        ('content="Rio Santa Maria">', 'content="Rio equipe">'),
    ):
        assert html.count(antes) == 1, antes
        html = html.replace(antes, depois)
    return re.sub(r'<link rel="canonical"[^>]*>\n', "", html)


def tranca(html, senha):
    """Cifra a página com AES-256; a chave sai da senha. Devolve a tela de entrada com ela dentro."""
    senha = unicodedata.normalize("NFC", senha).strip()
    chave = hashlib.pbkdf2_hmac("sha256", senha.encode(), SAL, VOLTAS, 32)
    iv = os.urandom(16)
    dado = subprocess.run(["openssl", "enc", "-aes-256-cbc", "-K", chave.hex(), "-iv", iv.hex()],
                          input=("RIO1" + html).encode(), stdout=subprocess.PIPE, check=True).stdout
    with open(os.path.join(AQUI, "entrada.html"), encoding="utf-8") as f:
        tela = f.read()
    for nome, valor in (("SAL", SAL), ("IV", iv), ("DADO", dado)):
        tela = tela.replace("{{%s}}" % nome, base64.b64encode(valor).decode())
    return tela.replace("{{VOLTAS}}", str(VOLTAS))


def monta(saida, url="", previa=False, versao="", senha=""):
    if url and not url.endswith("/"):
        url += "/"
    if os.path.exists(saida):
        shutil.rmtree(saida)
    shutil.copytree(RAIZ, saida)
    caminho = os.path.join(saida, "index.html")
    with open(caminho, encoding="utf-8") as f:
        html = f.read()
    if previa:
        html = re.sub(r"<!--publico-->.*?<!--/publico-->\n", "", html, flags=re.S)
        html = html.replace("previa: false,", "previa: true, ")
        for nome in ("sw.js", "manifest.webmanifest", "equipe.webmanifest"):
            if os.path.exists(os.path.join(saida, nome)):
                os.remove(os.path.join(saida, nome))
        with open(os.path.join(AQUI, "previa.html"), encoding="utf-8") as f:
            html = html.replace("</body>", f.read() + "</body>")  # guarda o que foi digitado se a prévia recarregar
    html = html.replace("{{URL}}", url).replace("{{VERSAO}}", versao)
    if not previa:
        equipe = com_equipe(html)
        os.makedirs(os.path.join(saida, "equipe"))
        with open(os.path.join(saida, "equipe", "index.html"), "w", encoding="utf-8") as f:
            f.write(tranca(equipe, senha) if senha.strip() else equipe)
        html = sem_equipe(html)
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(html)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--saida", required=True)
    p.add_argument("--url", default="")
    p.add_argument("--previa", action="store_true")
    p.add_argument("--versao", default="")
    a = p.parse_args()
    if not a.previa and not a.url.startswith("http"):
        p.error("informe --url ou use --previa")
    senha = os.environ.get("SENHA_EQUIPE", "")
    monta(a.saida, a.url, a.previa, a.versao, senha)
    if not a.previa:
        print("área da equipe:", "com senha" if senha.strip() else "sem senha")
