#!/usr/bin/env python3
# ============================================================
# ARQUIVO: Inventario_Coletas.py
# MOTIVO: Gerar tabela exata do que é coletado por cada coletor
# USO:
#   python Inventario_Coletas.py                 # resumo
#   python Inventario_Coletas.py --detalhado     # campo a campo
#   python Inventario_Coletas.py --verificar     # confere JSONs reais
#   python Inventario_Coletas.py --export md     # Markdown
#   python Inventario_Coletas.py --export json   # JSON
# ============================================================
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
COLETAS_DIR = os.path.join(BASE_DIR, "Coletas")
os.makedirs(COLETAS_DIR, exist_ok=True)

# ------------------------------------------------------------
# Config (opcional) — mostra os ativos reais
# ------------------------------------------------------------
try:
    from config import TICKERS_TRADINGVIEW, ATIVOS_FINNHUB, ATIVOS_MT5_B3
except Exception:
    TICKERS_TRADINGVIEW = ["<config.py indisponível>"]
    ATIVOS_FINNHUB = []
    ATIVOS_MT5_B3 = []


# ============================================================
# HELPERS
# ============================================================
def _field(campo, tipo, origem, desc, obs=""):
    return {"campo": campo, "tipo": tipo, "origem": origem, "desc": desc, "obs": obs}


def _clip(s, n):
    s = str(s)
    return s if len(s) <= n else s[: n - 3] + "..."


def _table(headers, rows, max_widths=None):
    if max_widths is None:
        max_widths = [40] * len(headers)
    hc = [_clip(h, max_widths[i]) for i, h in enumerate(headers)]
    rc = [[_clip(c, max_widths[i]) if i < len(r) else "" for i, c in enumerate(r)] for r in rows]
    w = []
    for i, h in enumerate(hc):
        ww = len(h)
        for r in rc:
            if i < len(r):
                ww = max(ww, len(r[i]))
        w.append(ww)
    sep = "+" + "+".join("-" * (x + 2) for x in w) + "+"
    print(sep)
    print("|" + "|".join(f" {h:<{w[i]}} " for i, h in enumerate(hc)) + "|")
    print(sep)
    for r in rc:
        print("|" + "|".join(
            f" {(r[i] if i < len(r) else ''):<{w[i]}} " for i in range(len(hc))
        ) + "|")
    print(sep)


def _banner(t):
    print()
    print("=" * 108)
    print(f" {t}")
    print("=" * 108)


# ============================================================
# SCHEMA — TUDO QUE É COLETADO
# ============================================================
COLETORES = [

    # ---------------------- Notícias / Calendário ----------------------
    {
        "arquivo": "Coleta_Noticias_Calendario.py",
        "descricao": "Calendário econômico (eventos macro)",
        "fonte": "TradingView Economic Calendar API",
        "saidas": [
            "Coletas/Noticias_Calendario.json",
            "Coletas/Noticias_Calendario_0900.json",
        ],
        "filtros": "Países BR + US | Importância 2★ ou 3★ (com ajuste manual por palavras-chave)",
        "blocos": [{
            "nome": "Evento de calendário",
            "aplica_a": "Brasil (BRL) e EUA (USD) — 2★ e 3★",
            "obs_geral": "NÃO coleta OHLC, volume, bid/ask nem livro. Só o evento.",
            "campos": [
                _field("hora", "str 'HH:MM'", "date (UTC) −3h", "Horário de Brasília", "todas as linhas"),
                _field("pais", "str", "country", "Brazil / United States", "todas as linhas"),
                _field("moeda", "str", "country", "BRL / USD", "todas as linhas"),
                _field("evento", "str", "title", "Nome do evento", "todas as linhas"),
                _field("importancia", "int (2|3)", "importance + keywords", "Estrelas", "ajuste manual: cpi, selic, fomc, payrolls…"),
                _field("anterior", "str", "previous", "Valor anterior", "pode ser ''"),
                _field("previsao", "str", "forecast", "Previsão", "pode ser ''"),
                _field("atual", "str", "actual", "Valor atual (após divulgação)", "vazio até divulgar"),
            ],
        }],
    },

    # ---------------------------- Coletor.py ----------------------------
    {
        "arquivo": "Coletor.py",
        "descricao": "Coletor principal — orquestra múltiplas fontes",
        "fonte": "BACEN, BRAPI, TradingView, Finnhub, MetaTrader5",
        "saidas": [
            "Coletas/RAM.json, ROM0..ROM11.json",
            "Coletas/Unificado.json",
        ],
        "filtros": "Deduplicação BRAPI→TV; cache/congelado fora do pregão",
        "blocos": [
            {
                "nome": "USD_PTAX (BACEN)",
                "aplica_a": "SGS 10813 (dólar PTAX)",
                "obs_geral": "NÃO coleta OHLC, volume, bid/ask, spread.",
                "campos": [
                    _field("ativo", "str", "literal", "USD_PTAX"),
                    _field("fonte", "str", "literal", "BACEN"),
                    _field("timestamp", "ISO", "datetime.now()", "Momento"),
                    _field("status", "str", "resultado", "OK / SEM_DADOS"),
                    _field("dados_reais.close", "float", "SGS 10813 último valor", "Cotação PTAX", "só se OK"),
                ],
            },
            {
                "nome": "Ajuste BRAPI",
                "aplica_a": "WIN, WDO — brapi.dev v2/futures/quote",
                "obs_geral": "Só close (settlement e close do contrato). Sem OHLC.",
                "campos": [
                    _field("ativo", "str", "literal", "B3_AJUSTE_WIN, B3_AJUSTE_WDO, B3_FECHAMENTO_WIN, B3_FECHAMENTO_WDO"),
                    _field("fonte", "str", "literal", "BRAPI"),
                    _field("timestamp", "ISO", "datetime.now()", "Momento"),
                    _field("status", "str", "resultado", "OK / ERRO"),
                    _field("dados_reais.close", "float", "settlement | close", "Ajuste ou fechamento", "só se OK"),
                ],
            },
            {
                "nome": "Ajuste Oficial (TV fallback)",
                "aplica_a": "WIN, WDO — TradingView BMFBOVESPA:WIN1!/WDO1!",
                "obs_geral": "Usado só quando BRAPI falha. Só close.",
                "campos": [
                    _field("ativo", "str", "literal", "B3_AJUSTE_WIN, B3_AJUSTE_WDO"),
                    _field("fonte", "str", "literal", "TV"),
                    _field("timestamp", "ISO", "datetime.now()", "Momento"),
                    _field("status", "str", "resultado", "OK / ERRO"),
                    _field("dados_reais.close", "float", "scanner close", "Ajuste oficial"),
                ],
            },
            {
                "nome": "TradingView Global (macro)",
                "aplica_a": f"{len(TICKERS_TRADINGVIEW)} tickers em TICKERS_TRADINGVIEW",
                "obs_geral": "OHLC + volume + var% completos. Sem pre/post-market.",
                "campos": [
                    _field("ativo", "str", "symbol", "Ticker TV (ex: BMFBOVESPA:IBOV, FX_IDC:USDBRL)"),
                    _field("fonte", "str", "literal", "TRADINGVIEW"),
                    _field("timestamp", "ISO", "datetime.now()", "Momento"),
                    _field("status", "str", "resultado", "OK / ERRO"),
                    _field("dados_reais.close", "float", "close", "Último preço"),
                    _field("dados_reais.open", "float", "open", "Abertura"),
                    _field("dados_reais.high", "float", "high", "Máxima"),
                    _field("dados_reais.low", "float", "low", "Mínima"),
                    _field("dados_reais.change_percent", "float", "change", "Variação %"),
                    _field("dados_reais.volume", "float", "volume", "Volume"),
                    _field("dados_reais.change_daily", "float", "= change_percent", "Variação diária (macro = fluxo)"),
                    _field("dados_reais.premarket_change", "None", "—", "Não aplicável"),
                    _field("dados_reais.premarket_close", "None", "—", "Não aplicável"),
                ],
            },
            {
                "nome": "ADRs / BDRs (TradingView → fallback Finnhub)",
                "aplica_a": f"{len(ATIVOS_FINNHUB)} ativos em ATIVOS_FINNHUB",
                "obs_geral": "NÃO coleta OHLC nem volume. TV traz pré/pós; Finnhub só close/var.",
                "campos": [
                    _field("ativo", "str", "cfg['ativo']", "Nome interno (ex: AAPL, MSFT)"),
                    _field("fonte", "str", "TRADINGVIEW | FINNHUB", "Origem efetiva"),
                    _field("timestamp", "ISO", "datetime.now()", "Momento"),
                    _field("status", "str", "resultado", "OK / SEM_DADOS / ERRO"),
                    _field("dados_reais.close", "float", "close/pré/pós conforme BRT", "Preço contextual"),
                    _field("dados_reais.change_percent", "float", "change/pré/pós", "Var% do período"),
                    _field("dados_reais.change_daily", "float", "change (regular)", "Var% diária (fixa)"),
                    _field("dados_reais.premarket_change", "float|null", "premarket_change", "Var% pré-market", "só TV path"),
                    _field("dados_reais.premarket_close", "float|null", "premarket_close", "Preço pré-market", "só TV path"),
                    _field("dados_reais.var_abs", "float", "d", "Variação absoluta", "só Finnhub path"),
                    _field("dados_reais.fechamento_anterior", "float", "pc", "Fech. anterior", "só Finnhub path"),
                    _field("dados_reais.open", "None", "—", "NÃO coletado"),
                    _field("dados_reais.high", "None", "—", "NÃO coletado"),
                    _field("dados_reais.low", "None", "—", "NÃO coletado"),
                    _field("dados_reais.volume", "None", "—", "NÃO coletado"),
                ],
            },
            {
                "nome": "Ações B3 (MT5)",
                "aplica_a": f"{len(ATIVOS_MT5_B3)} ativos em ATIVOS_MT5_B3",
                "obs_geral": "NÃO coleta OHLC/volume via MT5 (usa só o tick). Sem pre/post-market.",
                "campos": [
                    _field("ativo", "str", "cfg['ativo']", "Ticker (ex: PETR4)"),
                    _field("fonte", "str", "literal", "MetaTrader5"),
                    _field("timestamp", "ISO", "datetime.now()", "Momento"),
                    _field("status", "str", "resultado", "OK / SEM_DADOS / ERRO"),
                    _field("dados_reais.close", "float", "last | bid | ask", "Último preço"),
                    _field("dados_reais.change_percent", "float", "calculado", "(preço/fech_ant −1)×100"),
                    _field("dados_reais.change_daily", "float", "= change_percent", "Variação diária"),
                    _field("dados_reais.var_abs", "float", "calculado", "preço − fech_ant"),
                    _field("dados_reais.fechamento_anterior", "float", "session_close", "Fech. anterior"),
                    _field("dados_reais.open/high/low/volume", "None", "—", "NÃO coletado"),
                    _field("dados_reais.premarket_change/close", "None", "—", "NÃO aplicável"),
                ],
            },
            {
                "nome": "WINFUT / WDOFUT — montagem final",
                "aplica_a": "Combina MT5 v2.2 + brapi + cache congelado",
                "obs_geral": "OHLC + volume + var% completos. Sem pre/post-market.",
                "campos": [
                    _field("ativo", "str", "literal", "BMFBOVESPA:WIN1!/WDO1! (futuro) | WIN_LAST_TICK/WDO_LAST_TICK (último real)"),
                    _field("fonte", "str", "MT5 | CONGELADO | CACHE", "Origem"),
                    _field("timestamp", "ISO", "datetime.now()", "Momento"),
                    _field("dados_reais.close", "float", "last / média bid-ask", "Preço do contrato"),
                    _field("dados_reais.open", "float", "info.open (D1)", "Abertura do dia"),
                    _field("dados_reais.high", "float", "info.high (D1)", "Máxima do dia"),
                    _field("dados_reais.low", "float", "info.low (D1)", "Mínima do dia"),
                    _field("dados_reais.change_percent", "float", "calculado", "(close/prev −1)×100"),
                    _field("dados_reais.volume", "float", "volume_d1", "Volume do dia"),
                    _field("dados_reais.fechamento_anterior", "float", "prev_close", "Fech. anterior"),
                ],
            },
        ],
    },

    # -------------------------- Coletor_MT5_v2_2.py --------------------------
    {
        "arquivo": "Coletor_MT5_v2_2.py",
        "descricao": "Coleta OHLC, market book e contratos vigentes via MT5",
        "fonte": "MetaTrader5",
        "saidas": [
            "Coletas/Dados_MT5_v2_2.json",
            "Coletas/Historico_MT5/MT5_v2_2_YYYYMMDD_HHMMSS_*.json (rotação, retenção 7d)",
        ],
        "filtros": "WIN/WDO → front-month (menor vencimento futuro); DI1 → maior session_volume",
        "blocos": [{
            "nome": "WIN / WDO / DI1",
            "aplica_a": "Cada um dos 3 ativos (contrato principal + vigentes)",
            "obs_geral": (
                "ÚNICO coletor que traz OHLC D1 + market book + contratos vigentes. "
                "NÃO coleta pre/post-market (é futuros B3, sem esse conceito)."
            ),
            "campos": [
                _field("ativo", "str", "literal", "WIN, WDO, DI1"),
                _field("descricao", "str", "cfg", "Descrição do ativo"),
                _field("contrato_principal", "str", "selecionar_contrato()", "Ex: WINV26, DI1F27"),
                _field("timestamp", "ISO", "datetime.now()", "Momento"),
                _field("bid", "float", "tick.bid", "Melhor compra"),
                _field("ask", "float", "tick.ask", "Melhor venda"),
                _field("last", "float", "tick.last", "Último negócio"),
                _field("volume", "float", "tick.volume", "Volume do tick"),
                _field("spread", "float", "ask − bid", "Spread"),
                _field("open", "float", "D1 rates[-1].open", "Abertura do dia"),
                _field("high", "float", "D1 rates[-1].high", "Máxima do dia"),
                _field("low", "float", "D1 rates[-1].low", "Mínima do dia"),
                _field("close", "float", "D1 rates[-1].close", "Fechamento do dia"),
                _field("volume_d1", "float", "D1 rates[-1].tick_volume", "Volume do dia (D1)"),
                _field("prev_close", "float", "session_close | rates[-2].close", "Fech. anterior"),
                _field("change_percent", "float", "calculado", "(preço_ref/prev_close −1)×100"),
                _field("session_close", "float", "= prev_close", "Fech. da sessão"),
                _field("preco_teorico", "float|null", "info.price_theoretical", "Preço de ajuste teórico", "pode ser null"),
                _field("vencimento", "ISO|null", "principal.expiracao", "Data de vencimento"),
                _field("status", "str", "resultado", "OK / sem_contrato / sem_tick / ERRO"),
                _field("market_book.disponivel", "bool", "mt5.market_book_get", "Se book está disponível"),
                _field("market_book.quantidade_niveis", "int", "len(book)", "Níveis do book"),
                _field("market_book.bids[]", "list<{preco,volume}>", "BOOK_TYPE_BUY", "Níveis de compra"),
                _field("market_book.asks[]", "list<{preco,volume}>", "BOOK_TYPE_SELL", "Níveis de venda"),
                _field("contratos_vigentes[]", "list", "obter_contratos()", "[{contrato, expiracao, volume, bid, ask, last}]"),
            ],
        }],
    },
]


# ============================================================
# RENDER: RESUMO
# ============================================================
def imprimir_resumo():
    _banner(f"INVENTÁRIO DE COLETAS — RESUMO ({datetime.now().strftime('%Y-%m-%d %H:%M')})")

    for col in COLETORES:
        print()
        print(f"📦 {col['arquivo']}")
        print(f"   {col['descricao']}")
        print(f"   Fonte   : {col['fonte']}")
        print(f"   Filtros : {col['filtros']}")
        print(f"   Saídas  :")
        for s in col["saidas"]:
            print(f"              • {s}")

        headers = ["Bloco", "Aplica a", "Nº campos", "Campos principais"]
        rows = []
        for b in col["blocos"]:
            nomes = [f["campo"] for f in b["campos"]]
            resumo = ", ".join(nomes[:6]) + ("…" if len(nomes) > 6 else "")
            rows.append((b["nome"], b["aplica_a"], str(len(nomes)), resumo))
        _table(headers, rows, max_widths=[30, 34, 10, 60])

        if any(b.get("obs_geral") for b in col["blocos"]):
            print("   ⚠️ Observações (o que NÃO é coletado):")
            for b in col["blocos"]:
                if b.get("obs_geral"):
                    print(f"      • {b['nome']}: {b['obs_geral']}")


# ============================================================
# RENDER: DETALHADO
# ============================================================
def imprimir_detalhado():
    _banner(f"INVENTÁRIO DETALHADO — CAMPO A CAMPO ({datetime.now().strftime('%Y-%m-%d %H:%M')})")

    for col in COLETORES:
        print()
        print(f"📦 {col['arquivo']}  —  {col['descricao']}")
        print(f"   Fonte: {col['fonte']}   |   Filtros: {col['filtros']}")

        for b in col["blocos"]:
            print()
            print(f"── {b['nome']}  →  {b['aplica_a']} ──")
            if b.get("obs_geral"):
                print(f"   ⚠️ {b['obs_geral']}")
            headers = ["Campo", "Tipo", "Origem", "Descrição", "Observação"]
            rows = [(f["campo"], f["tipo"], f["origem"], f["desc"], f["obs"]) for f in b["campos"]]
            _table(headers, rows, max_widths=[34, 22, 24, 42, 32])


# ============================================================
# VERIFICAÇÃO CONTRA JSONs REAIS
# ============================================================
def verificar_json_reais():
    _banner("VERIFICAÇÃO: JSONs reais vs inventário")

    candidatos = [
        ("Noticias_Calendario.json", os.path.join(COLETAS_DIR, "Noticias_Calendario.json")),
        ("Noticias_Calendario_0900.json", os.path.join(COLETAS_DIR, "Noticias_Calendario_0900.json")),
        ("Dados_MT5_v2_2.json", os.path.join(COLETAS_DIR, "Dados_MT5_v2_2.json")),
        ("Unificado.json", os.path.join(COLETAS_DIR, "Unificado.json")),
        ("RAM.json", os.path.join(COLETAS_DIR, "RAM.json")),
    ]

    for nome, caminho in candidatos:
        print()
        print(f"📄 {nome}")
        if not os.path.exists(caminho):
            print("   ⚠️ arquivo não existe (coletor ainda não rodou?)")
            continue
        try:
            with open(caminho, "r", encoding="utf-8") as f:
                dados = json.load(f)
        except Exception as e:
            print(f"   ❌ falha lendo: {e}")
            continue

        tam = os.path.getsize(caminho)
        print(f"   tamanho: {tam:,} bytes   |   chaves topo: {list(dados.keys())}")

        # Heurística de extração de ativos e campos
        ativos, campos = set(), set()

        def _walk(obj):
            if isinstance(obj, dict):
                if "ativo" in obj and isinstance(obj["ativo"], str):
                    ativos.add(obj["ativo"])
                if "nome" in obj and isinstance(obj["nome"], str):
                    ativos.add(obj["nome"])
                if "dados_reais" in obj and isinstance(obj["dados_reais"], dict):
                    for k in obj["dados_reais"].keys():
                        campos.add(f"dados_reais.{k}")
                for k, v in obj.items():
                    _walk(v)
            elif isinstance(obj, list):
                for it in obj:
                    _walk(it)

        _walk(dados)

        if ativos:
            amostra = sorted(ativos)[:20]
            print(f"   ativos ({len(ativos)}): {', '.join(amostra)}" + (" …" if len(ativos) > 20 else ""))
        if campos:
            amostra = sorted(campos)[:20]
            print(f"   campos ({len(campos)}): {', '.join(amostra)}" + (" …" if len(campos) > 20 else ""))


# ============================================================
# EXPORTAR
# ============================================================
def _render_md() -> str:
    linhas = [f"# Inventário de Coletas — {datetime.now().isoformat(timespec='seconds')}", ""]
    for col in COLETORES:
        linhas.append(f"## `{col['arquivo']}`")
        linhas.append("")
        linhas.append(f"- **Descrição:** {col['descricao']}")
        linhas.append(f"- **Fonte:** {col['fonte']}")
        linhas.append(f"- **Filtros:** {col['filtros']}")
        linhas.append("- **Saídas:**")
        for s in col["saidas"]:
            linhas.append(f"  - `{s}`")
        linhas.append("")
        for b in col["blocos"]:
            linhas.append(f"### {b['nome']}")
            linhas.append("")
            linhas.append(f"Aplica-se a: {b['aplica_a']}")
            if b.get("obs_geral"):
                linhas.append("")
                linhas.append(f"> ⚠️ {b['obs_geral']}")
            linhas.append("")
            linhas.append("| Campo | Tipo | Origem | Descrição | Obs |")
            linhas.append("|---|---|---|---|---|")
            for f in b["campos"]:
                linhas.append(
                    f"| `{f['campo']}` | {f['tipo']} | {f['origem']} | {f['desc']} | {f['obs']} |"
                )
            linhas.append("")
    return "\n".join(linhas)


def exportar_markdown(caminho=None):
    caminho = caminho or os.path.join(COLETAS_DIR, "Inventario_Coletas.md")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(_render_md())
    print(f"✅ Markdown exportado: {caminho}")


def exportar_json(caminho=None):
    caminho = caminho or os.path.join(COLETAS_DIR, "Inventario_Coletas.json")
    payload = {
        "metadata": {
            "gerado_em": datetime.now().isoformat(),
            "total_coletores": len(COLETORES),
        },
        "coletores": COLETORES,
    }
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"✅ JSON exportado: {caminho}")


# ============================================================
# MAIN
# ============================================================
def main():
    parser = argparse.ArgumentParser(
        description="Inventário do que é coletado por cada coletor."
    )
    parser.add_argument("--detalhado", action="store_true", help="Mostra campo a campo")
    parser.add_argument("--resumo", action="store_true", help="Mostra só o resumo (padrão)")
    parser.add_argument("--verificar", action="store_true", help="Confere JSONs reais")
    parser.add_argument("--export", choices=["md", "json"], default=None,
                        help="Exporta para Markdown ou JSON")
    parser.add_argument("--tudo", action="store_true", help="Resumo + detalhado + verificação")
    args = parser.parse_args()

    if args.tudo:
        imprimir_resumo()
        imprimir_detalhado()
        verificar_json_reais()
    elif args.detalhado:
        imprimir_detalhado()
    elif args.verificar:
        verificar_json_reais()
    else:
        imprimir_resumo()

    if args.export == "md":
        exportar_markdown()
    elif args.export == "json":
        exportar_json()


if __name__ == "__main__":
    main()