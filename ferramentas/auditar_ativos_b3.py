import json
import os
import sys
from datetime import datetime
import MetaTrader5 as mt5

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR) if os.path.basename(SCRIPT_DIR).lower() == "ferramentas" else SCRIPT_DIR
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from config import ATIVOS_MT5_B3

ARQUIVO_VALIDADOS = os.path.join(BASE_DIR, "Coletas", "Dados_Validados.json")
MAX_IDADE_TICK_MINUTOS = 15

def auditar(silencioso: bool = False) -> dict:
    agora_local = datetime.now()
    em_pregao_vista = (agora_local.weekday() < 5) and (10 <= agora_local.hour < 17)
    ativos_b3 = [item["id_interno"] for item in ATIVOS_MT5_B3]

    if not silencioso:
        print("=" * 92)
        print(f"🩺 AUDITORIA DE LIQUIDEZ E FRESCOR B3 — {agora_local.strftime('%d/%m/%Y %H:%M:%S')} (Local)")
        print("=" * 92)

    mapa_json = {}
    if os.path.exists(ARQUIVO_VALIDADOS):
        with open(ARQUIVO_VALIDADOS, "r", encoding="utf-8") as f:
            conteudo = json.load(f)
            lista = conteudo.get("ativos_validados") or []
            for item in lista:
                if isinstance(item, dict) and item.get("ativo_id"):
                    mapa_json[item["ativo_id"]] = item
    elif not silencioso:
        print(f"⚠️  Arquivo não encontrado: {ARQUIVO_VALIDADOS}\n")

    if not mt5.initialize():
        erro = f"Falha ao conectar no MT5: {mt5.last_error()}"
        if not silencioso:
            print(f"❌ {erro}")
        return {"ok": False, "alertas": 1, "detalhes": [erro]}

    ticks_raw = {}
    max_server_ts = 0
    for ticker in ativos_b3:
        mt5.symbol_select(ticker, True)
        t = mt5.symbol_info_tick(ticker)
        ticks_raw[ticker] = t
        if t and t.time > max_server_ts:
            max_server_ts = t.time

    dt_servidor_ref = datetime.fromtimestamp(max_server_ts) if max_server_ts else agora_local

    if not silencioso:
        print(
            f"{'ATIVO':<8} | {'JSON':<10} | {'VAR %':<8} | {'BID / ASK':<17} | "
            f"{'TICK (SRV MT5)':<19} | {'DIAGNÓSTICO'}"
        )
        print("-" * 92)

    alertas = 0
    detalhes_alertas = []

    for ticker in ativos_b3:
        item = mapa_json.get(ticker)
        val_preco = item.get("close") if item else None
        val_var = item.get("change_percent") if item else None

        preco_json = f"{float(val_preco):.2f}" if val_preco is not None else "AUSENTE"
        var_json = f"{float(val_var):+.2f}%" if val_var is not None else "N/A"

        tick = ticks_raw.get(ticker)

        if not tick or tick.time == 0:
            msg = f"{ticker}: Sem tick no MT5"
            detalhes_alertas.append(msg)
            alertas += 1
            if not silencioso:
                print(f"{ticker:<8} | {preco_json:<10} | {var_json:<8} | {'SEM BOOK':<17} | {'NUNCA / OFFLINE':<19} | 🔴 CRÍTICO: Sem tick no MT5")
            continue

        dt_tick = datetime.fromtimestamp(tick.time)
        idade_min = max(0.0, (dt_servidor_ref - dt_tick).total_seconds() / 60.0)
        book_str = f"{tick.bid:.2f} / {tick.ask:.2f}"
        dt_str = dt_tick.strftime("%d/%m %H:%M:%S")

        if dt_tick.date() < dt_servidor_ref.date():
            status = f"🔴 CONGELADO (Data antiga: {dt_tick.strftime('%d/%m/%Y')})"
            detalhes_alertas.append(f"{ticker}: {status}")
            alertas += 1
        elif em_pregao_vista and idade_min > MAX_IDADE_TICK_MINUTOS:
            status = f"🟡 ATRASADO ({idade_min:.0f} min sem negócio)"
            detalhes_alertas.append(f"{ticker}: {status}")
            alertas += 1
        elif em_pregao_vista and (tick.bid <= 0 or tick.ask <= tick.bid):
            status = "🟡 LEILÃO / BOOK CRUZADO"
            detalhes_alertas.append(f"{ticker}: {status}")
            alertas += 1
        elif preco_json == "AUSENTE":
            status = "🔴 FORA DO Dados_Validados.json"
            detalhes_alertas.append(f"{ticker}: {status}")
            alertas += 1
        else:
            status = f"🟢 OK ({idade_min:.1f}m atrás)"

        if not silencioso:
            print(f"{ticker:<8} | {preco_json:<10} | {var_json:<8} | {book_str:<17} | {dt_str:<19} | {status}")

    mt5.shutdown()
    if not silencioso:
        print("-" * 92)
        if alertas == 0:
            print(f"✅ TUDO SAUDÁVEL: Todos os {len(ativos_b3)} ativos do config.py estão ativos no MT5 e no Dados_Validados.json.")
        else:
            print(f"⚠️  ATENÇÃO: {alertas} ativo(s) apresentaram anomalia ou congelamento!")
        print("=" * 92)

    return {
        "ok": alertas == 0,
        "alertas": alertas,
        "detalhes": detalhes_alertas,
        "timestamp": agora_local.isoformat(),
    }




if __name__ == "__main__":
    auditar()
