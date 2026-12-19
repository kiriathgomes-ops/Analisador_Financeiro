from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Any, Optional
from zoneinfo import ZoneInfo

import MetaTrader5 as mt5
import numpy as np
import pandas as pd


MT5_B3_PATH = r"C:\Program Files\Genial Investimentos MetaTrader 5\terminal64.exe"
MT5_GLOBAL_PATH = r"C:\Program Files\MetaTrader 5 - Global\terminal64.exe"

SIMBOLOS_WIN_CACHE = ["WING27", "WINZ26"]
SIMBOLOS_WIN_MT5 = ["WING27", "WIN$"]
SIMBOLO_US500 = "US500"
SIMBOLO_VIX = "VIX_F7"

TZ_BRT = ZoneInfo("America/Sao_Paulo")
TZ_GLOBAL = ZoneInfo("Europe/Athens")

BASE_DIR = Path(__file__).resolve().parent
COLETAS_DIR = BASE_DIR / "Coletas"
CACHE_DIR = COLETAS_DIR / "cache"
ARQUIVO_DIR = CACHE_DIR / "_arquivo"
SAIDA_JSON = COLETAS_DIR / "Analise_ES_WIN.json"

FILE_ESTRANGEIRO = COLETAS_DIR / "Dados_MT5_Estrangeiro.json"
FILE_MT5_V2 = COLETAS_DIR / "Dados_MT5_v2_2.json"

# Limiares calibrados após o estudo M5/M15
LIMIAR_GAP_PCT = 0.20          # diferença absoluta >= 0.20% caracteriza esticado/atrasado
BETA_PARIDADE_PADRAO = 1.0     # sensibilidade base WIN vs US500 (ajustável via CLI)
MAX_IDADE_JSON_SEG = 120


def _escrever_json_atomico(caminho: Path, payload: dict[str, Any]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_name(f"{caminho.name}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp, caminho)


def _dentro_janela_abertura(agora_brt: datetime) -> bool:
    hm = agora_brt.hour * 100 + agora_brt.minute
    return 850 <= hm <= 1030


def _extrair_candles(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, dict):
        for chave in ("candles", "rates", "data", "bars"):
            val = payload.get(chave)
            if isinstance(val, list):
                return [r for r in val if isinstance(r, dict)]
    if isinstance(payload, list):
        return [r for r in payload if isinstance(r, dict)]
    return []


def _parse_ts_brt(val: Any) -> Optional[pd.Timestamp]:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        unidade = "ms" if float(val) > 1e11 else "s"
        return pd.to_datetime(val, unit=unidade, utc=True).tz_convert(TZ_BRT)
    ts = pd.Timestamp(val)
    return ts.tz_localize(TZ_BRT) if ts.tzinfo is None else ts.tz_convert(TZ_BRT)


def carregar_win_candles(tf_min: int = 5) -> tuple[pd.DataFrame, str, str]:
    """Carrega candles do WING27 em Coletas/cache (fallback _arquivo ou MT5 Genial)."""
    for pasta in (CACHE_DIR, ARQUIVO_DIR):
        for sym in SIMBOLOS_WIN_CACHE:
            arq = pasta / f"candles_{sym}_{tf_min}m.json"
            if not arq.exists():
                continue
            try:
                payload = json.loads(arq.read_text(encoding="utf-8"))
                registros = _extrair_candles(payload)
                if not registros:
                    continue
                df = pd.DataFrame(registros)
                col_t = next((c for c in ("time", "dt_brt", "datetime", "timestamp") if c in df.columns), None)
                if col_t is None or "close" not in df.columns:
                    continue
                df["dt_brt"] = df[col_t].map(_parse_ts_brt)
                df["close"] = pd.to_numeric(df["close"], errors="coerce")
                df = df.dropna(subset=["dt_brt", "close"]).sort_values("dt_brt").reset_index(drop=True)
                if not df.empty:
                    simbolo = str(payload.get("simbolo") or sym) if isinstance(payload, dict) else sym
                    return df, simbolo, f"cache:{arq.name}"
            except Exception:
                continue

    if not mt5.initialize(path=MT5_B3_PATH):
        raise RuntimeError(f"Sem cache WIN e falha no MT5 Genial: {mt5.last_error()}")
    try:
        for sym in SIMBOLOS_WIN_MT5:
            info = mt5.symbol_info(sym)
            if info is None:
                continue
            if not info.visible:
                mt5.symbol_select(sym, True)
            rates = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_M5, 0, 500)
            if rates is not None and len(rates) > 0:
                df = pd.DataFrame(rates)
                df["dt_brt"] = pd.to_datetime(df["time"], unit="s").dt.tz_localize(TZ_BRT)
                df["close"] = df["close"].astype(float)
                return df[["dt_brt", "close"]].sort_values("dt_brt").reset_index(drop=True), sym, "mt5_b3"
        raise RuntimeError("Nenhum símbolo WIN disponível no MT5 Genial.")
    finally:
        mt5.shutdown()


def ler_snapshot_estrangeiro_fresco() -> Optional[dict[str, Any]]:
    """Tenta ler US500 e VIX_F7 de Dados_MT5_Estrangeiro.json se estiver recente."""
    if not FILE_ESTRANGEIRO.exists():
        return None
    try:
        idade = datetime.now().timestamp() - FILE_ESTRANGEIRO.stat().st_mtime
        if idade > MAX_IDADE_JSON_SEG:
            return None
        dados = json.loads(FILE_ESTRANGEIRO.read_text(encoding="utf-8"))
        ativos = dados.get("ativos") or dados
        us_obj = ativos.get(SIMBOLO_US500) or {}
        vix_obj = ativos.get(SIMBOLO_VIX) or {}
        us_last = us_obj.get("last") or us_obj.get("close") or us_obj.get("preco")
        if us_last is None:
            return None
        vix_last = vix_obj.get("last") or vix_obj.get("close") or vix_obj.get("preco")
        return {
            "origem": "json_estrangeiro",
            "idade_seg": round(idade, 1),
            "us500_ultimo": float(us_last),
            "vix_ultimo": float(vix_last) if vix_last is not None else None,
        }
    except Exception:
        return None


def coletar_global_snapshot(dt_ref_brt: datetime) -> dict[str, Any]:
    """Lê US500 e VIX_F7 via MT5 Global (isolado) para referência de fechamento 18:25 e preço atual."""
    if not mt5.initialize(path=MT5_GLOBAL_PATH):
        raise RuntimeError(f"Falha ao inicializar MT5 Global: {mt5.last_error()}")
    try:
        def _serie_brt(simbolo: str) -> pd.DataFrame:
            info = mt5.symbol_info(simbolo)
            if info is None:
                raise RuntimeError(f"Símbolo {simbolo} indisponível no MT5 Global.")
            if not info.visible:
                mt5.symbol_select(simbolo, True)
            rates = mt5.copy_rates_from_pos(simbolo, mt5.TIMEFRAME_M5, 0, 600)
            if rates is None or len(rates) == 0:
                raise RuntimeError(f"Sem rates para {simbolo}.")
            df = pd.DataFrame(rates)
            df["dt_brt"] = pd.to_datetime(df["time"], unit="s").dt.tz_localize(TZ_GLOBAL).dt.tz_convert(TZ_BRT)
            df["close"] = df["close"].astype(float)
            return df[["dt_brt", "close"]].sort_values("dt_brt").reset_index(drop=True)

        df_us = _serie_brt(SIMBOLO_US500)
        corte_fech = dt_ref_brt.replace(hour=18, minute=25, second=0, microsecond=0)
        if dt_ref_brt.time() < time(18, 25):
            corte_fech -= timedelta(days=1)
        # Recua para último dia útil com dados antes do corte
        df_us_ref = df_us[df_us["dt_brt"] <= corte_fech]
        us_ref = float(df_us_ref["close"].iloc[-1]) if not df_us_ref.empty else float(df_us["close"].iloc[0])
        us_atual = float(df_us["close"].iloc[-1])

        vix_ref: Optional[float] = None
        vix_atual: Optional[float] = None
        try:
            df_vix = _serie_brt(SIMBOLO_VIX)
            df_vix_ref = df_vix[df_vix["dt_brt"] <= corte_fech]
            vix_ref = float(df_vix_ref["close"].iloc[-1]) if not df_vix_ref.empty else None
            vix_atual = float(df_vix["close"].iloc[-1])
        except Exception:
            pass

        return {
            "origem": "mt5_global",
            "us500_ref_fech_b3": us_ref,
            "us500_atual": us_atual,
            "vix_ref_fech_b3": vix_ref,
            "vix_atual": vix_atual,
            "ts_global_brt": df_us["dt_brt"].iloc[-1].isoformat(),
        }
    finally:
        mt5.shutdown()


def calcular_paridade_e_gap(
    win_df: pd.DataFrame,
    win_simbolo: str,
    win_origem: str,
    global_snap: dict[str, Any],
    beta: float = BETA_PARIDADE_PADRAO,
    limiar_gap_pct: float = LIMIAR_GAP_PCT,
) -> dict[str, Any]:
    agora_brt = datetime.now(TZ_BRT)
    corte_fech = agora_brt.replace(hour=18, minute=25, second=0, microsecond=0)
    if agora_brt.time() < time(18, 25):
        corte_fech -= timedelta(days=1)

    win_ref_df = win_df[win_df["dt_brt"] <= corte_fech]
    win_ref = float(win_ref_df["close"].iloc[-1]) if not win_ref_df.empty else float(win_df["close"].iloc[0])
    win_atual = float(win_df["close"].iloc[-1])

    us_ref = float(global_snap["us500_ref_fech_b3"])
    us_atual = float(global_snap["us500_atual"])

    us_var_pct = ((us_atual / us_ref) - 1.0) * 100.0 if us_ref else 0.0
    win_var_pct = ((win_atual / win_ref) - 1.0) * 100.0 if win_ref else 0.0

    paridade_var_pct = us_var_pct * beta
    win_preco_justo = win_ref * (1.0 + paridade_var_pct / 100.0)
    gap_pts = win_atual - win_preco_justo
    gap_pct = win_var_pct - paridade_var_pct

    if gap_pct >= limiar_gap_pct:
        status = "ESTICADO_ALTA"
    elif gap_pct <= -limiar_gap_pct:
        status = "ESTICADO_BAIXA"
    elif paridade_var_pct - win_var_pct >= limiar_gap_pct:
        status = "ATRASADO_ALTA"
    elif win_var_pct - paridade_var_pct >= limiar_gap_pct:
        status = "ATRASADO_BAIXA"
    else:
        status = "ALINHADO"

    vix_ref = global_snap.get("vix_ref_fech_b3")
    vix_atual = global_snap.get("vix_atual")
    vix_var_pct: Optional[float] = None
    vix_confirmacao = "SEM_DADO"
    if vix_ref not in (None, 0) and vix_atual is not None:
        vix_var_pct = ((float(vix_atual) / float(vix_ref)) - 1.0) * 100.0
        if us_var_pct > 0.05 and vix_var_pct < -0.5:
            vix_confirmacao = "CONFIRMADO_RISK_ON"
        elif us_var_pct < -0.05 and vix_var_pct > 0.5:
            vix_confirmacao = "CONFIRMADO_RISK_OFF"
        else:
            vix_confirmacao = "DIVERGENTE_OU_NEUTRO"

    return {
        "modulo": "Analise_Correlacao_ES_WIN",
        "frente": "OPCAO_C_PARIDADE_GAP",
        "atualizado_em_brt": agora_brt.isoformat(timespec="seconds"),
        "janela_abertura_0850_1030": _dentro_janela_abertura(agora_brt),
        "win": {
            "simbolo": win_simbolo,
            "origem": win_origem,
            "ref_fech_b3": round(win_ref, 2),
            "atual": round(win_atual, 2),
            "var_pct": round(win_var_pct, 4),
        },
        "us500": {
            "simbolo": SIMBOLO_US500,
            "origem": global_snap["origem"],
            "ref_fech_b3": round(us_ref, 2),
            "atual": round(us_atual, 2),
            "var_pct": round(us_var_pct, 4),
        },
        "paridade": {
            "beta": beta,
            "limiar_gap_pct": limiar_gap_pct,
            "var_justa_pct": round(paridade_var_pct, 4),
            "preco_justo_win": round(win_preco_justo, 2),
            "gap_pts": round(gap_pts, 2),
            "gap_pct": round(gap_pct, 4),
            "status": status,
        },
        "vix": {
            "simbolo": SIMBOLO_VIX,
            "ref_fech_b3": vix_ref,
            "atual": vix_atual,
            "var_pct": round(vix_var_pct, 4) if vix_var_pct is not None else None,
            "confirmacao": vix_confirmacao,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Opção C: Paridade e Gap Justo US500 vs WING27")
    parser.add_argument("--beta", type=float, default=BETA_PARIDADE_PADRAO)
    parser.add_argument("--limiar-gap", type=float, default=LIMIAR_GAP_PCT)
    parser.add_argument("--forcar-janela", action="store_true", help="Calcula mesmo fora de 08:50-10:30 BRT")
    args = parser.parse_args()

    agora_brt = datetime.now(TZ_BRT)
    if not _dentro_janela_abertura(agora_brt) and not args.forcar_janela:
        print(
            f"[AVISO] Fora da janela 08:50-10:30 BRT ({agora_brt:%H:%M}). "
            "Use --forcar-janela para gravar snapshot de teste."
        )
        return

    win_df, win_sim, win_orig = carregar_win_candles(tf_min=5)
    global_snap = coletar_global_snapshot(agora_brt)

    # Se o daemon Estrangeiro estiver fresco, sobrepõe apenas o último tick do US500/VIX
    snap_json = ler_snapshot_estrangeiro_fresco()
    if snap_json is not None:
        global_snap["us500_atual"] = snap_json["us500_ultimo"]
        if snap_json["vix_ultimo"] is not None:
            global_snap["vix_atual"] = snap_json["vix_ultimo"]
        global_snap["origem"] = f"{global_snap['origem']}+json_fresco"

    payload = calcular_paridade_e_gap(
        win_df=win_df,
        win_simbolo=win_sim,
        win_origem=win_orig,
        global_snap=global_snap,
        beta=args.beta,
        limiar_gap_pct=args.limiar_gap,
    )
    _escrever_json_atomico(SAIDA_JSON, payload)
    print(
        f"[OK] {payload['paridade']['status']} | "
        f"Gap: {payload['paridade']['gap_pts']:+.0f} pts ({payload['paridade']['gap_pct']:+.2f}%) | "
        f"VIX: {payload['vix']['confirmacao']} -> {SAIDA_JSON.relative_to(BASE_DIR)}"
    )


if __name__ == "__main__":
    main()