import ast
import json
from datetime import datetime
from pathlib import Path

from config import BASE_DIR, COLETAS_DIR

DESCRICOES_CONHECIDAS = {
    "Agendador.py": (
        "Orquestrador Contínuo (Daemon)",
        "Controla os ciclos dinâmicos (TURBO-10s na abertura, PREGAO-30s e STANDBY-5m), executando o Coletor.py e disparando o main_pipeline.py a cada 5 min.",
        ["Relógio / Janelas Operacionais B3"],
        ["DadosAtivosUnificados.json", "Dados_Validados.json"],
    ),
    "Coletor_MT5_v2_2.py": (
        "Coletor Direto MetaTrader 5 (Futuros & Curva DI)",
        "Conecta na corretora via MT5 para extrair WIN, WDO e toda a curva de DI1 vigente com Book (Bid/Ask), OHLC e Preço Teórico de leilão.",
        ["Terminal MetaTrader 5 (B3)"],
        ["Dados_MT5_v2_2.json"],
    ),
    "Coletor.py": (
        "Coletor Híbrido Multi-Fonte (v2.9.5)",
        "Coleta 38 ativos em paralelo (TradingView Pre/Regular/Post, MT5 Ações B3, BRAPI, BACEN PTAX e Finnhub) com escrita atômica e rotação de memória.",
        ["TradingView Scanner", "Dados_MT5_v2_2.json", "API BACEN / BRAPI / Finnhub"],
        ["Coleta_ram.json", "Coleta_rom-0.json", "DadosAtivosUnificados.json", "Dados_Validados.json"],
    ),
    "Validador.py": (
        "Auditor & Sanitizador de Dados (38 Ativos)",
        "Valida integridade, preços, variações e classifica os 38 ativos nas 7 categorias institucionais.",
        ["Coleta_ram.json"],
        ["Dados_Validados.json"],
    ),
    "win_abertura_sniper.py": (
        "Monitor de Leilão & Abertura WIN",
        "Monitora o leilão de pré-abertura do Mini Índice e grava o status e preço teórico em tempo real.",
        ["Terminal MetaTrader 5 (WIN)"],
        ["status_leilao_win.json"],
    ),
    "winfut_engine.py": (
        "Motor Operacional WINFUT v2.5 (Realtime)",
        "Calcula o Fair Value (ADR-PRE / B3-REAL), aplica travas de leilão das 8 Blue Chips, spread <= 1200 pts e filtros SMC/Macro, gravando sinais e snapshots diários.",
        ["DadosAtivosUnificados.json", "AnaliseGraficaSMC_MTF.json", "status_leilao_win.json"],
        ["Sinais_Log/YYYY-MM-DD.jsonl", "Snapshots_Sinais/YYYY-MM-DD/", "spread_historico/YYYY-MM-DD.csv"],
    ),
}

def extrair_scripts_do_main_pipeline() -> list[str]:
    arq_pipeline = BASE_DIR / "main_pipeline.py"
    if not arq_pipeline.exists():
        return []

    stems_raiz = {
        p.stem: p.name
        for p in BASE_DIR.glob("*.py")
        if p.stem not in {"main_pipeline", "config", "Gerar_Mapa_Fluxo"}
    }

    scripts = []
    try:
        arvore = ast.parse(arq_pipeline.read_text(encoding="utf-8", errors="ignore"))
        for no in ast.walk(arvore):
            candidato = None
            if isinstance(no, ast.Constant) and isinstance(no.value, str):
                candidato = Path(no.value.strip()).stem
            elif isinstance(no, ast.ImportFrom) and no.module:
                candidato = no.module.split(".")[0]
            elif isinstance(no, ast.Import):
                for alias in no.names:
                    nome_imp = alias.name.split(".")[0]
                    if nome_imp in stems_raiz and stems_raiz[nome_imp] not in scripts:
                        scripts.append(stems_raiz[nome_imp])

            if candidato and candidato in stems_raiz:
                arq_nome = stems_raiz[candidato]
                if arq_nome not in scripts:
                    scripts.append(arq_nome)
    except Exception:
        pass
    return scripts

def extrair_jsons_referenciados(caminho_py: Path) -> tuple[list[str], list[str]]:
    inputs, outputs = [], []
    try:
        codigo = caminho_py.read_text(encoding="utf-8", errors="ignore")
        arvore = ast.parse(codigo)
        for no in ast.walk(arvore):
            if isinstance(no, ast.Constant) and isinstance(no.value, str):
                val = no.value
                if val.endswith((".json", ".jsonl", ".csv", ".md")) and "/" not in val and "\\" not in val:
                    if val not in inputs:
                        inputs.append(val)
    except Exception:
        pass
    return inputs, outputs

def gerar_mapa():
    COLETAS_DIR.mkdir(parents=True, exist_ok=True)
    etapas = []

    # 1. Etapas de Alta Frequência (Tempo Real)
    realtime_scripts = [
        "Agendador.py",
        "Coletor_MT5_v2_2.py",
        "Coletor.py",
        "Validador.py",
        "win_abertura_sniper.py",
        "winfut_engine.py",
    ]

    idx = 0
    for script in realtime_scripts:
        if not (BASE_DIR / script).exists():
            continue
        nome, desc, ent, sai = DESCRICOES_CONHECIDAS[script]
        etapas.append({
            "etapa": idx,
            "nome": f"[REALTIME] {nome}",
            "descricao": desc,
            "arquivos": [script],
            "entrada": ent,
            "saida": sai,
        })
        idx += 1

    # 2. Etapas extraídas dinamicamente via AST do main_pipeline.py
    scripts_pipeline = extrair_scripts_do_main_pipeline()
    for script in scripts_pipeline:
        if script in realtime_scripts:
            continue
        caminho_py = BASE_DIR / script
        jsons_ast, _ = extrair_jsons_referenciados(caminho_py)
        etapas.append({
            "etapa": idx,
            "nome": f"[PIPELINE] {script.replace('.py', '').replace('_', ' ')}",
            "descricao": f"Módulo executado na esteira do main_pipeline.py ({script}).",
            "arquivos": [script],
            "entrada": ["Dados_Validados.json", "DadosAtivosUnificados.json"],
            "saida": jsons_ast if jsons_ast else [],
        })
        idx += 1

    mapa = {
        "metadata": {
            "gerado_em": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "projeto": "Analisador Financeiro — Quant Terminal V2.5",
            "total_etapas": len(etapas),
        },
        "pipeline": etapas,
    }

    destino = COLETAS_DIR / "Mapa_Fluxo.json"
    tmp = destino.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(mapa, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(destino)
    print(f"✅ Mapa_Fluxo.json gerado com {len(etapas)} etapas em: {destino}")

if __name__ == "__main__":
    gerar_mapa()
