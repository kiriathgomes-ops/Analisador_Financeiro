# -*- coding: utf-8 -*-
"""
Módulo: pages/7.1_📊_SMC_Regras.py
Versão: 6.1 - Cockpit Master (Topo/Cenários/Parâmetros em Fragment 60s)
Objetivo: Renderizar estruturas SMC/ICT em gráfico de candles reais (MT5).
"""

import streamlit as st
import json
import plotly.graph_objects as go
from datetime import datetime
from pathlib import Path

from config import COLETAS_DIR

# ==============================================================================
# CONFIGURAÇÕES E CONSTANTES
# ==============================================================================
ARQUIVOS_TF = {
    1:  COLETAS_DIR / "AnaliseGraficaSMC_Regras_M1.json",
    5:  COLETAS_DIR / "AnaliseGraficaSMC_Regras.json",
    15: COLETAS_DIR / "AnaliseGraficaSMC_Regras_M15.json",
}
ARQUIVO_MTF = COLETAS_DIR / "AnaliseGraficaSMC_MTF.json"

QTD_CANDLES_PADRAO = {1: 60, 5: 30, 15: 20}
OPCOES_CANDLES = {1: [30, 60, 120, 240], 5: [30, 60, 100, 200], 15: [10, 20, 40, 60]}
REFRESH_SEG_POR_TF = {1: 60, 5: 300, 15: 300}
REFRESH_SEG_TOPO = 60
REFRESH_SEG_DADOS = 300

RANGEBREAKS_B3 = [
    dict(bounds=["sat", "mon"]),
    dict(bounds=[18.5, 9], pattern="hour"),
]

# ==============================================================================
# HELPERS
# ==============================================================================
def _parse_dt(s):
    if isinstance(s, datetime): return s.replace(tzinfo=None)
    try: return datetime.fromisoformat(str(s)).replace(tzinfo=None)
    except Exception: return s

@st.cache_data(ttl=5, show_spinner=False)
def carregar_json_defensivo(caminho_str: str):
    caminho = Path(caminho_str)
    if not caminho.exists(): return {}
    try:
        with open(caminho, "r", encoding="utf-8") as f: return json.load(f)
    except Exception: return {}

@st.cache_data(ttl=30, show_spinner=False)
def carregar_candles_mt5(symbol: str = "WIN$", timeframe_min: int = 5, qtd: int = 200):
    try:
        from cache_candles import obter_candles
        candles, contrato = obter_candles(symbol, timeframe_min, qtd)
        return candles, contrato
    except Exception as e:
        return [], str(e)

# ==============================================================================
# CSS GLOBAL
# ==============================================================================
st.set_page_config(page_title="Quant Terminal - SMC Regras", layout="wide")
st.markdown("""
<style>
  .main h1, .main h2, .main h3 { font-weight: 700 !important; }
  .main h2 { font-size: 1.8rem !important; }
  .main h3 { font-size: 1.35rem !important; margin-top: 0.5rem; }
  .main h4 { font-size: 1.1rem !important; }
  .main .stCaption, .main [data-testid="stCaptionContainer"] { font-size: 0.95rem !important; color: #a0a9b8 !important; }
  .metric-box { background-color:#161b24; padding:15px; border-radius:8px; text-align:center; height: 100%; border: 1px solid #30363d; }
  .metric-title { font-size: 0.9rem; color: #8b949e; margin-bottom: 5px; }
  .metric-value { font-size: 1.5rem; font-weight: bold; }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# SIDEBAR
# ==============================================================================
with st.sidebar:
    st.markdown("### ⚙️ Controles SMC")
    st.caption("🔄 **Refresh automático:**")
    st.markdown("- **Painel Master / Cenários / Parâmetros:** 60 s\n- **Gráfico M1:** 1 min\n- **Gráficos M5/M15:** 5 min\n- **Estruturas / Preço WIN:** 10 s")
    st.markdown("---")
    st.markdown("### 🧭 Fluxo de Análise")
    st.markdown(
        "1. **Painel Master** — Vieses e Veredito\n"
        "2. **Cenários** — O que o motor diz\n"
        "3. **Parâmetros** — Entrada e Stop\n"
        "4. **Gráficos** — Confirmação visual\n"
        "5. **Estruturas** — Detalhe de OB/FVG/Liq"
    )

# ==============================================================================
# 1, 2 e 3. CABEÇALHO, PAINEL MASTER, CENÁRIOS E PARÂMETROS (FRAGMENT 60s)
# ==============================================================================
def _render_bias_card(col, tf_nome, dados):
    bias = dados.get("bias_direcional", "LATERAL")
    conf = dados.get("confianca_visual", 0)
    cor = "#00ff88" if bias == "ALTA" else ("#ff6b6b" if bias == "BAIXA" else "#ffa500")
    
    with col:
        st.markdown(
            f"<div class='metric-box' style='border-left: 5px solid {cor};'>"
            f"<div class='metric-title'>{tf_nome} (Bias)</div>"
            f"<div class='metric-value' style='color:{cor};'>{bias}</div>"
            f"<div style='font-size:0.8rem; color:#c9d1d9; margin-top:5px;'>Conf: {conf}%</div>"
            f"</div>", 
            unsafe_allow_html=True
        )

@st.fragment(run_every=REFRESH_SEG_TOPO)
def secao_topo_cenarios_e_parametros():
    dados_m1 = carregar_json_defensivo(str(ARQUIVOS_TF[1]))
    dados_m5 = carregar_json_defensivo(str(ARQUIVOS_TF[5]))
    dados_m15 = carregar_json_defensivo(str(ARQUIVOS_TF[15]))
    dados_mtf = carregar_json_defensivo(str(ARQUIVO_MTF))

    st.markdown("<h2 style='color:#00d4ff;'>🧠 Smart Money Concepts (SMC) & ICT</h2>", unsafe_allow_html=True)
    _ts_dados = dados_m5.get('timestamp', 'N/A')
    st.caption(f"Análise algorítmica pura · Snapshot MT5: **{_ts_dados}** · Bloco atualizado às **{datetime.now().strftime('%H:%M:%S')}** (60s)")

    st.markdown("### 🎯 Painel Master de Confluência")
    col_m15, col_m5, col_m1, col_veredito = st.columns([1, 1, 1, 2])

    _render_bias_card(col_m15, "M15 (Macro)", dados_m15)
    _render_bias_card(col_m5, "M5 (Médio)", dados_m5)
    _render_bias_card(col_m1, "M1 (Micro)", dados_m1)

    with col_veredito:
        conf_meta = dados_mtf.get("confluencia", {})
        veredito = conf_meta.get("veredito_mtf", "AGUARDANDO")
        direcao = conf_meta.get("direcao_dominante", "—")
        racional = conf_meta.get("racional", "Sem confluência mapeada.")
        
        cor_v = "#00ff88" if "ALINHADO" in veredito else ("#ff6b6b" if "DIVERGENTE" in veredito or "CONFLITO" in veredito else "#ffa500")
        
        st.markdown(
            f"<div class='metric-box' style='border-left: 5px solid {cor_v}; text-align:left; padding: 15px;'>"
            f"<div style='font-size: 0.9rem; color:#8b949e;'>Veredito MTF:</div>"
            f"<div style='font-size: 1.3rem; font-weight: bold; color:{cor_v}; margin-bottom: 5px;'>{veredito} <span style='font-size:1rem; color:#c9d1d9;'>({direcao})</span></div>"
            f"<div style='font-size: 0.85rem; color:#c9d1d9; line-height: 1.2;'>{racional}</div>"
            f"</div>", 
            unsafe_allow_html=True
        )

    st.markdown("---")

    # 2. CENÁRIOS OPERACIONAIS
    st.markdown("### 🗺️ Cenários Operacionais Mapeados")
    cenarios = dados_m5.get("zonas_de_interesse_e_cenarios", [])
    
    if cenarios:
        for cen in cenarios:
            if isinstance(cen, dict):
                titulo = cen.get("cenario") or cen.get("titulo") or "Cenário Mapeado"
                desc = cen.get("descricao") or cen.get("detalhes") or ""
                texto_cenario = f"**{titulo}:** {desc}" if desc else str(titulo)
            else:
                texto_cenario = str(cen)

            if "DIVERGÊNCIA" in texto_cenario or "armadilha" in texto_cenario.lower():
                st.error(f"🚨 {texto_cenario}")
            elif "Vendedor" in texto_cenario or "BAIXA" in texto_cenario:
                st.warning(f"🔻 {texto_cenario}")
            elif "Comprador" in texto_cenario or "ALTA" in texto_cenario:
                st.success(f"🟢 {texto_cenario}")
            else:
                st.info(f"ℹ️ {texto_cenario}")
    else:
        st.caption("Aguardando consolidação do range.")

    st.markdown("---")

    # 3. PARÂMETROS DE EXECUÇÃO
    st.markdown("### 🎯 Parâmetros de Execução do Motor")
    
    tf_ref = st.radio("Referência para Setup:", ["M1", "M5", "M15"], horizontal=True, index=1, key="tf_ref_parametros")
    dados_ref = dados_m1 if tf_ref == "M1" else (dados_m5 if tf_ref == "M5" else dados_m15)

    col_trade, col_status_filtro = st.columns([2.5, 1])

    with col_trade:
        entrada = dados_ref.get("entrada_sugerida")
        stop = dados_ref.get("stop_sugerido")
        alvos = dados_ref.get("alvos", [])

        if entrada and stop:
            t_col1, t_col2, t_col3 = st.columns(3)
            t_col1.markdown(
                f"<div class='metric-box'><div class='metric-title'>🟢 ORDEM (STOP)</div>"
                f"<div class='metric-value' style='color:#00d4ff;'>{entrada:,.0f}</div></div>", unsafe_allow_html=True
            )
            t_col2.markdown(
                f"<div class='metric-box'><div class='metric-title'>🛑 STOP LOSS</div>"
                f"<div class='metric-value' style='color:#ff6b6b;'>{stop:,.0f}</div></div>", unsafe_allow_html=True
            )
            alvos_txt = " / ".join([f"{x:,.0f}" for x in alvos]) if alvos else "—"
            t_col3.markdown(
                f"<div class='metric-box'><div class='metric-title'>🏁 ALVOS (MITIGAÇÃO)</div>"
                f"<div class='metric-value' style='color:#00ff88; font-size:1.1rem;'>{alvos_txt}</div></div>", unsafe_allow_html=True
            )
        else:
            st.info(f"⚖️ **Modo de Observação ({tf_ref}):** O preço não mitigou nenhum Order Block relevante com confirmação.")

    with col_status_filtro:
        meta = dados_ref.get("metadados", {})
        vol_filtro = meta.get("filtro_volume_real_aplicado", False)
        st.markdown("**Status das Validações:**")
        st.markdown(f"• Filtro de Volume: {'✅ **ATIVO**' if vol_filtro else '❌ Inativo'}")
        st.markdown(f"• Candles (Lookback): `{meta.get('n_candles', 0)}` bars")
        st.markdown(f"• Motor: `v{meta.get('versao_motor', 'N/A')}`")

secao_topo_cenarios_e_parametros()
st.markdown("---")

# ==============================================================================
# 4. GRÁFICOS (TABS + FRAGMENTS)
# ==============================================================================
st.markdown('## 📊 Visão Gráfica Multi-Timeframe')
st.caption('Arraste o gráfico ou os números da direita para mover verticalmente; use o scroll do mouse para zoom e duplo clique para resetar.')

def render_grafico_candles(dados, qtd_visivel, timeframe_min, tf_label, altura_px=680, focar_candles=True, limitar_niveis=True):
    vies = dados.get('bias_direcional', 'LATERAL')
    preco_atual = dados.get('preco_atual', 0.0)
    _qtd_fetch = max(200, qtd_visivel + 20)
    candles, simbolo_ok = carregar_candles_mt5('WIN$', timeframe_min, _qtd_fetch)
    if not candles:
        st.warning(f'⚠️ Sem candles do MT5 ({simbolo_ok}).')
        return go.Figure()
    for c in candles: c['_dt'] = _parse_dt(c.get('time'))
    if qtd_visivel < len(candles): candles = candles[-qtd_visivel:]
    x_min, x_max = candles[0]['_dt'], candles[-1]['_dt']
    fig = go.Figure()

    obs = dados.get('order_blocks', [])
    if limitar_niveis: obs = sorted(obs, key=lambda x: x.get('time', ''), reverse=True)[:4]
    for ob in obs:
        low, high = ob.get('low'), ob.get('high')
        if low is None or high is None: continue
        tipo = ob.get('tipo')
        cor_fill = 'rgba(0, 255, 136, 0.10)' if tipo == 'COMPRA' else 'rgba(255, 107, 107, 0.10)'
        cor_borda = '#00ff88' if tipo == 'COMPRA' else '#ff6b6b'
        dt_ob = _parse_dt(ob.get('time'))
        x0_ob = dt_ob if dt_ob > x_min else x_min
        fig.add_shape(type='rect', x0=x0_ob, x1=x_max, y0=low, y1=high, fillcolor=cor_fill, line=dict(color=cor_borda, width=1, dash='dot'), layer='below')
        fig.add_annotation(x=x0_ob, y=high, text=f'OB {tipo}', showarrow=False, font=dict(color=cor_borda, size=10), xanchor='left', yanchor='bottom')

    fvgs_abertos = [f for f in dados.get('fair_value_gaps', []) if not f.get('preenchido')]
    if limitar_niveis: fvgs_abertos = sorted(fvgs_abertos, key=lambda x: x.get('time', ''), reverse=True)[:4]
    for fvg in fvgs_abertos:
        sup, inf = fvg.get('superior'), fvg.get('inferior')
        if sup is None or inf is None: continue
        tipo = fvg.get('tipo')
        cor = 'rgba(0, 212, 255, 0.10)' if tipo == 'COMPRA' else 'rgba(255, 165, 0, 0.10)'
        cor_borda = '#00d4ff' if tipo == 'COMPRA' else '#ffa500'
        dt_fvg = _parse_dt(fvg.get('time'))
        x0_fvg = dt_fvg if dt_fvg > x_min else x_min
        fig.add_shape(type='rect', x0=x0_fvg, x1=x_max, y0=inf, y1=sup, fillcolor=cor, line=dict(color=cor_borda, width=1, dash='dashdot'), layer='below')
        fig.add_annotation(x=x0_fvg, y=sup, text='FVG', showarrow=False, font=dict(color=cor_borda, size=9), xanchor='left', yanchor='bottom')

    x_vals = [c['_dt'] for c in candles]
    fig.add_trace(go.Candlestick(
        x=x_vals, open=[c['open'] for c in candles], high=[c['high'] for c in candles],
        low=[c['low'] for c in candles], close=[c['close'] for c in candles], name=f'WIN {tf_label}',
        increasing=dict(line=dict(color='#00ff88', width=1), fillcolor='#00ff88'),
        decreasing=dict(line=dict(color='#ff6b6b', width=1), fillcolor='#ff6b6b'),
    ))
    ni = dados.get('niveis_institucionais', {})
    if ni.get('poc_ontem'): fig.add_hline(y=ni['poc_ontem'], line=dict(color='#a855f7', width=1.5, dash='dot'), annotation_text='POC')
    if ni.get('vwap_ontem'): fig.add_hline(y=ni['vwap_ontem'], line=dict(color='#9ca3af', width=1.5, dash='dot'), annotation_text='VWAP')
    liq = dados.get('liquidez', {})
    for p in liq.get('bsl', [])[:2]: fig.add_hline(y=p, line=dict(color='#00bfff', width=1, dash='dot'), opacity=0.7, annotation_text='BSL', annotation_position='top left')
    for p in liq.get('ssl', [])[:2]: fig.add_hline(y=p, line=dict(color='#ff6b6b', width=1, dash='dot'), opacity=0.7, annotation_text='SSL', annotation_position='bottom left')
    if preco_atual > 0: fig.add_hline(y=preco_atual, line=dict(color='white', width=1), annotation_text='Atual')

    yaxis_cfg = dict(title='Pontos (WIN)', showgrid=True, gridcolor='#1f2937', side='right', fixedrange=False)
    if focar_candles and candles:
        y_min_c = min(float(c['low']) for c in candles)
        y_max_c = max(float(c['high']) for c in candles)
        pad = max(100.0, (y_max_c - y_min_c) * 0.15)
        yaxis_cfg['range'] = [y_min_c - pad, y_max_c + pad]
        yaxis_cfg['autorange'] = False
    else:
        yaxis_cfg['autorange'] = True

    cor_vies = '#00ff88' if vies == 'ALTA' else ('#ff6b6b' if vies == 'BAIXA' else '#ccc')
    fig.update_layout(
        title=dict(text=f"<b>WIN {tf_label}</b> · Viés: <span style='color:{cor_vies}'>{vies}</span>", font=dict(size=14)),
        height=altura_px, template='plotly_dark', paper_bgcolor='#0e1117', plot_bgcolor='#0e1117',
        dragmode='pan',
        xaxis=dict(showgrid=True, gridcolor='#1f2937', rangeslider=dict(visible=False), type='date', fixedrange=False),
        yaxis=yaxis_cfg,
        margin=dict(l=20, r=80, t=40, b=20), hovermode='x unified', showlegend=False
    )
    fig.update_xaxes(rangeslider_visible=False, rangebreaks=RANGEBREAKS_B3)
    return fig

def _render_aba_tf(tf_min: int, tf_nome: str):
    c1, c2, c3 = st.columns([1.2, 1.2, 1.6])
    with c1: q = st.selectbox(f'Candles {tf_nome}:', OPCOES_CANDLES[tf_min], index=1, key=f'q_{tf_nome.lower()}')
    with c2: alt = st.selectbox(f'Altura {tf_nome} (px):', [550, 680, 820, 980], index=1, key=f'alt_{tf_nome.lower()}')
    with c3:
        st.markdown('<div style="height:28px"></div>', unsafe_allow_html=True)
        focar = st.checkbox('🎯 Focar amplitude dos candles', value=True, key=f'foc_{tf_nome.lower()}')
    fig = render_grafico_candles(carregar_json_defensivo(str(ARQUIVOS_TF[tf_min])), q, tf_min, tf_nome, altura_px=alt, focar_candles=focar)
    st.plotly_chart(fig, use_container_width=True, config={'displayModeBar': 'hover', 'scrollZoom': True})

@st.fragment(run_every=REFRESH_SEG_POR_TF[1])
def _grafico_m1(): _render_aba_tf(1, 'M1')

@st.fragment(run_every=REFRESH_SEG_POR_TF[5])
def _grafico_m5(): _render_aba_tf(5, 'M5')

@st.fragment(run_every=REFRESH_SEG_POR_TF[15])
def _grafico_m15(): _render_aba_tf(15, 'M15')

aba_m1, aba_m5, aba_m15 = st.tabs(['🕯️ Gráfico M1 (Micro)', '📊 Gráfico M5 (Médio)', '📈 Gráfico M15 (Macro)'])
with aba_m1: _grafico_m1()
with aba_m5: _grafico_m5()
with aba_m15: _grafico_m15()
st.markdown('---')

# ==============================================================================
# 5. ESTRUTURAS DETALHADAS (FRAGMENT)
# ==============================================================================
def _obter_preco_win_tempo_real(fallback_smc: float) -> tuple[float, str]:
    arq_val = Path(__file__).resolve().parent.parent / 'Coletas' / 'Dados_Validados.json'
    dados_val = carregar_json_defensivo(str(arq_val))
    for item in dados_val.get('ativos_validados', []):
        if isinstance(item, dict) and item.get('ativo_id') == 'WIN_FUT':
            val = item.get('close')
            if val is not None and float(val) > 0:
                return float(val), 'Tempo Real (Dados_Validados)'
    return fallback_smc, 'Snapshot M5'

@st.fragment(run_every=10)
def _bloco_estruturas():
    c_tit, c_tf = st.columns([2.5, 1.5])
    with c_tf:
        tf_est = st.radio('Base Timeframe:', [1, 5, 15], index=1, format_func=lambda x: f'M{x}', horizontal=True, key='tf_detalhe_estruturas')
    with c_tit:
        st.markdown(f'### 🏢 Detalhamento de Estruturas (Base M{tf_est})')
    dados_smc = carregar_json_defensivo(str(ARQUIVOS_TF[tf_est]))
    preco_smc = float(dados_smc.get('preco_atual') or 0.0)
    preco_atual, fonte_preco = _obter_preco_win_tempo_real(preco_smc)

    def _badge_distancia(low: float, high: float):
        if preco_atual <= 0:
            return False, ''
        if low <= preco_atual <= high:
            return True, "<span style='background:#00d4ff; color:#0e1117; font-weight:800; padding:1px 6px; border-radius:4px; font-size:0.78em;'>🎯 PREÇO AQUI</span>"
        if preco_atual < low:
            dist = low - preco_atual
            return False, f"<span style='color:#8b949e; font-size:0.82em;'>(↑ +{dist:,.0f} pts)</span>"
        dist = preco_atual - high
        return False, f"<span style='color:#8b949e; font-size:0.82em;'>(↓ -{dist:,.0f} pts)</span>"

    def _linha_marcador_preco():
        st.markdown(
            f"<div style='display:flex; align-items:center; gap:8px; margin:8px 0 10px 0;'>"
            f"<div style='flex:1; height:2px; background:linear-gradient(90deg, transparent, #00d4ff);'></div>"
            f"<span style='background:#00d4ff; color:#0e1117; font-weight:900; font-size:0.78rem; padding:2px 10px; border-radius:12px; white-space:nowrap;'>"
            f"➔ 🎯 PREÇO: {preco_atual:,.0f} pts</span>"
            f"<div style='flex:1; height:2px; background:linear-gradient(90deg, #00d4ff, transparent);'></div>"
            f"</div>",
            unsafe_allow_html=True,
        )

    if preco_atual > 0:
        st.markdown(
            f"<div style='background:#161b24; border:1px solid #00d4ff; border-radius:8px; padding:8px 14px; margin-bottom:12px; display:inline-block;'>"
            f"📍 <b>Preço Atual WIN ({fonte_preco}):</b> <span style='color:#00d4ff; font-size:1.1rem; font-weight:800;'>{preco_atual:,.0f} pts</span>"
            f"</div>",
            unsafe_allow_html=True,
        )

    col_ob, col_fvg, col_liq = st.columns(3)

    with col_ob:
        st.markdown('#### 🟢 Order Blocks')
        obs = sorted(dados_smc.get('order_blocks', []), key=lambda x: float(x['high']), reverse=True)
        if obs:
            marcador_exibido = (preco_atual <= 0)
            for ob in obs:
                low_v, high_v = float(ob['low']), float(ob['high'])
                dentro, tag_dist = _badge_distancia(low_v, high_v)
                if not marcador_exibido and (dentro or preco_atual > high_v):
                    if not dentro:
                        _linha_marcador_preco()
                    marcador_exibido = True
                cor = '#00d4ff' if dentro else ('#00ff88' if ob['tipo'] == 'COMPRA' else '#ff6b6b')
                bg = '#1b2636' if dentro else '#161b24'
                validado = ob.get('validado_por', '')
                badge = f" <span style='color:#00d4ff; font-size:0.8em;'>[{validado}]</span>" if validado else ''
                st.markdown(f"""
                <div style='background-color:{bg}; padding:10px; border-radius:6px; margin-bottom:8px; border-left:4px solid {cor};'>
                    <b>OB de {ob['tipo']}</b>{badge} {tag_dist}<br>
                    • Ref: <b>{ob['preco']:,.0f}</b><br>
                    • Range: {low_v:,.0f} - {high_v:,.0f}
                </div>
                """, unsafe_allow_html=True)
            if not marcador_exibido:
                _linha_marcador_preco()
        else:
            st.caption('Nenhum Order Block ativo.')

    with col_fvg:
        st.markdown('#### 🕳️ Fair Value Gaps')
        fvgs = sorted(dados_smc.get('fair_value_gaps', []), key=lambda x: float(x['superior']), reverse=True)
        if fvgs:
            marcador_exibido = (preco_atual <= 0)
            for fvg in fvgs:
                low_v, high_v = float(fvg['inferior']), float(fvg['superior'])
                dentro, tag_dist = _badge_distancia(low_v, high_v)
                if not marcador_exibido and (dentro or preco_atual > high_v):
                    if not dentro:
                        _linha_marcador_preco()
                    marcador_exibido = True
                cor = '#00d4ff' if dentro else ('#00ff88' if fvg['tipo'] == 'COMPRA' else '#ff6b6b')
                bg = '#1b2636' if dentro else '#161b24'
                st_txt = '⚠️ Preenchido' if fvg.get('preenchido') else '🟢 Aberto'
                st.markdown(f"""
                <div style='background-color:{bg}; padding:10px; border-radius:6px; margin-bottom:8px; border-left:4px solid {cor};'>
                    <b>FVG {fvg['tipo']}</b> {tag_dist}<br>
                    • Faixa: {low_v:,.0f} ➔ {high_v:,.0f}<br>
                    • Status: {st_txt}
                </div>
                """, unsafe_allow_html=True)
            if not marcador_exibido:
                _linha_marcador_preco()
        else:
            st.caption('Nenhum FVG em aberto.')

    with col_liq:
        st.markdown('#### 🎯 Liquidez Institucional')
        liq = dados_smc.get('liquidez', {})
        niveis_liq = []

        for p in liq.get('bsl', []):
            if p is not None and float(p) > 0:
                niveis_liq.append((float(p), 'BSL', '🌐', 'Equal Highs'))

        for p in liq.get('ssl', []):
            if p is not None and float(p) > 0:
                niveis_liq.append((float(p), 'SSL', '🩸', 'Equal Lows'))

        # Ordena do maior nível de preço para o menor
        niveis_liq.sort(key=lambda item: item[0], reverse=True)

        if niveis_liq:
            marcador_exibido = (preco_atual <= 0)
            for preco_nivel, rotulo, icone, desc in niveis_liq:
                if not marcador_exibido and preco_atual >= preco_nivel:
                    _linha_marcador_preco()
                    marcador_exibido = True

                diff = preco_nivel - preco_atual
                sinal = '+' if diff > 0 else ''
                diff_txt = f' *({sinal}{diff:,.0f} pts)*' if preco_atual > 0 else ''
                st.markdown(f'{icone} **`{rotulo}`** `{preco_nivel:,.0f}` — *{desc}*{diff_txt}')

            # Se o preço atual estiver abaixo de todos os níveis listados
            if not marcador_exibido:
                _linha_marcador_preco()
        else:
            st.caption('Sem liquidez mapeada.')
    
_bloco_estruturas()
