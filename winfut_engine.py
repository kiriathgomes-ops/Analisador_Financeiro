import json
import os
import time
from datetime import datetime, time as dt_time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DIR_COLETAS = os.path.join(BASE_DIR, "Coletas")
ARQUIVO_DADOS = os.path.join(DIR_COLETAS, "DadosAtivosUnificados.json")
ARQUIVO_CONFIG_MOTOR = os.path.join(DIR_COLETAS, "config_motor.json")
ARQUIVO_SMC_MTF = os.path.join(DIR_COLETAS, "AnaliseGraficaSMC_MTF.json")
ARQUIVO_SMC_M5 = os.path.join(DIR_COLETAS, "AnaliseGraficaSMC_Regras.json")
ARQUIVO_SMC_M1 = os.path.join(DIR_COLETAS, "AnaliseGraficaSMC_Regras_M1.json")
ARQUIVO_STATUS_LEILAO = os.path.join(DIR_COLETAS, "status_leilao_win.json")

def obter_caminhos_dia():
    data_str = datetime.now().strftime("%Y-%m-%d")

    dir_snapshots_dia = os.path.join(DIR_COLETAS, "Snapshots_Sinais", data_str)
    os.makedirs(dir_snapshots_dia, exist_ok=True)

    dir_spread = os.path.join(DIR_COLETAS, "spread_historico")
    os.makedirs(dir_spread, exist_ok=True)
    arq_hist_spread = os.path.join(dir_spread, f"{data_str}.csv")

    dir_logs = os.path.join(DIR_COLETAS, "Sinais_Log")
    os.makedirs(dir_logs, exist_ok=True)
    arq_log_dia = os.path.join(dir_logs, f"{data_str}.jsonl")

    return dir_snapshots_dia, arq_hist_spread, arq_log_dia

GATILHO_SPREAD_PTS = 250.0
ZONA_MORTA_PTS = 60.0
TEMPO_HISTERESE_SEG = 5.0

estado_motor = {
    "ultimo_mtime_dados": None,
    "sinal_ativo": None,
    "ts_sinal_ativo": None,
    "inicio_gatilho": None,
    "direcao_pendente": None,
    "ultimo_alerta_bloqueio": None
}

def carregar_dados():
    if not os.path.exists(ARQUIVO_DADOS):
        return None
    try:
        with open(ARQUIVO_DADOS, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None

def ler_modo_smc():
    if not os.path.exists(ARQUIVO_CONFIG_MOTOR):
        return "OBSERVADOR"
    try:
        with open(ARQUIVO_CONFIG_MOTOR, "r", encoding="utf-8") as f:
            return json.load(f).get("modo_smc", "OBSERVADOR")
    except Exception:
        return "OBSERVADOR"

def analisar_zonas_smc(win_atual: float):
    res = {"disponivel": False, "zona_ativa": "Nenhuma", "bloqueio_compra": None, "bloqueio_venda": None}
    try:
        m5 = json.load(open(ARQUIVO_SMC_M5, "r", encoding="utf-8")) if os.path.exists(ARQUIVO_SMC_M5) else {}
        m1 = json.load(open(ARQUIVO_SMC_M1, "r", encoding="utf-8")) if os.path.exists(ARQUIVO_SMC_M1) else {}
        mtf = json.load(open(ARQUIVO_SMC_MTF, "r", encoding="utf-8")) if os.path.exists(ARQUIVO_SMC_MTF) else {}
        if not m5:
            return res

        res["disponivel"] = True
        bias_m5 = m5.get("bias_direcional", "-")
        bias_m1 = m1.get("bias_direcional", "-")
        conf_mtf = mtf.get("confluencia", {})
        veredito = conf_mtf.get("veredito_mtf", "-")
        dir_dom = conf_mtf.get("direcao_dominante", "-")

        zonas_tocadas = []
        for ob in m5.get("order_blocks", []):
            low, high, tipo = ob.get("low"), ob.get("high"), ob.get("tipo")
            if low is not None and high is not None and (low - 30) <= win_atual <= (high + 30):
                zonas_tocadas.append(f"OB_{tipo} ({low:.0f}-{high:.0f})")
                if tipo == "VENDA":
                    res["bloqueio_compra"] = f"Preço em OB de Venda M5 ({low:.0f}-{high:.0f})"
                elif tipo == "COMPRA":
                    res["bloqueio_venda"] = f"Preço em OB de Compra M5 ({low:.0f}-{high:.0f})"

        for fvg in m5.get("fair_value_gaps", []):
            if fvg.get("preenchido"):
                continue
            inf, sup, tipo = fvg.get("inferior"), fvg.get("superior"), fvg.get("tipo")
            if inf is not None and sup is not None and (inf - 15) <= win_atual <= (sup + 15):
                zonas_tocadas.append(f"FVG_{tipo} ({inf:.0f}-{sup:.0f})")

        liq = m5.get("liquidez", {})
        for p in liq.get("bsl", []):
            if abs(win_atual - p) <= 40:
                zonas_tocadas.append(f"BSL ({p:.0f})")
        for p in liq.get("ssl", []):
            if abs(win_atual - p) <= 40:
                zonas_tocadas.append(f"SSL ({p:.0f})")

        if "ALINHADO" in veredito and dir_dom == "BAIXA" and bias_m1 == "BAIXA":
            res["bloqueio_compra"] = res["bloqueio_compra"] or f"SMC MTF Alinhado em BAIXA (M5={bias_m5}, M1={bias_m1})"
        if "ALINHADO" in veredito and dir_dom == "ALTA" and bias_m1 == "ALTA":
            res["bloqueio_venda"] = res["bloqueio_venda"] or f"SMC MTF Alinhado em ALTA (M5={bias_m5}, M1={bias_m1})"

        res["zona_ativa"] = ", ".join(zonas_tocadas) if zonas_tocadas else f"Livre (MTF: {veredito} {dir_dom} | M1: {bias_m1})"
        res["bias_m5"] = bias_m5
        res["bias_m1"] = bias_m1
        res["veredito_mtf"] = veredito
        res["direcao_dominante"] = dir_dom
        return res
    except Exception:
        return res
def obter_ativo(ativos_dict, chave):
    return ativos_dict.get(chave, {}) or {}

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
            taxa_anterior = taxa_atual / (1.0 + var_rel)
            return (taxa_atual - taxa_anterior) * 100.0

    return 0.0

def calcular_ibov_adr_brl(ativos, var_wdo, var_di_bps, agora_time):
    sp500 = (obter_ativo(ativos, "SP500_FUT").get("variacao_pct") or 0.0) / 100.0
    minerio = (obter_ativo(ativos, "IRON_ORE").get("variacao_pct") or 0.0) / 100.0
    petroleo = (obter_ativo(ativos, "CRUDE_OIL").get("variacao_pct") or 0.0) / 100.0

    var_vale_usd, ok_vale = obter_var_adr(obter_ativo(ativos, "VALE_ADR"), 5000, agora_time)
    if not ok_vale:
        var_vale_usd = minerio * 0.65

    var_pbr_usd, ok_pbr = obter_var_adr(obter_ativo(ativos, "PETR_ADR"), 5000, agora_time)
    if not ok_pbr:
        var_pbr_usd = petroleo * 0.60

    var_vale_brl = ((1.0 + var_vale_usd) * (1.0 + var_wdo)) - 1.0
    var_pbr_brl = ((1.0 + var_pbr_usd) * (1.0 + var_wdo)) - 1.0
    cesta_commodities = (0.55 * var_vale_brl) + (0.45 * var_pbr_brl)

    var_itub_usd, ok_itub = obter_var_adr(obter_ativo(ativos, "ITUB_ADR"), 5000, agora_time)
    var_bbd_usd, ok_bbd = obter_var_adr(obter_ativo(ativos, "BBD_ADR"), 5000, agora_time)

    var_itub_brl = ((1.0 + var_itub_usd) * (1.0 + var_wdo)) - 1.0 if ok_itub else (-0.00045 * var_di_bps)
    var_bbd_brl = ((1.0 + var_bbd_usd) * (1.0 + var_wdo)) - 1.0 if ok_bbd else (-0.00045 * var_di_bps)
    cesta_bancos = (0.60 * var_itub_brl) + (0.40 * var_bbd_brl)

    var_ewz_usd, ok_ewz = obter_var_adr(obter_ativo(ativos, "EWZ"), 15000, agora_time)
    if ok_ewz:
        cesta_domesticas = ((1.0 + var_ewz_usd) * (1.0 + var_wdo)) - 1.0
    else:
        cesta_domesticas = (0.50 * sp500) - (0.00055 * var_di_bps)

    return (0.30 * cesta_commodities) + (0.25 * cesta_bancos) + (0.45 * cesta_domesticas)

def blue_chips_fora_do_leilao(ativos):
    acoes_cesta = ["VALE3", "PETR4", "ITUB4", "BBDC4", "WEGE3", "BBAS3", "AXIA3", "B3SA3"]
    abertas = 0
    for tk in acoes_cesta:
        st = obter_ativo(ativos, tk)
        bid = float(st.get("bid") or 0.0)
        ask = float(st.get("ask") or 0.0)
        if bid > 0 and ask > 0 and ask > bid:
            abertas += 1
    return abertas >= 7

def calcular_ibov_b3_real(ativos):
    if not blue_chips_fora_do_leilao(ativos):
        return 0.0, False

    pesos_b3 = {
        "VALE3": 0.220, "PETR4": 0.200, "ITUB4": 0.160, "BBDC4": 0.090,
        "WEGE3": 0.090, "BBAS3": 0.080, "AXIA3": 0.080, "B3SA3": 0.080,
    }

    soma_ponderada = 0.0
    peso_valido = 0.0

    for ticker, peso in pesos_b3.items():
        item = obter_ativo(ativos, ticker)
        var_pct = item.get("variacao_pct")
        preco = item.get("preco")
        bid = float(item.get("bid") or 0.0)
        ask = float(item.get("ask") or 0.0)
        if preco is not None and preco > 0 and var_pct is not None and bid > 0 and ask > bid:
            soma_ponderada += (float(var_pct) / 100.0) * peso
            peso_valido += peso

    if peso_valido >= 0.70:
        return soma_ponderada / peso_valido, True

    return 0.0, False

def verificar_circuit_breakers(direcao, ativos, var_wdo_pct, var_di_bps, win_atual=0.0, spread=0.0):
    if abs(spread) > 1200.0:
        return "BLOQUEADO_SPREAD", f"Spread anômalo ({spread:+.0f} pts > 1200 pts)"

    es1 = obter_ativo(ativos, "SP500_FUT").get("variacao_pct") or 0.0
    nq1 = obter_ativo(ativos, "NASDAQ_FUT").get("variacao_pct") or 0.0
    vix = obter_ativo(ativos, "VIX").get("variacao_pct") or 0.0
    dxy = obter_ativo(ativos, "DXY").get("variacao_pct") or 0.0
    us10y_obj = obter_ativo(ativos, "US10Y") or obter_ativo(ativos, "TVC:US10Y")
    us10y = us10y_obj.get("variacao_pct") or 0.0

    if direcao == "COMPRA_WIN":
        if var_wdo_pct > 0.60 and var_di_bps >= 12.0 and dxy <= 0.0 and us10y <= 0.0:
            return "BLOQUEADO_ESTRESSE", f"Estresse Fiscal Local (WDO +{var_wdo_pct:.2f}%, DI +{var_di_bps:.1f}bps)"

        if es1 < -1.0 or nq1 < -1.2 or vix > 8.0:
            return "BLOQUEADO_MACRO", f"Risk-Off Global (SP500 {es1:+.2f}%, NQ {nq1:+.2f}%, VIX {vix:+.2f}%)"

    elif direcao == "VENDA_WIN":
        if es1 > 1.0 and nq1 > 1.2 and vix < -6.0:
            return "BLOQUEADO_MACRO", f"Forte Risk-On Global (SP500 {es1:+.2f}%, NQ {nq1:+.2f}%, VIX {vix:+.2f}%)"

    modo_smc = ler_modo_smc()
    smc_z = analisar_zonas_smc(win_atual)
    if smc_z.get("disponivel"):
        veredito_mtf = str(smc_z.get("veredito_mtf") or "").upper()
        dir_dom = str(smc_z.get("direcao_dominante") or "").upper()
        zona_ativa = str(smc_z.get("zona_ativa") or "")

        if direcao == "COMPRA_WIN" and "ALINHADO_FORTE" in veredito_mtf and dir_dom == "BAIXA":
            return "BLOQUEADO_SMC_MTF", "Compra bloqueada contra SMC MTF ALINHADO_FORTE BAIXA"
        if direcao == "VENDA_WIN" and "ALINHADO_FORTE" in veredito_mtf and dir_dom == "ALTA":
            return "BLOQUEADO_SMC_MTF", "Venda bloqueada contra SMC MTF ALINHADO_FORTE ALTA"

        # Trava dura de zona oposta isolada (FVG/OB oposto sem zona a favor no mesmo nível)
        tem_demanda = ("FVG_COMPRA" in zona_ativa) or ("OB_COMPRA" in zona_ativa)
        tem_oferta = ("FVG_VENDA" in zona_ativa) or ("OB_VENDA" in zona_ativa)
        if direcao == "VENDA_WIN" and tem_demanda and not tem_oferta:
            return "BLOQUEADO_ZONA_SMC", f"Venda bloqueada em zona de demanda isolada ({zona_ativa})"
        if direcao == "COMPRA_WIN" and tem_oferta and not tem_demanda:
            return "BLOQUEADO_ZONA_SMC", f"Compra bloqueada em zona de oferta isolada ({zona_ativa})"

        if modo_smc == "FILTRO":
            if direcao == "COMPRA_WIN" and smc_z.get("bloqueio_compra"):
                return "BLOQUEADO_SMC", smc_z["bloqueio_compra"]
            if direcao == "VENDA_WIN" and smc_z.get("bloqueio_venda"):
                return "BLOQUEADO_SMC", smc_z["bloqueio_venda"]


    sufixo_smc = f" | SMC [{modo_smc}]: {smc_z.get('zona_ativa')}" if smc_z.get("disponivel") else ""
    return "LIBERADO", f"Condições macro e locais alinhadas{sufixo_smc}"
def registrar_evento(tipo_evento, direcao, win_atual, win_justo, spread, motivo, dados_completos):
    agora_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ts_arquivo = datetime.now().strftime("%Y%m%d_%H%M%S")
    smc_info = analisar_zonas_smc(win_atual)

    registro = {
        "timestamp_evento": agora_str,
        "tipo": tipo_evento,
        "direcao": direcao,
        "win_atual": win_atual,
        "win_justo": round(win_justo, 2),
        "spread_pts": round(spread, 1),
        "motivo": motivo,
        "smc": smc_info
    }

    dir_snapshots_dia, _, arq_log_dia = obter_caminhos_dia()

    with open(arq_log_dia, "a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")

    nome_snap = f"snapshot_{ts_arquivo}_{tipo_evento}_{direcao}.json"
    caminho_snap = os.path.join(dir_snapshots_dia, nome_snap)
    with open(caminho_snap, "w", encoding="utf-8") as f:
        json.dump({
            "evento": registro,
            "dados_mercado": dados_completos
        }, f, indent=2, ensure_ascii=False)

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

def executar_ciclo():
    if not os.path.exists(ARQUIVO_DADOS):
        return

    mtime_atual = os.path.getmtime(ARQUIVO_DADOS)
    if mtime_atual == estado_motor["ultimo_mtime_dados"]:
        return

    dados = carregar_dados()
    if not dados:
        return
    estado_motor["ultimo_mtime_dados"] = mtime_atual

    agora = datetime.now()
    agora_time = agora.time()

    if not (dt_time(8, 55) <= agora_time <= dt_time(17, 55)):
        return

    ativos = dados.get("ativos", {})
    win_atual = obter_ativo(ativos, "WIN_FUT").get("preco")
    wdo_atual = obter_ativo(ativos, "WDO_FUT").get("preco")
    ajuste_win = obter_referencia_ajuste(ativos, "WIN_AJUSTE", "WIN_FECHAMENTO_B3", "WIN_FUT")
    ajuste_wdo = obter_referencia_ajuste(ativos, "WDO_AJUSTE", "WDO_FECHAMENTO_B3", "WDO_FUT")

    if not all([win_atual, wdo_atual, ajuste_win, ajuste_wdo]):
        return

    win_atual = float(win_atual)
    wdo_atual = float(wdo_atual)

    var_wdo = (wdo_atual / ajuste_wdo) - 1.0
    var_wdo_pct = var_wdo * 100.0
    var_di_bps = calcular_di_bps(ativos)

    if agora_time >= dt_time(10, 0):
        ibov_b3, b3_ok = calcular_ibov_b3_real(ativos)
        if b3_ok:
            ibov_final = ibov_b3
            modo_calc = "B3-REAL"
        else:
            ibov_final = calcular_ibov_adr_brl(ativos, var_wdo, var_di_bps, agora_time)
            modo_calc = "ADR-FALLBACK"
    else:
        ibov_final = calcular_ibov_adr_brl(ativos, var_wdo, var_di_bps, agora_time)
        modo_calc = "ADR-PRE"

    win_justo = ajuste_win * (1.0 + ibov_final)
    spread = win_atual - win_justo
    modo_smc = ler_modo_smc()

    hora_fmt = agora.strftime("%H:%M:%S")

    win_obj = obter_ativo(ativos, "WIN_FUT")
    bid_win, ask_win = win_obj.get("bid"), win_obj.get("ask")
    if bid_win and ask_win and (float(ask_win) - float(bid_win)) > 25.0:
        print(f"[{hora_fmt}] ⚠️ BOOK ABERTO ({float(ask_win) - float(bid_win):.0f} pts) — Aguardando liquidez...")
        return

    print(f"[{hora_fmt}] [{modo_calc}] [SMC:{modo_smc}] WIN: {win_atual:.0f} | Justo: {win_justo:.0f} | Spread: {spread:+.0f} pts | DI: {var_di_bps:+.1f} bps | WDO: {var_wdo_pct:+.2f}%")

    _, arq_hist_spread, _ = obter_caminhos_dia()
    novo_csv = not os.path.exists(arq_hist_spread)
    with open(arq_hist_spread, "a", encoding="utf-8") as f_csv:
        if novo_csv:
            f_csv.write("timestamp;modo;win_atual;win_justo;spread_pts;di_bps;wdo_pct\n")
        f_csv.write(f"{agora.strftime('%Y-%m-%d %H:%M:%S')};{modo_calc};{win_atual:.0f};{win_justo:.1f};{spread:+.1f};{var_di_bps:+.1f};{var_wdo_pct:+.2f}\n")

    if os.path.exists(ARQUIVO_STATUS_LEILAO):
        try:
            with open(ARQUIVO_STATUS_LEILAO, "r", encoding="utf-8") as f:
                st_leilao = json.load(f)
            if st_leilao.get("em_leilao") and agora_time < dt_time(9, 15):
                teorico = st_leilao.get("preco_teorico")
                print(f"[{hora_fmt}] ⏸️ EM LEILÃO (Sniper) | Teórico: {teorico} vs Justo: {win_justo:.0f} — Aguardando abertura...")
                return
        except Exception:
            pass

    GATILHO_SPREAD_PTS = 160.0 if agora_time >= dt_time(10, 0) else 250.0
    ZONA_MORTA_PTS = 40.0 if agora_time >= dt_time(10, 0) else 60.0

    if estado_motor["sinal_ativo"] and estado_motor["ts_sinal_ativo"]:
        if (time.time() - estado_motor["ts_sinal_ativo"]) >= 900:
            print(f"[{hora_fmt}] 🔄 REARME AUTOMÁTICO — 15 min decorridos desde {estado_motor['sinal_ativo']}")
            estado_motor["sinal_ativo"] = None
            estado_motor["ts_sinal_ativo"] = None
            estado_motor["inicio_gatilho"] = None
            estado_motor["direcao_pendente"] = None

    if abs(spread) <= ZONA_MORTA_PTS:
        estado_motor["sinal_ativo"] = None
        estado_motor["ts_sinal_ativo"] = None
        estado_motor["inicio_gatilho"] = None
        estado_motor["direcao_pendente"] = None
        estado_motor["ultimo_alerta_bloqueio"] = None
        return

    direcao_atual = None

    if spread <= -GATILHO_SPREAD_PTS:
        direcao_atual = "COMPRA_WIN"
    elif spread >= GATILHO_SPREAD_PTS:
        direcao_atual = "VENDA_WIN"

    if not direcao_atual:
        estado_motor["inicio_gatilho"] = None
        estado_motor["direcao_pendente"] = None
        return

    if estado_motor["sinal_ativo"] == direcao_atual:
        return

    agora_ts = time.time()
    if estado_motor["direcao_pendente"] != direcao_atual:
        estado_motor["direcao_pendente"] = direcao_atual
        estado_motor["inicio_gatilho"] = agora_ts
        print(f"[{hora_fmt}] ⏳ GATILHO ARMADO ({direcao_atual}) | Aguardando confirmação no próximo ciclo...")
        return

    if (agora_ts - estado_motor["inicio_gatilho"]) < TEMPO_HISTERESE_SEG:
        return

    status_cb, motivo_cb = verificar_circuit_breakers(direcao_atual, ativos, var_wdo_pct, var_di_bps, win_atual, spread=spread)

    if status_cb != "LIBERADO":
        chave_bloq = f"{status_cb}_{direcao_atual}"
        if estado_motor["ultimo_alerta_bloqueio"] != chave_bloq:
            estado_motor["ultimo_alerta_bloqueio"] = chave_bloq
            print(f"[{hora_fmt}] {status_cb} -> {direcao_atual} | Motivo: {motivo_cb} (Spread: {spread:+.0f} pts)")
            registrar_evento(status_cb, direcao_atual, win_atual, win_justo, spread, motivo_cb, dados)
        return

    estado_motor["sinal_ativo"] = direcao_atual
    estado_motor["ts_sinal_ativo"] = time.time()
    print(f"[{hora_fmt}] SINAL DISPARADO -> {direcao_atual} | WIN: {win_atual:.1f} vs Justo: {win_justo:.2f} (Spread: {spread:+.0f} pts) | {motivo_cb}")
    registrar_evento("DISPARADO", direcao_atual, win_atual, win_justo, spread, motivo_cb, dados)

if __name__ == "__main__":
    print("Motor WINFUT v2.5 (8 Ações Leilão + Spread <= 1200 + Trava MTF) Iniciado...")
    while True:
        try:
            executar_ciclo()
        except Exception as e:
            print(f"[ERRO] Ciclo interrompido: {e}")
        time.sleep(0.5)
