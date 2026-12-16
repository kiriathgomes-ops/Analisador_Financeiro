# -*- coding: utf-8 -*-
"""
Script: relatorio_dia.py
Função: Audita os sinais e bloqueios do Motor WINFUT em Coletas/Sinais_Log.jsonl
Uso:
  python _relatorio_dia_Motor_WINFUT.py              -> Mostra o relatório de hoje
  python relatorio_dia.py 2026-12-07   -> Mostra o relatório de uma data específica
"""

import json
import os
import sys
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ARQUIVO_LOG = os.path.join(BASE_DIR, "Coletas\Sinais_log", "2026-12-15.jsonl")


def limpar_ansi(texto: str) -> str:
    if not texto:
        return ""
    return texto.replace("\x1b[91m", "").replace("\x1b[0m", "").strip()


def gerar_relatorio(data_alvo: str):
    if not os.path.exists(ARQUIVO_LOG):
        print(f"[AVISO] Arquivo não encontrado: {ARQUIVO_LOG}")
        return

    eventos = []
    with open(ARQUIVO_LOG, "r", encoding="utf-8") as f:
        for linha in f:
            linha = linha.strip()
            if not linha or data_alvo not in linha:
                continue
            try:
                eventos.append(json.loads(linha))
            except Exception:
                continue

    print("=" * 78)
    print(f"📊 AUDITORIA DO MOTOR WINFUT — DATA: {data_alvo}")
    print("=" * 78)

    if not eventos:
        print(f"Nenhum registro encontrado para {data_alvo}.")
        return

    disparados = [e for e in eventos if (e.get("tipo") or e.get("status")) == "DISPARADO"]
    bloqueados = [e for e in eventos if "BLOQUEADO" in str(e.get("tipo") or e.get("status") or "")]
    compras = [e for e in disparados if (e.get("direcao") or e.get("sinal")) == "COMPRA_WIN"]
    vendas = [e for e in disparados if (e.get("direcao") or e.get("sinal")) == "VENDA_WIN"]

    print(f"• Total de Eventos Registrados : {len(eventos)}")
    print(f"• Sinais Disparados (Liberados): {len(disparados)} ({len(compras)} Compras | {len(vendas)} Vendas)")
    print(f"• Bloqueios Preventivos (CB)   : {len(bloqueados)}")
    print("-" * 78)

    for item in eventos:
        ts = item.get("timestamp_evento") or item.get("timestamp") or ""
        hora = ts[11:19] if len(ts) >= 19 else ts
        tipo = item.get("tipo") or item.get("status") or "SINAL"
        direcao = item.get("direcao") or item.get("sinal") or ""
        win = item.get("win_atual")
        justo = item.get("win_justo")
        spread = item.get("spread_pts") if item.get("spread_pts") is not None else item.get("spread")
        motivo = limpar_ansi(item.get("motivo") or item.get("detalhe") or "")

        icone = "🟢" if tipo == "DISPARADO" else "🛡️"
        print(
            f"{icone} [{hora}] {tipo:<18} | {direcao:<10} | "
            f"WIN: {win:<8} | Justo: {justo:<9} | Spread: {spread:+7.1f} pts | {motivo}"
        )

    print("=" * 78)


if __name__ == "__main__":
    data_param = sys.argv[1] if len(sys.argv) > 1 else datetime.now().strftime("%Y-%m-%d")
    gerar_relatorio(data_param)
