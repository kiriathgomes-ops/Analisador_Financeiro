#!/usr/bin/env python3
# ============================================================
# ARQUIVO: Inventario_Coletas V2.py (Atualizado p/ Engine)
# ============================================================
from __future__ import annotations

import argparse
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
_PARENT = os.path.dirname(_HERE)

if os.path.exists(os.path.join(_HERE, "config.py")):
    BASE_DIR = _HERE
elif os.path.exists(os.path.join(_PARENT, "config.py")):
    BASE_DIR = _PARENT
else:
    BASE_DIR = _HERE

COLETAS_DIR = os.path.join(BASE_DIR, "Coletas")
os.makedirs(COLETAS_DIR, exist_ok=True)

if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

CONFIG_OK = True
CONFIG_ERRO = ""
try:
    from config import (
        TICKERS_TRADINGVIEW, ATIVOS_FINNHUB, ATIVOS_MT5_B3, MAPEAMENTO_TICKERS,
    )
except Exception as e:
    CONFIG_OK = False
    CONFIG_ERRO = f"{type(e).__name__}: {e}"
    TICKERS_TRADINGVIEW = []
    ATIVOS_FINNHUB = []
    ATIVOS_MT5_B3 = []
    MAPEAMENTO_TICKERS = {}

def _resolve_json_path(cfg_name: str, default_basename: str) -> str:
    if CONFIG_OK:
        try:
            import config as _cfg_mod
            v = getattr(_cfg_mod, cfg_name, None)
            if v: return str(v)
        except Exception:
            pass
    return os.path.join(COLETAS_DIR, default_basename)

CFG_FILE_RAM       = _resolve_json_path("FILE_RAM", "RAM.json")
CFG_FILE_UNIFICADO = _resolve_json_path("FILE_UNIFICADO", "Unificado.json")
CFG_FILE_MT5_V2    = _resolve_json_path("FILE_MT5_V2", "Dados_MT5_v2_2.json")

def _field(campo, tipo, origem, desc, obs=""):
    return {"campo": campo, "tipo": tipo, "origem": origem, "desc": desc, "obs": obs}

def _clip(s, n):
    s = str(s)
    if len(s) <= n: return s
    corte = s[: n - 1]
    if " " in corte: corte = corte.rsplit(" ", 1)[0]
    return corte + "…"

def _fmt_lista(itens, limite=15, vazio_msg="(vazio)"):
    if not itens: return vazio_msg
    itens = list(itens)
    if len(itens) <= limite: return ", ".join(str(x) for x in itens)
    return ", ".join(str(x) for x in itens[:limite]) + f" (+{len(itens) - limite})"

def _table(headers, rows, max_widths=None, sep_char="-"):
    if max_widths is None: max_widths = [40] * len(headers)
    n_cols = len(headers)
    hc = [_clip(h, max_widths[i]) for i, h in enumerate(headers)]
    rc = [[_clip(r[i], max_widths[i]) if i < len(r) else "" for i in range(n_cols)] for r in rows]
    w = []
    for i, h in enumerate(hc):
        ww = len(h)
        for r in rc:
            if i < len(r): ww = max(ww, len(r[i]))
        w.append(ww)
    sep = "+" + "+".join(sep_char * (x + 2) for x in w) + "+"
    print(sep)
    print("|" + "|".join(f" {h:<{w[i]}} " for i, h in enumerate(hc)) + "|")
    print(sep)
    for r in rc:
        print("|" + "|".join(f" {(r[i] if i < len(r) else ''):<{w[i]}} " for i in range(n_cols)) + "|")
    print(sep)

def _banner(t):
    print()
    print("=" * 108)
    print(f" {t}")
    print("=" * 108)

def detectar_problemas() -> list[dict]:
    problemas = []
    if not CONFIG_OK:
        problemas.append({"severidade": "ERRO", "origem": "config.py", "mensagem": f"Não foi possível importar config.py: {CONFIG_ERRO}"})
        return problemas
    if len(ATIVOS_FINNHUB) == 0:
        problemas.append({"severidade": "ERRO", "origem": "ATIVOS_FINNHUB", "mensagem": "Lista vazia."})
    if len(ATIVOS_MT5_B3) == 0:
        problemas.append({"severidade": "ERRO", "origem": "ATIVOS_MT5_B3", "mensagem": "Lista vazia."})
    if len(TICKERS_TRADINGVIEW) == 0:
        problemas.append({"severidade": "ERRO", "origem": "TICKERS_TRADINGVIEW", "mensagem": "Lista vazia."})
    
    faltando_map = [c.get("ativo") for c in ATIVOS_FINNHUB if c.get("ativo") and c.get("ativo") not in MAPEAMENTO_TICKERS]
    if faltando_map:
        problemas.append({"severidade": "AVISO", "origem": "MAPEAMENTO_TICKERS", "mensagem": f"{len(faltando_map)} ativo(s) sem mapeamento."})
    return problemas

COLETORES = [
    {
        "arquivo": "Coleta_Noticias_Calendario.py",
        "descricao": "Calendário econômico (eventos macro)",
        "fonte": "TradingView Economic Calendar API",
        "saidas": ["Coletas/Noticias_Calendario.json", "Coletas/Noticias_Calendario_0900.json"],
        "filtros": "Países BR + US | Importância 2★ ou 3★",
        "blocos": [{
            "nome": "Evento de calendário",
            "aplica_a": "Brasil (BRL) e EUA (USD)",
            "campos": [
                _field("hora", "str", "date (UTC) −3h", "Horário de Brasília"),
                _field("pais", "str", "country", "Brazil / United States"),
                _field("moeda", "str", "country", "BRL / USD"),
                _field("evento", "str", "title", "Nome do evento"),
                _field("importancia", "int", "importance + keywords", "Estrelas"),
                _field("anterior", "str", "previous", "Valor anterior"),
                _field("previsao", "str", "forecast", "Previsão"),
                _field("atual", "str", "actual", "Valor atual"),
            ],
        }],
    },
    {
        "arquivo": "Coletor.py",
        "descricao": "Coletor principal",
        "fonte": "BACEN, BRAPI, TV, Finnhub, MT5",
        "saidas": ["Coletas/RAM", "Coletas/Unificado"],
        "filtros": "Deduplicação BRAPI→TV",
        "blocos": [
            {
                "nome": "USD_PTAX (BACEN)",
                "campos": [
                    _field("ativo", "str", "literal", "USD_PTAX"),
                    _field("fonte", "str", "literal", "BACEN"),
                    _field("timestamp", "ISO", "datetime.now()", "Momento"),
                    _field("status", "str", "resultado", "OK / SEM_DADOS"),
                    _field("dados_reais.close", "float", "SGS 10813", "Cotação PTAX"),
                    _field("dados_reais.open", "None", "—", "Não coletado"),
                    _field("dados_reais.high", "None", "—", "Não coletado"),
                    _field("dados_reais.low", "None", "—", "Não coletado"),
                    _field("dados_reais.change_percent", "None", "—", "Não coletado"),
                    _field("dados_reais.volume", "None", "—", "Não coletado"),
                ],
            },
            {
                "nome": "Ajuste BRAPI",
                "campos": [
                    _field("ativo", "str", "literal", "B3_AJUSTE_WIN, B3_AJUSTE_WDO, ..."),
                    _field("fonte", "str", "literal", "BRAPI"),
                    _field("timestamp", "ISO", "datetime.now()", "Momento"),
                    _field("status", "str", "resultado", "OK / ERRO"),
                    _field("dados_reais.close", "float", "settlement | close", "Ajuste"),
                    _field("dados_reais.open", "None", "—", "Não coletado"),
                    _field("dados_reais.high", "None", "—", "Não coletado"),
                    _field("dados_reais.low", "None", "—", "Não coletado"),
                    _field("dados_reais.change_percent", "None", "—", "Não coletado"),
                    _field("dados_reais.volume", "None", "—", "Não coletado"),
                ],
            },
            {
                "nome": "Ajuste Oficial (TV fallback)",
                "campos": [
                    _field("ativo", "str", "literal", "B3_AJUSTE_WIN, B3_AJUSTE_WDO"),
                    _field("fonte", "str", "literal", "TV"),
                    _field("timestamp", "ISO", "datetime.now()", "Momento"),
                    _field("status", "str", "resultado", "OK / ERRO"),
                    _field("dados_reais.close", "float", "scanner close", "Ajuste"),
                    _field("dados_reais.open", "None", "—", "Não coletado"),
                    _field("dados_reais.high", "None", "—", "Não coletado"),
                    _field("dados_reais.low", "None", "—", "Não coletado"),
                    _field("dados_reais.change_percent", "None", "—", "Não coletado"),
                    _field("dados_reais.volume", "None", "—", "Não coletado"),
                ],
            },
            {
                "nome": "TradingView Global (macro)",
                "campos": [
                    _field("ativo", "str", "symbol", "Ticker TV"),
                    _field("fonte", "str", "literal", "TRADINGVIEW"),
                    _field("timestamp", "ISO", "datetime.now()", "Momento"),
                    _field("status", "str", "resultado", "OK / ERRO"),
                    _field("dados_reais.close", "float", "close", "Último preço"),
                    _field("dados_reais.open", "float", "open", "Abertura"),
                    _field("dados_reais.high", "float", "high", "Máxima"),
                    _field("dados_reais.low", "float", "low", "Mínima"),
                    _field("dados_reais.change_percent", "float", "change", "Variação %"),
                    _field("dados_reais.volume", "float", "volume", "Volume"),
                    _field("dados_reais.change_daily", "float", "= change_percent", "Var% diária"),
                    _field("dados_reais.premarket_change", "None", "—", "Não aplicável"),
                    _field("dados_reais.premarket_close", "None", "—", "Não aplicável"),
                ],
            },
            {
                "nome": "ADRs / BDRs (TV → fallback Finnhub)",
                "campos": [
                    _field("ativo", "str", "cfg['ativo']", "Nome interno"),
                    _field("fonte", "str", "TRADINGVIEW | FINNHUB", "Origem efetiva"),
                    _field("timestamp", "ISO", "datetime.now()", "Momento"),
                    _field("status", "str", "resultado", "OK / SEM_DADOS / ERRO"),
                    _field("dados_reais.close", "float", "close/pré/pós (BRT)", "Preço contextual"),
                    _field("dados_reais.change_percent", "float", "change/pré/pós", "Var% do período"),
                    _field("dados_reais.change_daily", "float", "change (regular)", "Var% diária"),
                    _field("dados_reais.premarket_change", "float|null", "premarket_change", "Var% pré-market"),
                    _field("dados_reais.premarket_close", "float|null", "premarket_close", "Preço pré-market"),
                    _field("dados_reais.premarket_volume", "float|null", "premarket_volume", "Volume pré-market"),
                    _field("dados_reais.var_abs", "float", "d (Finnhub) | 0.0 (TV)", "Variação absoluta"),
                    _field("dados_reais.fechamento_anterior", "float", "pc (Finnhub) | 0.0 (TV)", "Fech. anterior"),
                    _field("dados_reais.open", "None", "—", "Não coletado"),
                    _field("dados_reais.high", "None", "—", "Não coletado"),
                    _field("dados_reais.low", "None", "—", "Não coletado"),
                    _field("dados_reais.volume", "float|null", "volume (TV) | null", "Volume regular"),
                ],
            },
            {
                "nome": "Ações B3 (MT5)",
                "campos": [
                    _field("ativo", "str", "cfg['ativo']", "Ticker"),
                    _field("fonte", "str", "literal", "MetaTrader5"),
                    _field("timestamp", "ISO", "datetime.now()", "Momento"),
                    _field("status", "str", "resultado", "OK / SEM_DADOS / ERRO"),
                    _field("dados_reais.close", "float", "last | bid | ask", "Último preço"),
                    _field("dados_reais.change_percent", "float", "calculado", "(preço/fech_ant −1)×100"),
                    _field("dados_reais.change_daily", "float", "= change_percent", "Var% diária"),
                    _field("dados_reais.var_abs", "float", "calculado", "preço − fech_ant"),
                    _field("dados_reais.fechamento_anterior", "float", "session_close", "Fech. anterior"),
                    _field("dados_reais.bid", "float|null", "tick.bid", "Melhor compra"),
                    _field("dados_reais.ask", "float|null", "tick.ask", "Melhor venda"),
                    _field("dados_reais.open", "None", "—", "Não coletado"),
                    _field("dados_reais.high", "None", "—", "Não coletado"),
                    _field("dados_reais.low", "None", "—", "Não coletado"),
                    _field("dados_reais.volume", "None", "—", "Não coletado"),
                    _field("dados_reais.premarket_change", "None", "—", "Não aplicável"),
                    _field("dados_reais.premarket_close", "None", "—", "Não aplicável"),
                ],
            },
            {
                "nome": "WINFUT / WDOFUT — montagem final",
                "campos": [
                    _field("ativo", "str", "literal", "BMFBOVESPA:WIN1!..."),
                    _field("fonte", "str", "MT5 | CONGELADO | CACHE", "Origem"),
                    _field("timestamp", "ISO", "datetime.now()", "Momento"),
                    _field("status", "str", "OK implícito", "N/A"),
                    _field("dados_reais.close", "float", "last / média bid-ask", "Preço do contrato"),
                    _field("dados_reais.open", "float", "info.open (D1)", "Abertura"),
                    _field("dados_reais.high", "float", "info.high (D1)", "Máxima"),
                    _field("dados_reais.low", "float", "info.low (D1)", "Mínima"),
                    _field("dados_reais.change_percent", "float", "calculado", "(close/prev −1)×100"),
                    _field("dados_reais.volume", "float", "volume_d1", "Volume"),
                    _field("dados_reais.fechamento_anterior", "float", "prev_close", "Fech. anterior"),
                ],
            },
            {
                "nome": "Unificado (derivado)",
                "campos": [
                    _field("preco", "float", "close do ativo", "Preço / último"),
                    _field("variacao_pct", "float", "change_percent", "% de variação"),
                    _field("change_daily", "float|null", "change_daily", "Var% diária"),
                    _field("premarket_change", "float|null", "premarket_change", "Var% pré-market"),
                    _field("premarket_close", "float|null", "premarket_close", "Preço pré-market"),
                    _field("premarket_volume", "float|null", "premarket_volume", "Volume pré-market"),
                    _field("volume", "float|null", "volume", "Volume regular"),
                    _field("bid", "float|null", "bid", "Melhor compra"),
                    _field("ask", "float|null", "ask", "Melhor venda"),
                    _field("ticker_original", "str", "ativo", "Ticker de origem"),
                    _field("status", "str", "status", "OK / SEM_DADOS / ERRO"),
                    _field("fonte", "str", "fonte", "Origem do dado"),
                    _field("timestamp_coleta", "ISO", "timestamp", "Momento da coleta"),
                ],
            },
        ],
    },
    {
        "arquivo": "Coletor_MT5_v2_2.py",
        "descricao": "Coleta OHLC, market book e contratos vigentes via MT5",
        "fonte": "MetaTrader5",
        "saidas": ["Coletas/Dados_MT5_v2_2.json"],
        "filtros": "WIN/WDO front-month; DI1 session_volume",
        "blocos": [{
            "nome": "WIN / WDO / DI1",
            "campos": [
                _field("ativo", "str", "literal", "WIN, WDO, DI1"),
                _field("descricao", "str", "cfg", "Descrição"),
                _field("contrato_principal", "str", "selecionar_contrato()", "Ex: WINZ26"),
                _field("timestamp", "ISO", "datetime.now()", "Momento"),
                _field("bid", "float", "tick.bid", "Melhor compra"),
                _field("ask", "float", "tick.ask", "Melhor venda"),
                _field("last", "float", "tick.last", "Último negócio"),
                _field("volume", "float", "tick.volume", "Volume do tick"),
                _field("spread", "float", "ask − bid", "Spread"),
                _field("open", "float", "D1 rates[-1].open", "Abertura"),
                _field("high", "float", "D1 rates[-1].high", "Máxima"),
                _field("low", "float", "D1 rates[-1].low", "Mínima"),
                _field("close", "float", "D1 rates[-1].close", "Fechamento"),
                _field("volume_d1", "float", "D1 rates[-1].tick_volume", "Volume do dia"),
                _field("prev_close", "float", "session_close", "Fech. anterior"),
                _field("change_percent", "float", "calculado", "Var%"),
                _field("session_close", "float", "= prev_close", "Fech. da sessão"),
                _field("preco_teorico", "float|null", "info.price_theoretical", "Ajuste teórico"),
                _field("vencimento", "ISO|null", "principal.expiracao", "Vencimento"),
                _field("status", "str", "resultado", "OK / ERRO"),
                _field("market_book.disponivel", "bool", "market_book_get", "Book disponível?"),
                _field("market_book.quantidade_niveis", "int", "len(book)", "Níveis"),
                _field("market_book.bids[]", "list", "BOOK_TYPE_BUY", "Níveis de compra"),
                _field("market_book.asks[]", "list", "BOOK_TYPE_SELL", "Níveis de venda"),
                _field("contratos_vigentes[]", "list", "obter_contratos()", "Vigentes"),
            ],
        }],
    },
]

# Restante das funções de renderização e diff (mantidas exatamente iguais às anteriores)
def imprimir_resumo():
    _banner(f"INVENTÁRIO DE COLETAS — RESUMO ({datetime.now().strftime('%Y-%m-%d %H:%M')})")
    if not CONFIG_OK: print(f"\n❌ config.py não importou: {CONFIG_ERRO}")
    print(f"\n📁 Caminhos resolvidos:\n   FILE_MT5_V2    → {CFG_FILE_MT5_V2}\n   FILE_RAM       → {CFG_FILE_RAM}\n   FILE_UNIFICADO → {CFG_FILE_UNIFICADO}")
    for col in COLETORES:
        print(f"\n📦 {col['arquivo']}\n   {col['descricao']}\n   Fonte   : {col['fonte']}\n   Filtros : {col['filtros']}\n   Saídas  :")
        for s in col["saidas"]: print(f"              • {s}")
        rows = []
        for b in col["blocos"]:
            nomes = [f["campo"] for f in b["campos"]]
            rows.append((b["nome"], b.get("aplica_a", "-"), str(len(nomes)), ", ".join(nomes[:6]) + ("…" if len(nomes) > 6 else "")))
        _table(["Bloco", "Aplica a", "Nº campos", "Campos principais"], rows, [30, 40, 10, 60])
        obs = [b for b in col["blocos"] if b.get("obs_geral")]
        if obs:
            print("   ⚠️ Observações:")
            for b in obs: print(f"      • {b['nome']}: {b['obs_geral']}")

def imprimir_detalhado():
    _banner(f"INVENTÁRIO DETALHADO ({datetime.now().strftime('%Y-%m-%d %H:%M')})")
    for col in COLETORES:
        print(f"\n📦 {col['arquivo']}  —  {col['descricao']}")
        for b in col["blocos"]:
            print(f"\n── {b['nome']}  →  {b.get('aplica_a', '-')} ──")
            if b.get("obs_geral"): print(f"   ⚠️ {b['obs_geral']}")
            _table(["Campo", "Tipo", "Origem", "Descrição", "Observação"], [(f["campo"], f["tipo"], f["origem"], f["desc"], f["obs"]) for f in b["campos"]], [34, 22, 24, 42, 32])

def imprimir_problemas():
    problemas = detectar_problemas()
    _banner("DIAGNÓSTICO DE CONFIG")
    if not problemas: print("\n✅ Nenhum problema detectado.\n"); return
    _table(["Severidade", "Origem", "Mensagem"], [(p["severidade"], p["origem"], p["mensagem"]) for p in problemas], [10, 26, 90])

def verificar_json_reais():
    _banner("VERIFICAÇÃO: JSONs reais")
    candidatos = [
        ("Noticias_Calendario.json", os.path.join(COLETAS_DIR, "Noticias_Calendario.json")),
        ("Noticias_Calendario_0900.json", os.path.join(COLETAS_DIR, "Noticias_Calendario_0900.json")),
        (os.path.basename(CFG_FILE_MT5_V2), CFG_FILE_MT5_V2),
        (os.path.basename(CFG_FILE_UNIFICADO), CFG_FILE_UNIFICADO),
        (os.path.basename(CFG_FILE_RAM), CFG_FILE_RAM),
    ]
    for nome, caminho in candidatos:
        print(f"\n📄 {nome}")
        if not os.path.exists(caminho): print(f"   ⚠️ ausente — esperado em {caminho}"); continue
        try:
            with open(caminho, "r", encoding="utf-8") as f: dados = json.load(f)
        except Exception as e: print(f"   ❌ falha lendo: {e}"); continue
        print(f"   path: {caminho}\n   tamanho: {os.path.getsize(caminho):,} bytes   |   chaves topo: {list(dados.keys())}")

def _expandir_campo(campo: str) -> list[str]:
    if "/" not in campo: return [campo]
    parts = campo.split("/")
    if "." in parts[0]:
        prefix = parts[0].rsplit(".", 1)[0] + "."
        return [parts[0]] + [prefix + p for p in parts[1:]]
    return parts

def _campos_do_bloco(arquivo_coletor: str, nome_bloco: str) -> set[str]:
    for col in COLETORES:
        if col["arquivo"] != arquivo_coletor: continue
        for b in col["blocos"]:
            if b["nome"] != nome_bloco: continue
            out = set()
            for f in b["campos"]: out.update(_expandir_campo(f["campo"]))
            return out
    return set()

def _flatten_json_paths(obj, prefix="") -> set[str]:
    out = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            path = f"{prefix}.{k}" if prefix else k
            out.add(path); out |= _flatten_json_paths(v, path)
    elif isinstance(obj, list):
        for item in obj: out |= _flatten_json_paths(item, f"{prefix}[]")
    return out

def _normalizar(path: str) -> str: return path.replace("[]", "")

def _diff_campos(schema_norm: set[str], json_norm: set[str]) -> tuple[set, set]:
    faltando = set()
    for c in schema_norm:
        if c in json_norm or any(j.startswith(c + ".") for j in json_norm): continue
        faltando.add(c)
    extra = set()
    for j in json_norm:
        if j in schema_norm: continue
        coberto = False
        parts = j.split(".")
        for i in range(len(parts) - 1, 0, -1):
            if ".".join(parts[:i]) in schema_norm: coberto = True; break
        if not coberto and any(s.startswith(j + ".") for s in schema_norm): coberto = True
        if not coberto: extra.add(j)
    return faltando, extra

def _classificar_item_ram(item: dict) -> str | None:
    ativo = item.get("ativo", "")
    if ativo == "USD_PTAX": return "USD_PTAX (BACEN)"
    if ativo.startswith(("B3_AJUSTE_", "B3_FECHAMENTO_")):
        return "Ajuste Oficial (TV fallback)" if "TV" in str(item.get("fonte", "")).upper() else "Ajuste BRAPI"
    if ativo.startswith(("WIN_LAST_TICK", "WDO_LAST_TICK", "BMFBOVESPA:WIN", "BMFBOVESPA:WDO")): return "WINFUT / WDOFUT — montagem final"
    if ativo in {c.get("ativo") for c in ATIVOS_FINNHUB if c.get("ativo")}: return "ADRs / BDRs (TV → fallback Finnhub)"
    if ativo in {c.get("ativo") for c in ATIVOS_MT5_B3 if c.get("ativo")}: return "Ações B3 (MT5)"
    if ativo in TICKERS_TRADINGVIEW: return "TradingView Global (macro)"
    return None

def _diff_bloco(bloco_nome: str, arquivo_coletor: str, itens_json: list[dict]) -> dict:
    campos_schema = _campos_do_bloco(arquivo_coletor, bloco_nome)
    itens_com_dados = [it for it in itens_json if (it.get("dados_reais") is not None) or ("dados_reais" not in it)]
    if not itens_com_dados: itens_com_dados = itens_json
    campos_json = set()
    for it in itens_com_dados: campos_json |= _flatten_json_paths(it)
    schema_norm = {_normalizar(c) for c in campos_schema}
    json_norm = {_normalizar(c) for c in campos_json}
    faltando, extra = _diff_campos(schema_norm, json_norm)
    return {"bloco": bloco_nome, "arquivo_coletor": arquivo_coletor, "campos_schema": len(schema_norm), "campos_json": len(json_norm), "faltando": sorted(faltando), "extra": sorted(extra), "n_itens": len(itens_json)}

def _extrair_itens(dados: dict, path: list[str]) -> list[dict]:
    cur = dados
    for k in path:
        if isinstance(cur, dict) and k in cur: cur = cur[k]
        else: return []
    if isinstance(cur, list): return [x for x in cur if isinstance(x, dict)]
    if isinstance(cur, dict): return [cur]
    return []

def _diff_ram(dados: dict) -> list[dict]:
    itens = _extrair_itens(dados, ["coletas"])
    por_bloco: dict[str, list[dict]] = {}
    for it in itens:
        b = _classificar_item_ram(it)
        if b: por_bloco.setdefault(b, []).append(it)
    return [_diff_bloco(b, "Coletor.py", lst) for b, lst in por_bloco.items()]

def diff_todos_jsons() -> dict:
    resultado: dict = {}
    for nome in ("Noticias_Calendario.json", "Noticias_Calendario_0900.json"):
        p = os.path.join(COLETAS_DIR, nome)
        if not os.path.exists(p): resultado[nome] = f"ausente"; continue
        try:
            with open(p, "r", encoding="utf-8") as f: dados = json.load(f)
        except Exception as e: resultado[nome] = f"erro: {e}"; continue
        itens = _extrair_itens(dados, ["calendario_eventos", "eventos"] if nome == "Noticias_Calendario.json" else ["alerta_noticia_0900", "eventos"])
        if not itens: resultado[nome] = "sem eventos"; continue
        resultado[nome] = [_diff_bloco("Evento de calendário", "Coleta_Noticias_Calendario.py", itens)]
    label_mt5 = os.path.basename(CFG_FILE_MT5_V2)
    if os.path.exists(CFG_FILE_MT5_V2):
        try:
            with open(CFG_FILE_MT5_V2, "r", encoding="utf-8") as f: dados = json.load(f)
            ativos = dados.get("ativos", {}) or {}; itens = [v for v in ativos.values() if isinstance(v, dict)]
            resultado[label_mt5] = [_diff_bloco("WIN / WDO / DI1", "Coletor_MT5_v2_2.py", itens)] if itens else "sem ativos"
        except Exception as e: resultado[label_mt5] = f"erro: {e}"
    else: resultado[label_mt5] = f"ausente"
    label_ram = os.path.basename(CFG_FILE_RAM)
    if os.path.exists(CFG_FILE_RAM):
        try:
            with open(CFG_FILE_RAM, "r", encoding="utf-8") as f: dados = json.load(f)
            resultado[label_ram] = _diff_ram(dados)
        except Exception as e: resultado[label_ram] = f"erro: {e}"
    else: resultado[label_ram] = f"ausente"
    label_unif = os.path.basename(CFG_FILE_UNIFICADO)
    if os.path.exists(CFG_FILE_UNIFICADO):
        try:
            with open(CFG_FILE_UNIFICADO, "r", encoding="utf-8") as f: dados = json.load(f)
            ativos = dados.get("ativos", {}) or {}; itens = [v for v in ativos.values() if isinstance(v, dict)]
            resultado[label_unif] = [_diff_bloco("Unificado (derivado)", "Coletor.py", itens)] if itens else "sem ativos"
        except Exception as e: resultado[label_unif] = f"erro: {e}"
    else: resultado[label_unif] = f"ausente"
    return resultado

def imprimir_diff_schema_json():
    _banner("DIFF SCHEMA vs JSONs REAIS")
    resultado = diff_todos_jsons()
    total_drifts = 0
    for nome, diffs in resultado.items():
        print(f"\n📄 {nome}")
        if isinstance(diffs, str): print(f"   ℹ️ {diffs}"); continue
        for d in diffs:
            fal, ext = d["faltando"], d["extra"]
            total_drifts += len(fal) + len(ext)
            if not fal and not ext: print(f"   ✅ [{d['bloco']}] — {d['n_itens']} item(s), {d['campos_schema']} campos, sem drift."); continue
            print(f"   ⚠️ [{d['bloco']}] — (schema={d['campos_schema']}, json={d['campos_json']})")
            if fal: print("      🔻 Schema declara MAS JSON não produziu:"); [print(f"           • {c}") for c in fal]
            if ext: print("      🔺 JSON produziu MAS schema não documenta:"); [print(f"           • {c}") for c in ext]
    if total_drifts == 0: print("\n✅ Nenhum drift detectado.")
    else: print(f"\n⚠️  {total_drifts} divergência(s) entre schema e JSONs reais.")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--detalhado", action="store_true")
    parser.add_argument("--verificar", action="store_true")
    parser.add_argument("--diff", action="store_true")
    parser.add_argument("--tudo", action="store_true")
    args = parser.parse_args()
    if args.tudo:
        imprimir_resumo(); imprimir_problemas(); imprimir_detalhado(); verificar_json_reais(); imprimir_diff_schema_json()
    elif args.diff: imprimir_diff_schema_json()
    elif args.verificar: verificar_json_reais(); imprimir_diff_schema_json()
    elif args.detalhado: imprimir_detalhado()
    else: imprimir_resumo(); imprimir_problemas()

if __name__ == "__main__":
    main()