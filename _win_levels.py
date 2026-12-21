from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path
from typing import Any, Iterable
from zoneinfo import ZoneInfo

import pandas as pd

BRT_TZ = "America/Sao_Paulo"
BRT_ZONE = ZoneInfo(BRT_TZ)


@dataclass(frozen=True)
class RangeWindow:
    high: float | None
    low: float | None
    mid: float | None
    amplitude: float | None
    candle_count: int
    status: str  # "ok" | "empty_window"

    def to_dict(self) -> dict[str, Any]:
        return {
            "high": self.high,
            "low": self.low,
            "mid": self.mid,
            "amplitude": self.amplitude,
            "candle_count": self.candle_count,
            "status": self.status,
        }


@dataclass(frozen=True)
class WinSessionLevels:
    session_date: date
    prev_session_date: date | None
    pdh: float | None
    pdl: float | None
    pd_mid: float | None
    first_5m: RangeWindow
    opening_15m: RangeWindow
    session_09_10: RangeWindow
    source_file: str | None = None
    timeframe: str = "unknown"

    def to_json_dict(self) -> dict[str, Any]:
        pd_range = (
            round(self.pdh - self.pdl, 6)
            if self.pdh is not None and self.pdl is not None
            else None
        )
        return {
            "session_date": self.session_date.isoformat(),
            "prev_session_date": (
                self.prev_session_date.isoformat()
                if self.prev_session_date is not None
                else None
            ),
            "timezone": BRT_TZ,
            "timeframe": self.timeframe,
            "source_file": self.source_file,
            "prev_day": {
                "pdh": self.pdh,
                "pdl": self.pdl,
                "mid": self.pd_mid,
                "range": pd_range,
                "status": "ok" if (self.pdh is not None and self.pdl is not None) else "empty_window",
            },
            "first_5m_0900_0905": self.first_5m.to_dict(),
            "opening_15m_0900_0915": self.opening_15m.to_dict(),
            "range_0900_1000": self.session_09_10.to_dict(),
        }


def _normalize_timestamp_series(df: pd.DataFrame) -> pd.Series:
    """Normaliza coluna temporal ou DatetimeIndex para BRT timezone-aware."""
    if isinstance(df.index, pd.DatetimeIndex):
        ts = pd.to_datetime(df.index, errors="coerce")
        series = pd.Series(ts, index=df.index)
    else:
        candidates = ("time", "timestamp", "datetime", "date", "hora")
        col = next((c for c in candidates if c in df.columns), None)
        if col is None:
            raise KeyError(
                f"Coluna temporal não encontrada em {list(df.columns)}. "
                "Esperado: time, timestamp, datetime, date ou hora."
            )
        raw_col = df[col]
        if pd.api.types.is_numeric_dtype(raw_col):
            max_val = float(pd.to_numeric(raw_col, errors="coerce").max())
            unit = "ms" if max_val > 1e12 else "s"
            series = pd.to_datetime(raw_col, unit=unit, errors="coerce", utc=True)
        else:
            series = pd.to_datetime(raw_col, errors="coerce")

    if series.dt.tz is None:
        return series.dt.tz_localize(BRT_TZ)
    return series.dt.tz_convert(BRT_TZ)


def _resolve_ohlc_columns(df: pd.DataFrame) -> tuple[str, str]:
    """Localiza colunas de máxima e mínima."""
    high_col = next((c for c in ("high", "max", "máxima", "High") if c in df.columns), None)
    low_col = next((c for c in ("low", "min", "mínima", "Low") if c in df.columns), None)
    if high_col is None or low_col is None:
        raise KeyError(f"Colunas OHLC ausentes em {list(df.columns)}.")
    return high_col, low_col


def _infer_timeframe(path: Path) -> str:
    stem = path.stem.lower()
    for tf in ("1m", "5m", "15m", "30m", "60m", "h1", "d1"):
        if stem.endswith(f"_{tf}") or f"_{tf}_" in stem:
            return tf
    return "unknown"


def _load_candle_file(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    suffix = path.suffix.lower()
    if suffix == ".parquet":
        return pd.read_parquet(path)
    if suffix == ".feather":
        return pd.read_feather(path)
    if suffix == ".csv":
        return pd.read_csv(path)
    if suffix == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return pd.DataFrame(raw)
        if isinstance(raw, dict):
            for key in ("candles", "data", "rates", "items"):
                if isinstance(raw.get(key), list):
                    return pd.DataFrame(raw[key])
            df = pd.DataFrame.from_dict(raw, orient="index")
            if "time" not in df.columns:
                df = df.reset_index().rename(columns={"index": "time"})
            return df
    return None


def _compute_window(
    day_df: pd.DataFrame,
    high_col: str,
    low_col: str,
    start_t: time,
    end_t: time,
    inclusive_end: bool = False,
) -> RangeWindow:
    if day_df.empty:
        return RangeWindow(None, None, None, None, 0, "empty_window")

    t_series = day_df["_ts_brt"].dt.time
    mask = (
        (t_series >= start_t) & (t_series <= end_t)
        if inclusive_end
        else (t_series >= start_t) & (t_series < end_t)
    )
    win = day_df.loc[mask].dropna(subset=[high_col, low_col])
    if win.empty:
        return RangeWindow(None, None, None, None, 0, "empty_window")

    high = float(win[high_col].max())
    low = float(win[low_col].min())
    mid = round((high + low) / 2.0, 6)
    amp = round(high - low, 6)
    return RangeWindow(
        high=high,
        low=low,
        mid=mid,
        amplitude=amp,
        candle_count=int(len(win)),
        status="ok",
    )


def calcular_historico_win_df(
    df_win: pd.DataFrame,
    source_file: str | None = None,
    timeframe: str = "unknown",
) -> list[WinSessionLevels]:
    """Calcula PDH/PDL, 1ª vela de 5m, range de 15m e range 09:00–10:00."""
    if df_win.empty:
        return []

    work = df_win.copy()
    work["_ts_brt"] = _normalize_timestamp_series(work)
    work = work.dropna(subset=["_ts_brt"])

    high_col, low_col = _resolve_ohlc_columns(work)
    work[high_col] = pd.to_numeric(work[high_col], errors="coerce")
    work[low_col] = pd.to_numeric(work[low_col], errors="coerce")
    work = work.dropna(subset=[high_col, low_col])

    work["_date"] = work["_ts_brt"].dt.date
    dates = sorted(work["_date"].unique())

    daily_hi_lo: dict[date, tuple[float, float]] = {}
    for d in dates:
        sub = work.loc[work["_date"] == d]
        daily_hi_lo[d] = (float(sub[high_col].max()), float(sub[low_col].min()))

    resultados: list[WinSessionLevels] = []
    for idx, d in enumerate(dates):
        prev_d = dates[idx - 1] if idx > 0 else None
        pdh, pdl = daily_hi_lo[prev_d] if prev_d is not None else (None, None)
        pd_mid = (
            round((pdh + pdl) / 2.0, 6)
            if pdh is not None and pdl is not None
            else None
        )

        day_df = work.loc[work["_date"] == d]

        first_5m = _compute_window(day_df, high_col, low_col, time(9, 0), time(9, 5))
        opening_15m = _compute_window(day_df, high_col, low_col, time(9, 0), time(9, 15))
        session_09_10 = _compute_window(day_df, high_col, low_col, time(9, 0), time(10, 0))

        resultados.append(
            WinSessionLevels(
                session_date=d,
                prev_session_date=prev_d,
                pdh=pdh,
                pdl=pdl,
                pd_mid=pd_mid,
                first_5m=first_5m,
                opening_15m=opening_15m,
                session_09_10=session_09_10,
                source_file=source_file,
                timeframe=timeframe,
            )
        )

    return resultados


def _write_json_atomic(output_path: Path, payload: dict[str, Any]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(output_path.parent),
        prefix=f".{output_path.stem}_",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        os.replace(tmp_name, output_path)
    finally:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)


def _score_entry(entry: dict[str, Any]) -> int:
    score = 0
    if entry["prev_day"]["status"] == "ok":
        score += 2
    for key in ("first_5m_0900_0905", "opening_15m_0900_0915", "range_0900_1000"):
        if entry[key]["status"] == "ok":
            score += 3
    return score


def exportar_win_levels_json(
    candle_files: Iterable[str | Path],
    output_path: str | Path,
    symbol: str = "WING27",
    preferred_timeframes: tuple[str, ...] = ("5m", "1m", "15m"),
) -> dict[str, Any]:
    """Consolida os níveis diários do WING27 e salva em JSON atômico."""
    by_timeframe: dict[str, dict[str, dict[str, Any]]] = {}
    all_dates: set[str] = set()

    for raw_path in candle_files:
        path = Path(raw_path)
        df = _load_candle_file(path)
        if df is None or df.empty:
            continue

        tf = _infer_timeframe(path)
        historico = calcular_historico_win_df(
            df_win=df,
            source_file=path.name,
            timeframe=tf,
        )

        tf_map = by_timeframe.setdefault(tf, {})
        for item in historico:
            key = item.session_date.isoformat()
            all_dates.add(key)
            entry = item.to_json_dict()
            existing = tf_map.get(key)
            if existing is None or _score_entry(entry) > _score_entry(existing):
                tf_map[key] = entry

    sorted_dates = sorted(all_dates)
    daily_index: dict[str, dict[str, Any]] = {}

    for d_str in sorted_dates:
        chosen: dict[str, Any] | None = None
        chosen_score = -1

        for tf in preferred_timeframes:
            cand = by_timeframe.get(tf, {}).get(d_str)
            if cand:
                sc = _score_entry(cand)
                if sc > chosen_score:
                    chosen = cand
                    chosen_score = sc

        if chosen is None:
            for tf_map in by_timeframe.values():
                cand = tf_map.get(d_str)
                if cand:
                    chosen = cand
                    break

        daily_index[d_str] = {
            "active_timeframe": chosen["timeframe"] if chosen else None,
            "source_file": chosen["source_file"] if chosen else None,
            "prev_day": chosen["prev_day"] if chosen else None,
            "first_5m_0900_0905": chosen["first_5m_0900_0905"] if chosen else None,
            "opening_15m_0900_0915": chosen["opening_15m_0900_0915"] if chosen else None,
            "range_0900_1000": chosen["range_0900_1000"] if chosen else None,
            "by_timeframe": {
                tf: tf_map[d_str]
                for tf, tf_map in by_timeframe.items()
                if d_str in tf_map
            },
        }

    latest_date = sorted_dates[-1] if sorted_dates else None
    payload: dict[str, Any] = {
        "generated_at": datetime.now(BRT_ZONE).isoformat(),
        "timezone": BRT_TZ,
        "symbol": symbol,
        "latest_session_date": latest_date,
        "latest": daily_index[latest_date] if latest_date else None,
        "daily": daily_index,
    }

    target_json = Path(output_path)
    _write_json_atomic(target_json, payload)
    return payload


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    cache_dir = root / "Coletas" / "cache"
    output_json = root / "cache" / "win_levels_WING27.json"
    arquivos = sorted(cache_dir.glob("candles_WING27_*.*"))

    dados = exportar_win_levels_json(
        candle_files=arquivos,
        output_path=output_json,
        symbol="WING27",
    )

    print(f"JSON salvo em: cache\\win_levels_WING27.json | pregões={len(dados['daily'])}")