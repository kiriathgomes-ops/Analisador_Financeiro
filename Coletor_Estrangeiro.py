import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import MetaTrader5 as mt5

# 1. Caminho do executável do MT5 da IC Markets
caminho_mt5 = r"C:\Program Files\MetaTrader 5 - Global\terminal64.exe"

# Fusos horários (Europe/Athens acompanha exatamente o GMT+2 / GMT+3 da IC Markets)
FUSO_SERVIDOR = ZoneInfo("Europe/Athens")
FUSO_BRASILIA = ZoneInfo("America/Sao_Paulo")

def converter_tempo_mt5_para_br(timestamp_mt5: int) -> datetime:
    """
    Converte o timestamp epoch (deslocado pelo relógio do servidor MT5)
    para o horário oficial de Brasília, ajustando automaticamente o horário de verão.
    """
    # O MT5 entrega um timestamp onde os campos de data/hora refletem o relógio do servidor
    dt_ingenuo_servidor = datetime.fromtimestamp(timestamp_mt5, tz=timezone.utc).replace(tzinfo=None)
    
    # Anexa o fuso do servidor (aplica GMT+2 ou GMT+3 conforme a data exata do candle/tick)
    dt_servidor = dt_ingenuo_servidor.replace(tzinfo=FUSO_SERVIDOR)
    
    # Converte para Brasília (GMT-3)
    return dt_servidor.astimezone(FUSO_BRASILIA)

# 2. Inicialização do terminal
if not mt5.initialize(path=caminho_mt5):
    print("Erro ao conectar no MT5:", mt5.last_error())
    quit()

ativo = "US500"
mt5.symbol_select(ativo, True)

try:
    print(f"Coletando {ativo} alinhado ao horário da B3 (Ctrl+C para encerrar)...\n")
    while True:
        tick = mt5.symbol_info_tick(ativo)
        candles = mt5.copy_rates_from_pos(ativo, mt5.TIMEFRAME_M1, 0, 1)

        if tick and candles is not None:
            hora_tick_br = converter_tempo_mt5_para_br(tick.time)
            hora_candle_br = converter_tempo_mt5_para_br(int(candles[-1]['time']))

            print(
                f"[B3: {hora_tick_br.strftime('%Y-%m-%d %H:%M:%S')}] "
                f"{ativo} | Bid: {tick.bid:.2f} | Ask: {tick.ask:.2f} | "
                f"Candle M1 ({hora_candle_br.strftime('%H:%M')}): {candles[-1]['close']:.2f}"
            )

        time.sleep(1)

except KeyboardInterrupt:
    print("\nColeta encerrada.")
finally:
    mt5.shutdown()
