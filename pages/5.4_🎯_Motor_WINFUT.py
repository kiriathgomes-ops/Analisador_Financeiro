# -*- coding: utf-8 -*-
import json
from pathlib import Path
from datetime import datetime, time as dt_time

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

BASE_DIR = Path(__file__).resolve().parent.parent
COLETAS_DIR = BASE_DIR / "Coletas"
ARQUIVO_DADOS = COLETAS_DIR / "DadosAtivosUnificados.json"
ARQUIVO_LOG = COLETAS_DIR / "Sinais_Log.jsonl"
ARQUIVO_SMC = COLETAS_DIR / "AnaliseGraficaSMC_MTF.json"

GATILHO_SPREAD_PTS = 250.0
ZONA_MORTA_PTS = 60.0

st.set_page_config(page_title="Quant Terminal - Motor WINFUT v2.5", layout="wide")

st.markdown(
    """
    <style>
    .win-card { background: linear-gradient(145deg, #161b24 0%, #1c2230 100%); border: 1px solid #2a3a4a; border-radius: 12px; padding: 18px; text-align: center; box-shadow: 0 4px 16px rgba(0,0,0,0.25); }
    .win-card-title { font-size: 0.80rem; color: #8b949e; text-transform: uppercase; letter-spacing: 1px; margin-bottom: 6px; }
    .win-card-val { font-size: 1.75rem; font-weight: 900; color: #e6edf3; }
    .win-card-sub { font-size: 0.82rem; margin-top: 4px; }
    .cb-box { border-radius: 10px; padding: 14px 18px; margin-bottom: 10px; font-weight: 600; }
    .cb-ok { background: rgba(0, 204, 68, 0.10); border: 1px solid rgba(0, 204, 68, 0.45); color: #00ff88; }
    .cb-block { background: rgba(255, 75, 75, 0.12); border: 1px solid rgba(255, 75, 75, 0.55); color: #ff6b6b; }
    .tip-card { background: #161b24; border-left: 4px solid #00d4ff; border-radius: 8px; padding: 16px 20px; margin-bottom: 14px; color: #c9d1d9; }
    </style>
    """,
    unsafe_allow_html=True,
)


def carregar_dados_unificados():
    if not ARQUIVO_DADOS.exists():
        return {}
    try:
        with open(ARQUIVO_DADOS, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def obter_ativo(ativos_dict, chave):
    return ativos_dict.get(chave, {}) or {}


def obter_referencia_ajuste(ativos, chave_ajuste, chave_fechamento, chave_futuro):
    val = obter_ativo(ativos, chave_ajuste).get("preco")
    if val is None:
        val = obter_ativo(ativos, chave_fechamento).get("preco")
    if val is None:
        fut = obter_ativo(ativos, chave_futuro)
        val = fut.get("prev_close") or fut.get("fechamento_anterior")
        if val is None and fut.get("preco") and fut.get("variacao_pct") is not None:
            var_rel = float(fut["variacao_pct"]) / 100.0
            if (1.0 + var_rel) != 0:
                val = float(fut["preco"]) / (1.0 + var_rel)
    return float(val) if val is not None else None


def calcular_di_bps(ativos):
    di_ativo = obter_ativo(ativos, "DI1_2031")
    taxa_atual = di_ativo.get("preco")
    if taxa_atual is None:
        return 0.0
    taxa_atual = float(taxa_atual)
    prev = di_ativo.get("prev_close") or di_ativo.get("fechamento_anterior")
    if prev is not None and float(prev) > 0:
        return (taxa_atual - float(prev)) * 100.0
    var_pct = di_ativo.get("variacao_pct")
    if var_pct is not None:
        var_rel = float(var_pct) / 100.0
        if (1.0 + var_rel) != 0:
            return (taxa_atual - (taxa_atual / (1.0 + var_rel))) * 100.0
    return 0.0


def obter_var_adr(ativo_dict, min_vol_pre, agora_time):
    em_janela_pre = dt_time(6, 0) <= agora_time <= dt_time(11, 29)
    pre_chg = ativo_dict.get("premarket_change")
    pre_vol = ativo_dict.get("premarket_volume") or 0
    if em_janela_pre and pre_chg is not None and pre_vol >= min_vol_pre:
        return float(pre_chg) / 100.0, True
    var_reg = ativo_dict.get("variacao_pct")
    if var_reg is not None:
        return float(var_reg) / 100.0, not em_janela_pre
    return 0.0, False


def calcular_ibov_adr_brl(ativos, var_wdo, var_di_bps, agora_time):
    sp500 = (obter_ativo(ativos, "SP500_FUT").get("variacao_pct") or 0.0) / 100.0
    minerio = (obter_ativo(ativos, "IRON_ORE").get("variacao_pct") or 0.0) / 100.0
    petroleo = (obter_ativo(ativos, "CRUDE_OIL").get("variacao_pct") or 0.0) / 100.0

    v_vale, ok_v = obter_var_adr(obter_ativo(ativos, "VALE_ADR"), 5000, agora_time)
    if not ok_v:
        v_vale = minerio * 0.65
    v_pbr, ok_p = obter_var_adr(obter_ativo(ativos, "PETR_ADR"), 5000, agora_time)
    if not ok_p:
        v_pbr = petroleo * 0.60
    c_comm = 0.55 * (((1 + v_vale) * (1 + var_wdo)) - 1) + 0.45 * (((1 + v_pbr) * (1 + var_wdo)) - 1)

    v_itub, ok_i = obter_var_adr(obter_ativo(ativos, "ITUB_ADR"), 5000, agora_time)
    v_bbd, ok_b = obter_var_adr(obter_ativo(ativos, "BBD_ADR"), 5000, agora_time)
    i_brl = (((1 + v_itub) * (1 + var_wdo)) - 1) if ok_i else (-0.00045 * var_di_bps)
    b_brl = (((1 + v_bbd) * (1 + var_wdo)) - 1) if ok_b else (-0.00045 * var_di_bps)
    c_bancos = 0.60 * i_brl + 0.40 * b_brl

    v_ewz, ok_e = obter_var_adr(obter_ativo(ativos, "EWZ"), 15000, agora_time)
    c_dom = (((1 + v_ewz) * (1 + var_wdo)) - 1) if ok_e else ((0.50 * sp500) - (0.00055 * var_di_bps))
    return (0.30 * c_comm) + (0.25 * c_bancos) + (0.45 * c_dom)

def blue_chips_fora_do_leilao(ativos):
    acoes_cesta = ["VALE3", "PETR4", "ITUB4", "BBDC4", "WEGE3", "BBAS3", "AXIA3", "B3SA3"]
    abertas = sum(
        1 for tk in acoes_cesta
        if (obter_ativo(ativos, tk).get("bid") or 0.0) > 0
        and (obter_ativo(ativos, tk).get("ask") or 0.0) > (obter_ativo(ativos, tk).get("bid") or 0.0)
    )
    return abertas >= 7

def calcular_ibov_b3_real(ativos):
    if not blue_chips_fora_do_leilao(ativos):
        return 0.0, False, "Fallback ADR (Leilão B3)"

    pesos_b3 = {
        "VALE3": 0.220, "PETR4": 0.200, "ITUB4": 0.160, "BBDC4": 0.090,
        "WEGE3": 0.090, "BBAS3": 0.080, "AXIA3": 0.080, "B3SA3": 0.080,
    }
    
    soma, peso_val = 0.0, 0.0
    for tk, p in pesos_b3.items():
        it = obter_ativo(ativos, tk)
        bid = float(it.get("bid") or 0.0)
        ask = float(it.get("ask") or 0.0)
        if it.get("preco") and it.get("preco") > 0 and it.get("variacao_pct") is not None and bid > 0 and ask > bid:
            soma += (float(it["variacao_pct"]) / 100.0) * p
            peso_val += p
    if peso_val >= 0.70:
        return soma / peso_val, True, "Carteira 8 Blue Chips"
    return 0.0, False, "Fallback ADR"

def arredondar_tick_win(valor: float) -> int:
    return int(round(valor / 5.0) * 5)

def barra_termometro_spread(spread: float, gatilho: float = 250.0, zona_morta: float = 60.0):
    clamped = max(-600.0, min(600.0, spread))
    pct = ((clamped + 600.0) / 1200.0) * 100.0
    cor_ponteiro = "#00ff88" if spread <= -gatilho else ("#ff4b4b" if spread >= gatilho else "#00d4ff")
    status_txt = "WIN Barato — Viés Compra" if spread <= -gatilho else ("WIN Caro — Viés Venda" if spread >= gatilho else "Neutro / Convergido")

    html = f"""
    <div style="background:#161b24; border:1px solid #2a3a4a; border-radius:10px; padding:14px 20px; font-family:Arial,sans-serif; color:#e6edf3;">
        <div style="display:flex; justify-content:space-between; font-size:11px; color:#8b949e; margin-bottom:6px;">
            <span>🟢 COMPRA (-{gatilho:.0f} pts)</span>
            <span>⚪ ZONA MORTA (±{zona_morta:.0f} pts)</span>
            <span>🔴 VENDA (+{gatilho:.0f} pts)</span>
        </div>
        <div style="position:relative; height:18px; background:linear-gradient(90deg, #00cc44 0%, #1c2230 30%, #2a3a4a 45%, #2a3a4a 55%, #1c2230 70%, #ff4b4b 100%); border-radius:9px;">
            <div style="position:absolute; left:29.1%; top:0; bottom:0; width:2px; background:rgba(255,255,255,0.4);"></div>
            <div style="position:absolute; left:70.8%; top:0; bottom:0; width:2px; background:rgba(255,255,255,0.4);"></div>
            <div style="position:absolute; left:calc({pct:.1f}% - 7px); top:-3px; width:14px; height:24px; background:{cor_ponteiro}; border:2px solid #fff; border-radius:4px;"></div>
        </div>
        <div style="text-align:center; font-size:12px; color:#c9d1d9; margin-top:8px;">
            Spread Atual: <b style="color:{cor_ponteiro};">{spread:+.0f} pts</b> ({status_txt})
        </div>
    </div>
    """
    components.html(html, height=85, scrolling=False)


def render_card_smc():
    arq_m5 = COLETAS_DIR / "AnaliseGraficaSMC_Regras.json"
    arq_m1 = COLETAS_DIR / "AnaliseGraficaSMC_Regras_M1.json"
    arq_cfg = COLETAS_DIR / "config_motor.json"

    modo_atual = "OBSERVADOR"
    if arq_cfg.exists():
        try:
            modo_atual = json.loads(arq_cfg.read_text(encoding="utf-8")).get("modo_smc", "OBSERVADOR")
        except Exception:
            pass

    escolha = st.radio(
        "Modo de Integração SMC no Motor:",
        ["👁️ Observador (Apenas Log)", "🛡️ Filtro Ativo (Bloqueia OB/MTF)"],
        index=0 if modo_atual == "OBSERVADOR" else 1,
        horizontal=True,
        key="radio_modo_smc",
    )
    novo_modo = "OBSERVADOR" if "Observador" in escolha else "FILTRO"
    if novo_modo != modo_atual:
        arq_cfg.write_text(json.dumps({"modo_smc": novo_modo}, indent=2), encoding="utf-8")
        st.toast(f"Motor alterado para Modo {novo_modo}!")

    if not arq_m5.exists() and not ARQUIVO_SMC.exists():
        return

    try:
        smc_mtf = json.loads(ARQUIVO_SMC.read_text(encoding="utf-8")) if ARQUIVO_SMC.exists() else {}
        smc_m5 = json.loads(arq_m5.read_text(encoding="utf-8")) if arq_m5.exists() else {}
        smc_m1 = json.loads(arq_m1.read_text(encoding="utf-8")) if arq_m1.exists() else {}
    except Exception:
        return

    conf_meta = smc_mtf.get("confluencia", {})
    tfs = smc_mtf.get("timeframes", {})
    b15 = tfs.get("15m", {}).get("bias", "-")
    b5 = smc_m5.get("bias_direcional") or tfs.get("5m", {}).get("bias", "-")
    b1 = smc_m1.get("bias_direcional") or tfs.get("1m", {}).get("bias", "-")

    veredito = conf_meta.get("veredito_mtf") or smc_mtf.get("confluencia_mtf", {}).get("veredito", "-")
    bias_dom = conf_meta.get("direcao_dominante") or b5
    conf = smc_m5.get("confianca_visual") or tfs.get("5m", {}).get("confianca", 0)

    ni = smc_m5.get("niveis_institucionais", {})
    poc = ni.get("poc_ontem") or tfs.get("5m", {}).get("poc_ontem")
    vwap = ni.get("vwap_ontem") or tfs.get("5m", {}).get("vwap_ontem")
    alvos = smc_m5.get("alvos") or tfs.get("5m", {}).get("alvos", [])
    stop_smc = smc_m5.get("stop_sugerido") or tfs.get("5m", {}).get("stop")

    preco_ref = smc_m5.get("preco_atual") or 0.0
    alertas_zona = []
    for ob in smc_m5.get("order_blocks", []):
        if ob.get("low") and ob.get("high") and (ob["low"] - 30) <= preco_ref <= (ob["high"] + 30):
            alertas_zona.append(f"OB {ob['tipo']} [{ob['low']:,.0f}-{ob['high']:,.0f}]")
    for fvg in smc_m5.get("fair_value_gaps", []):
        if not fvg.get("preenchido") and fvg.get("inferior") and fvg.get("superior") and (fvg["inferior"] - 15) <= preco_ref <= (fvg["superior"] + 15):
            alertas_zona.append(f"FVG {fvg['tipo']} [{fvg['inferior']:,.0f}-{fvg['superior']:,.0f}]")
    liq = smc_m5.get("liquidez", {})
    for p in liq.get("bsl", []):
        if abs(preco_ref - p) <= 40:
            alertas_zona.append(f"BSL {p:,.0f}")
    for p in liq.get("ssl", []):
        if abs(preco_ref - p) <= 40:
            alertas_zona.append(f"SSL {p:,.0f}")

    zona_txt = " · ".join(alertas_zona) if alertas_zona else "Nenhuma zona imediata tocada (espaço livre)"
    cor_bias = "#00ff88" if bias_dom == "ALTA" else ("#ff4b4b" if bias_dom == "BAIXA" else "#ffb300")
    alvos_fmt = " / ".join([f"{float(a):,.0f}" for a in alvos[:2]]) if alvos else "-"
    poc_fmt = f"{float(poc):,.0f}" if poc else "-"
    vwap_fmt = f"{float(vwap):,.0f}" if vwap else "-"
    stop_fmt = f"{float(stop_smc):,.0f}" if stop_smc else "-"

    st.markdown(
        f"""
        <div style="background:#161b24; border:1px solid #2a3a4a; border-left:4px solid {cor_bias}; border-radius:10px; padding:14px 18px; margin-top:6px;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
                <span style="font-size:0.88rem; font-weight:800; color:#e6edf3;">📐 RADAR SMC & ZONAS INSTITUCIONAIS ({novo_modo})</span>
                <span style="font-size:0.82rem; font-weight:700; color:{cor_bias};">{veredito} · Viés {bias_dom} ({float(conf):.0f}%)</span>
            </div>
            <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:12px; font-size:0.86rem; color:#c9d1d9; margin-bottom:6px;">
                <span>🕒 <b>M15:</b> {b15}</span>
                <span>🕒 <b>M5:</b> {b5}</span>
                <span>⚡ <b>M1:</b> {b1}</span>
                <span>📊 <b>POC:</b> <code>{poc_fmt}</code></span>
                <span>📈 <b>VWAP:</b> <code>{vwap_fmt}</code></span>
                <span>🎯 <b>Alvos M5:</b> <code>{alvos_fmt}</code> (Stop: <code>{stop_fmt}</code>)</span>
            </div>
            <div style="font-size:0.82rem; color:#00d4ff;">📍 <b>Zonas M5 (OB / FVG / Liquidez):</b> {zona_txt}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


@st.fragment(run_every=5)
def render_painel_ao_vivo():
    dados = carregar_dados_unificados()
    ativos = dados.get("ativos", {})
    agora = datetime.now()
    agora_time = agora.time()

    if not ativos:
        st.warning("⚠️ Aguardando dados em `Coletas/DadosAtivosUnificados.json`...")
        return

    win_atual = obter_ativo(ativos, "WIN_FUT").get("preco")
    wdo_atual = obter_ativo(ativos, "WDO_FUT").get("preco")
    ajuste_win = obter_referencia_ajuste(ativos, "WIN_AJUSTE", "WIN_FECHAMENTO_B3", "WIN_FUT")
    ajuste_wdo = obter_referencia_ajuste(ativos, "WDO_AJUSTE", "WDO_FECHAMENTO_B3", "WDO_FUT")

    if not all([win_atual, wdo_atual, ajuste_win, ajuste_wdo]):
        st.info("ℹ️ Coletando referências iniciais de WIN/WDO...")
        return

    win_atual, wdo_atual = float(win_atual), float(wdo_atual)
    var_wdo = (wdo_atual / ajuste_wdo) - 1.0
    var_wdo_pct = var_wdo * 100.0
    var_di_bps = calcular_di_bps(ativos)

    if agora_time >= dt_time(10, 0):
        ibov_b3, b3_ok, sub_fonte = calcular_ibov_b3_real(ativos)
        if b3_ok:
            ibov_final, modo_calc = ibov_b3, f"B3-REAL ({sub_fonte})"
        else:
            ibov_final, modo_calc = calcular_ibov_adr_brl(ativos, var_wdo, var_di_bps, agora_time), "ADR-FALLBACK"
    else:
        ibov_final, modo_calc = calcular_ibov_adr_brl(ativos, var_wdo, var_di_bps, agora_time), "ADR-PRE (Paridade NY)"

    win_justo = ajuste_win * (1.0 + ibov_final)
    spread = win_atual - win_justo

    gatilho_ativo = 160.0 if agora_time >= dt_time(10, 0) else 250.0
    zona_morta_ativa = 40.0 if agora_time >= dt_time(10, 0) else 60.0
    stop_pts_ativo = 180 if agora_time >= dt_time(10, 0) else 250

    cor_spread = "#00ff88" if spread <= -gatilho_ativo else ("#ff4b4b" if spread >= gatilho_ativo else "#00d4ff")

    arq_leilao = COLETAS_DIR / "status_leilao_win.json"
    if arq_leilao.exists() and agora_time < dt_time(9, 15):
        try:
            st_leilao = json.loads(arq_leilao.read_text(encoding="utf-8"))
            if st_leilao.get("em_leilao"):
                teorico = st_leilao.get("preco_teorico")
                teorico_fmt = f"{float(teorico):,.0f}" if teorico else "Calculando..."
                st.warning(f"⏸️ **WIN EM LEILÃO DE ABERTURA (Sniper Ativo)** · Preço Teórico: **`{teorico_fmt}`** vs WIN Justo: **`{win_justo:,.0f}`** — Disparos segurados até a abertura do book.")
        except Exception:
            pass

    st.caption(f"⏱️ Atualizado às **{agora.strftime('%H:%M:%S')}** · Modo Ativo: **`{modo_calc}`** · Gatilho: **`±{gatilho_ativo:.0f} pts`** · Ajuste WIN: `{ajuste_win:,.0f}`")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(f'<div class="win-card"><div class="win-card-title">WIN Futuro (MT5)</div><div class="win-card-val">{win_atual:,.0f}</div><div class="win-card-sub" style="color:#8b949e;">Var: {((win_atual/ajuste_win)-1)*100:+.2f}%</div></div>', unsafe_allow_html=True)
    with c2:
        st.markdown(f'<div class="win-card"><div class="win-card-title">WIN Justo Calculado</div><div class="win-card-val" style="color:#00d4ff;">{win_justo:,.0f}</div><div class="win-card-sub" style="color:#8b949e;">IBOV Sint: {ibov_final*100:+.2f}%</div></div>', unsafe_allow_html=True)
    with c3:
        st.markdown(f'<div class="win-card"><div class="win-card-title">Spread Operacional</div><div class="win-card-val" style="color:{cor_spread};">{spread:+.0f} pts</div><div class="win-card-sub" style="color:#8b949e;">Gatilho: ±{gatilho_ativo:.0f} pts</div></div>', unsafe_allow_html=True)
    with c4:
        cor_di = "#00ff88" if var_di_bps < 0 else "#ff4b4b"
        st.markdown(f'<div class="win-card"><div class="win-card-title">Câmbio & Juros Longos</div><div class="win-card-val" style="color:{cor_di};">{var_di_bps:+.1f} bps</div><div class="win-card-sub" style="color:#c9d1d9;">WDO: {var_wdo_pct:+.2f}%</div></div>', unsafe_allow_html=True)

    st.markdown("")
    barra_termometro_spread(spread, gatilho_ativo, zona_morta_ativa)
    es1 = obter_ativo(ativos, "SP500_FUT").get("variacao_pct") or 0.0
    nq1 = obter_ativo(ativos, "NASDAQ_FUT").get("variacao_pct") or 0.0
    vix = obter_ativo(ativos, "VIX").get("variacao_pct") or 0.0
    dxy = obter_ativo(ativos, "DXY").get("variacao_pct") or 0.0
    us10y_obj = obter_ativo(ativos, "US10Y") or obter_ativo(ativos, "TVC:US10Y")
    us10y = us10y_obj.get("variacao_pct") or 0.0

    from winfut_engine import verificar_circuit_breakers as verificar_cb_engine
    spread_anomalo = abs(spread) > 1200.0
    
    estresse_local = (var_wdo_pct > 0.60 and var_di_bps >= 12.0 and dxy <= 0.0 and us10y <= 0.0)
    risk_off = (es1 < -1.0 or nq1 < -1.2 or vix > 8.0)
    risk_on = (es1 > 1.0 and nq1 > 1.2 and vix < -6.0)

    if spread <= -gatilho_ativo:
        st_cb, mot_cb = verificar_cb_engine("COMPRA_WIN", ativos, var_wdo_pct, var_di_bps, win_atual, spread=spread)
        bloqueado = (st_cb != "LIBERADO")
        entrada_lim = arredondar_tick_win(win_atual - 15)
        dist_alvo = abs(spread)
        alvo_parcial = arredondar_tick_win(entrada_lim + (dist_alvo * 0.55))
        alvo_final = arredondar_tick_win(win_justo - zona_morta_ativa)
        stop_tec = arredondar_tick_win(entrada_lim - stop_pts_ativo)
        borda_boleta = "#ffb300" if bloqueado else "#00ff88"
        titulo_boleta = f"⛔ COMPRA BLOQUEADA [{st_cb}] — {mot_cb}" if bloqueado else "🟢 PLANO DE BOLETA — COMPRA LIMITADA (WIN DESCONTADO)"

        st.markdown(
            f"""
            <div style="background:#161b24; border:1px solid {borda_boleta}; border-radius:10px; padding:14px 18px; margin:8px 0 12px 0;">
                <div style="font-size:0.85rem; font-weight:800; color:{borda_boleta}; margin-bottom:8px;">{titulo_boleta}</div>
                <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:10px; font-size:0.92rem; color:#e6edf3;">
                    <span>📌 <b>Ordem Limite Compra:</b> <code style="color:#00ff88; font-size:1rem;">{entrada_lim:,}</code> (15 pts abaixo)</span>
                    <span>🎯 <b>Alvo Parcial (55%):</b> <code>{alvo_parcial:,}</code> (+{alvo_parcial - entrada_lim} pts)</span>
                    <span>🏁 <b>Alvo Final (Zona Morta):</b> <code>{alvo_final:,}</code> (+{alvo_final - entrada_lim} pts)</span>
                    <span>🛑 <b>Stop Técnico:</b> <code style="color:#ff6b6b;">{stop_tec:,}</code> (-{stop_pts_ativo} pts)</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    elif spread >= gatilho_ativo:
        st_cb, mot_cb = verificar_cb_engine("VENDA_WIN", ativos, var_wdo_pct, var_di_bps, win_atual, spread=spread)
        bloqueado = (st_cb != "LIBERADO")
        entrada_lim = arredondar_tick_win(win_atual + 15)
        dist_alvo = abs(spread)
        alvo_parcial = arredondar_tick_win(entrada_lim - (dist_alvo * 0.55))
        alvo_final = arredondar_tick_win(win_justo + zona_morta_ativa)
        stop_tec = arredondar_tick_win(entrada_lim + stop_pts_ativo)
        borda_boleta = "#ffb300" if bloqueado else "#ff4b4b"
        titulo_boleta = f"⛔ VENDA BLOQUEADA [{st_cb}] — {mot_cb}" if bloqueado else "🔴 PLANO DE BOLETA — VENDA LIMITADA (WIN SOBRECOMPRADO)"

        st.markdown(
            f"""
            <div style="background:#161b24; border:1px solid {borda_boleta}; border-radius:10px; padding:14px 18px; margin:8px 0 12px 0;">
                <div style="font-size:0.85rem; font-weight:800; color:{borda_boleta}; margin-bottom:8px;">{titulo_boleta}</div>
                <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:10px; font-size:0.92rem; color:#e6edf3;">
                    <span>📌 <b>Ordem Limite Venda:</b> <code style="color:#ff4b4b; font-size:1rem;">{entrada_lim:,}</code> (15 pts acima)</span>
                    <span>🎯 <b>Alvo Parcial (55%):</b> <code>{alvo_parcial:,}</code> (+{entrada_lim - alvo_parcial} pts)</span>
                    <span>🏁 <b>Alvo Final (Zona Morta):</b> <code>{alvo_final:,}</code> (+{entrada_lim - alvo_final} pts)</span>
                    <span>🛑 <b>Stop Técnico:</b> <code style="color:#ff6b6b;">{stop_tec:,}</code> (-{stop_pts_ativo} pts)</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        gatilho_compra = arredondar_tick_win(win_justo - gatilho_ativo)
        gatilho_venda = arredondar_tick_win(win_justo + gatilho_ativo)
        st.markdown(
            f"""
            <div style="background:#161b24; border:1px solid #2a3a4a; border-radius:10px; padding:12px 18px; margin:8px 0 12px 0; font-size:0.88rem; color:#8b949e; display:flex; justify-content:space-between; flex-wrap:wrap; gap:10px;">
                <span>⏳ <b>Aguardando Distorção (±{gatilho_ativo:.0f} pts):</b> Mercado dentro da faixa normal.</span>
                <span>🟢 <b>Arma Compra abaixo de:</b> <code style="color:#00ff88;">{gatilho_compra:,}</code></span>
                <span>🔴 <b>Arma Venda acima de:</b> <code style="color:#ff4b4b;">{gatilho_venda:,}</code></span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    bova_var = obter_ativo(ativos, "BOVA11").get("variacao_pct")
    ibov_ref_pct = float(bova_var) if bova_var is not None else (ibov_final * 100.0)

    pontos_compra = 0
    if ibov_ref_pct > 0.05: pontos_compra += 1
    if var_di_bps < -1.0: pontos_compra += 1
    if var_wdo_pct < -0.05: pontos_compra += 1
    if es1 > 0.05: pontos_compra += 1

    pontos_venda = 0
    if ibov_ref_pct < -0.05: pontos_venda += 1
    if var_di_bps > 1.0: pontos_venda += 1
    if var_wdo_pct > 0.05: pontos_venda += 1
    if es1 < -0.05: pontos_venda += 1

    if pontos_compra >= 3 and not (estresse_local or risk_off):
        cor_fluxo, txt_fluxo = "#00ff88", f"🟢 CONFLUÊNCIA DE ROMPIMENTO SETUP 10H: COMPRA FAVORECIDA ({pontos_compra}/4 motores a favor)"
    elif pontos_venda >= 3 and not risk_on:
        cor_fluxo, txt_fluxo = "#ff4b4b", f"🔴 CONFLUÊNCIA DE ROMPIMENTO SETUP 10H: VENDA FAVORECIDA ({pontos_venda}/4 motores a favor)"
    else:
        cor_fluxo, txt_fluxo = "#ffb300", f"🟡 CONFLUÊNCIA DE ROMPIMENTO SETUP 10H: FLUXO MISTO (Compra {pontos_compra}/4 · Venda {pontos_venda}/4)"

    st.markdown(
        f"""
        <div style="background:#161b24; border:1px solid #2a3a4a; border-left:4px solid {cor_fluxo}; border-radius:8px; padding:10px 16px; margin-bottom:10px; display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; font-size:0.86rem;">
            <span style="font-weight:800; color:{cor_fluxo};">{txt_fluxo}</span>
            <span style="color:#c9d1d9;">BOVA11: <b>{ibov_ref_pct:+.2f}%</b> · DI31: <b>{var_di_bps:+.1f} bps</b> · WDO: <b>{var_wdo_pct:+.2f}%</b> · SP500: <b>{es1:+.2f}%</b></span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_cb1, col_cb2 = st.columns(2)
    with col_cb1:
        if estresse_local:
            st.markdown(f'<div class="cb-box cb-block">🚨 ESTRESSE FISCAL LOCAL — Compras Bloqueadas (WDO {var_wdo_pct:+.2f}% | DI {var_di_bps:+.1f} bps)</div>', unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="cb-box cb-ok">🛡️ Filtro Fiscal Local: LIBERADO (WDO {var_wdo_pct:+.2f}% | DI {var_di_bps:+.1f} bps | DXY {dxy:+.2f}%)</div>', unsafe_allow_html=True)

    with col_cb2:
        if risk_off:
            st.markdown(f'<div class="cb-box cb-block">🚨 RISK-OFF GLOBAL — Compras Bloqueadas (SP500 {es1:+.2f}% | NQ {nq1:+.2f}% | VIX {vix:+.2f}%)</div>', unsafe_allow_html=True)
        elif risk_on:
            st.markdown(f'<div class="cb-box cb-block">🚨 FORTE RISK-ON GLOBAL — Vendas Bloqueadas (SP500 {es1:+.2f}% | NQ {nq1:+.2f}% | VIX {vix:+.2f}%)</div>', unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="cb-box cb-ok">🌍 Filtro Macro Global: LIBERADO (SP500 {es1:+.2f}% | NQ {nq1:+.2f}% | VIX {vix:+.2f}%)</div>', unsafe_allow_html=True)

    render_card_smc()



@st.fragment(run_every=15)
def render_historico_sinais():
    dir_logs = COLETAS_DIR / "Sinais_Log"
    arquivos_jsonl = sorted(dir_logs.glob("*.jsonl")) if dir_logs.exists() else []
    if ARQUIVO_LOG.exists():
        arquivos_jsonl.insert(0, ARQUIVO_LOG)

    if not arquivos_jsonl:
        st.info("ℹ️ Nenhum evento registrado em `Coletas/Sinais_Log/` ainda.")
        return

    registros = []
    mapa_log_por_hora = {}
    try:
        for arq_log in arquivos_jsonl:
            with open(arq_log, "r", encoding="utf-8") as f:
                for linha in f:
                    linha = linha.strip()
                    if not linha:
                        continue
                    item = json.loads(linha)
                    ts_raw = str(item.get("timestamp_evento") or item.get("timestamp") or "")
                    motivo_limpo = str(item.get("motivo") or item.get("detalhe") or "")
                    motivo_limpo = motivo_limpo.replace("\x1b[91m", "").replace("\x1b[0m", "").strip()

                    reg = {
                        "Horário": ts_raw,
                        "Evento": item.get("tipo") or item.get("status") or "SINAL",
                        "Direção": item.get("direcao") or item.get("sinal", ""),
                        "WIN": item.get("win_atual"),
                        "Justo": item.get("win_justo"),
                        "Spread (pts)": item.get("spread_pts") if item.get("spread_pts") is not None else item.get("spread"),
                        "Motivo / Filtro": motivo_limpo,
                    }
                    registros.append(reg)

                    arq_snap_log = item.get("arquivo_snapshot")
                    if arq_snap_log:
                        mapa_log_por_hora[arq_snap_log] = reg
                    chave_ts = ts_raw[:19].replace("-", "").replace(":", "").replace("T", "_").replace(" ", "_")
                    if len(chave_ts) == 15:
                        mapa_log_por_hora[chave_ts] = reg
    except Exception as e:
        st.error(f"Erro ao ler log de sinais: {e}")
        return
    if registros:
        df_logs = pd.DataFrame(registros).iloc[::-1].head(30)
        st.dataframe(df_logs, use_container_width=True, hide_index=True)

    st.markdown("---")
    st.markdown("#### 🔍 Inspetor de Caixa-Preta (`Snapshots_Sinais`)")
    dir_snaps = COLETAS_DIR / "Snapshots_Sinais"

    if not dir_snaps.exists():
        st.info("ℹ️ Pasta `Coletas/Snapshots_Sinais/` ainda não possui arquivos.")
        return

    arquivos_snap = sorted(dir_snaps.rglob("snapshot_*.json"), key=lambda p: p.name, reverse=True)
    if not arquivos_snap:
        st.info("ℹ️ Nenhum snapshot gravado até o momento.")
        return

    opcoes_snap = {f"{arq.parent.name}/{arq.name}": arq for arq in arquivos_snap[:50]}
    selecionado = st.selectbox(
        "Selecione um Snapshot para ver a fotografia exata dos 38 ativos no momento do evento:",
        options=list(opcoes_snap.keys()),
    )

    if selecionado:
        try:
            arq_escolhido = opcoes_snap[selecionado]
            nome_arquivo = arq_escolhido.name
            with open(arq_escolhido, "r", encoding="utf-8") as f:
                conteudo = json.load(f)

            evento = conteudo.get("evento") or {}
            mercado = conteudo.get("dados_mercado") or conteudo
            ativos_snap = mercado.get("ativos", mercado)

            tipo_ev = evento.get("tipo") or evento.get("status")
            dir_ev = evento.get("direcao") or evento.get("sinal")
            win_ev = evento.get("win_atual")
            justo_ev = evento.get("win_justo")
            spread_ev = evento.get("spread_pts") if evento.get("spread_pts") is not None else evento.get("spread")

            reg_log = mapa_log_por_hora.get(nome_arquivo, {})
            partes = nome_arquivo.replace(".json", "").split("_")
            if not reg_log and len(partes) >= 3:
                reg_log = mapa_log_por_hora.get(f"{partes[1]}_{partes[2]}", {})

            tipo_ev = tipo_ev or reg_log.get("Evento") or ("BLOQUEADO" if "BLOQUEADO" in nome_arquivo else (partes[3] if len(partes) > 3 else "-"))
            dir_ev = dir_ev or reg_log.get("Direção") or ("COMPRA_WIN" if "COMPRA" in nome_arquivo else ("VENDA_WIN" if "VENDA" in nome_arquivo else "-"))
            if win_ev is None:
                win_ev = reg_log.get("WIN") or ativos_snap.get("WIN_FUT", {}).get("preco")
            if justo_ev is None:
                justo_ev = reg_log.get("Justo")
            if spread_ev is None:
                spread_ev = reg_log.get("Spread (pts)")

            cor_dir = "#00ff88" if "COMPRA" in str(dir_ev) else ("#ff4b4b" if "VENDA" in str(dir_ev) else "#e6edf3")
            cor_ev = "#ffb300" if "BLOQUEADO" in str(tipo_ev) else "#00d4ff"
            win_fmt = f"{float(win_ev):,.0f}" if isinstance(win_ev, (int, float)) else (win_ev or "-")
            justo_fmt = f"{float(justo_ev):,.0f}" if isinstance(justo_ev, (int, float)) else (justo_ev or "-")
            spread_fmt = f"{float(spread_ev):+.0f} pts" if isinstance(spread_ev, (int, float)) else (f"{spread_ev} pts" if spread_ev is not None else "- pts")

            c1, c2, c3, c4 = st.columns(4)
            with c1:
                st.markdown(f'<div class="win-card" style="padding:12px;"><div class="win-card-title">Evento</div><div style="font-size:1.25rem; font-weight:800; color:{cor_ev};">{tipo_ev or "-"}</div></div>', unsafe_allow_html=True)
            with c2:
                st.markdown(f'<div class="win-card" style="padding:12px;"><div class="win-card-title">Direção</div><div style="font-size:1.25rem; font-weight:800; color:{cor_dir};">{dir_ev or "-"}</div></div>', unsafe_allow_html=True)
            with c3:
                st.markdown(f'<div class="win-card" style="padding:12px;"><div class="win-card-title">WIN vs Justo</div><div style="font-size:1.25rem; font-weight:800; color:#e6edf3;">{win_fmt} / {justo_fmt}</div></div>', unsafe_allow_html=True)
            with c4:
                st.markdown(f'<div class="win-card" style="padding:12px;"><div class="win-card-title">Spread</div><div style="font-size:1.25rem; font-weight:800; color:{cor_dir};">{spread_fmt}</div></div>', unsafe_allow_html=True)
            st.markdown("")

            linhas_ativos = []
            for chave, info in ativos_snap.items():
                if not isinstance(info, dict) or chave in ("evento", "alerta", "metadata"):
                    continue
                linhas_ativos.append({
                    "Ativo / Chave": chave,
                    "Preço": info.get("preco"),
                    "Var (%)": info.get("variacao_pct"),
                    "Pre-Market (%)": info.get("premarket_change"),
                    "Vol Pre-Market": info.get("premarket_volume"),
                    "Fech. Anterior": info.get("prev_close") or info.get("fechamento_anterior"),
                })

            if linhas_ativos:
                st.dataframe(pd.DataFrame(linhas_ativos), use_container_width=True, hide_index=True)
        except Exception as e:
            st.error(f"Erro ao abrir snapshot: {e}")


def render_conceitos_dicas():
    st.markdown("### 🧠 Como o Motor WINFUT v2.5 Funciona")
    dicas = [
        ("1. Arbitragem de Paridade (08h55 às 09h59 — Modo <code>[ADR-PRE]</code>):",
         "Antes da abertura das ações na B3 (10h00), o motor calcula o preço justo do Ibovespa usando os ADRs brasileiros negociados em Nova York (<code>VALE</code>, <code>PBR</code>, <code>ITUB</code>, <code>BBD</code> e <code>EWZ</code>), convertendo a variação em dólar para reais através da paridade cambial <code>((1 + Var_USD) × (1 + Var_WDO)) - 1</code>. Se o volume do pre-market for baixo, aciona automaticamente os fallbacks de Minério, Petróleo, DI31 e S&P500."),
        ("2. Mercado à Vista em Tempo Real (10h00 às 17h55 — Modo <code>[B3-REAL]</code>):",
         "A partir das 10h00, assim que pelo menos 7 das 8 maiores Blue Chips saem do leilão de abertura (book descruzado), o motor comuta automaticamente para a carteira ponderada das 8 Blue Chips ao vivo via MT5."),
        ("3. Validador de Rompimentos (Setup 10h00 — Confluência BOVA11 + DI31 + WDO + SP500):",
         "Cruza os 4 motores institucionais em tempo real para validar rompimentos técnicos:<br>• <b>4/4 ou 3/4 a favor:</b> 🟢 <b>FLUXO ALINHADO PARA COMPRA</b> (ou 🔴 <b>FLUXO ALINHADO PARA VENDA</b>) — rompimento técnico com respaldo institucional completo.<br>• <b>2/4 (Misto):</b> 🟡 <b>FLUXO DIVIDIDO / CAUTELA</b> — exigir volume alto ou parcial curta no rompimento."),
        ("4. Integração SMC (Modo Observador vs Filtro Ativo):",
         "Lê os Order Blocks, Fair Value Gaps e Liquidez (BSL/SSL) do gráfico de 5 minutos e o alinhamento M15/M5/M1. Em <b>Modo Observador</b> registra as zonas no log (bloqueando apenas contra tendência MTF <code>ALINHADO_FORTE</code>); em <b>Filtro Ativo</b> bloqueia compras contra OB de Venda ou tendência MTF alinhada em baixa (e vice-versa)."),
        ("5. Gestão de Risco & Dicas de Execução na Mesa:",
         "• <b>Ordem Limite:</b> Posicione a entrada 10 a 20 pts atrás do último negócio (Bid na Compra / Ask na Venda) para evitar slippage.<br>• <b>Alvo Parcial:</b> Realize 50% a 60% do lote ao capturar metade do spread e proteja o restante no zero a zero (<i>breakeven</i>).<br>• <b>Alvo Final & Stop:</b> Convergência na Zona Morta (±60 pts) ou Stop Técnico de 250 pts / Stop Time de 15–20 minutos."),
    ]
    for tit, corpo in dicas:
        st.markdown(f'<div class="tip-card"><b>{tit}</b><br>{corpo}</div>', unsafe_allow_html=True)

st.markdown("<h2 style='color:#00d4ff;'>🎯 Motor Operacional WINFUT v2.5</h2>", unsafe_allow_html=True)
st.caption("Arbitragem Estatística · Paridade ADR/Blue Chips · Curva DI31 · Circuit-Breakers · SMC Observador/Filtro")

aba_monitor, aba_logs, aba_guia = st.tabs([
    "⚡ Painel Ao Vivo (Realtime)",
    "📜 Histórico de Sinais & Bloqueios",
    "📘 Conceitos, Regras & Dicas",
])

with aba_monitor:
    render_painel_ao_vivo()

with aba_logs:
    render_historico_sinais()

with aba_guia:
    render_conceitos_dicas()


