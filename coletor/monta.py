#!/usr/bin/env python3
"""Prepara a pasta final do site: copia site/ e preenche o endereço público.

  monta.py --saida pronto --url https://exemplo.gov.br/rio/    site de verdade
  monta.py --saida previa --previa                             prévia com dados congelados
"""
import argparse
import os
import re
import shutil

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site")


def monta(saida, url="", previa=False, versao=""):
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
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "previa.html"), encoding="utf-8") as f:
            html = html.replace("</body>", f.read() + "</body>")  # guarda o que foi digitado se a prévia recarregar
    html = html.replace("{{URL}}", url).replace("{{VERSAO}}", versao)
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
    monta(a.saida, a.url, a.previa, a.versao)
