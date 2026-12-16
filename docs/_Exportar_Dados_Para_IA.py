#!/usr/bin/env python3
# ============================================================
# ARQUIVO: Exportar_Dados_Para_IA.py
# MOTIVO: Relatório Markdown completo com amostras específicas 
#         dos novos campos e logs do motor para auditoria externa.
# ============================================================
from __future__ import annotations

import json
import os
import sys
from datetime import datetime

if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

_HERE = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = _HERE if os.path.exists(os.path.join(_HERE, "config.py")) else os.path.dirname(_HERE)
COLETAS_DIR = os.path.join(BASE_DIR, "Coletas")

try:
    from config import (
        FILE_UNIFICADO, FILE_MT5_V2, FILE_RAM,
        TICKERS_TRADINGVIEW, ATIVOS_FINNHUB, ATIVOS_MT5_B3
    )
    CONFIG_OK = True
except ImportError as e:
    CONFIG_OK = False
    print(f"❌ ERRO ao importar config.py: {e}")
    FILE_UNIFICADO = os.path.join(COLETAS_DIR, "DadosAtivosUnificados.json")
    FILE_MT5_V2 = os.path.join(COLETAS_DIR, "Dados_MT5_v2_2.json")
    FILE_RAM = os.path.join(COLETAS_DIR, "Coleta_ram.json")
    TICKERS_TRADINGVIEW, ATIVOS_FINNHUB, ATIVOS_MT5_B3 = [], [], []

FILE_SINAIS_LOG = os.path.join(COLETAS_DIR, "Sinais_Log.jsonl")

def carregar_json(caminho: str) -> dict:
    if not os.path.exists(caminho): return {}
    try:
        with open(caminho, "r", encoding="utf-8") as f: return json.load(f)
    except Exception as e: return {"erro": str(e)}

def gerar_relatorio() -> str:
    md = []
    md.append("# Relatório de Integração: Coletor, Dados Unificados e Motor")
    md.append(f"**Gerado em:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    md.append("Este relatório prova a integração completa do pipeline. Os dados abaixo são extrações reais do JSON.")
    md.append("---\n")

    # ==========================================
    # 0. RELAÇÃO DE ATIVOS
    # ==========================================
    md.append("## 0. Universo de Ativos Monitorados (config.py)")
    md.append(f"- **Macro (TradingView):** {', '.join(TICKERS_TRADINGVIEW)}")
    md.append(f"- **ADRs (TradingView/Finnhub):** {', '.join([c['ativo'] for c in ATIVOS_FINNHUB])}")
    md.append(f"- **Ações B3 (MT5):** {', '.join([c['ativo'] for c in ATIVOS_MT5_B3])}\n")

    # ==========================================
    # 1. DADOS UNIFICADOS (FOCO NOS NOVOS CAMPOS)
    # ==========================================
    md.append("## 1. Amostras Cruciais do DadosAtivosUnificados.json")
    md.append("Aqui provamos que os novos campos (`bid`, `ask`, `premarket_volume`, `volume`) estão sendo exportados corretamente.\n")
    
    unif = carregar_json(FILE_UNIFICADO).get("ativos", {})
    
    ativos_chave = [
        ("WIN_AJUSTE", "Ajuste Oficial B3 (Base do Cálculo)"),
        ("WIN_FUT", "WIN Futuro (Preço Atual)"),
        ("VALE_ADR", "ADR VALE (Prova do premarket_volume)"),
        ("VALE3", "Ação VALE3 (Prova do bid/ask no MT5)"),
        ("DI1_2031", "DI Longo (Novo Ticker Adicionado)"),
        ("DXY", "Dólar Index (Gatilho de Estresse)"),
        ("EWZ", "EWZ (Prova do Filtro de Volume)")
    ]

    for chave, desc in ativos_chave:
        if chave in unif:
            md.append(f"### `{chave}` — {desc}")
            md.append("```json")
            md.append(json.dumps({chave: unif[chave]}, indent=2, ensure_ascii=False))
            md.append("```\n")

    # ==========================================
    # 2. DADOS MT5 (CONTRATOS VIGENTES)
    # ==========================================
    md.append("## 2. Coleta Direta do MT5 (`Dados_MT5_v2_2.json`)")
    md.append("Prova de que o MT5 está coletando OHLC e Volume D1.\n")
    mt5_data = carregar_json(FILE_MT5_V2).get("ativos", {})
    
    if "WIN" in mt5_data:
        md.append("### Estrutura WIN (Contrato Principal)")
        ex_win = mt5_data["WIN"].copy()
        ex_win["contratos_vigentes"] = "[...] (omitidos)"
        md.append("```json")
        md.append(json.dumps(ex_win, indent=2, ensure_ascii=False))
        md.append("```\n")

    # ==========================================
    # 3. CALENDÁRIO (SE HOUVER)
    # ==========================================
    md.append("## 3. Calendário Econômico (Noticias_Calendario.json)")
    noticias = carregar_json(os.path.join(COLETAS_DIR, "Noticias_Calendario.json"))
    eventos = noticias.get("calendario_eventos", {}).get("eventos", [])
    
    if eventos:
        md.append("```json")
        md.append(json.dumps(eventos[0], indent=2, ensure_ascii=False))
        md.append("```\n")
    else:
        md.append("_Nenhum evento 2★ ou 3★ para hoje (fim de semana ou dia vazio)._\n")

    # ==========================================
    # 4. LOGS DO MOTOR (SINAIS)
    # ==========================================
    md.append("## 4. Saída do Motor Matemático (`winfut_engine.py`)")
    md.append("Aqui estão os últimos sinais gerados pelo motor usando as regras matemáticas definidas.\n")
    
    if os.path.exists(FILE_SINAIS_LOG):
        with open(FILE_SINAIS_LOG, "r", encoding="utf-8") as f:
            linhas = f.readlines()
            ultimos = linhas[-5:] if len(linhas) > 5 else linhas
            
            md.append("```json")
            for linha in ultimos:
                md.append(linha.strip())
            md.append("```\n")
    else:
        md.append("_Nenhum sinal gerado ainda. O arquivo Sinais_Log.jsonl não existe._\n")

    md.append("---")
    md.append("**Fim do Relatório de Dados.**")
    return "\n".join(md)

def main():
    print("Gerando relatório de integração...")
    relatorio = gerar_relatorio()
    
    caminho = os.path.join(COLETAS_DIR, "Relatorio_Coleta_IA.md")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(relatorio)
        
    print(f"✅ Relatório gerado: {caminho}")
    print("Envie o conteúdo desse arquivo para a outra IA.")

if __name__ == "__main__":
    main()