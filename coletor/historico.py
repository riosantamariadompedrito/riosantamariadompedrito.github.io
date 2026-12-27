#!/usr/bin/env python3
"""Guarda todas as medições do SACE em historico/AAAA-MM.csv, uma vez por dia.

O SACE só mostra cerca de 15 dias. Este arquivo é a memória das cheias e serve
para ligar o nível do rio às marcas de água em cada rua.
Termina com erro se o SACE estiver parado há mais de 12 horas, e o GitHub avisa por e-mail.
"""
import os
import sys
import time
from datetime import datetime

import coleta

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "historico")


def guarda(serie, pasta=PASTA):
    os.makedirs(pasta, exist_ok=True)
    meses = {}
    for t, v in serie:
        d = datetime.fromtimestamp(t, coleta.FUSO)
        meses.setdefault(f"{d:%Y-%m}", {})[f"{d:%Y-%m-%d %H:%M}"] = round(v)
    for mes, novas in meses.items():
        arq = os.path.join(pasta, mes + ".csv")
        velhas = {}
        if os.path.exists(arq):
            for linha in coleta.le(arq).splitlines()[1:]:
                quando, cm = linha.split(";")
                velhas[quando] = int(cm)
        velhas.update(novas)
        with open(arq, "w") as f:
            f.write("data_hora;nivel_cm\n" + "".join(f"{q};{c}\n" for q, c in sorted(velhas.items())))


if __name__ == "__main__":
    agora = int(time.time())
    serie = coleta.limpa_nivel(coleta.le_csv(coleta.baixa(coleta.SACE.format("cota"))), agora)
    guarda(serie)
    idade = (agora - serie[-1][0]) / 3600 if serie else 999
    print(f"{len(serie)} medições, última há {idade:.1f} h")
    if idade > 12:
        sys.exit("SACE parado há mais de 12 horas")
