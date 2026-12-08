# ferramentas/teste_runtime_mt5.py
# Teste de runtime: verifica se a Genial publica price_theoretical e market_book
# para os símbolos que o coletor usa.
import MetaTrader5 as mt5

SIMBOLOS = [
    "WINZ26", "WDOF27", "DI1F27",         # futuros (MT5 v2.2)
    "VALE3", "PETR4", "ITUB4",            # ações B3 (Coletor.py)
    "BBAS3", "BBDC4", "B3SA3",
]

if not mt5.initialize():
    print("❌ mt5.initialize() falhou:", mt5.last_error())
    raise SystemExit(1)

terminal = mt5.terminal_info()
conta = mt5.account_info()
print("🔌 MT5")
print(f"   Versão   : {mt5.version()}")
print(f"   Empresa  : {getattr(terminal, 'company', None)}")
print(f"   Conectado: {getattr(terminal, 'connected', False)}")
if conta:
    print(f"   Conta    : {getattr(conta, 'login', '?')}")
print()

header = f"{'Símbolo':<10} {'price_theoretical':>18} {'book_add':>9} {'níveis':>7} {'session_volume':>15}"
print(header)
print("-" * len(header))

for s in SIMBOLOS:
    if not mt5.symbol_select(s, True):
        print(f"{s:<10} ⚠️ symbol_select falhou")
        continue
    info = mt5.symbol_info(s)
    if info is None:
        print(f"{s:<10} ⚠️ symbol_info None (símbolo não existe nesta corretora?)")
        continue

    pt = getattr(info, "price_theoretical", None)
    sv = getattr(info, "session_volume", None)

    try:
        book_ok = mt5.market_book_add(s)
        book = mt5.market_book_get(s) if book_ok else None
        niveis = len(book) if book else 0
        try:
            mt5.market_book_release(s)
        except Exception:
            pass
    except Exception as e:
        book_ok = f"ERRO({e})"
        niveis = 0

    print(f"{s:<10} {str(pt):>18} {str(book_ok):>9} {niveis:>7} {str(sv):>15}")

print()
mt5.shutdown()
print("🔌 MT5 desconectado.")