import argparse
import glob
import json
import os
import time
from datetime import datetime

from config import (
    ATIVOS_FINNHUB,
    ATIVOS_MT5_B3,
    FILE_ESTIMATIVA_ABERTURA,
    FILE_MT5_ESTRANGEIRO,
    FILE_ROM0,
    FILE_UNIFICADO,
    FILE_VALIDADOS,
    IDS_MT5_ESTRANGEIRO,
    LOGS_DIR,
    MT5_ESTRANGEIRO_STALE_SEG,
    esta_na_janela_ajuste,
    esta_no_pregao,
)

REF_B3 = ["WDO_AJUSTE", "WDO_FECHAMENTO_B3", "WIN_AJUSTE", "WIN_FECHAMENTO_B3", "USD_PTAX"]
ADRS_NY = [item["id_interno"] for item in ATIVOS_FINNHUB]
ACOES_B3 = [item["id_interno"] for item in ATIVOS_MT5_B3]
FUTUROS_B3 = ["WIN_FUT", "WDO_FUT", "DI1_2027", "DI1_2029", "DI1_2031"]


def carregar_json(caminho) -> dict:
    if not os.path.exists(caminho):
        return {}
    with open(caminho, "r", encoding="utf-8") as f:
        return json.load(f)


def _normalizar_para_mapa(bruto) -> dict:
    if isinstance(bruto, dict):
        return bruto
    if isinstance(bruto, list):
        mapa = {}
        for item in bruto:
            if isinstance(item, dict):
                chave = (
                    item.get("ativo")
                    or item.get("id_interno")
                    or item.get("id")
                    or item.get("nome")
                    or item.get("simbolo")
                    or item.get("ticker")
                )
                if chave:
                    mapa[chave] = item
        return mapa
    return {}



def obter_mapa_unificado() -> dict:
    data = carregar_json(FILE_UNIFICADO)
    if not isinstance(data, dict):
        return {}
    if "ativos" in data:
        return _normalizar_para_mapa(data["ativos"])
    return {k: v for k, v in data.items() if isinstance(v, dict) and not k.startswith("metadata")}


def obter_mapa_validados() -> tuple[dict, list]:
    data = carregar_json(FILE_VALIDADOS)
    if not isinstance(data, dict):
        return {}, []
    ativos = _normalizar_para_mapa(data.get("ativos_validados"))
    rejeicoes = data.get("relatorio_rejeicoes") or []
    return ativos, rejeicoes


def _ler_var_pre(info: dict):
    if info.get("change_percent") is not None:
        return info.get("change_percent")
    return info.get("variacao_pct")


def _ler_var_diaria(info: dict):
    if info.get("change_daily") is not None:
        return info.get("change_daily")
    return info.get("variacao_diaria")


def executar_etapa_1():
    print("\n" + "=" * 75)
    print(f"ETAPA 1: AUDITORIA TÉCNICA PRÉ-ABERTURA ({datetime.now().strftime('%H:%M:%S')})")
    print("=" * 75)

    if not os.path.exists(FILE_MT5_ESTRANGEIRO):
        print("❌ [DAEMON] Dados_MT5_Estrangeiro.json NÃO encontrado!")
    else:
        idade_seg = time.time() - os.path.getmtime(FILE_MT5_ESTRANGEIRO)
        status_daemon = (
            "✅ FRESCO"
            if idade_seg <= MT5_ESTRANGEIRO_STALE_SEG
            else f"⚠️ DESATUALIZADO (> {MT5_ESTRANGEIRO_STALE_SEG}s - Fallback TV ativo)"
        )
        print(f"📡 [DAEMON] Idade do arquivo estrangeiro: {idade_seg:.1f}s -> {status_daemon}")

    unif = obter_mapa_unificado()
    val, rejeicoes = obter_mapa_validados()
    print(f"📊 [CONTAGEM] Unificado: {len(unif)} ativos | Validado: {len(val)} ativos")

    if rejeicoes:
        print(f"❌ [REJEIÇÕES NO VALIDADOR]: {len(rejeicoes)}")
        for r in rejeicoes:
            print(f"   -> {r}")
    else:
        print("✅ [VALIDADOR] Nenhuma rejeição registrada.")

    erros = []
    for ativo, info in unif.items():
        fonte = str(info.get("fonte") or info.get("fonte_coleta") or "")
        if "TRADINGVIEW" in fonte and ativo in IDS_MT5_ESTRANGEIRO:
            erros.append(f"[{ativo}] Caiu no FALLBACK TRADINGVIEW! Verifique o daemon MT5.")

        if "MT5_ICMARKETS" in fonte:
            v_pre = _ler_var_pre(info)
            v_dia = _ler_var_diaria(info)
            if v_pre is None or v_dia is None:
                erros.append(f"[{ativo}] Variações nulas (pre={v_pre}, daily={v_dia}).")

    est = carregar_json(FILE_MT5_ESTRANGEIRO).get("ativos", {})
    print("\n⏱️  [LATÊNCIA DE TICK - MT5 ICMARKETS]")
    agora = datetime.now()
    for ativo, info in est.items():
        ts_tick_str = info.get("timestamp_tick_br", "").replace(" ", "T")
        try:
            dt_tick = datetime.fromisoformat(ts_tick_str)
            atraso = (agora - dt_tick).total_seconds()
            alerta = "⚠️ PARADO > 5min" if atraso > 300 else "✅ ATIVO"
            print(f"   {ativo:<12} | Último Tick: {ts_tick_str.split('T')[-1]} ({atraso:>5.0f}s atrás) -> {alerta}")
        except ValueError:
            print(f"   {ativo:<12} | ❌ Timestamp inválido: {ts_tick_str}")

    print("-" * 75)
    if erros:
        print(f"❌ {len(erros)} PROBLEMA(S) DETECTADO(S):")
        for e in erros:
            print("  -", e)
    else:
        print("✅ PIPELINE 100% ÍNTEGRO!")





def executar_etapa_2():
    print("\n" + "=" * 75)
    print(f"ETAPA 2: AUDITORIA DE LEILÃO E SINAL OPERACIONAL ({datetime.now().strftime('%H:%M:%S')})")
    print("=" * 75)

    ativos, _ = obter_mapa_validados()
    if not ativos:
        ativos = obter_mapa_unificado()
    if not ativos:
        print("❌ Dados_Validados.json e DadosAtivosUnificados.json vazios ou não encontrados.")
        return
    
    print(f"🕒 Janela de Ajuste Oficial TV ativa? {'SIM' if esta_na_janela_ajuste() else 'NÃO (Após 08:50)'}")

    print("\n📌 [1. REFERÊNCIAS B3 & PTAX]")
    for nome in REF_B3:
        info = ativos.get(nome) or {}
        preco = info.get("close") or info.get("preco")
        status = f"✅ {preco}" if preco and float(preco) > 0 else "❌ AUSENTE / ZERADO"
        print(f"   {nome:<20}: {status}")

    print("\n🌍 [2. DRIVERS GLOBAIS (FLUXO REAL MADRUGADA vs. DIÁRIO)]")
    print(f"   {'ATIVO':<14} | {'PREÇO':<10} | {'VAR SESSÃO (PRE)':<16} | {'VAR DIÁRIA':<12} | FONTE")
    print("   " + "-" * 72)
    for nome in IDS_MT5_ESTRANGEIRO:
        info = ativos.get(nome)
        if not info:
            print(f"   {nome:<14} | ❌ NÃO ENCONTRADO")
            continue
        preco = info.get("close") or info.get("preco") or 0.0
        v_pre = _ler_var_pre(info)
        v_dia = _ler_var_diaria(info)
        fonte = info.get("fonte", "?")
        s_pre = f"{v_pre:+.2f}%" if v_pre is not None else "N/A"
        s_dia = f"{v_dia:+.2f}%" if v_dia is not None else "N/A"
        print(f"   {nome:<14} | {preco:<10} | {s_pre:<16} | {s_dia:<12} | {fonte}")

    print("\n🇺🇸 [3. ADRs NY - FILTRO DE LIQUIDEZ PRÉ-MERCADO]")
    for nome in ADRS_NY:
        info = ativos.get(nome)
        if not info:
            continue
        v_pre = _ler_var_pre(info)
        v_dia = _ler_var_diaria(info)
        vol_pre = info.get("premarket_volume") or 0
        fonte = str(info.get("fonte", ""))
        alerta_vol = (
            "⚠️ BAIXA LIQUIDEZ (< 1k)"
            if (v_pre is not None and vol_pre < 1000 and "FINNHUB" not in fonte)
            else "✅ OK"
        )
        s_pre = f"{v_pre:+.2f}%" if v_pre is not None else "N/A"
        s_dia = f"{v_dia:+.2f}%" if v_dia is not None else "N/A"
        print(f"   {nome:<12} | Var Ext: {s_pre:<8} | Var Dia: {s_dia:<8} | Vol Pré: {vol_pre:<8.0f} -> {alerta_vol}")

    est_ab = carregar_json(FILE_ESTIMATIVA_ABERTURA)
    if est_ab:
        print(f"\n🎯 [4. ESTIMATIVA DE ABERTURA]: {est_ab.get('direcao', '?')} | Gap Previsto: {est_ab.get('gap_pontos', '?')} pts")


def executar_etapa_3():
    agora = datetime.now()
    print("\n" + "=" * 75)
    print(f"ETAPA 3: AUDITORIA DE TRANSIÇÃO DE PREGÃO ({agora.strftime('%H:%M:%S')})")
    print("=" * 75)

    rom0 = carregar_json(FILE_ROM0)
    if not rom0:
        print("❌ Coleta_rom-0.json não encontrado.")
        return

    meta = rom0.get("metadata_coleta") or {}
    fora_pregao = meta.get("fora_do_pregao")
    esperado_pregao = esta_no_pregao()
    print(f"🚦 Pregão B3 (config.esta_no_pregao): {esperado_pregao} | Flag no JSON 'fora_do_pregao': {fora_pregao}")

    if esperado_pregao and fora_pregao is True:
        print("   ⚠️ ALERTA: Horário de pregão ativo, mas 'fora_do_pregao' ainda está True!")

    unif = obter_mapa_unificado()

    print("\n🇧🇷 [1. INTEGRIDADE DE BOOK E VOLUME - B3]")
    for nome in FUTUROS_B3 + ACOES_B3:
        info = unif.get(nome)
        if not info:
            print(f"   ❌ {nome:<10} | Ausente no DadosAtivosUnificados.json")
            continue

        bid = info.get("bid")
        ask = info.get("ask")
        vol = info.get("volume") or 0
        close = info.get("close")

        problemas = []
        if bid and ask and ask < bid:
            problemas.append(f"Book invertido/leilão (Bid {bid} > Ask {ask})")
        if agora.hour >= 10 and nome in ACOES_B3 and vol <= 0:
            problemas.append("Volume zerado após 10:00 (Em leilão ou sem negócio)")

        status = "✅ PREGÃO ATIVO" if not problemas else f"⚠️ {', '.join(problemas)}"
        print(f"   {nome:<10} | Últ: {str(close):<9} | Bid/Ask: {bid}/{ask} | Vol: {vol:<10.0f} -> {status}")

    print("\n🇺🇸 [2. ATUALIZAÇÃO DE PREGÃO REGULAR - NYSE (PÓS-11:30)]")
    if agora.hour < 11 or (agora.hour == 11 and agora.minute < 30):
        print("   ℹ️ NYSE ainda fechada (abre às 11:30 BRT). Exibindo última foto pré-mercado:")
    for nome in ADRS_NY:
        info = unif.get(nome)
        if not info:
            continue
        v_dia = _ler_var_diaria(info)
        close = info.get("close")
        fonte = info.get("fonte", "?")
        print(f"   {nome:<10} | Close: {str(close):<8} | Var Diária: {v_dia}% | Fonte: {fonte}")



def executar_etapa_4():
    agora = datetime.now()
    print("\n" + "=" * 75)
    print(f"ETAPA 4: AUDITORIA DE MANUTENÇÃO SEMANAL ({agora.strftime('%Y-%m-%d %H:%M')})")
    print("=" * 75)

    print("\n📅 [1. SAÚDE DOS CONTRATOS FUTUROS (ROLAGEM & LIQUIDEZ)]")
    est = carregar_json(FILE_MT5_ESTRANGEIRO).get("ativos", {})
    for id_ativo, info in est.items():
        simbolo = info.get("simbolo_mt5", "")
        ts_str = info.get("timestamp_tick_br", "").replace(" ", "T")
        try:
            dias_sem_tick = (agora - datetime.fromisoformat(ts_str)).days
            alerta = "❌ POSSÍVEL CONTRATO VENCIDO!" if dias_sem_tick >= 3 else "✅ CONTRATO VIGENTE"
            print(f"   {id_ativo:<12} ({simbolo:<10}) | Último tick: {ts_str} ({dias_sem_tick}d) -> {alerta}")
        except ValueError:
            print(f"   {id_ativo:<12} ({simbolo:<10}) | ❌ Erro ao ler data: {ts_str}")

    unif = obter_mapa_unificado()
    for ativo, info in unif.items():
        if any(k in ativo for k in ("WIN", "WDO", "DI1", "IRON")):
            print(f"   {ativo:<18} | Fonte: {str(info.get('fonte')):<14} | Close: {info.get('close')} | Vol: {info.get('volume')}")

    print("\n🔍 [2. VARREDURA DE FALLBACKS E ERROS NOS LOGS]")
    arquivos_log = glob.glob(os.path.join(LOGS_DIR, "*.log"))
    if not arquivos_log:
        print(f"   ⚠️ Nenhum arquivo .log encontrado em {LOGS_DIR}.")
        return

    for arq in sorted(arquivos_log)[-5:]:
        fallbacks = 0
        erros_api = 0
        with open(arq, "r", encoding="utf-8", errors="ignore") as f:
            for linha in f:
                if "Acionando fallback" in linha or "FALLBACK" in linha.upper():
                    fallbacks += 1
                if "ERROR" in linha or "Falha" in linha or "Exception" in linha:
                    erros_api += 1
        print(f"   📄 {os.path.basename(arq):<30}: {fallbacks} fallback(s) | {erros_api} erro(s)")


def exibir_menu():
    acoes = {
        "1": executar_etapa_1,
        "2": executar_etapa_2,
        "3": executar_etapa_3,
        "4": executar_etapa_4,
    }
    while True:
        print("\n" + "═" * 65)
        print("  🛠️  AUDITORIA DO PIPELINE FINANCEIRO — MENU OPERACIONAL")
        print("═" * 65)
        print("  [1] Etapa 1: Pré-Abertura B3 (08:30 - 08:45) | Daemon, Latência")
        print("  [2] Etapa 2: Leilão & Abertura (08:50 - 09:05) | Ajustes, Drivers, ADRs")
        print("  [3] Etapa 3: Transição Pregão (10:05 e 11:35) | Book B3 & NYSE")
        print("  [4] Etapa 4: Manutenção Semanal (Sexta/Dom)   | Vencimentos & Logs")
        print("  [5] Executar TODAS as etapas em sequência")
        print("  [0] Sair")
        print("═" * 65)

        escolha = input("👉 Escolha uma opção [0-5]: ").strip()
        if escolha == "0":
            print("Encerrando auditoria.")
            break
        elif escolha in acoes:
            acoes[escolha]()
            input("\nPressione ENTER para voltar ao menu...")
        elif escolha == "5":
            for fn in acoes.values():
                fn()
            input("\nPressione ENTER para voltar ao menu...")
        else:
            print("⚠️ Opção inválida. Digite um número de 0 a 5.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Auditoria Unificada do Pipeline Financeiro")
    parser.add_argument(
        "--etapa",
        type=str,
        choices=["1", "2", "3", "4", "todas"],
        help="Executa diretamente uma etapa sem abrir o menu interativo",
    )
    args = parser.parse_args()

    mapa_cli = {
        "1": executar_etapa_1,
        "2": executar_etapa_2,
        "3": executar_etapa_3,
        "4": executar_etapa_4,
    }

    if args.etapa:
        if args.etapa == "todas":
            for fn in mapa_cli.values():
                fn()
        else:
            mapa_cli[args.etapa]()
    else:
        exibir_menu()
