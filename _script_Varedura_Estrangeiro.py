import MetaTrader5 as mt5

caminho_mt5 = r"C:\Program Files\MetaTrader 5 - Global\terminal64.exe"

if not mt5.initialize(path=caminho_mt5):
    print("Erro ao conectar:", mt5.last_error())
    quit()

palavras_chave = ["NAS", "USTEC", "NDX", "100", "VIX", "VOL", "DXY", "USDX", "DOLLAR", "XTI", "WTI", "OIL", "BRENT", "XAU", "GOLD"]

print("=== SÍMBOLOS DISPONÍVEIS NO SERVIDOR ===\n")
todos_simbolos = mt5.symbols_get()

for s in todos_simbolos:
    nome_upper = s.name.upper()
    desc_upper = s.description.upper()
    if any(k in nome_upper or k in desc_upper for k in palavras_chave):
        # Filtra para não poluir com ações individuais que contenham "100" ou "OIL"
        if any(x in s.path for x in ["Indices", "Metals", "Energies", "Commodities", "Futures", "Forex"]):
            print(f"{s.name:<15} | {s.description:<35} | Pasta: {s.path}")

mt5.shutdown()
