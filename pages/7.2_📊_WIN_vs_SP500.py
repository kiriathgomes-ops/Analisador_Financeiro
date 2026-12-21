# -*- coding: utf-8 -*-
"""
Módulo: pages/7.2_📊_WIN_vs_SP500.py
Objetivo: Comparar candles reais de WING27 (B3) e US500 (S&P 500)
          lado a lado, empilhados ou normalizados em base 100%,
          priorizando caches alinhados (--alinhar-win) para correlação exata,
          com botão de alinhamento sob demanda na barra lateral.
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from config import COLETAS_DIR
from _ict_overlays import (
    apply_us500_london_lines,
    apply_win_levels_lines,
    load_ict_caches,
    render_checklist_badge_and_toggle,
)

# ==============================================================================
# CONFIGURAÇÕES E CONSTANTES
# ==============================================================================
BASE_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = COLETAS_DIR / "cache"
SCRIPT_ALINHAR = BASE_DIR / "cache_candles_sp500.py"

QTD_CANDLES_PADRAO = {1: 60, 5: 60, 15: 40}
OPCOES_CANDLES = {1: [30, 60, 120, 240], 5: [30, 60, 100, 200], 15: [20, 40, 60, 120]}
REFRESH_SEG_POR_TF = {1: 60, 5: 300, 15: 300}

SIMBOLO_WIN_PADRAO = "WING27"
SIMBOLO_SP500_PADRAO = "US500"

RANGEBREAKS_B3 = [
    dict(bounds=["sat", "mon"]),
    dict(bounds=[18.5, 9], pattern="hour"),
]

# ==============================================================================
# HELPERS
# ==============================================================================
def _parse_dt(s) -> datetime | None:
    if isinstance(s, datetime):
        return s.replace(tzinfo=None)
    try:
        return datetime.fromisoformat(str(s)).replace(tzinfo=None)
    except Exception:
        return None


@st.cache_data(ttl=15, show_spinner=False)
def _ler_cache_arquivo(caminho_str: str, qtd: int) -> Tuple[List[Dict], str, str]:
    caminho = Path(caminho_str)
    if not caminho.exists():
        return [], "", "ausente"
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            data = json.load(f)
        candles = data.get("candles") or []
        if candles:
            simbolo = str(data.get("simbolo") or "")
            fonte = str(data.get("fonte") or caminho.name)
            return candles[-qtd:], simbolo, fonte
    except Exception:
        pass
    return [], "", "erro"


@st.cache_data(ttl=30, show_spinner=False)
def carregar_candles_win(symbol: str, tf_min: int, qtd: int) -> Tuple[List[Dict], str, str]:
    caminho_padrao = CACHE_DIR / f"candles_{symbol}_{tf_min}m.json"
    candles, sym, fonte = _ler_cache_arquivo(str(caminho_padrao), qtd)
    if candles:
        return candles, sym or symbol, f"cache:{caminho_padrao.name}"
    try:
        from cache_candles import obter_candles
        c_mt5, contrato = obter_candles(symbol, tf_min, qtd)
        return c_mt5 or [], contrato or symbol, "mt5:genial"
    except Exception as e:
        return [], symbol, f"erro:{e}"


@st.cache_data(ttl=30, show_spinner=False)
def carregar_candles_sp500(
    symbol: str,
    tf_min: int,
    qtd: int,
    priorizar_alinhado: bool = True,
) -> Tuple[List[Dict], str, str]:
    if priorizar_alinhado:
        caminho_alinhado = CACHE_DIR / f"candles_{symbol}_alinhado_win_{tf_min}m.json"
        candles, sym, fonte = _ler_cache_arquivo(str(caminho_alinhado), qtd)
        if candles:
            return candles, sym or symbol, f"alinhado_win:{fonte}"

    caminho_padrao = CACHE_DIR / f"candles_{symbol}_{tf_min}m.json"
    candles, sym, fonte = _ler_cache_arquivo(str(caminho_padrao), qtd)
    if candles:
        return candles, sym or symbol, f"cache:{caminho_padrao.name}"

    try:
        from cache_candles_sp500 import obter_candles_sp500
        c_mt5, contrato = obter_candles_sp500(symbol=symbol, tf_min=tf_min, qtd=qtd)
        return c_mt5 or [], contrato or symbol, "mt5:estrangeiro"
    except Exception as e:
        return [], symbol, f"erro:{e}"


def _executar_alinhamento_sp500(simbolo_sp: str, simbolo_win: str) -> Tuple[bool, str]:
    if not SCRIPT_ALINHAR.exists():
        return False, f"Script não encontrado: {SCRIPT_ALINHAR}"
    cmd = [
        sys.executable,
        str(SCRIPT_ALINHAR),
        "--alinhar-win",
        "--symbol",
        simbolo_sp.strip(),
        "--win-symbol",
        simbolo_win.strip(),
    ]
    try:
        res = subprocess.run(
            cmd,
            cwd=str(BASE_DIR),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        saida = (res.stdout or "").strip()
        erro = (res.stderr or "").strip()
        if res.returncode == 0:
            return True, saida or "Alinhamento concluído."
        return False, erro or saida or f"Erro (exit code {res.returncode})"
    except subprocess.TimeoutExpired:
        return False, "Tempo limite excedido (60s). Verifique se o MT5 Estrangeiro está aberto."
    except Exception as e:
        return False, f"Falha ao executar alinhamento: {e}"


def _correlacao_pearson(xs: List[float], ys: List[float]) -> float | None:
    n = len(xs)
    if n < 5 or n != len(ys):
        return None
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den_x = math.sqrt(sum((x - mx) ** 2 for x in xs))
    den_y = math.sqrt(sum((y - my) ** 2 for y in ys))
    if den_x == 0 or den_y == 0:
        return None
    return num / (den_x * den_y)


def _alinhar_series(
    c_win: List[Dict],
    c_sp: List[Dict],
) -> Tuple[List[datetime], List[float], List[float], List[float], List[float]]:
    mapa_win = {_parse_dt(c.get("time")): float(c["close"]) for c in c_win if _parse_dt(c.get("time"))}
    mapa_sp = {_parse_dt(c.get("time")): float(c["close"]) for c in c_sp if _parse_dt(c.get("time"))}
    comuns = sorted(set(mapa_win.keys()) & set(mapa_sp.keys()))
    if not comuns:
        return [], [], [], [], []
    w_vals = [mapa_win[t] for t in comuns]
    s_vals = [mapa_sp[t] for t in comuns]
    w_norm = [(v / w_vals[0] - 1.0) * 100.0 for v in w_vals]
    s_norm = [(v / s_vals[0] - 1.0) * 100.0 for v in s_vals]
    return comuns, w_vals, s_vals, w_norm, s_norm


def _intervalo_texto(candles: List[Dict]) -> str:
    if not candles:
        return "sem dados"
    d0 = _parse_dt(candles[0].get("time"))
    d1 = _parse_dt(candles[-1].get("time"))
    if not d0 or not d1:
        return "sem data"
    return f"{d0.strftime('%d/%m %H:%M')}–{d1.strftime('%H:%M')}"


# ==============================================================================
# CSS GLOBAL (mesmo padrão de 7.1_SMC_Regras.py)
# ==============================================================================
st.set_page_config(page_title="Quant Terminal - WIN vs S&P 500", layout="wide")
st.markdown(
    """
<style>
  .main h1, .main h2, .main h3 { font-weight: 700 !important; }
  .main h2 { font-size: 1.8rem !important; }
  .main h3 { font-size: 1.35rem !important; margin-top: 0.5rem; }
  .main .stCaption, .main [data-testid="stCaptionContainer"] { font-size: 0.95rem !important; color: #a0a9b8 !important; }
  .metric-box { background-color:#161b24; padding:14px; border-radius:8px; text-align:center; height: 100%; border: 1px solid #30363d; }
  .metric-title { font-size: 0.85rem; color: #8b949e; margin-bottom: 4px; }
  .metric-value { font-size: 1.45rem; font-weight: bold; }
</style>
""",
    unsafe_allow_html=True,
)

# ==============================================================================
# SIDEBAR
# ==============================================================================
with st.sidebar:
    st.markdown("### ⚙️ Controles WIN vs S&P 500")
    simbolo_win = st.text_input("Contrato WIN:", value=SIMBOLO_WIN_PADRAO)
    simbolo_sp = st.text_input("Símbolo S&P 500:", value=SIMBOLO_SP500_PADRAO)
    priorizar_alinhado = st.checkbox(
        "Priorizar cache --alinhar-win (US500)",
        value=True,
        help="Usa Coletas/cache/candles_US500_alinhado_win_{TF}m.json quando existir.",
    )
    modo_view = st.radio(
        "Modo de Exibição:",
        ["Lado a Lado (Candles)", "Empilhados (Sincronizado)", "Sobreposto (Base %)"],
        index=0,
    )
    usar_rangebreaks = st.checkbox("Ocultar fim de semana / noite B3", value=True)

    st.markdown("---")
    if st.button("🎯 Alinhar US500 ao WIN agora", use_container_width=True, type="primary"):
        with st.spinner(f"Alinhando {simbolo_sp} aos horários de {simbolo_win}..."):
            ok, msg = _executar_alinhamento_sp500(simbolo_sp, simbolo_win)
        if ok:
            st.session_state["_alinhar_msg"] = ("ok", msg)
            st.cache_data.clear()
            st.rerun()
        else:
            st.session_state["_alinhar_msg"] = ("erro", msg)

    if "_alinhar_msg" in st.session_state:
        tipo_msg, texto_msg = st.session_state["_alinhar_msg"]
        if tipo_msg == "ok":
            st.success("US500 alinhado com sucesso!")
            st.code(texto_msg, language="text")
        else:
            st.error(texto_msg)

    if st.button("🔄 Limpar cache da página", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.markdown("---")
    st.caption("🔄 **Refresh automático:** M1 (60s) · M5/M15 (5 min)")
    st.caption("Fonte: `Coletas/cache/candles_*.json` (sem disputa de MT5).")

# ==============================================================================
# RENDERIZAÇÃO DOS GRÁFICOS
# ==============================================================================
def _fig_candles_simples(candles: List[Dict], titulo: str, cor_destaque: str, altura_px: int, aplicar_rb: bool) -> go.Figure:
    fig = go.Figure()
    if not candles:
        return fig
    xs = [_parse_dt(c.get("time")) for c in candles]
    fig.add_trace(
        go.Candlestick(
            x=xs,
            open=[c["open"] for c in candles],
            high=[c["high"] for c in candles],
            low=[c["low"] for c in candles],
            close=[c["close"] for c in candles],
            name=titulo,
            increasing=dict(line=dict(color="#00ff88", width=1), fillcolor="#00ff88"),
            decreasing=dict(line=dict(color="#ff6b6b", width=1), fillcolor="#ff6b6b"),
        )
    )
    ultimo = float(candles[-1]["close"])
    fig.add_hline(y=ultimo, line=dict(color=cor_destaque, width=1, dash="dot"), annotation_text=f"{ultimo:,.2f}")
    fig.update_layout(
        title=dict(text=f"<b>{titulo}</b>", font=dict(size=14)),
        height=altura_px,
        template="plotly_dark",
        paper_bgcolor="#0e1117",
        plot_bgcolor="#0e1117",
        dragmode="pan",
        xaxis=dict(showgrid=True, gridcolor="#1f2937", rangeslider=dict(visible=False), type="date", fixedrange=False),
        yaxis=dict(showgrid=True, gridcolor="#1f2937", side="right", fixedrange=False),
        margin=dict(l=15, r=75, t=40, b=20),
        hovermode="x unified",
        showlegend=False,
    )
    if aplicar_rb:
        fig.update_xaxes(rangeslider_visible=False, rangebreaks=RANGEBREAKS_B3)
    return fig


def _fig_empilhados(c_win: List[Dict], c_sp: List[Dict], tf_nome: str, altura_px: int, aplicar_rb: bool) -> go.Figure:
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.06,
        subplot_titles=(f"{simbolo_win} ({tf_nome})", f"{simbolo_sp} ({tf_nome})"),
    )
    if c_win:
        xw = [_parse_dt(c.get("time")) for c in c_win]
        fig.add_trace(
            go.Candlestick(
                x=xw,
                open=[c["open"] for c in c_win],
                high=[c["high"] for c in c_win],
                low=[c["low"] for c in c_win],
                close=[c["close"] for c in c_win],
                name=simbolo_win,
                increasing=dict(line=dict(color="#00ff88", width=1), fillcolor="#00ff88"),
                decreasing=dict(line=dict(color="#ff6b6b", width=1), fillcolor="#ff6b6b"),
            ),
            row=1,
            col=1,
        )
    if c_sp:
        xs = [_parse_dt(c.get("time")) for c in c_sp]
        fig.add_trace(
            go.Candlestick(
                x=xs,
                open=[c["open"] for c in c_sp],
                high=[c["high"] for c in c_sp],
                low=[c["low"] for c in c_sp],
                close=[c["close"] for c in c_sp],
                name=simbolo_sp,
                increasing=dict(line=dict(color="#00d4ff", width=1), fillcolor="#00d4ff"),
                decreasing=dict(line=dict(color="#ffa500", width=1), fillcolor="#ffa500"),
            ),
            row=2,
            col=1,
        )
    fig.update_layout(
        height=altura_px,
        template="plotly_dark",
        paper_bgcolor="#0e1117",
        plot_bgcolor="#0e1117",
        dragmode="pan",
        margin=dict(l=20, r=80, t=40, b=20),
        hovermode="x unified",
        showlegend=False,
    )
    fig.update_xaxes(rangeslider_visible=False, showgrid=True, gridcolor="#1f2937")
    fig.update_yaxes(side="right", showgrid=True, gridcolor="#1f2937")
    if aplicar_rb:
        fig.update_xaxes(rangebreaks=RANGEBREAKS_B3)
    return fig


def _fig_sobreposto_norm(
    comuns: List[datetime],
    w_norm: List[float],
    s_norm: List[float],
    tf_nome: str,
    altura_px: int,
) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=comuns,
            y=w_norm,
            mode="lines",
            name=f"{simbolo_win} (%)",
            line=dict(color="#00ff88", width=2),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=comuns,
            y=s_norm,
            mode="lines",
            name=f"{simbolo_sp} (%)",
            line=dict(color="#00d4ff", width=2),
        )
    )
    fig.add_hline(y=0.0, line=dict(color="#6b7280", width=1, dash="dot"))
    fig.update_layout(
        title=dict(text=f"<b>Variação Acumulada na Janela — {simbolo_win} vs {simbolo_sp} ({tf_nome})</b>", font=dict(size=14)),
        height=altura_px,
        template="plotly_dark",
        paper_bgcolor="#0e1117",
        plot_bgcolor="#0e1117",
        dragmode="pan",
        xaxis=dict(showgrid=True, gridcolor="#1f2937", type="date"),
        yaxis=dict(title="Variação (%)", showgrid=True, gridcolor="#1f2937", side="right"),
        margin=dict(l=20, r=80, t=45, b=25),
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    return fig


def _render_card(col, titulo: str, valor: str, sub: str, cor: str):
    with col:
        st.markdown(
            f"<div class='metric-box' style='border-left: 5px solid {cor};'>"
            f"<div class='metric-title'>{titulo}</div>"
            f"<div class='metric-value' style='color:{cor};'>{valor}</div>"
            f"<div style='font-size:0.8rem; color:#c9d1d9; margin-top:4px;'>{sub}</div>"
            f"</div>",
            unsafe_allow_html=True,
        )


def _render_aba_tf(tf_min: int, tf_nome: str):
    c1, c2 = st.columns([1.2, 1.2])
    with c1:
        qtd = st.selectbox(f"Candles {tf_nome}:", OPCOES_CANDLES[tf_min], index=1, key=f"cmp_q_{tf_nome}")
    with c2:
        altura = st.selectbox(f"Altura {tf_nome} (px):", [520, 620, 740, 900], index=1, key=f"cmp_alt_{tf_nome}")

    candles_win, sym_win, fonte_win = carregar_candles_win(simbolo_win, tf_min, qtd)
    candles_sp, sym_sp, fonte_sp = carregar_candles_sp500(simbolo_sp, tf_min, qtd, priorizar_alinhado=priorizar_alinhado)

    comuns, w_vals, s_vals, w_norm, s_norm = _alinhar_series(candles_win, candles_sp)
    ret_w = [(w_vals[i] / w_vals[i - 1] - 1.0) for i in range(1, len(w_vals))] if len(w_vals) > 1 else []
    ret_s = [(s_vals[i] / s_vals[i - 1] - 1.0) for i in range(1, len(s_vals))] if len(s_vals) > 1 else []
    corr = _correlacao_pearson(ret_w, ret_s)

    k1, k2, k3, k4 = st.columns(4)
    if candles_win:
        p_w = float(candles_win[-1]["close"])
        v_w = (p_w / float(candles_win[0]["close"]) - 1.0) * 100.0
        _render_card(k1, f"{sym_win} ({tf_nome})", f"{p_w:,.0f}", f"Janela: {v_w:+.2f}%", "#00ff88" if v_w >= 0 else "#ff6b6b")
    else:
        _render_card(k1, f"{simbolo_win} ({tf_nome})", "—", "Sem candles no cache", "#ffa500")

    if candles_sp:
        p_s = float(candles_sp[-1]["close"])
        v_s = (p_s / float(candles_sp[0]["close"]) - 1.0) * 100.0
        _render_card(k2, f"{sym_sp} ({tf_nome})", f"{p_s:,.2f}", f"Janela: {v_s:+.2f}%", "#00d4ff" if v_s >= 0 else "#ff6b6b")
    else:
        _render_card(k2, f"{simbolo_sp} ({tf_nome})", "—", "Sem candles no cache", "#ffa500")

    if corr is not None:
        cor_c = "#00ff88" if corr >= 0.4 else ("#ff6b6b" if corr <= -0.4 else "#ffa500")
        _render_card(k3, "Correlação (Retornos)", f"{corr:+.2f}", f"{len(comuns)} barras alinhadas", cor_c)
    else:
        sub_c = f"WIN {_intervalo_texto(candles_win)} | SP {_intervalo_texto(candles_sp)}" if not comuns else f"{len(comuns)} barras comuns"
        _render_card(k3, "Correlação (Retornos)", "—", sub_c, "#8b949e")

    ts_ult = comuns[-1].strftime("%d/%m %H:%M") if comuns else "—"
    _render_card(k4, "Última Barra Comum (BRT)", ts_ult, f"Atualizado às {datetime.now().strftime('%H:%M:%S')}", "#00d4ff")

    st.caption(f"Fontes ativas: **{fonte_win}** · **{fonte_sp}**")
    st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)

    if modo_view == "Lado a Lado (Candles)":
        col_w, col_s = st.columns(2)
        with col_w:
            if candles_win:
                fig_w = _fig_candles_simples(candles_win, f"{sym_win} ({tf_nome})", "#00ff88", altura, usar_rangebreaks)
                if show_ict_levels:
                    fig_w = apply_win_levels_lines(fig_w, ict_caches["win"])
                st.plotly_chart(
                    fig_w,
                    use_container_width=True,
                    config={"displayModeBar": "hover", "scrollZoom": True},
                )
            else:
                st.warning(f"Sem candles para {simbolo_win} em {tf_nome}.")
        with col_s:
            if candles_sp:
                fig_s = _fig_candles_simples(candles_sp, f"{sym_sp} ({tf_nome})", "#00d4ff", altura, usar_rangebreaks)
                if show_ict_levels:
                    fig_s = apply_us500_london_lines(fig_s, ict_caches["london"])
                st.plotly_chart(
                    fig_s,
                    use_container_width=True,
                    config={"displayModeBar": "hover", "scrollZoom": True},
                )
            else:
                st.warning(f"Sem candles para {simbolo_sp} em {tf_nome}.")
    elif modo_view == "Empilhados (Sincronizado)":
        fig_emp = _fig_empilhados(candles_win, candles_sp, tf_nome, altura + 160, usar_rangebreaks)
        if show_ict_levels:
            fig_emp = apply_win_levels_lines(fig_emp, ict_caches["win"])
            fig_emp = apply_us500_london_lines(fig_emp, ict_caches["london"])
        st.plotly_chart(
            fig_emp,
            use_container_width=True,
            config={"displayModeBar": "hover", "scrollZoom": True},
        )
    else:
        if len(comuns) >= 2:
            st.plotly_chart(
                _fig_sobreposto_norm(comuns, w_norm, s_norm, tf_nome, altura),
                use_container_width=True,
                config={"displayModeBar": "hover", "scrollZoom": True},
            )
        else:
            st.warning(
                f"Sem sobreposição suficiente em BRT ({len(comuns)} barras comuns). "
                f"WIN: {_intervalo_texto(candles_win)} · US500: {_intervalo_texto(candles_sp)}."
            )


@st.fragment(run_every=REFRESH_SEG_POR_TF[1])
def _aba_m1():
    _render_aba_tf(1, "M1")


@st.fragment(run_every=REFRESH_SEG_POR_TF[5])
def _aba_m5():
    _render_aba_tf(5, "M5")


@st.fragment(run_every=REFRESH_SEG_POR_TF[15])
def _aba_m15():
    _render_aba_tf(15, "M15")


# ==============================================================================
# CABEÇALHO E ABAS
# ==============================================================================
st.markdown("<h2 style='color:#00d4ff;'>📈 Monitor WIN × S&P 500 (Multi-Timeframe)</h2>", unsafe_allow_html=True)
st.caption("Leitura direta de Coletas/cache com prioridade para `--alinhar-win` e alinhamento por timestamp BRT (-03:00).")

ict_caches = load_ict_caches(BASE_DIR / "cache")
show_ict_levels = render_checklist_badge_and_toggle(ict_caches["checklist"])

tab_m1, tab_m5, tab_m15 = st.tabs(["🕯️ M1 (Micro)", "📊 M5 (Médio)", "📈 M15 (Macro)"])
with tab_m1:
    _aba_m1()
with tab_m5:
    _aba_m5()
with tab_m15:
    _aba_m15()