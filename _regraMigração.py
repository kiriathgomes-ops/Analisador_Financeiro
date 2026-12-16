"""
Diagnóstico da regra de migração — WIN
Não altera nada. Só lê e imprime.

Uso: python _diag_regra_migracao.py
"""

import MetaTrader5 as mt5
from datetime import datetime


def _volume_d1_para_migracao(nome: str) -> float:
    rates = mt5.copy_rates_from_pos(nome, mt5.TIMEFRAME_D1, 0, 2)
    if rates is None or len(rates) == 0:
        return 0.0
    nomes = rates.dtype.names or ()
    r = rates[-2] if len(rates) >= 2 else rates[-1]
    if "real_volume" in nomes:
        rv = float(r["real_volume"] or 0.0)
        if rv > 0:
            return rv
    if "tick_volume" in nomes:
        return float(r["tick_volume"] or 0.0)
    return 0.0


def main():
    if not mt5.initialize():
        print("❌ MT5:", mt5.last_error())
        return

    print(f"🕒 {datetime.now().isoformat(timespec='seconds')}\n")

    for nome in ("WINZ26", "WING27"):
        mt5.symbol_select(nome, True)
        rates = mt5.copy_rates_from_pos(nome, mt5.TIMEFRAME_D1, 0, 2)
        nomes = rates.dtype.names if rates is not None else ()

        print(f"── {nome} ──")
        if rates is None or len(rates) == 0:
            print("  ⚠️ sem barras\n")
            continue

        for i, r in enumerate(rates):
            t = datetime.fromtimestamp(int(r["time"]))
            rv = r["real_volume"] if "real_volume" in nomes else None
            tv = r["tick_volume"] if "tick_volume" in nomes else None
            print(f"  barra[{i}] {t} | real_volume={rv} | tick_volume={tv}")

        escolhida = rates[-2] if len(rates) >= 2 else rates[-1]
        t_esc = datetime.fromtimestamp(int(escolhida["time"]))
        vol = _volume_d1_para_migracao(nome)
        print(f"  → barra escolhida: {t_esc} | volume usado: {vol:.0f}\n")

    v_atual = _volume_d1_para_migracao("WINZ26")
    v_prox = _volume_d1_para_migracao("WING27")
    razao = (v_prox / v_atual) if v_atual > 0 else 0.0

    print("── RESULTADO ──")
    print(f"  WINZ26 (atual)   : {v_atual:.0f}")
    print(f"  WING27 (próximo) : {v_prox:.0f}")
    print(f"  razão            : {razao:.2f}")
    print(f"  K=3.0 → {'DISPARA ✅' if razao >= 3.0 else 'NÃO dispara ❌'}")

    mt5.shutdown()


if __name__ == "__main__":
    main()