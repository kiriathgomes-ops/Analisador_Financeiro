"""
cache_candles_sp500.py — Cache incremental de candles do S&P 500 (1m / 5m / 15m)

Fonte única: MT5 Estrangeiro (CAMINHO_MT5_ESTRANGEIRO no config.py).
Sem fallback para yfinance ou outras APIs.

Suporta modo normal (cache completo) e modo alinhado aos timestamps do WING27
(--alinhar-win), lendo Coletas/cache/candles_WING27_{TF}m.json.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
CACHE_DIR = BASE_DIR / "Coletas" / "cache"

BRT = timezone(timedelta(hours=-3))
MAX_CACHE_POR_TF = 1500
QTD_REFRESH_INCREMENTAL = 60
GAP_MIN_PERMITIDO_MIN = 5
TF_QTD_PADRAO: Dict[int, int] = {1: 600, 5: 300, 15: 300}

CANDIDATOS_MT5_SP500 = ("US500", "SP500", "S&P500", "ES")

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError as e:
        logger.warning("[CACHE_SP500] stdout.reconfigure indisponivel: %s", e)


def _caminho_mt5_estrangeiro() -> Optional[str]:
    try:
        from config import CAMINHO_MT5_ESTRANGEIRO
        if CAMINHO_MT5_ESTRANGEIRO and os.path.exists(str(CAMINHO_MT5_ESTRANGEIRO)):
            return str(CAMINHO_MT5_ESTRANGEIRO)
    except Exception as e:
        logger.warning("[CACHE_SP500] Falha lendo CAMINHO_MT5_ESTRANGEIRO: %s", e)

    for env_key in ("MT5_ESTRANGEIRO_PATH", "CAMINHO_MT5_ESTRANGEIRO"):
        val = (os.environ.get(env_key) or "").strip()
        if val and os.path.exists(val):
            return val

    fallback = r"C:\Program Files\MetaTrader 5 - Global\terminal64.exe"
    return fallback if os.path.exists(fallback) else None


def _cache_path(simbolo: str, tf_min: int, sufixo: str = "") -> Path:
    safe = simbolo.replace("^", "").replace("=", "_").replace("/", "_")
    tag = f"_{sufixo}" if sufixo else ""
    return CACHE_DIR / f"candles_{safe}{tag}_{tf_min}m.json"


def _ler_cache(path: Path) -> Optional[Dict[str, Any]]:
    if not path.exists():
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.warning("[CACHE_SP500] Erro lendo %s: %s", path.name, e)
        return None


def _carregar_timestamps_win(tf_min: int, simbolo_win: str = "WING27") -> Tuple[Set[str], Optional[datetime], Optional[datetime]]:
    path_win = _cache_path(simbolo_win, tf_min)
    cache_win = _ler_cache(path_win)
    candles = (cache_win or {}).get("candles") or []
    ts_set: Set[str] = set()
    dts: List[datetime] = []

    for c in candles:
        t_raw = c.get("time")
        if not t_raw:
            continue
        try:
            dt = datetime.fromisoformat(str(t_raw))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=BRT)
            dt_brt = dt.astimezone(BRT)
            ts_set.add(dt_brt.isoformat())
            dts.append(dt_brt)
        except Exception:
            continue

    if not dts:
        return set(), None, None
    return ts_set, min(dts), max(dts)


def _salvar_cache(
    path: Path,
    simbolo: str,
    fonte: str,
    tf_min: int,
    candles: List[Dict[str, Any]],
    extra_meta: Optional[Dict[str, Any]] = None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload: Dict[str, Any] = {
        "versao": 1,
        "simbolo": simbolo,
        "fonte": fonte,
        "tf_min": tf_min,
        "atualizado_em": datetime.now(BRT).isoformat(timespec="seconds"),
        "total_candles": len(candles),
        "candles": candles,
    }
    if extra_meta:
        payload.update(extra_meta)

    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    os.replace(tmp, path)


def _merge_candles(antigos: List[Dict[str, Any]], novos: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    mapa = {c["time"]: c for c in antigos if "time" in c}
    for c in novos:
        if "time" in c:
            mapa[c["time"]] = c
    return sorted(mapa.values(), key=lambda c: c["time"])


def _detectar_gaps(candles: List[Dict[str, Any]], tf_min: int) -> List[float]:
    if len(candles) < 2:
        return []
    gaps: List[float] = []
    tol = max(tf_min * 2, GAP_MIN_PERMITIDO_MIN)
    for i in range(1, len(candles)):
        try:
            t1 = datetime.fromisoformat(candles[i - 1]["time"])
            t2 = datetime.fromisoformat(candles[i]["time"])
        except Exception as e:
            logger.warning("[CACHE_SP500] Falha parseando time (idx=%d): %s", i, e)
            continue
        delta_min = (t2 - t1).total_seconds() / 60.0
        if delta_min <= tol or delta_min >= 12 * 60:
            continue
        gaps.append(delta_min)
    return gaps


def _rate_para_dict(rate) -> Dict[str, Any]:
    try:
        dt_brt = datetime.fromtimestamp(int(rate["time"]), tz=timezone.utc).astimezone(BRT)
    except Exception as e:
        logger.warning("[CACHE_SP500] Falha convertendo time do rate: %s", e)
        dt_brt = datetime.now(BRT)

    vol = 0.0
    try:
        if "real_volume" in rate.dtype.names:
            vol = float(rate["real_volume"])
    except Exception as e:
        logger.warning("[CACHE_SP500] Falha lendo real_volume: %s", e)
    if vol <= 0:
        try:
            if "tick_volume" in rate.dtype.names:
                vol = float(rate["tick_volume"])
        except Exception as e:
            logger.warning("[CACHE_SP500] Falha lendo tick_volume: %s", e)

    return {
        "time": dt_brt.isoformat(),
        "open": float(rate["open"]),
        "high": float(rate["high"]),
        "low": float(rate["low"]),
        "close": float(rate["close"]),
        "volume": vol,
    }


def _resolver_simbolo_mt5(mt5, simbolo_preferido: str) -> Optional[str]:
    candidatos = [simbolo_preferido] + [s for s in CANDIDATOS_MT5_SP500 if s != simbolo_preferido]
    for sym in candidatos:
        if not sym:
            continue
        info = mt5.symbol_info(sym)
        if info is not None:
            if not info.visible:
                mt5.symbol_select(sym, True)
            return sym
    return None


def _fetch_mt5_multi_tf(
    simbolo_preferido: str,
    tf_qtd: Dict[int, int],
) -> Tuple[Dict[int, List[Dict[str, Any]]], str]:
    caminho = _caminho_mt5_estrangeiro()
    if not caminho:
        logger.warning("[CACHE_SP500] Caminho do MT5 estrangeiro nao encontrado")
        return {}, ""
    try:
        import MetaTrader5 as mt5
    except ImportError:
        logger.warning("[CACHE_SP500] MetaTrader5 nao instalado")
        return {}, ""

    tf_map = {1: mt5.TIMEFRAME_M1, 5: mt5.TIMEFRAME_M5, 15: mt5.TIMEFRAME_M15}
    if not mt5.initialize(path=caminho):
        logger.warning("[CACHE_SP500] mt5.initialize(%s) falhou: %s", caminho, mt5.last_error())
        return {}, ""

    try:
        simbolo_ok = _resolver_simbolo_mt5(mt5, simbolo_preferido)
        if not simbolo_ok:
            logger.warning("[CACHE_SP500] Nenhum simbolo encontrado no MT5 estrangeiro")
            return {}, ""

        coletados: Dict[int, List[Dict[str, Any]]] = {}
        for tf_min, qtd in tf_qtd.items():
            tf = tf_map.get(tf_min)
            if tf is None:
                continue
            rates = mt5.copy_rates_from_pos(simbolo_ok, tf, 0, qtd)
            if rates is None or len(rates) == 0:
                logger.warning(
                    "[CACHE_SP500] copy_rates_from_pos vazio para %s %dm: %s",
                    simbolo_ok,
                    tf_min,
                    mt5.last_error(),
                )
                continue
            coletados[tf_min] = [_rate_para_dict(r) for r in rates]
        return coletados, f"mt5:{simbolo_ok}"
    finally:
        try:
            mt5.shutdown()
        except Exception as e:
            logger.warning("[CACHE_SP500] Falha no mt5.shutdown: %s", e)


def _fetch_mt5_por_intervalos_win(
    simbolo_preferido: str,
    janelas_win: Dict[int, Tuple[Set[str], datetime, datetime]],
) -> Tuple[Dict[int, List[Dict[str, Any]]], str]:
    caminho = _caminho_mt5_estrangeiro()
    if not caminho:
        logger.warning("[CACHE_SP500] Caminho do MT5 estrangeiro nao encontrado")
        return {}, ""
    try:
        import MetaTrader5 as mt5
    except ImportError:
        logger.warning("[CACHE_SP500] MetaTrader5 nao instalado")
        return {}, ""

    tf_map = {1: mt5.TIMEFRAME_M1, 5: mt5.TIMEFRAME_M5, 15: mt5.TIMEFRAME_M15}
    if not mt5.initialize(path=caminho):
        logger.warning("[CACHE_SP500] mt5.initialize(%s) falhou: %s", caminho, mt5.last_error())
        return {}, ""

    try:
        simbolo_ok = _resolver_simbolo_mt5(mt5, simbolo_preferido)
        if not simbolo_ok:
            logger.warning("[CACHE_SP500] Nenhum simbolo encontrado no MT5 estrangeiro")
            return {}, ""

        coletados: Dict[int, List[Dict[str, Any]]] = {}
        for tf_min, (ts_set, dt_min, dt_max) in janelas_win.items():
            tf = tf_map.get(tf_min)
            if tf is None:
                continue

            dt_min_aware = dt_min.replace(tzinfo=BRT) if dt_min.tzinfo is None else dt_min
            dt_max_aware = dt_max.replace(tzinfo=BRT) if dt_max.tzinfo is None else dt_max

            margem_ini = max(timedelta(hours=6), timedelta(minutes=tf_min * 2))
            margem_fim = timedelta(minutes=tf_min * 2)
            dt_ini_utc = (dt_min_aware - margem_ini).astimezone(timezone.utc).replace(tzinfo=None)
            dt_fim_utc = (dt_max_aware + margem_fim).astimezone(timezone.utc).replace(tzinfo=None)

            rates = mt5.copy_rates_range(simbolo_ok, tf, dt_ini_utc, dt_fim_utc)
            if rates is None or len(rates) == 0:
                logger.warning(
                    "[CACHE_SP500] copy_rates_range vazio para %s %dm (%s -> %s): %s",
                    simbolo_ok,
                    tf_min,
                    dt_min_aware.isoformat(),
                    dt_max_aware.isoformat(),
                    mt5.last_error(),
                )
                continue

            filtrados: List[Dict[str, Any]] = []
            for r in rates:
                item = _rate_para_dict(r)
                if item["time"] in ts_set:
                    filtrados.append(item)

            logger.info(
                "[CACHE_SP500] %s %dm: rates=%d | filtrados=%d/%d (win %s -> %s)",
                simbolo_ok,
                tf_min,
                len(rates),
                len(filtrados),
                len(ts_set),
                dt_min_aware.isoformat(),
                dt_max_aware.isoformat(),
            )
            coletados[tf_min] = filtrados

        return coletados, f"mt5:{simbolo_ok}:range_win"
    finally:
        try:
            mt5.shutdown()
        except Exception as e:
            logger.warning("[CACHE_SP500] Falha no mt5.shutdown: %s", e)

def _atualizar_tf_com_candles(
    symbol: str,
    tf_min: int,
    qtd: int,
    novos: List[Dict[str, Any]],
    fonte: str,
    sufixo_arquivo: str = "",
    substituir_exato: bool = False,
    extra_meta: Optional[Dict[str, Any]] = None,
) -> Tuple[List[Dict[str, Any]], str]:
    path = _cache_path(symbol, tf_min, sufixo=sufixo_arquivo)
    cache = _ler_cache(path)
    antigos = (cache or {}).get("candles") or []

    if not novos:
        return [], symbol

    if substituir_exato:
        merged = sorted({c["time"]: c for c in novos if "time" in c}.values(), key=lambda c: c["time"])
    else:
        merged = _merge_candles(antigos, novos)
        if _detectar_gaps(merged, tf_min):
            merged = novos[-MAX_CACHE_POR_TF:]

    if len(merged) > MAX_CACHE_POR_TF:
        merged = merged[-MAX_CACHE_POR_TF:]

    _salvar_cache(path, symbol, fonte, tf_min, merged, extra_meta=extra_meta)
    return merged[-qtd:] if len(merged) > qtd else merged, symbol


def obter_candles_sp500_alinhado_win(
    symbol: str = "US500",
    simbolo_win: str = "WING27",
    tf_qtd: Optional[Dict[int, int]] = None,
) -> Dict[int, Tuple[List[Dict[str, Any]], str]]:
    if tf_qtd is None:
        tf_qtd = dict(TF_QTD_PADRAO)

    janelas_win: Dict[int, Tuple[Set[str], datetime, datetime]] = {}
    for tf_min in tf_qtd:
        ts_set, dt_min, dt_max = _carregar_timestamps_win(tf_min, simbolo_win=simbolo_win)
        if ts_set and dt_min and dt_max:
            janelas_win[tf_min] = (ts_set, dt_min, dt_max)
        else:
            logger.warning("[CACHE_SP500] Sem cache do %s para TF %dm", simbolo_win, tf_min)

    coletados, fonte = _fetch_mt5_por_intervalos_win(symbol, janelas_win) if janelas_win else ({}, "")

    resultado: Dict[int, Tuple[List[Dict[str, Any]], str]] = {}
    for tf_min, qtd in tf_qtd.items():
        novos = coletados.get(tf_min) or []
        meta = {
            "alinhado_com": simbolo_win,
            "timestamps_win_qtd": len(janelas_win[tf_min][0]) if tf_min in janelas_win else 0,
        }
        resultado[tf_min] = _atualizar_tf_com_candles(
            symbol,
            tf_min,
            qtd,
            novos,
            fonte,
            sufixo_arquivo="alinhado_win",
            substituir_exato=True,
            extra_meta=meta,
        )
    return resultado


def obter_candles_sp500_multi_tf(
    symbol: str = "US500",
    tf_qtd: Optional[Dict[int, int]] = None,
) -> Dict[int, Tuple[List[Dict[str, Any]], str]]:
    if tf_qtd is None:
        tf_qtd = dict(TF_QTD_PADRAO)

    qtd_fetch = {tf: max(qtd, QTD_REFRESH_INCREMENTAL, 300) for tf, qtd in tf_qtd.items()}
    coletados_mt5, fonte_mt5 = _fetch_mt5_multi_tf(symbol, qtd_fetch)

    resultado: Dict[int, Tuple[List[Dict[str, Any]], str]] = {}
    for tf_min, qtd in tf_qtd.items():
        novos = coletados_mt5.get(tf_min) or []
        resultado[tf_min] = _atualizar_tf_com_candles(symbol, tf_min, qtd, novos, fonte_mt5)

    return resultado


def obter_candles_sp500(
    symbol: str = "US500",
    tf_min: int = 5,
    qtd: int = 200,
) -> Tuple[List[Dict[str, Any]], str]:
    res = obter_candles_sp500_multi_tf(symbol=symbol, tf_qtd={tf_min: qtd})
    return res[tf_min]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Cache incremental de candles do S&P 500 (MT5 estrangeiro)")
    ap.add_argument("--symbol", default="US500")
    ap.add_argument("--win-symbol", default="WING27")
    ap.add_argument("--tf", type=int, default=None, choices=(1, 5, 15))
    ap.add_argument("--qtd", type=int, default=200)
    ap.add_argument("--alinhar-win", action="store_true", help="Baixa apenas o intervalo e filtra os horários do WING27")
    args = ap.parse_args()

    if args.alinhar_win:
        tfs = {args.tf: args.qtd} if args.tf is not None else dict(TF_QTD_PADRAO)
        res = obter_candles_sp500_alinhado_win(symbol=args.symbol, simbolo_win=args.win_symbol, tf_qtd=tfs)
        for tf in sorted(tfs):
            candles, sym = res.get(tf, ([], args.symbol))
            primeiro = candles[0] if candles else {}
            ultimo = candles[-1] if candles else {}
            print(
                f"[ALINHADO] TF {tf:2d}m ({sym}): {len(candles)} candles | "
                f"inicio={primeiro.get('time')} | ultimo={ultimo.get('time')}"
            )
    elif args.tf is not None:
        candles, sym = obter_candles_sp500(symbol=args.symbol, tf_min=args.tf, qtd=args.qtd)
        print(f"Contrato: {sym} | TF: {args.tf}m | Candles: {len(candles)}")
        if candles:
            print(f"Primeiro: {candles[0]['time']}")
            print(f"Ultimo:   {candles[-1]['time']}")
            print(f"Ultimo close: {candles[-1]['close']}")
    else:
        res = obter_candles_sp500_multi_tf(symbol=args.symbol)
        for tf in (1, 5, 15):
            candles, sym = res.get(tf, ([], args.symbol))
            ultimo = candles[-1] if candles else {}
            primeiro = candles[0] if candles else {}
            print(
                f"TF {tf:2d}m ({sym}): {len(candles)} candles | "
                f"inicio={primeiro.get('time')} | ultimo={ultimo.get('time')} | close={ultimo.get('close')}"
            )