# ============================================================
# ARQUIVO: Coletor.py
# VERSÃO: 2.9.6 (Escrita Atômica + MT5 Estrangeiro IC Markets + Fallback TV)
# ============================================================

from __future__ import annotations

import json
import logging
import os
import shutil
import ssl
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time as dt_time
from typing import Any, Dict, List, Optional

import MetaTrader5 as mt5
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import (
    BASE_DIR, COLETAS_DIR, ARQUIVOS_ROM, FILE_ROM0, FILE_RAM, FILE_UNIFICADO,
    FILE_MT5_V2, FILE_MT5_ESTRANGEIRO, FILE_LAST_TICK_CONGELADO, FINNHUB_API_KEY,
    TICKERS_TRADINGVIEW, ATIVOS_FINNHUB, ATIVOS_MT5_B3, MAPEAMENTO_TICKERS,
    TIMEOUT_TRADINGVIEW, TIMEOUT_FINNHUB, TIMEOUT_BACEN, MT5_ESTRANGEIRO_STALE_SEG,
    esta_na_janela_ajuste, esta_fora_do_pregao,
    JANELA_AJUSTE_INICIO, JANELA_AJUSTE_FIM,
)

logger = logging.getLogger(__name__)

BASE_DIR = str(BASE_DIR)
COLETAS_DIR = str(COLETAS_DIR)
ARQUIVOS_ROM = [str(p) for p in ARQUIVOS_ROM]
FILE_ROM0 = str(FILE_ROM0)
FILE_RAM = str(FILE_RAM)
FILE_UNIFICADO = str(FILE_UNIFICADO)
FILE_MT5_V2 = str(FILE_MT5_V2)
FILE_MT5_ESTRANGEIRO = str(FILE_MT5_ESTRANGEIRO)
FILE_LAST_TICK_CONGELADO = str(FILE_LAST_TICK_CONGELADO)

for _cfg in ATIVOS_FINNHUB + ATIVOS_MT5_B3:
    if "id_interno" in _cfg and "id_limpo" not in _cfg:
        _cfg["id_limpo"] = _cfg["id_interno"]

os.makedirs(COLETAS_DIR, exist_ok=True)


def _salvar_json_atomico(caminho: str, payload: dict, indent: Optional[int] = None) -> None:
    tmp = f"{caminho}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        if indent is not None:
            json.dump(payload, f, ensure_ascii=False, indent=indent)
        else:
            json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, caminho)


def _build_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(total=2, backoff_factor=0.3, status_forcelist=(429, 500, 502, 503, 504), allowed_methods=["GET", "POST"])
    adapter = HTTPAdapter(max_retries=retry, pool_connections=10, pool_maxsize=10)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({"User-Agent": "Mozilla/5.0"})
    return session


_HTTP = _build_session()


def capturar_last_do_mt5() -> dict:
    resultado: dict = {}
    if os.path.exists(FILE_MT5_V2):
        try:
            with open(FILE_MT5_V2, "r", encoding="utf-8") as f:
                dados = json.load(f)
            timestamp = dados.get("timestamp", datetime.now().isoformat())
            ativos = dados.get("ativos", {})
            for prefixo in ("WIN", "WDO"):
                info_ativo = ativos.get(prefixo, {})
                if info_ativo.get("status") == "OK" or info_ativo.get("last") is not None:
                    last = info_ativo.get("last")
                    contrato = info_ativo.get("contrato_principal")
                    if last is not None and last > 0 and contrato:
                        resultado[prefixo] = {"contrato": contrato, "last": float(last), "timestamp": timestamp, "fonte": "MT5_v2.2"}
            if resultado:
                if "WIN" in resultado:
                    print(f"   ✅ Last WIN via MT5: {resultado['WIN']['last']} ({resultado['WIN']['contrato']})")
                if "WDO" in resultado:
                    print(f"   ✅ Last WDO via MT5: {resultado['WDO']['last']} ({resultado['WDO']['contrato']})")
                return resultado
        except Exception as e:
            print(f"[AVISO] Falha ao ler Dados_MT5_v2_2.json: {e}")
    return resultado


def _coletar_tv_adr(ticker_tv: str) -> Optional[Dict[str, Any]]:
    url = (
        "https://scanner.tradingview." + "com/symbol?"
        f"symbol={ticker_tv}&fields=close,change,premarket_close,premarket_change,postmarket_close,postmarket_change,volume,premarket_volume"
    )

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            res = json.loads(resp.read().decode("utf-8"))

        close_val = res.get("close")
        change_val = res.get("change")
        pre_close = res.get("premarket_close")
        pre_change = res.get("premarket_change")
        post_close = res.get("postmarket_close")
        post_change = res.get("postmarket_change")

        agora = datetime.now().time()
        change_daily = float(change_val) if change_val is not None else 0.0

        if dt_time(10, 30) <= agora <= dt_time(17, 0):
            final_close, final_change, tipo = close_val, change_val, "REGULAR"
        elif agora < dt_time(10, 30):
            if pre_close is not None and float(pre_close) > 0 and pre_change is not None:
                final_close, final_change, tipo = pre_close, pre_change, "PRE"
            else:
                print(f"      [TV] {ticker_tv}: Pré-market indisponível. Descartando.")
                return None
        else:
            if post_close is not None and float(post_close) > 0 and post_change is not None and abs(float(post_change)) > 1e-6:
                final_close, final_change, tipo = post_close, post_change, "POST"
            elif close_val is not None and float(close_val) > 0:
                final_close, final_change, tipo = close_val, change_daily, "REGULAR-CLOSE"
            else:
                print(f"      [TV] {ticker_tv}: After-market e fechamento indisponíveis. Descartando.")
                return None

        if final_close is None or float(final_close) <= 0:
            return None
        if final_change is None:
            return None

        if tipo != "REGULAR":
            print(f"      [TV] {ticker_tv}: {tipo} ({final_change:+.2f}% | Diário: {change_daily:+.2f}%)")

        return {
            "c": float(final_close), "d": 0.0, "dp": float(final_change), "pc": 0.0, "t": 0,
            "change_daily": round(change_daily, 2),
            "premarket_change": round(float(pre_change), 2) if pre_change is not None else None,
            "premarket_close": float(pre_close) if pre_close is not None else None,
            "volume": float(res["volume"]) if res.get("volume") is not None else None,
            "premarket_volume": float(res["premarket_volume"]) if res.get("premarket_volume") is not None else None
        }
    except Exception as e:
        print(f"      [TV] {ticker_tv}: erro {e}")
        return None


def coletar_finnhub() -> List[Dict[str, Any]]:
    timestamp = datetime.now().isoformat()

    def _um(cfg: dict) -> dict:
        ticker = cfg["ticker_coleta"]
        ticker_tv = cfg["ativo"]

        _tv = _coletar_tv_adr(ticker_tv)
        if _tv is not None:
            print(f"   ✅ TV OK para {ticker}: {_tv['dp']:+.2f}% (Diário: {_tv.get('change_daily', 0.0):+.2f}%)")
            return {
                "ativo": cfg["ativo"], "fonte": "TRADINGVIEW", "timestamp": timestamp, "status": "OK",
                "dados_reais": {
                    "close": _tv["c"], "open": None, "high": None, "low": None,
                    "change_percent": round(_tv["dp"], 2), "volume": _tv.get("volume"), "var_abs": 0.0, "fechamento_anterior": 0.0,
                    "change_daily": _tv.get("change_daily", 0.0),
                    "premarket_change": _tv.get("premarket_change"),
                    "premarket_close": _tv.get("premarket_close"),
                    "premarket_volume": _tv.get("premarket_volume")
                }
            }

        if not FINNHUB_API_KEY:
            return {"ativo": cfg["ativo"], "fonte": "NENHUMA", "timestamp": timestamp, "status": "ERRO", "dados_reais": None}

        url = "https://finnhub." + f"io/api/v1/quote?symbol={ticker}&token={FINNHUB_API_KEY}"

        try:
            res = _HTTP.get(url, timeout=TIMEOUT_FINNHUB or 5).json()
            if "c" in res and res["c"] != 0:
                dp = round(float(res.get("dp", 0)), 2)
                return {
                    "ativo": cfg["ativo"], "fonte": "FINNHUB", "timestamp": timestamp, "status": "OK",
                    "dados_reais": {
                        "close": float(res["c"]), "open": None, "high": None, "low": None,
                        "change_percent": dp, "volume": None, "var_abs": round(float(res.get("d", 0)), 2), "fechamento_anterior": float(res.get("pc", 0)),
                        "change_daily": dp, "premarket_change": None, "premarket_close": None, "premarket_volume": None
                    }
                }
            return {"ativo": cfg["ativo"], "fonte": "FINNHUB", "timestamp": timestamp, "status": "SEM_DADOS", "dados_reais": None}
        except Exception as e:
            logger.warning("[COLETOR] Falha Finnhub para %s: %s", ticker, e)
            return {"ativo": cfg["ativo"], "fonte": "FINNHUB", "timestamp": timestamp, "status": "ERRO", "dados_reais": None}

    with ThreadPoolExecutor(max_workers=min(8, len(ATIVOS_FINNHUB))) as ex:
        return list(ex.map(_um, ATIVOS_FINNHUB))


def coletar_mt5_acoes_b3(mt5_ja_inicializado: bool = False) -> List[Dict[str, Any]]:
    timestamp = datetime.now().isoformat()
    resultados: List[Dict[str, Any]] = []
    own_init = False
    if not mt5_ja_inicializado:
        if not mt5.initialize():
            return resultados
        own_init = True
    try:
        for cfg in ATIVOS_MT5_B3:
            symbol = cfg["ticker_coleta"]
            mt5.symbol_select(symbol, True)
            info = mt5.symbol_info(symbol)
            tick = mt5.symbol_info_tick(symbol)
            if not info or not tick:
                resultados.append({"ativo": cfg["ativo"], "fonte": "MT5", "timestamp": timestamp, "status": "ERRO", "dados_reais": None})
                continue
            prev_close = float(getattr(info, "session_close", 0.0) or 0.0)
            preco = float(tick.last if tick.last > 0 else (tick.bid if tick.bid > 0 else tick.ask))
            if preco <= 0:
                resultados.append({"ativo": cfg["ativo"], "fonte": "MT5", "timestamp": timestamp, "status": "SEM_DADOS", "dados_reais": None})
                continue

            rates_d1 = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_D1, 0, 1)
            if rates_d1 is not None and len(rates_d1) > 0:
                open_val = float(rates_d1[-1]["open"])
                high_val = float(rates_d1[-1]["high"])
                low_val = float(rates_d1[-1]["low"])
            else:
                open_val = float(getattr(info, "session_open", 0.0) or 0.0) or None
                high_val = preco
                low_val = preco

            var_pct = round(((preco / prev_close) - 1) * 100, 2) if prev_close > 0 else 0.0
            bid_val = float(tick.bid) if tick.bid > 0 else None
            ask_val = float(tick.ask) if tick.ask > 0 else None
            vol_val = float(getattr(info, "session_volume", 0) or getattr(tick, "volume", 0) or 0) or None

            resultados.append({
                "ativo": cfg["ativo"], "fonte": "MT5", "timestamp": timestamp, "status": "OK",
                "dados_reais": {
                    "close": preco,
                    "open": open_val,
                    "high": high_val,
                    "low": low_val,
                    "change_percent": var_pct,
                    "volume": vol_val,
                    "var_abs": round(preco - prev_close, 2) if prev_close > 0 else 0.0,
                    "fechamento_anterior": prev_close,
                    "change_daily": var_pct,
                    "premarket_change": None,
                    "premarket_close": None,
                    "bid": bid_val,
                    "ask": ask_val
                }
            })
    finally:
        if own_init:
            mt5.shutdown()
    return resultados

def coletar_mt5_estrangeiro() -> List[Dict[str, Any]]:
    """
    Lê Dados_MT5_Estrangeiro.json gerado pelo daemon Coletor_Estrangeiro_CMvA.py.
    Valida se o arquivo está fresco (<= MT5_ESTRANGEIRO_STALE_SEG) usando mtime do SO
    para evitar problemas de fuso/clock. Retorna itens no formato padrão do pipeline
    usando o ID interno como 'ativo' para substituir os equivalentes do TradingView.
    """
    if not os.path.exists(FILE_MT5_ESTRANGEIRO):
        return []

    try:
        idade_arq = time.time() - os.path.getmtime(FILE_MT5_ESTRANGEIRO)
        if idade_arq > MT5_ESTRANGEIRO_STALE_SEG:
            logger.warning(
                "[COLETOR] Dados_MT5_Estrangeiro.json desatualizado (%.1fs > %ss). Acionando fallback TV.",
                idade_arq,
                MT5_ESTRANGEIRO_STALE_SEG,
            )
            return []

        with open(FILE_MT5_ESTRANGEIRO, "r", encoding="utf-8") as f:
            payload = json.load(f)

        ativos_dict = payload.get("ativos") or {}
        if not ativos_dict:
            return []

        resultados: List[Dict[str, Any]] = []
        timestamp_coleta = datetime.now().isoformat()

        for id_interno, info in ativos_dict.items():
            preco = float(info.get("preco") or 0.0)
            if preco <= 0:
                continue

            fech_ant = float(info.get("fechamento_anterior") or 0.0)
            var_diaria = float(
                info.get("variacao_diaria_pct")
                if info.get("variacao_diaria_pct") is not None
                else (info.get("variacao_pct") or 0.0)
            )
            var_abs = (
                float(info.get("variacao_diaria_abs"))
                if info.get("variacao_diaria_abs") is not None
                else (round(preco - fech_ant, 6) if fech_ant > 0 else 0.0)
            )
            var_abertura = info.get("variacao_abertura_pct")

            bid = info.get("bid")
            ask = info.get("ask")
            op = info.get("open")
            hi = info.get("high")
            lo = info.get("low")
            simbolo_mt5 = info.get("simbolo_mt5") or id_interno

            ts_tick_raw = info.get("timestamp_tick_br")
            ts_tick_iso = (
                ts_tick_raw.replace(" ", "T")
                if isinstance(ts_tick_raw, str)
                else timestamp_coleta
            )
            var_ext_pre = (
                round(float(var_abertura), 4)
                if var_abertura is not None
                else round(var_diaria, 4)
            )

            resultados.append({
                "ativo": id_interno,
                "fonte": f"MT5_ICMARKETS({simbolo_mt5})",
                "timestamp": timestamp_coleta,
                "timestamp_tick": ts_tick_iso,
                "status": "OK",
                "dados_reais": {
                    "close": preco,
                    "open": float(op) if op is not None else None,
                    "high": float(hi) if hi is not None else None,
                    "low": float(lo) if lo is not None else None,
                    "change_percent": var_ext_pre,
                    "volume": None,
                    "var_abs": round(var_abs, 6),
                    "fechamento_anterior": fech_ant if fech_ant > 0 else None,
                    "change_daily": round(var_diaria, 4),
                    "premarket_change": var_ext_pre,
                    "premarket_close": preco,
                    "bid": float(bid) if bid is not None else None,
                    "ask": float(ask) if ask is not None else None,
                },
            })

        if resultados:
            print(f"   ✅ MT5 Estrangeiro OK: {len(resultados)} ativos ao vivo ({', '.join(r['ativo'] for r in resultados)})")
        return resultados
    except Exception as e:
        logger.warning("[COLETOR] Falha ao ler Dados_MT5_Estrangeiro.json: %s", e)
        return []

def _fetch_url_com_retry(url: str, ctx=None, data: bytes = None, tentativas: int = 3, timeout: int = 10, headers: dict = None) -> bytes:
    headers = headers or {"User-Agent": "Mozilla/5.0"}
    for tent in range(1, tentativas + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=headers)
            if ctx is not None:
                with urllib.request.urlopen(req, context=ctx, timeout=timeout) as resp:
                    return resp.read()
            else:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    return resp.read()
        except Exception as e:
            if tent == tentativas:
                raise e
            time.sleep(2 ** (tent - 1))
    return b""


def coletar_bacen_ptax():
    timestamp = datetime.now().isoformat()  # <-- Padronizado com o resto do Coletor.py
    #timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    headers_bcb = {
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    }

    # 1. Tenta API SGS Série 10813 (Dólar comercial venda PTAX)
    try:
        url = "https://api." + "bcb.gov.br/dados/serie/bcdata.sgs.10813/dados/ultimos/2?formato=json"
        resp = _HTTP.get(url, headers=headers_bcb, timeout=8)
        if resp.status_code == 200 and resp.text and resp.text.strip().startswith("["):
            dados = resp.json()
            if dados:
                ultimo = float(str(dados[-1]["valor"]).replace(",", "."))
                anterior = float(str(dados[-2]["valor"]).replace(",", ".")) if len(dados) > 1 else ultimo
                var_pct = round(((ultimo - anterior) / anterior) * 100, 4) if anterior > 0 else 0.0
                return {
                    "ativo": "USD_PTAX", "fonte": "BACEN", "timestamp": timestamp, "status": "OK",
                    "dados_reais": {
                        "close": ultimo, "open": None, "high": None, "low": None,
                        "change_percent": var_pct, "change_daily": var_pct,
                        "volume": None, "fechamento_anterior": anterior,
                        "var_abs": round(ultimo - anterior, 4),
                    }
                }
    except Exception as e:
        logger.warning("[COLETOR] Falha SGS BCB PTAX: %s", e)

    # 2. Fallback: API Olinda PTAX (últimos 5 dias úteis)
    try:
        from datetime import timedelta
        dt_fim = datetime.now().strftime("%m-%d-%Y")
        dt_ini = (datetime.now() - timedelta(days=7)).strftime("%m-%d-%Y")
        url_olinda = (
            "https://olinda." + "bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
        "CotacaoDolarPeriodo(dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)?"
        f"@dataInicial='{dt_ini}'&@dataFinalCotacao='{dt_fim}'&$top=2&$orderby=dataHoraCotacao%20desc&$format=json"
        )
        resp = _HTTP.get(url_olinda, headers=headers_bcb, timeout=8)
        if resp.status_code == 200 and resp.text and resp.text.strip().startswith("{"):
            vals = resp.json().get("value") or []
            if vals:
                ultimo = float(vals[0]["cotacaoVenda"])
                anterior = float(vals[1]["cotacaoVenda"]) if len(vals) > 1 else ultimo
                var_pct = round(((ultimo - anterior) / anterior) * 100, 4) if anterior > 0 else 0.0
                return {
                    "ativo": "USD_PTAX", "fonte": "BACEN_OLINDA", "timestamp": timestamp, "status": "OK",
                    "dados_reais": {
                        "close": ultimo, "open": None, "high": None, "low": None,
                        "change_percent": var_pct, "change_daily": var_pct,
                        "volume": None, "fechamento_anterior": anterior,
                        "var_abs": round(ultimo - anterior, 4),
                    }
                }
    except Exception as e:
        logger.warning("[COLETOR] Falha Olinda BCB PTAX: %s", e)

    # 3. Fallback de disco: recupera o último PTAX válido salvo em Coleta_rom-0.json
    for arq_cache in (FILE_RAM, FILE_ROM0):
        if os.path.exists(arq_cache):
            try:
                with open(arq_cache, "r", encoding="utf-8") as f:
                    for item in json.load(f).get("coletas") or []:
                        if item.get("ativo") == "USD_PTAX" and item.get("status") == "OK":
                            dados_cache = item.get("dados_reais") or {}
                            if dados_cache.get("close"):
                                return {
                                    "ativo": "USD_PTAX", "fonte": "BACEN_CACHE",
                                    "timestamp": timestamp, "status": "OK",
                                    "dados_reais": dados_cache
                                }
            except Exception:
                pass

    return {"ativo": "USD_PTAX", "fonte": "BACEN", "timestamp": timestamp, "status": "SEM_DADOS", "dados_reais": None}


def _descobrir_contrato_win() -> Optional[str]:
    if os.path.exists(FILE_MT5_V2):
        try:
            with open(FILE_MT5_V2, "r", encoding="utf-8") as f:
                contrato = ((json.load(f).get("ativos") or {}).get("WIN", {}).get("contrato_principal"))
            if contrato and str(contrato).upper().startswith("WIN"):
                return str(contrato).upper()
        except Exception as e:
            logger.warning("[COLETOR] Falha descobrindo contrato WIN em %s: %s", FILE_MT5_V2, e)
    return None


def _descobrir_contrato_wdo() -> Optional[str]:
    if os.path.exists(FILE_MT5_V2):
        try:
            with open(FILE_MT5_V2, "r", encoding="utf-8") as f:
                contrato = ((json.load(f).get("ativos") or {}).get("WDO", {}).get("contrato_principal"))
            if contrato and str(contrato).upper().startswith("WDO"):
                return str(contrato).upper()
        except Exception as e:
            logger.warning("[COLETOR] Falha descobrindo contrato WDO em %s: %s", FILE_MT5_V2, e)
    return None


def coletar_ajuste_brapi() -> List[dict]:
    timestamp = datetime.now().isoformat()
    saida: List[dict] = []
    simbolos = [s for s in (_descobrir_contrato_win(), _descobrir_contrato_wdo()) if s]
    if not simbolos:
        logger.warning("[COLETOR] BRAPI sem contratos vigentes no MT5 — pulando consulta.")
        return []
    try:
        url = "https://brapi." + f"dev/api/v2/futures/quote?symbols={','.join(simbolos)}"

        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            dados = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        logger.warning("[COLETOR] Falha na API da BRAPI (coletar_ajuste_brapi): %s", e)
        return []

    for item in dados.get("quotes") or []:
        symbol = str(item.get("symbol", "")).upper()
        prefixo = "WIN" if symbol.startswith("WIN") else ("WDO" if symbol.startswith("WDO") else None)
        if not prefixo:
            continue

        if item.get("settlement"):
            saida.append({"ativo": f"B3_AJUSTE_{prefixo}", "fonte": "BRAPI", "timestamp": timestamp, "status": "OK", "dados_reais": {"close": float(item["settlement"]), "open": None, "high": None, "low": None, "change_percent": None, "volume": None}})
        if item.get("close"):
            saida.append({"ativo": f"B3_FECHAMENTO_{prefixo}", "fonte": "BRAPI", "timestamp": timestamp, "status": "OK", "dados_reais": {"close": float(item["close"]), "open": None, "high": None, "low": None, "change_percent": None, "volume": None}})
    return saida


def coletar_ajuste_oficial(silencioso: bool = False) -> List[dict]:
    timestamp = datetime.now().isoformat()
    hora_atual = datetime.now().time()
    if JANELA_AJUSTE_FIM < hora_atual < JANELA_AJUSTE_INICIO:
        return []

    def _um(item: dict) -> dict:
        url = "https://scanner.tradingview." + f"com/symbol?symbol={item['ticker']}&fields=close"

        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=TIMEOUT_TRADINGVIEW or 10) as resp:
                res = json.loads(resp.read().decode("utf-8"))
            return {"ativo": item["ativo"], "fonte": "TV", "timestamp": timestamp, "status": "OK", "dados_reais": {"close": float(res["close"]) if res.get("close") else None, "open": None, "high": None, "low": None, "change_percent": None, "volume": None}}
        except Exception as e:
            logger.warning("[COLETOR] Falha em coletar_ajuste_oficial (%s): %s", item['ativo'], e)
            return {"ativo": item["ativo"], "fonte": "TV", "timestamp": timestamp, "status": "ERRO", "dados_reais": None}

    with ThreadPoolExecutor(max_workers=2) as ex:
        return list(ex.map(_um, [{"ativo": "B3_AJUSTE_WIN", "ticker": "BMFBOVESPA:WIN1!"}, {"ativo": "B3_AJUSTE_WDO", "ticker": "BMFBOVESPA:WDO1!"}]))


def coletar_tradingview() -> List[dict]:
    url = "https://scanner.tradingview." + "com/global/scan"

    timestamp = datetime.now().isoformat()
    try:
        data = json.dumps({"symbols": {"tickers": TICKERS_TRADINGVIEW}, "columns": ["close", "open", "high", "low", "change", "volume"]}).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=TIMEOUT_TRADINGVIEW or 10) as resp:
            resultados = []
            for item in json.loads(resp.read().decode("utf-8")).get("data", []):
                vals = item.get("d", [])
                if len(vals) >= 5 and vals[0] is not None:
                    var = float(vals[4]) if vals[4] else 0.0
                    resultados.append({
                        "ativo": item.get("s"), "fonte": "TRADINGVIEW", "timestamp": timestamp, "status": "OK",
                        "dados_reais": {
                            "close": float(vals[0]), "open": float(vals[1]) if vals[1] else None,
                            "high": float(vals[2]) if vals[2] else None, "low": float(vals[3]) if vals[3] else None,
                            "change_percent": var, "volume": float(vals[5]) if len(vals) > 5 and vals[5] else None,
                            "change_daily": var, "premarket_change": None, "premarket_close": None
                        }
                    })
            return resultados
    except Exception as e:
        logger.warning("[COLETOR] Falha em coletar_tradingview: %s", e)
        return []


INTERVALO_ROTACAO_SEGUNDOS = 120  # Rotaciona a fila ROM-1..ROM-11 a cada 2 minutos


def executar_rotacao_memoria(is_ram_mode: bool = False) -> str:
    if is_ram_mode:
        return FILE_RAM

    alvo_rom_0 = ARQUIVOS_ROM[0]
    alvo_rom_1 = ARQUIVOS_ROM[1]

    # Verifica a idade do ROM-1 (ou ROM-0 na primeira execução) para rotacionar a cada 120s
    referencia = alvo_rom_1 if os.path.exists(alvo_rom_1) else alvo_rom_0
    deve_rotacionar = True
    if os.path.exists(referencia):
        if (time.time() - os.path.getmtime(referencia)) < INTERVALO_ROTACAO_SEGUNDOS:
            deve_rotacionar = False

    if deve_rotacionar:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Rotação de memória (12 slots | ciclo 2m)...")
        for i in range(len(ARQUIVOS_ROM) - 1, 0, -1):
            origem, destino = ARQUIVOS_ROM[i - 1], ARQUIVOS_ROM[i]
            if os.path.exists(origem):
                try:
                    os.replace(origem, destino)
                except OSError:
                    shutil.copy2(origem, destino)

    return alvo_rom_0


def gerar_arquivo_unificado(coletas: List[dict]) -> None:
    ativos_map = {}
    for item in coletas:
        ativo_raw, dados = item.get("ativo"), (item.get("dados_reais") or {})
        nome = MAPEAMENTO_TICKERS.get(ativo_raw, ativo_raw)

        ch_daily = dados.get("change_daily")
        pre_ch = dados.get("premarket_change")
        pre_close = dados.get("premarket_close")
        vol = dados.get("volume")
        pre_vol = dados.get("premarket_volume")
        bid = dados.get("bid")
        ask = dados.get("ask")
        op = dados.get("open")
        hi = dados.get("high")
        lo = dados.get("low")
        prev_c = dados.get("fechamento_anterior")
        p_teo = dados.get("preco_teorico")

        ativos_map[nome] = {
            "preco": float(dados.get("close") or 0.0),
            "variacao_pct": float(dados.get("change_percent") or 0.0),
            "change_daily": float(ch_daily) if ch_daily is not None else None,
            "premarket_change": float(pre_ch) if pre_ch is not None else None,
            "premarket_close": float(pre_close) if pre_close is not None else None,
            "premarket_volume": float(pre_vol) if pre_vol is not None else None,
            "volume": float(vol) if vol is not None else None,
            "bid": float(bid) if bid is not None else None,
            "ask": float(ask) if ask is not None else None,
            "open": float(op) if op is not None else None,
            "high": float(hi) if hi is not None else None,
            "low": float(lo) if lo is not None else None,
            "fechamento_anterior": float(prev_c) if prev_c is not None else None,
            "preco_teorico": float(p_teo) if p_teo is not None else None,
            "ticker_original": ativo_raw,
            "status": item.get("status", "OK"),
            "fonte": item.get("fonte") or "DESCONHECIDA",
            "timestamp_coleta": item.get("timestamp")
        }
    _salvar_json_atomico(FILE_UNIFICADO, {"metadata": {"timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "total_ativos": len(ativos_map)}, "ativos": ativos_map})
    print(f"✅ Unificado: {FILE_UNIFICADO}")


def _montar_win_wdo_mt5(coletas: List[dict]) -> bool:
    mt5_json = {}
    if os.path.exists(FILE_MT5_V2):
        try:
            with open(FILE_MT5_V2, "r", encoding="utf-8") as f:
                mt5_json = json.load(f)
        except Exception as e:
            logger.warning("[COLETOR] Falha lendo %s em _montar_win_wdo_mt5: %s", FILE_MT5_V2, e)
    lasts = capturar_last_do_mt5()
    ativos_mt5 = (mt5_json.get("ativos") or {})
    ts = datetime.now().isoformat()
    fora_pregao = esta_fora_do_pregao()
    montou = False
    fech_brapi = {item["ativo"]: float((item.get("dados_reais") or {}).get("close")) for item in coletas if item.get("ativo") in ("B3_FECHAMENTO_WIN", "B3_FECHAMENTO_WDO") and item.get("status") == "OK" and (item.get("dados_reais") or {}).get("close")}
    freeze_map = {}
    cache_itens = []
    if not fora_pregao:
        if os.path.exists(FILE_LAST_TICK_CONGELADO):
            try:
                with open(FILE_LAST_TICK_CONGELADO, "r", encoding="utf-8") as f:
                    freeze_map = json.load(f).get("ticks") or {}
            except Exception as e:
                logger.warning("[COLETOR] Falha lendo %s (freeze_map): %s", FILE_LAST_TICK_CONGELADO, e)
        if not freeze_map:
            for arq in (FILE_RAM, FILE_ROM0):
                if os.path.exists(arq):
                    try:
                        with open(arq, "r", encoding="utf-8") as f:
                            cache_itens = json.load(f).get("coletas") or []
                        if cache_itens:
                            break
                    except Exception as e:
                        logger.warning("[COLETOR] Falha lendo cache %s: %s", arq, e)

    for prefixo, (ativo_last, ativo_fut) in {"WIN": ("WIN_LAST_TICK", "BMFBOVESPA:WIN1!"), "WDO": ("WDO_LAST_TICK", "BMFBOVESPA:WDO1!")}.items():
        info = ativos_mt5.get(prefixo) or {}
        last_val = (lasts.get(prefixo) or {}).get("last") or info.get("last")
        if (last_val is None or float(last_val) <= 0) and fech_brapi.get(f"B3_FECHAMENTO_{prefixo}"):
            last_val = fech_brapi[f"B3_FECHAMENTO_{prefixo}"]
            print(f"   🔄 {prefixo}: MT5 sem last — usando brapi")

        if last_val is not None and float(last_val) > 0:
            last_val, last_real = float(last_val), float(last_val)
            close_d1 = info.get("close")
            if close_d1 and float(close_d1) > 0:
                last_real = float(close_d1)
            prev_c, var_pct = info.get("prev_close") or info.get("session_close"), info.get("change_percent")
            bid, ask = info.get("bid"), info.get("ask")
            if var_pct is None and prev_c and float(prev_c) > 0:
                var_pct = round(((last_val / float(prev_c)) - 1) * 100, 4)
            last_fut = last_val
            if isinstance(bid, (int, float)) and isinstance(ask, (int, float)) and bid > 0 and ask > 0 and (last_fut < bid or last_fut > ask):
                last_fut = round((float(bid) + float(ask)) / 2.0, 1)

            ohlc_fut = {
                "close": last_fut,
                "open": info.get("open"),
                "high": info.get("high"),
                "low": info.get("low"),
                "bid": float(bid) if isinstance(bid, (int, float)) and bid > 0 else None,
                "ask": float(ask) if isinstance(ask, (int, float)) and ask > 0 else None,
                "preco_teorico": info.get("preco_teorico"),
                "change_percent": var_pct,
                "change_daily": var_pct,
                "volume": info.get("volume_d1") or info.get("volume"),
                "fechamento_anterior": float(prev_c) if prev_c else None,
            }

            ohlc_last = dict(ohlc_fut)
            ohlc_last["close"] = last_real
            if prev_c and float(prev_c) > 0:
                ohlc_last["change_percent"] = round(((last_real / float(prev_c)) - 1) * 100, 4)

            coletas.append({"ativo": ativo_fut, "fonte": "MT5", "timestamp": ts, "status": "OK", "dados_reais": ohlc_fut})
            if prefixo == "WIN":
                montou = True

            if fora_pregao:
                coletas.append({"ativo": ativo_last, "fonte": "MT5", "timestamp": ts, "status": "OK", "dados_reais": ohlc_last})
                if "ticks_para_congelar" not in locals():
                    ticks_para_congelar = {}
                ticks_para_congelar[ativo_last] = coletas[-1]
            else:
                frozen = freeze_map.get(ativo_last)
                if frozen and (frozen.get("dados_reais") or {}).get("close"):
                    frozen["timestamp"], frozen["fonte"] = ts, "CONGELADO"
                    coletas.append(frozen)
                else:
                    for it in cache_itens:
                        if it.get("ativo") == ativo_last:
                            it["timestamp"], it["fonte"] = ts, "CACHE"
                            coletas.append(it)
                            break
    if fora_pregao and locals().get("ticks_para_congelar"):
        atual = {}
        if os.path.exists(FILE_LAST_TICK_CONGELADO):
            try:
                with open(FILE_LAST_TICK_CONGELADO, "r", encoding="utf-8") as f:
                    atual = json.load(f).get("ticks") or {}
            except Exception as e:
                logger.warning("[COLETOR] Falha relendo %s antes de gravar: %s", FILE_LAST_TICK_CONGELADO, e)
        atual.update(ticks_para_congelar)
        _salvar_json_atomico(FILE_LAST_TICK_CONGELADO, {"timestamp_congelamento": datetime.now().isoformat(), "fonte": "MT5", "ticks": atual}, indent=2)
    return montou


def coletar_di1_mt5() -> List[dict]:
    timestamp = datetime.now().isoformat()
    if not os.path.exists(FILE_MT5_V2):
        return []
    mapa_di = {
        "DI1F27": "BMFBOVESPA:DI1F2027",
        "DI1F2027": "BMFBOVESPA:DI1F2027",
        "DI1F29": "BMFBOVESPA:DI1F2029",
        "DI1F2029": "BMFBOVESPA:DI1F2029",
        "DI1F31": "BMFBOVESPA:DI1F2031",
        "DI1F2031": "BMFBOVESPA:DI1F2031",
    }
    resultados_di: List[dict] = []
    vistos = set()
    try:
        with open(FILE_MT5_V2, "r", encoding="utf-8") as f:
            dados = json.load(f)

        di1_info = dados.get("ativos", {}).get("DI1", {})
        contrato_principal = str(di1_info.get("contrato_principal") or "").upper()
        contratos = di1_info.get("contratos_vigentes", [])

        for c in contratos:
            cod = str(c.get("contrato") or "").upper()
            ativo_tv = mapa_di.get(cod)
            if not ativo_tv or ativo_tv in vistos:
                continue

            prev_close = float(c.get("prev_close") or 0.0)
            last = float(c.get("last") or 0.0)
            bid = float(c.get("bid") or 0.0)
            ask = float(c.get("ask") or 0.0)

            preco_efetivo = last if last > 0 else ((bid + ask) / 2.0 if (bid > 0 and ask > 0) else 0.0)
            if preco_efetivo <= 0 or prev_close <= 0:
                continue

            if cod == contrato_principal:
                open_val = di1_info.get("open")
                high_val = di1_info.get("high")
                low_val = di1_info.get("low")
            else:
                open_val = c.get("open")
                high_val = c.get("high")
                low_val = c.get("low")

            var_pct = ((preco_efetivo / prev_close) - 1.0) * 100.0
            vistos.add(ativo_tv)
            resultados_di.append({
                "ativo": ativo_tv,
                "fonte": "MT5",
                "timestamp": timestamp,
                "status": "OK",
                "dados_reais": {
                    "close": preco_efetivo,
                    "open": float(open_val) if open_val else None,
                    "high": float(high_val) if high_val else None,
                    "low": float(low_val) if low_val else None,
                    "change_percent": round(var_pct, 4),
                    "volume": float(c.get("volume") or 0.0) if c.get("volume") is not None else None,
                    "var_abs": round(preco_efetivo - prev_close, 4),
                    "fechamento_anterior": prev_close,
                    "change_daily": round(var_pct, 4),
                    "premarket_change": None,
                    "premarket_close": None,
                    "bid": bid if bid > 0 else None,
                    "ask": ask if ask > 0 else None,
                },
            })
    except Exception as e:
        logger.warning("[COLETOR] Falha ao extrair curva DI1 do MT5: %s", e)
    return resultados_di


def executar_pipeline_coleta() -> None:
    t0 = datetime.now()
    is_ram = "--ram" in sys.argv
    arquivo_destino = executar_rotacao_memoria(is_ram)
    print(f"[{t0.strftime('%H:%M:%S')}] Iniciando coleta paralela...")

    with ThreadPoolExecutor(max_workers=5) as ex:
        fut_ptax = ex.submit(coletar_bacen_ptax)
        fut_ajuste_brapi = ex.submit(coletar_ajuste_brapi)
        fut_ajuste_tv = ex.submit(coletar_ajuste_oficial, True)
        fut_tv = ex.submit(coletar_tradingview)
        fut_fh = ex.submit(coletar_finnhub)
        ptax, ajustes_brapi, ajustes_tv, tv_dados, finnhub_dados = fut_ptax.result(), fut_ajuste_brapi.result(), fut_ajuste_tv.result(), fut_tv.result(), fut_fh.result()

    coletas: List[dict] = []
    if ajustes_brapi:
        coletas.extend(ajustes_brapi)
    else:
        coletas.extend(ajustes_tv)
    coletas.extend([ptax] + tv_dados + finnhub_dados)

    # Substitui indicadores globais com delay do TV pelos dados ao vivo do MT5 Estrangeiro
    estrangeiro_lista = coletar_mt5_estrangeiro()
    if estrangeiro_lista:
        ids_substituidos = {d["ativo"] for d in estrangeiro_lista}
        coletas = [
            x for x in coletas
            if MAPEAMENTO_TICKERS.get(x.get("ativo"), x.get("ativo")) not in ids_substituidos
        ]
        coletas.extend(estrangeiro_lista)

    print(f"[{datetime.now().strftime('%H:%M:%S')}] Coletando MT5 (WIN_FUT sempre)...")
    mt5_sessao_aberta = False
    try:
        from Coletor_MT5_v2_2 import executar_coleta_mt5_v2
        res_mt5 = executar_coleta_mt5_v2(manter_aberto=True)
        mt5_sessao_aberta = bool(res_mt5 and (res_mt5.get("mt5") or {}).get("conectado"))
    except Exception as e:
        logger.warning("[COLETOR] Falha executando Coletor_MT5_v2_2.executar_coleta_mt5_v2: %s", e)

    try:
        coletas.extend(coletar_mt5_acoes_b3(mt5_ja_inicializado=mt5_sessao_aberta))
    finally:
        if mt5_sessao_aberta:
            mt5.shutdown()
            print("🔌 MT5 desconectado (ciclo unificado).")

    di1_mt5_lista = coletar_di1_mt5()
    if di1_mt5_lista:
        ativos_di_substituidos = {d["ativo"] for d in di1_mt5_lista}
        coletas = [x for x in coletas if x.get("ativo") not in ativos_di_substituidos]
        coletas.extend(di1_mt5_lista)

    _montar_win_wdo_mt5(coletas)

    payload_coleta = {
        "metadata_coleta": {
            "timestamp_coleta": datetime.now().isoformat(),
            "total_ativos": len(coletas),
            "fora_do_pregao": esta_fora_do_pregao(),
        },
        "coletas": coletas,
    }
    _salvar_json_atomico(arquivo_destino, payload_coleta)
    if not is_ram:
        _salvar_json_atomico(FILE_RAM, payload_coleta)

    gerar_arquivo_unificado(coletas)

    try:
        from Validador import executar_validacao
        executar_validacao()
    except Exception as e:
        logger.warning("[COLETOR] Falha ao executar Validador: %s", e)

    print(f"[{datetime.now().strftime('%H:%M:%S')}] Coleta OK | {len(coletas)} itens | {'FORA' if esta_fora_do_pregao() else 'DENTRO'} do pregão")


if __name__ == "__main__":
    print("=" * 60)
    print(" COLETOR TURBO v2.9.6 — Escrita Atômica + MT5 Estrangeiro")
    print("=" * 60)
    executar_pipeline_coleta()