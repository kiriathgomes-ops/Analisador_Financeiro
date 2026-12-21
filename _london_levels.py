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
class LondonSessionLevels:
    session_date: date
    window_start: time
    window_end: time
    london_high: float | None
    london_low: float | None
    london_mid: float | None
    london_range: float | None
    candle_count: int
    first_timestamp: pd.Timestamp | None
    last_timestamp: pd.Timestamp | None
    status: str  # "ok" | "empty_window" | "missing_columns"
    source_file: str | None = None

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "session_date": self.session_date.isoformat(),
            "timezone": BRT_TZ,
            "window": {
                "start": self.window_start.strftime("%H:%M"),
                "end": self.window_end.strftime("%H:%M"),
            },
            "levels": {
                "london_high": self.london_high,
                "london_low": self.london_low,
                "london_mid": self.london_mid,
                "london_range": self.london_range,
            },
            "candle_count": self.candle_count,
            "first_timestamp": (
                self.first_timestamp.isoformat()
                if self.first_timestamp is not None
                else None
            ),
            "last_timestamp": (
                self.last_timestamp.isoformat()
                if self.last_timestamp is not None
                else None
            ),
            "status": self.status,
            "source_file": self.source_file,
        }


def _normalize_timestamp_column(df: pd.DataFrame) -> pd.Series:
    """Normaliza coluna de tempo (ou índice DatetimeIndex) para BRT timezone-aware."""
    if isinstance(df.index, pd.DatetimeIndex):
        ts = pd.to_datetime(df.index, errors="coerce")
        series = pd.Series(ts, index=df.index)
    else:
        col_candidates = ("time", "timestamp", "datetime", "date", "hora")
        found = next((c for c in col_candidates if c in df.columns), None)
        if found is None:
            raise KeyError(
                f"Nenhuma coluna temporal encontrada em {list(df.columns)}. "
                "Esperado: time, timestamp, datetime, date ou hora."
            )
        raw_col = df[found]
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
    """Localiza colunas de máxima e mínima (aceita minúsculas ou maiúsculas)."""
    high_candidates = ("high", "max", "máxima", "High")
    low_candidates = ("low", "min", "mínima", "Low")

    high_col = next((c for c in high_candidates if c in df.columns), None)
    low_col = next((c for c in low_candidates if c in df.columns), None)

    if high_col is None or low_col is None:
        raise KeyError(f"Colunas OHLC ausentes para high/low em {list(df.columns)}.")
    return high_col, low_col


def _infer_timeframe(path: Path) -> str:
    """Extrai o sufixo de timeframe de nomes como candles_US500_alinhado_win_5m.json."""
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


def calcular_london_levels_df(
    df_us500: pd.DataFrame,
    session_date: date | str | None = None,
    start_time: time = time(4, 0),
    end_time: time = time(9, 0),
    inclusive_end: bool = False,
    source_file: str | None = None,
) -> LondonSessionLevels:
    """Calcula London High, London Low, EQ (50%) e amplitude para um pregão em BRT."""
    if df_us500.empty:
        ref_date = (
            pd.to_datetime(session_date).date()
            if session_date is not None
            else datetime.now(BRT_ZONE).date()
        )
        return LondonSessionLevels(
            session_date=ref_date,
            window_start=start_time,
            window_end=end_time,
            london_high=None,
            london_low=None,
            london_mid=None,
            london_range=None,
            candle_count=0,
            first_timestamp=None,
            last_timestamp=None,
            status="empty_window",
            source_file=source_file,
        )

    work = df_us500.copy()
    work["_ts_brt"] = _normalize_timestamp_column(work)
    work = work.dropna(subset=["_ts_brt"])

    high_col, low_col = _resolve_ohlc_columns(work)
    work[high_col] = pd.to_numeric(work[high_col], errors="coerce")
    work[low_col] = pd.to_numeric(work[low_col], errors="coerce")

    target_date = (
        work["_ts_brt"].dt.date.max()
        if session_date is None
        else pd.to_datetime(session_date).date()
    )

    day_df = work.loc[work["_ts_brt"].dt.date == target_date].copy()
    t_series = day_df["_ts_brt"].dt.time
    if inclusive_end:
        win_mask = (t_series >= start_time) & (t_series <= end_time)
    else:
        win_mask = (t_series >= start_time) & (t_series < end_time)

    win_df = day_df.loc[win_mask].dropna(subset=[high_col, low_col])
    if win_df.empty:
        return LondonSessionLevels(
            session_date=target_date,
            window_start=start_time,
            window_end=end_time,
            london_high=None,
            london_low=None,
            london_mid=None,
            london_range=None,
            candle_count=0,
            first_timestamp=None,
            last_timestamp=None,
            status="empty_window",
            source_file=source_file,
        )

    london_high = float(win_df[high_col].max())
    london_low = float(win_df[low_col].min())
    london_mid = round((london_high + london_low) / 2.0, 6)
    london_range = round(london_high - london_low, 6)

    return LondonSessionLevels(
        session_date=target_date,
        window_start=start_time,
        window_end=end_time,
        london_high=london_high,
        london_low=london_low,
        london_mid=london_mid,
        london_range=london_range,
        candle_count=int(len(win_df)),
        first_timestamp=win_df["_ts_brt"].min(),
        last_timestamp=win_df["_ts_brt"].max(),
        status="ok",
        source_file=source_file,
    )


def calcular_historico_london_df(
    df_us500: pd.DataFrame,
    start_time: time = time(4, 0),
    end_time: time = time(9, 0),
    source_file: str | None = None,
) -> list[LondonSessionLevels]:
    """Calcula os níveis diários de Londres para todos os pregões presentes no DataFrame."""
    if df_us500.empty:
        return []

    work = df_us500.copy()
    work["_ts_brt"] = _normalize_timestamp_column(work)
    work = work.dropna(subset=["_ts_brt"])
    datas = sorted(work["_ts_brt"].dt.date.unique())

    return [
        calcular_london_levels_df(
            df_us500=work,
            session_date=d,
            start_time=start_time,
            end_time=end_time,
            source_file=source_file,
        )
        for d in datas
    ]


def _write_json_atomic(output_path: Path, payload: dict[str, Any]) -> None:
    """Evita leitura parcial pelo Streamlit/monitor durante atualização do cache."""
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


def exportar_london_levels_json(
    aligned_files: Iterable[str | Path],
    output_path: str | Path,
    start_time: time = time(4, 0),
    end_time: time = time(9, 0),
    win_symbol: str = "WING27",
    ref_symbol: str = "US500",
    preferred_timeframes: tuple[str, ...] = ("5m", "15m", "1m"),
) -> dict[str, Any]:
    """Consolida os níveis diários de Londres por timeframe e por data e exporta em JSON."""
    by_timeframe: dict[str, dict[str, dict[str, Any]]] = {}
    all_dates: set[str] = set()

    for raw_path in aligned_files:
        path = Path(raw_path)
        df = _load_candle_file(path)
        if df is None or df.empty:
            continue

        tf = _infer_timeframe(path)
        historico = calcular_historico_london_df(
            df_us500=df,
            start_time=start_time,
            end_time=end_time,
            source_file=path.name,
        )

        tf_map = by_timeframe.setdefault(tf, {})
        for item in historico:
            key = item.session_date.isoformat()
            all_dates.add(key)
            entry = item.to_json_dict()
            entry["timeframe"] = tf
            existing = tf_map.get(key)
            if existing is None or (
                existing["status"] != "ok" and entry["status"] == "ok"
            ):
                tf_map[key] = entry

    sorted_dates = sorted(all_dates)
    daily_index: dict[str, dict[str, Any]] = {}

    for d_str in sorted_dates:
        selected_tf: str | None = None
        selected_payload: dict[str, Any] | None = None

        for tf in preferred_timeframes:
            candidate = by_timeframe.get(tf, {}).get(d_str)
            if candidate and candidate["status"] == "ok":
                selected_tf = tf
                selected_payload = candidate
                break

        if selected_payload is None:
            for tf, tf_map in by_timeframe.items():
                candidate = tf_map.get(d_str)
                if candidate:
                    selected_tf = tf
                    selected_payload = candidate
                    break

        daily_index[d_str] = {
            "active_timeframe": selected_tf,
            "levels": selected_payload["levels"] if selected_payload else None,
            "status": selected_payload["status"] if selected_payload else "empty_window",
            "source_file": selected_payload["source_file"] if selected_payload else None,
            "by_timeframe": {
                tf: tf_map[d_str]["levels"]
                for tf, tf_map in by_timeframe.items()
                if d_str in tf_map
            },
        }

    latest_date = sorted_dates[-1] if sorted_dates else None
    payload: dict[str, Any] = {
        "generated_at": datetime.now(BRT_ZONE).isoformat(),
        "timezone": BRT_TZ,
        "contracts": {
            "win": win_symbol,
            "reference": ref_symbol,
            "alignment": "aligned_win",
        },
        "window": {
            "start": start_time.strftime("%H:%M"),
            "end": end_time.strftime("%H:%M"),
        },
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
    output_json = root / "cache" / "london_levels_win_us500.json"
    arquivos = sorted(cache_dir.glob("candles_US500_*.*"))

    dados = exportar_london_levels_json(
        aligned_files=arquivos,
        output_path=output_json,
        start_time=time(4, 0),
        end_time=time(9, 0),
        win_symbol="WING27",
        ref_symbol="US500",
    )

    print(f"JSON salvo em: cache\\london_levels_win_us500.json | pregões={len(dados['daily'])}")