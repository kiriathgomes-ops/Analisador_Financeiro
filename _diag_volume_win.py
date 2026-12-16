"""
Diagnóstico de volume — WIN (B3 / MT5)
NÃO altera nenhum arquivo do projeto. Só lê e imprime.

Uso:
    python _diag_volume_win.py

Objetivo:
    Mostrar, para cada contrato WIN vigente, todos os campos de volume
    que o MT5 expõe, para descobrir qual deles é o volume "de verdade"
    (o que a regra de migração deveria usar).
"""

import MetaTrader5 as mt5
from datetime import datetime


def _eh_contrato_valido(nome: str) -> bool:
    if not nome.startswith("WIN"):
        return False
    if "$" in nome or "@" in nome:
        return False
    resto = nome[3:]
    if "C" in resto or "P" in resto:
        if any(ch.isdigit() for ch in resto) and (resto.endswith("C") or resto.endswith("P")):
            return False
    return True


def main():
    print("=" * 72)
    print("DIAGNÓSTICO DE VOLUME — WIN")
    print("=" * 72)

    if not mt5.initialize():
        print("❌ Falha ao inicializar MT5:", mt5.last_error())
        return

    terminal = mt5.terminal_info()
    if terminal is None or not getattr(terminal, "connected", False):
        print("❌ MT5 não está conectado à corretora.")
        mt5.shutdown()
        return

    print(f"✅ MT5 conectado | versão: {mt5.version()}")
    print(f"🕒 {datetime.now().isoformat(timespec='seconds')}")
    print()

    simbolos = mt5.symbols_get(group="WIN*")
    if not simbolos:
        print("⚠️ symbols_get(group='WIN*') não retornou nada.")
        mt5.shutdown()
        return

    contratos = [s for s in simbolos if _eh_contrato_valido(s.name)]
    print(f"Contratos WIN encontrados: {len(contratos)}")
    print()

    for s in sorted(contratos, key=lambda x: x.name):
        nome = s.name
        mt5.symbol_select(nome, True)

        print("=" * 72)
        print(f"CONTRATO: {nome}")
        print("=" * 72)

        # --- Campos do symbol_info (o que o coletor lê hoje) ---
        session_volume = getattr(s, "session_volume", None)
        volume = getattr(s, "volume", None)  # existe em algumas versões
        expiration = getattr(s, "expiration_time", None)
        exp_dt = None
        if expiration:
            try:
                exp_dt = datetime.fromtimestamp(expiration)
            except Exception:
                pass

        print("  [symbol_info]")
        print(f"    session_volume : {session_volume}")
        print(f"    volume         : {volume}")
        print(f"    expiration_time: {exp_dt} (raw={expiration})")

        # --- Tick atual ---
        tick = mt5.symbol_info_tick(nome)
        if tick:
            print("  [symbol_info_tick]")
            print(f"    tick.volume    : {getattr(tick, 'volume', None)}")
            print(f"    tick.volume_real: {getattr(tick, 'volume_real', None)}")
            print(f"    bid / ask / last: {tick.bid} / {tick.ask} / {tick.last}")
        else:
            print("  [symbol_info_tick] ⚠️ None")

        # --- Rates D1 (últimas 3 barras) ---
        rates = mt5.copy_rates_from_pos(nome, mt5.TIMEFRAME_D1, 0, 3)
        print("  [rates D1 — últimas 3 barras]")
        if rates is None or len(rates) == 0:
            print("    ⚠️ None/vazio")
        else:
            nomes = rates.dtype.names or ()
            for i, r in enumerate(rates):
                try:
                    t = datetime.fromtimestamp(int(r["time"]))
                except Exception:
                    t = "?"
                tv = r["tick_volume"] if "tick_volume" in nomes else None
                rv = r["real_volume"] if "real_volume" in nomes else None
                sp = r["spread"] if "spread" in nomes else None
                print(f"    barra {i}: time={t} | tick_volume={tv} | real_volume={rv} | spread={sp}")

        # --- Resumo da comparação ---
        print("  [resumo]")
        print(f"    O coletor usa hoje: session_volume={session_volume}, tick.volume={getattr(tick, 'volume', None) if tick else None}")
        print()

    mt5.shutdown()
    print("🔌 MT5 desconectado.")


if __name__ == "__main__":
    main()