from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional
from zoneinfo import ZoneInfo

import MetaTrader5 as mt5
import numpy as np
import pandas as pd


MT5_B3_PATH = r"C:\Program Files\Genial Investimentos MetaTrader 5\terminal64.exe"
MT5_GLOBAL_PATH = r"C:\Program Files\MetaTrader 5 - Global\terminal64.exe"

SIMBOLOS_WIN_CACHE = ["WINZ26", "WING27"]
SIMBOLOS_WIN_MT5 = ["WING27", "WIN$"]
SIMBOLO_US500 = "US500"
SIMBOLO_VIX = "VIX_F7"

TZ_B3 = ZoneInfo("America/Sao_Paulo")
TZ_GLOBAL = ZoneInfo("Europe/Athens")

DIAS_HISTORICO = 15
LAGS = [-3, -2, -1, 0, 1, 2, 3]

BASE_DIR = Path(__file__).resolve().parent
COLETAS_DIR = BASE_DIR / "Coletas"
CACHE_DIR = COLETAS_DIR / "cache"
ARQUIVO_DIR = CACHE_DIR / "_arquivo"
COLETAS_DIR.mkdir(parents=True, exist_ok=True)

MAP_TF_CACHE_MT5: dict[str, tuple[int, int]] = {
    "M1": (1, mt5.TIMEFRAME_M1),
    "M5": (5, mt5.TIMEFRAME_M5),
    "M15": (15, mt5.TIMEFRAME_M15),
}


@dataclass
class ColetaSerie:
    df: pd.DataFrame
    origem: str
    simbolos: list[str]
    arquivos_lidos: list[str]


def _extrair_candles_payload(payload: Any) -> tuple[list[dict[str, Any]], Optional[str]]:
    if isinstance(payload, dict):
        simbolo = payload.get("simbolo")
        for chave in ("candles", "rates", "data", "bars", "items"):
            val = payload.get(chave)
            if isinstance(val, list):
                return [r for r in val if isinstance(r, dict)], str(simbolo) if simbolo else None
    if isinstance(payload, list):
        return [r for r in payload if isinstance(r, dict)], None
    return [], None


def _parse_timestamps_brt(serie_raw: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(serie_raw):
        valores = serie_raw.astype(float)
        unidade = "ms" if valores.dropna().median() > 1e11 else "s"
        return pd.to_datetime(valores, unit=unidade, utc=True).dt.tz_convert(TZ_B3)

    parsed: list[Optional[pd.Timestamp]] = []
    for val in serie_raw:
        if val is None or (isinstance(val, float) and np.isnan(val)):
            parsed.append(None)
            continue
        ts = pd.Timestamp(val)
        ts = ts.tz_localize(TZ_B3) if ts.tzinfo is None else ts.tz_convert(TZ_B3)
        parsed.append(ts)
    return pd.Series(parsed, index=serie_raw.index)


def _normalizar_df_candles(registros: list[dict[str, Any]], prefixo: str, simbolo: str) -> pd.DataFrame:
    colunas = [
        "dt_brt",
        f"{prefixo}_open",
        f"{prefixo}_high",
        f"{prefixo}_low",
        f"{prefixo}_close",
        f"{prefixo}_volume",
        f"{prefixo}_simbolo",
    ]
    if not registros:
        return pd.DataFrame(columns=colunas)

    df = pd.DataFrame(registros)
    col_tempo = next(
        (c for c in ("time", "dt_brt", "datetime", "timestamp", "date") if c in df.columns),
        None,
    )
    if col_tempo is None or "close" not in df.columns:
        raise ValueError(f"Cache de {simbolo} sem colunas time/close: {list(df.columns)}")

    out = pd.DataFrame(
        {
            "dt_brt": _parse_timestamps_brt(df[col_tempo]),
            f"{prefixo}_open": pd.to_numeric(df["open"], errors="coerce") if "open" in df.columns else np.nan,
            f"{prefixo}_high": pd.to_numeric(df["high"], errors="coerce") if "high" in df.columns else np.nan,
            f"{prefixo}_low": pd.to_numeric(df["low"], errors="coerce") if "low" in df.columns else np.nan,
            f"{prefixo}_close": pd.to_numeric(df["close"], errors="coerce"),
            f"{prefixo}_volume": pd.to_numeric(df["volume"], errors="coerce") if "volume" in df.columns else 0.0,
            f"{prefixo}_simbolo": simbolo,
        }
    )
    out = out.dropna(subset=["dt_brt", f"{prefixo}_close"])
    return out.drop_duplicates(subset=["dt_brt"], keep="last").sort_values("dt_brt").reset_index(drop=True)


def _escrever_json_atomico(caminho: Path, payload: dict[str, Any]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_name(f"{caminho.name}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp, caminho)


def carregar_win_do_cache(tf_min: int, incluir_arquivo: bool = True) -> Optional[ColetaSerie]:
    diretorios = [ARQUIVO_DIR, CACHE_DIR] if incluir_arquivo else [CACHE_DIR]
    frames: list[pd.DataFrame] = []
    simbolos_usados: list[str] = []
    arquivos_lidos: list[str] = []

    for sym in SIMBOLOS_WIN_CACHE:
        for pasta in diretorios:
            caminho = pasta / f"candles_{sym}_{tf_min}m.json"
            if not caminho.exists():
                continue
            try:
                payload = json.loads(caminho.read_text(encoding="utf-8"))
                registros, sym_json = _extrair_candles_payload(payload)
                simbolo_efetivo = sym_json or sym
                df_sym = _normalizar_df_candles(registros, "win", simbolo_efetivo)
                if not df_sym.empty:
                    frames.append(df_sym)
                    arquivos_lidos.append(str(caminho.relative_to(BASE_DIR)))
                    if simbolo_efetivo not in simbolos_usados:
                        simbolos_usados.append(simbolo_efetivo)
            except Exception as exc:
                print(f"[CACHE | {tf_min}m] Aviso ao ler {caminho.name}: {exc}")

    if not frames:
        return None

    combinado = pd.concat(frames, ignore_index=True)
    combinado = combinado.drop_duplicates(subset=["dt_brt"], keep="last").sort_values("dt_brt").reset_index(drop=True)
    return ColetaSerie(
        df=combinado,
        origem="cache_json_emendado" if len(simbolos_usados) > 1 else "cache_json",
        simbolos=simbolos_usados,
        arquivos_lidos=arquivos_lidos,
    )


def _resolver_simbolo_mt5(candidatos: list[str]) -> str:
    for sym in candidatos:
        info = mt5.symbol_info(sym)
        if info is not None:
            if not info.visible:
                mt5.symbol_select(sym, True)
            return sym
    raise RuntimeError(f"Nenhum símbolo encontrado no terminal ativo: {candidatos}")


def _rates_para_df(rates: np.ndarray, tz_origem: ZoneInfo, prefixo: str, simbolo: str) -> pd.DataFrame:
    df = pd.DataFrame(rates)
    dt_brt = pd.to_datetime(df["time"], unit="s").dt.tz_localize(tz_origem).dt.tz_convert(TZ_B3)
    vol = df["real_volume"].astype(float) if "real_volume" in df.columns else df["tick_volume"].astype(float)
    out = pd.DataFrame(
        {
            "dt_brt": dt_brt,
            f"{prefixo}_open": df["open"].astype(float),
            f"{prefixo}_high": df["high"].astype(float),
            f"{prefixo}_low": df["low"].astype(float),
            f"{prefixo}_close": df["close"].astype(float),
            f"{prefixo}_volume": vol,
            f"{prefixo}_simbolo": simbolo,
        }
    )
    return out.drop_duplicates(subset=["dt_brt"]).sort_values("dt_brt").reset_index(drop=True)


def coletar_win_mt5(tf_nome: str, tf_mt5: int, dt_inicio: datetime, dt_fim: datetime) -> ColetaSerie:
    if not mt5.initialize(path=MT5_B3_PATH):
        raise RuntimeError(f"Falha ao inicializar MT5 B3: {mt5.last_error()}")
    try:
        sym = _resolver_simbolo_mt5(SIMBOLOS_WIN_MT5)
        rates = mt5.copy_rates_range(sym, tf_mt5, dt_inicio, dt_fim)
        if rates is None or len(rates) == 0:
            raise RuntimeError(f"Sem candles para {sym} ({tf_nome}): {mt5.last_error()}")
        return ColetaSerie(df=_rates_para_df(rates, TZ_B3, "win", sym), origem="mt5_b3", simbolos=[sym], arquivos_lidos=[])
    finally:
        mt5.shutdown()


def coletar_global_mt5(
    tf_nome: str, tf_mt5: int, dt_inicio: datetime, dt_fim: datetime
) -> tuple[ColetaSerie, Optional[ColetaSerie]]:
    if not mt5.initialize(path=MT5_GLOBAL_PATH):
        raise RuntimeError(f"Falha ao inicializar MT5 Global: {mt5.last_error()}")
    try:
        sym_us = _resolver_simbolo_mt5([SIMBOLO_US500])
        rates_us = mt5.copy_rates_range(sym_us, tf_mt5, dt_inicio, dt_fim)
        if rates_us is None or len(rates_us) == 0:
            raise RuntimeError(f"Sem candles para {sym_us} ({tf_nome}): {mt5.last_error()}")
        serie_us = ColetaSerie(
            df=_rates_para_df(rates_us, TZ_GLOBAL, "us500", sym_us),
            origem="mt5_global",
            simbolos=[sym_us],
            arquivos_lidos=[],
        )

        serie_vix: Optional[ColetaSerie] = None
        try:
            sym_vix = _resolver_simbolo_mt5([SIMBOLO_VIX])
            rates_vix = mt5.copy_rates_range(sym_vix, tf_mt5, dt_inicio, dt_fim)
            if rates_vix is not None and len(rates_vix) > 0:
                serie_vix = ColetaSerie(
                    df=_rates_para_df(rates_vix, TZ_GLOBAL, "vix", sym_vix),
                    origem="mt5_global",
                    simbolos=[sym_vix],
                    arquivos_lidos=[],
                )
        except Exception as exc:
            print(f"[GLOBAL MT5 | {tf_nome}] Aviso VIX: {exc}")

        return serie_us, serie_vix
    finally:
        mt5.shutdown()


def classificar_sessao_brt(dt: pd.Timestamp) -> str:
    hm = dt.hour * 100 + dt.minute
    if 900 <= hm < 1000:
        return "09:00-10:00 (Futuros B3)"
    if 1000 <= hm < 1130:
        return "10:00-11:30 (À Vista B3)"
    if 1130 <= hm < 1300:
        return "11:30-13:00 (Abertura NY)"
    if 1300 <= hm <= 1825:
        return "13:00-18:25 (Tarde)"
    return "Fora do Pregão WIN"


def analisar_timeframe(tf_nome: str, force_mt5: bool, dias: int, incluir_arquivo: bool) -> Optional[dict[str, Any]]:
    tf_min, tf_mt5 = MAP_TF_CACHE_MT5[tf_nome]
    dt_fim = datetime.now()
    dt_inicio = dt_fim - timedelta(days=dias)

    serie_win = None if force_mt5 else carregar_win_do_cache(tf_min, incluir_arquivo=incluir_arquivo)
    if serie_win is None:
        serie_win = coletar_win_mt5(tf_nome, tf_mt5, dt_inicio, dt_fim)

    dt_min_global = serie_win.df["dt_brt"].min().tz_convert(TZ_GLOBAL).replace(tzinfo=None) - timedelta(hours=2)
    dt_max_global = serie_win.df["dt_brt"].max().tz_convert(TZ_GLOBAL).replace(tzinfo=None) + timedelta(hours=2)
    serie_us, serie_vix = coletar_global_mt5(tf_nome, tf_mt5, dt_min_global, dt_max_global)

    df = pd.merge(serie_win.df, serie_us.df, on="dt_brt", how="inner")
    if serie_vix is not None:
        df = pd.merge(df, serie_vix.df[["dt_brt", "vix_close"]], on="dt_brt", how="left")

    df = df.sort_values("dt_brt").reset_index(drop=True)
    if df.empty:
        return None

    df["win_ret"] = df["win_close"].pct_change(fill_method=None)
    df["us500_ret"] = df["us500_close"].pct_change(fill_method=None)
    df["sessao"] = df["dt_brt"].apply(classificar_sessao_brt)
    df_pregao = df[df["sessao"] != "Fora do Pregão WIN"].dropna(subset=["win_ret", "us500_ret"]).copy()
    if df_pregao.empty:
        return None

    lags_resultado: dict[str, Optional[float]] = {}
    melhor_lag: Optional[int] = None
    melhor_corr: Optional[float] = None
    for lag in LAGS:
        corr = df_pregao["win_ret"].corr(df_pregao["us500_ret"].shift(lag))
        val = None if pd.isna(corr) else round(float(corr), 4)
        lags_resultado[str(lag)] = val
        if val is not None and (melhor_corr is None or abs(val) > abs(melhor_corr)):
            melhor_corr = val
            melhor_lag = lag
        print(f"  Lag {lag:+2d}: Pearson = {val:+.4f}" if val is not None else f"  Lag {lag:+2d}: N/A")

    if melhor_lag is not None and melhor_corr is not None:
        print(f"=> Pico em Lag {melhor_lag:+d} (corr = {melhor_corr:+.4f})")

    sessoes_resultado: dict[str, dict[str, Any]] = {}
    for sessao, grupo in df_pregao.groupby("sessao"):
        if len(grupo) < 20:
            continue
        c0 = grupo["win_ret"].corr(grupo["us500_ret"])
        cp1 = grupo["win_ret"].corr(grupo["us500_ret"].shift(1))
        sessoes_resultado[sessao] = {
            "n": int(len(grupo)),
            "lag_0": None if pd.isna(c0) else round(float(c0), 4),
            "lag_mais_1": None if pd.isna(cp1) else round(float(cp1), 4),
        }

    vix_resultado: Optional[dict[str, Optional[float]]] = None
    if serie_vix is not None:
        df_v = df_pregao.copy()
        df_v["vix_ret"] = df_v["vix_close"].pct_change(fill_method=None)
        df_v = df_v.dropna(subset=["vix_ret"])
        if len(df_v) >= 20:
            c_us = df_v["vix_ret"].corr(df_v["us500_ret"])
            c_win = df_v["vix_ret"].corr(df_v["win_ret"])
            vix_resultado = {
                "corr_us500": None if pd.isna(c_us) else round(float(c_us), 4),
                "corr_win": None if pd.isna(c_win) else round(float(c_win), 4),
            }

    # Identifica fronteira de rollover caso haja mais de um símbolo emendado
    rollover_dt: Optional[str] = None
    if "win_simbolo" in df_pregao.columns and df_pregao["win_simbolo"].nunique() > 1:
        mudancas = df_pregao["win_simbolo"] != df_pregao["win_simbolo"].shift(1)
        idx_mudanca = mudancas[mudancas].index.tolist()
        if len(idx_mudanca) > 1:
            rollover_dt = df_pregao.loc[idx_mudanca[1], "dt_brt"].isoformat()

    csv_out = COLETAS_DIR / f"Estudo_Alinhado_ES_WIN_{tf_nome}.csv"
    df_pregao.to_csv(csv_out, index=False, encoding="utf-8")

    return {
        "timeframe": tf_nome,
        "win_origem": serie_win.origem,
        "win_simbolos": serie_win.simbolos,
        "rollover_detectado_brt": rollover_dt,
        "arquivos_cache": serie_win.arquivos_lidos,
        "candles_alinhados": int(len(df_pregao)),
        "inicio_brt": df_pregao["dt_brt"].min().isoformat(),
        "fim_brt": df_pregao["dt_brt"].max().isoformat(),
        "melhor_lag": melhor_lag,
        "melhor_corr": melhor_corr,
        "lags": lags_resultado,
        "sessoes": sessoes_resultado,
        "vix": vix_resultado,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Estudo Lead-Lag US500 vs WIN")
    parser.add_argument("--force-mt5", action="store_true")
    parser.add_argument("--sem-arquivo", action="store_true")
    parser.add_argument("--dias", type=int, default=DIAS_HISTORICO)
    parser.add_argument("--tfs", nargs="+", default=["M1", "M5", "M15"], choices=["M1", "M5", "M15"])
    args = parser.parse_args()

    resumo: dict[str, Any] = {
        "gerado_em_brt": datetime.now(TZ_B3).isoformat(timespec="seconds"),
        "timeframes": {},
    }
    for tf in args.tfs:
        dados = analisar_timeframe(tf, args.force_mt5, args.dias, not args.sem_arquivo)
        if dados is not None:
            resumo["timeframes"][tf] = dados

    _escrever_json_atomico(COLETAS_DIR / "Estudo_LeadLag_ES_WIN.json", resumo)
    print("Resumo JSON salvo: Coletas\\Estudo_LeadLag_ES_WIN.json")


if __name__ == "__main__":
    main()