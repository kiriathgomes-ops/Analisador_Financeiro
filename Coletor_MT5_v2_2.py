# ================================================================
# COLETOR MT5 v2.2
# Mercado B3 - WINFUT / WDO / DI1
#
# NÃO ALTERA OS COLETORES ANTERIORES
# blindagem: 7 except silenciosos viraram logger.warning
#   (_monta_info expiracao, obter_contratos group, obter_preco_teorico,
#    coletar_ativo OHLC inner, coletar_ativo prev_close inner,
#    _rotacionar_historico mtime, obter_book outer).
# ================================================================

import MetaTrader5 as mt5
import json
import logging
import os
from datetime import datetime

logger = logging.getLogger(__name__)

try:
    from config import CAMINHO_MT5_GENIAL
except Exception:
    CAMINHO_MT5_GENIAL = r"C:\Program Files\Genial Investimentos MetaTrader 5\terminal64.exe"
    logger.warning("[MT5] Fallback CAMINHO_MT5_GENIAL usado por falha ao importar config.py")

# ================================================================
# CONFIGURAÇÃO
# ================================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

COLETAS_DIR = os.path.join(BASE_DIR, "Coletas")
HISTORICO_DIR = os.path.join(COLETAS_DIR, "Historico_MT5")

ARQUIVO_ATUAL = os.path.join(
    COLETAS_DIR,
    "Dados_MT5_v2_2.json"
)

os.makedirs(COLETAS_DIR, exist_ok=True)
os.makedirs(HISTORICO_DIR, exist_ok=True)


# ================================================================
# ATIVOS
# ================================================================

ATIVOS = {
    "WIN": {
        "prefixo": "WIN",
        "descricao": "Mini Índice B3",
        "criterio": "expiracao"
    },
    "WDO": {
        "prefixo": "WDO",
        "descricao": "Mini Dólar B3",
        "criterio": "expiracao"
    },
    "DI1": {
        "prefixo": "DI1",
        "descricao": "DI Futuro B3",
        "criterio": "volume"
    }
}


# ================================================================
# CONEXÃO MT5
# ================================================================

def conectar_mt5():

    print()
    print("=" * 70)
    print("🚀 INICIANDO COLETOR MT5 v2.2")
    print("=" * 70)

    if not mt5.initialize(path=CAMINHO_MT5_GENIAL):
        print()
        print("❌ FALHA AO INICIALIZAR MT5")
        print("Erro:", mt5.last_error())
        return False

    # Confirma se o terminal está de fato ligado à corretora
    terminal = mt5.terminal_info()
    conta = mt5.account_info()
    versao = mt5.version()

    conectado = bool(terminal and getattr(terminal, "connected", False))
    empresa = getattr(terminal, "company", None) if terminal else None

    print()
    print("🔌 MT5")
    print(f"   Versão: {versao}")
    print(f"   Empresa: {empresa}")
    print(f"   Conectado à corretora: {conectado}")
    if conta:
        print(f"   Conta: {getattr(conta, 'login', '?')}")

    if not conectado:
        print()
        print("⚠️ MT5 abriu, mas NÃO está conectado à corretora.")
        print("   Abra o terminal, faça login e tente de novo.")
        print("   Pipeline seguirá com cache, se houver.")
        try:
            mt5.shutdown()
        except Exception as e:
            logger.warning(
                "[MT5] Falha no mt5.shutdown (conectar_mt5, sem conexao): %s", e
            )
        return False

    return True


# ================================================================
# DATA/HORA
# ================================================================

def agora():

    return datetime.now().isoformat(timespec="milliseconds")


# ================================================================
# IDENTIFICAÇÃO DO CONTRATO
# ================================================================

def obter_contratos(prefixo):

    """
    Procura somente contratos reais do ativo (rápido).
    """

    terminal = mt5.terminal_info()
    if terminal is None or not getattr(terminal, "connected", False):
        print(f"   ⚠️ obter_contratos({prefixo}): MT5 sem conexão — abortando busca.")
        return []

    def _eh_contrato_valido(nome: str) -> bool:
        if not nome.startswith(prefixo):
            return False
        if "$" in nome or "@" in nome:
            return False
        resto = nome[len(prefixo):]
        if "C" in resto or "P" in resto:
            if any(ch.isdigit() for ch in resto) and (resto.endswith("C") or resto.endswith("P")):
                return False
        return True

    def _monta_info(s) -> dict:
        nome = s.name
        data_expiracao = getattr(s, "expiration_time", 0) or 0
        if data_expiracao:
            try:
                data_expiracao = datetime.fromtimestamp(data_expiracao)
            except Exception as e:
                logger.warning(
                    "[MT5] Falha convertendo expiration_time de %s: %s", nome, e
                )
                data_expiracao = None
        else:
            data_expiracao = None

        tick = mt5.symbol_info_tick(nome)
        if tick:
            volume = float(getattr(tick, "volume", 0) or 0)
            bid = float(getattr(tick, "bid", 0) or 0)
            ask = float(getattr(tick, "ask", 0) or 0)
            last = float(getattr(tick, "last", 0) or 0)
        else:
            volume = bid = ask = last = 0.0

        session_volume = float(getattr(s, "session_volume", 0) or 0)
        prev_close_val = float(getattr(s, "session_close", 0) or 0)

        return {
            "nome": nome,
            "simbolo": s,
            "expiracao": data_expiracao,
            "volume": volume,
            "session_volume": session_volume,
            "bid": bid,
            "ask": ask,
            "last": last,
            "prev_close": prev_close_val
        }

    contratos = []
    vistos = set()

    # ---- 1) Filtro por grupo (rápido) ----
    for group in (f"{prefixo}*", f"*{prefixo}*"):
        try:
            simbolos = mt5.symbols_get(group=group)
        except Exception as e:
            logger.warning(
                "[MT5] symbols_get(group='%s') falhou para prefixo=%s: %s",
                group, prefixo, e,
            )
            simbolos = None
        if not simbolos:
            continue
        print(f"   🔎 {prefixo}: {len(simbolos)} símbolos via group='{group}'")
        for s in simbolos:
            nome = s.name
            if nome in vistos or not _eh_contrato_valido(nome):
                continue
            vistos.add(nome)
            mt5.symbol_select(nome, True)
            contratos.append(_monta_info(s))
        if contratos:
            return contratos

    # ---- 2) Candidatos explícitos (mês B3 + ano) ----
    meses = list("FGHJKMNQUVXZ")
    agora_dt = datetime.now()
    anos = [agora_dt.year % 100, (agora_dt.year + 1) % 100]
    candidatos = []
    for aa in anos:
        for m in meses:
            candidatos.append(f"{prefixo}{m}{aa:02d}")
    if prefixo == "WIN":
        candidatos.extend(["WIN$"])
    elif prefixo == "WDO":
        candidatos.extend(["WDO$"])
    elif prefixo == "DI1":
        candidatos.extend(["DI1F27", "DI1F28", "DI1F29"])

    print(f"   🔎 {prefixo}: testando {len(candidatos)} candidatos diretos...")
    for nome in candidatos:
        if nome in vistos:
            continue
        info_s = mt5.symbol_info(nome)
        if info_s is None:
            continue
        if not _eh_contrato_valido(nome):
            continue
        vistos.add(nome)
        mt5.symbol_select(nome, True)
        contratos.append(_monta_info(info_s))

    if contratos:
        print(f"   ✅ {prefixo}: {len(contratos)} contratos via candidatos")
        return contratos

    # ---- 3) Fallback completo (pode ser lento) ----
    print(f"   ⏳ {prefixo}: fallback symbols_get() completo (pode demorar)...")
    simbolos = mt5.symbols_get()
    if simbolos is None:
        print(f"   ⚠️ symbols_get() retornou None (prefixo={prefixo})")
        return []

    for s in simbolos:
        nome = s.name
        if nome in vistos or not _eh_contrato_valido(nome):
            continue
        vistos.add(nome)
        mt5.symbol_select(nome, True)
        contratos.append(_monta_info(s))

    print(f"   ✅ {prefixo}: {len(contratos)} contratos via varredura completa")
    return contratos


# ================================================================
# REGRA DE MIGRAÇÃO DE LIQUIDEZ (WIN)
# ================================================================

RAZAO_MIGRACAO_WIN = 3.0  # próximo contrato precisa ter >= 3x o volume do atual


def _volume_d1_para_migracao(nome: str) -> float:
    """
    Volume da barra D1 mais recente FECHADA (pregão anterior):
    usa real_volume; se vier 0, cai para tick_volume.
    """
    rates = mt5.copy_rates_from_pos(nome, mt5.TIMEFRAME_D1, 0, 2)
    if rates is None or len(rates) == 0:
        return 0.0
    nomes = rates.dtype.names or ()
    # Se houver 2 barras, a última é a de hoje (em formação) e a penúltima
    # é a de ontem (fechada). Usamos a fechada. Se só houver 1, usamos ela.
    r = rates[-1]
    if "real_volume" in nomes:
        rv = float(r["real_volume"] or 0.0)
        if rv > 0:
            return rv
    if "tick_volume" in nomes:
        return float(r["tick_volume"] or 0.0)
    return 0.0


def _aplicar_regra_migracao(validos):
    """
    Regra híbrida para WIN: se o contrato seguinte (em ordem de expiração)
    tiver volume D1 fechado >= RAZAO_MIGRACAO_WIN vezes o volume do atual,
    considera que o mercado migrou e escolhe o seguinte.
    """
    if len(validos) < 2:
        return validos

    atual = validos[0]
    proximo = validos[1]

    vol_atual = _volume_d1_para_migracao(atual["nome"])
    vol_proximo = _volume_d1_para_migracao(proximo["nome"])

    if vol_atual <= 0:
        return validos

    razao = vol_proximo / vol_atual
    if razao >= RAZAO_MIGRACAO_WIN:
        msg = (
            f"🔄 Migração de liquidez detectada: "
            f"{atual['nome']} (vol D1 {vol_atual:.0f}) → {proximo['nome']} "
            f"(vol D1 {vol_proximo:.0f}), razão {razao:.1f} >= {RAZAO_MIGRACAO_WIN}"
        )
        print(msg)
        logger.info(msg)
        return [proximo, atual] + validos[2:]

    return validos


def selecionar_contrato(prefixo, criterio="expiracao"):

    contratos = obter_contratos(prefixo)
    agora_dt = datetime.now()
    validos = []

    for c in contratos:
        expiracao = c["expiracao"]
        if expiracao is None:
            continue
        if expiracao <= agora_dt:
            continue
        if c["bid"] <= 0 and c["ask"] <= 0 and c["last"] <= 0:
            continue
        validos.append(c)

    def _volume_efetivo(c):
        return c.get("session_volume") or c["volume"]

    if criterio == "volume":
        validos.sort(
            key=lambda x: (
                -_volume_efetivo(x),
                x["expiracao"].timestamp(),
            )
        )
    else:
        validos.sort(
            key=lambda x: (
                x["expiracao"].timestamp(),
                -_volume_efetivo(x),
            )
        )

    if not validos:
        return None, []

    if prefixo == "WIN":
        validos = _aplicar_regra_migracao(validos)

    principal = validos[0]
    return principal, validos


# ================================================================
# PREÇO TEÓRICO
# ================================================================

def obter_preco_teorico(nome):
    info = mt5.symbol_info(nome)
    if info is None:
        return None
    try:
        valor = getattr(info, "price_theoretical", None)
        if valor is None:
            return None
        valor = float(valor)

        # BUGFIX: Genial envia -9.223372036854776e+16 (INT64_MIN)
        # como sentinela para "sem dado". Ignoramos valores negativos.
        if valor <= 0 or valor > 9999999:
            return None

        return valor
    except Exception as e:
        logger.warning(
            "[MT5] Falha lendo price_theoretical de %s: %s", nome, e
        )
        return None


# ================================================================
# MARKET BOOK
# ================================================================

def obter_book(nome):

    resultado = {
        "disponivel": False,
        "quantidade_niveis": 0,
        "bids": [],
        "asks": []
    }

    try:
        if not mt5.market_book_add(nome):
            return resultado

        book = mt5.market_book_get(nome)
        if not book:
            mt5.market_book_release(nome)
            return resultado

        resultado["disponivel"] = True

        for nivel in book:
            tipo = getattr(nivel, "type", None)
            preco = float(getattr(nivel, "price", 0) or 0)
            volume = float(getattr(nivel, "volume", 0) or 0)
            item = {"preco": preco, "volume": volume}

            if tipo == mt5.BOOK_TYPE_BUY:
                resultado["bids"].append(item)
            elif tipo == mt5.BOOK_TYPE_SELL:
                resultado["asks"].append(item)

        resultado["quantidade_niveis"] = len(book)
        mt5.market_book_release(nome)

    except Exception as erro_book:
        logger.warning(
            "[MT5] Erro inesperado em obter_book(%s): %s", nome, erro_book
        )
        try:
            mt5.market_book_release(nome)
        except Exception as e:
            logger.warning(
                "[MT5] Falha no market_book_release (%s): %s", nome, e
            )

    return resultado


# ================================================================
# COLETA DE UM ATIVO
# ================================================================

def coletar_ativo(nome_ativo, configuracao):

    prefixo = configuracao["prefixo"]
    criterio = configuracao.get("criterio", "expiracao")
    principal, contratos = selecionar_contrato(prefixo, criterio=criterio)

    if principal is None:
        print()
        print(f"📌 {nome_ativo}")
        print("   ❌ Nenhum contrato vigente encontrado")
        return {
            "ativo": nome_ativo,
            "status": "sem_contrato"
        }

    nome = principal["nome"]
    mt5.symbol_select(nome, True)
    tick = mt5.symbol_info_tick(nome)

    if tick is None:
        print()
        print(f"📌 {nome_ativo}")
        print(f"   Contrato: {nome}")
        print("   ❌ Não foi possível obter tick")
        return {
            "ativo": nome_ativo,
            "status": "sem_tick",
            "contrato": nome
        }

    bid = float(getattr(tick, "bid", 0) or 0)
    ask = float(getattr(tick, "ask", 0) or 0)
    last = float(getattr(tick, "last", 0) or 0)
    volume = float(getattr(tick, "volume", 0) or 0)

    spread = None
    if bid > 0 and ask > 0:
        spread = ask - bid

    open_d1 = None
    high_d1 = None
    low_d1 = None
    close_d1 = None
    volume_d1 = None
    prev_close = None
    change_percent = None

    try:
        info = mt5.symbol_info(nome)
        if info is not None:
            prev_close = float(getattr(info, "session_close", 0) or 0) or None

        rates = mt5.copy_rates_from_pos(nome, mt5.TIMEFRAME_D1, 0, 3)
        if rates is not None and len(rates) > 0:
            r_atual = rates[-1]
            try:
                open_d1 = float(r_atual["open"])
                high_d1 = float(r_atual["high"])
                low_d1 = float(r_atual["low"])
                close_d1 = float(r_atual["close"])
                volume_d1 = (
                    float(r_atual["tick_volume"])
                    if "tick_volume" in r_atual.dtype.names
                    else None
                )
            except Exception as e:
                logger.warning(
                    "[MT5] Fallback OHLC por indice (%s): %s", nome, e
                )
                open_d1 = float(r_atual[1])
                high_d1 = float(r_atual[2])
                low_d1 = float(r_atual[3])
                close_d1 = float(r_atual[4])
                volume_d1 = float(r_atual[5]) if len(r_atual) > 5 else None

            if (prev_close is None or prev_close <= 0) and len(rates) >= 2:
                r_ant = rates[-2]
                try:
                    prev_close = float(r_ant["close"])
                except Exception as e:
                    logger.warning(
                        "[MT5] Fallback prev_close por indice (%s): %s", nome, e
                    )
                    prev_close = float(r_ant[4])

        preco_ref = last if last > 0 else (close_d1 or 0)
        if prev_close and prev_close > 0 and preco_ref > 0:
            change_percent = round(((preco_ref / prev_close) - 1) * 100, 4)
    except Exception as e:
        print(f"   ⚠️ OHLC D1 ({nome}): {e}")

    teorico = obter_preco_teorico(nome)
    book = obter_book(nome)
    contratos_saida = []

    for c in contratos:
        contratos_saida.append({
            "contrato": c["nome"],
            "expiracao": (
                c["expiracao"].isoformat()
                if c["expiracao"]
                else None
            ),
            "volume": c["volume"],
            "bid": c["bid"],
            "ask": c["ask"],
            "last": c["last"],
            "prev_close": c.get("prev_close")
        })

    dados = {
        "ativo": nome_ativo,
        "descricao": configuracao["descricao"],
        "contrato_principal": nome,
        "timestamp": agora(),
        "bid": bid,
        "ask": ask,
        "last": last,
        "volume": volume,
        "spread": spread,
        "open": open_d1,
        "high": high_d1,
        "low": low_d1,
        "close": close_d1 if close_d1 else (last if last > 0 else None),
        "volume_d1": volume_d1,
        "prev_close": prev_close,
        "change_percent": change_percent,
        "session_close": prev_close,
        "preco_teorico": teorico,
        "vencimento": (
            principal["expiracao"].isoformat()
            if principal["expiracao"]
            else None
        ),
        "market_book": book,
        "contratos_vigentes": contratos_saida,
        "status": "OK"
    }

    print()
    print(f"📌 {nome_ativo}")
    print(f"   Contrato principal: {nome}")
    print()
    print("   Contratos vigentes:")
    for c in contratos_saida:
        print(
            f"      • {c['contrato']} | "
            f"Volume: {c['volume']}"
        )

    print()
    print(f"   Bid:    {bid}")
    print(f"   Ask:    {ask}")
    print(f"   Last:   {last}")
    print(f"   Volume: {volume}")
    print(f"   Spread: {spread}")
    if high_d1 is not None:
        print(f"   D1 O/H/L/C: {open_d1} / {high_d1} / {low_d1} / {close_d1}")
    if prev_close:
        print(f"   Prev close: {prev_close} | var: {change_percent}%")

    if teorico is not None:
        print(f"   Preço teórico: {teorico}")
    else:
        print("   Preço teórico: ⚠️ indisponível")

    if book["disponivel"]:
        print(f"   Market Book: ✅ {book['quantidade_niveis']} níveis")
    else:
        print("   Market Book: ⚠️ indisponível/vazio")

    return dados


# ================================================================
# SALVAR JSON E ROTACAO
# ================================================================

DIAS_RETENCAO_RAW = 7
HISTORICO_ARQUIVO_DIR = os.path.join(HISTORICO_DIR, "arquivo")

def _rotacionar_historico():
    import zipfile
    import glob
    from datetime import timedelta

    try:
        if not os.path.isdir(HISTORICO_DIR):
            return

        os.makedirs(HISTORICO_ARQUIVO_DIR, exist_ok=True)
        limite_dt = datetime.now() - timedelta(days=DIAS_RETENCAO_RAW)
        arquivos = glob.glob(os.path.join(HISTORICO_DIR, "MT5_v2_2_*.json"))

        antigos_por_mes = {}
        for arq in arquivos:
            try:
                mtime = datetime.fromtimestamp(os.path.getmtime(arq))
            except OSError as e:
                logger.warning(
                    "[ROTACAO] Falha lendo mtime de %s: %s", arq, e
                )
                continue
            if mtime >= limite_dt:
                continue
            mes = mtime.strftime("%Y-%m")
            antigos_por_mes.setdefault(mes, []).append(arq)

        for mes, lista in antigos_por_mes.items():
            zip_path = os.path.join(HISTORICO_ARQUIVO_DIR, f"{mes}.zip")
            try:
                with zipfile.ZipFile(zip_path, "a", zipfile.ZIP_DEFLATED) as zf:
                    nomes_existentes = set(zf.namelist())
                    for arq in lista:
                        nome = os.path.basename(arq)
                        if nome in nomes_existentes:
                            continue
                        zf.write(arq, nome)

                for arq in lista:
                    try:
                        os.remove(arq)
                    except OSError as e:
                        print(f"[ROTACAO] Aviso: nao removi {arq}: {e}")
            except Exception as e:
                print(f"[ROTACAO] Aviso: falha zipando {mes}: {e}")

        if antigos_por_mes:
            total = sum(len(v) for v in antigos_por_mes.values())
            print(f"[ROTACAO] {total} arquivo(s) rotacionado(s) para {len(antigos_por_mes)} zip(s)")

    except Exception as e:
        print(f"[ROTACAO] Aviso: falha geral: {e}")

def _escrever_json_atomico(caminho: str, dados: dict) -> None:
    caminho_tmp = f"{caminho}.{os.getpid()}.tmp"
    with open(caminho_tmp, "w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, ensure_ascii=False, indent=4)
    os.replace(caminho_tmp, caminho)


def salvar_json(dados):
    _escrever_json_atomico(ARQUIVO_ATUAL, dados)

    agora_dt = datetime.now()
    nome_historico = f"MT5_v2_2_{agora_dt.strftime('%Y%m%d_%H%M%S_%f')}.json"
    arquivo_historico = os.path.join(HISTORICO_DIR, nome_historico)

    _escrever_json_atomico(arquivo_historico, dados)

    _rotacionar_historico()
    return arquivo_historico


# ================================================================
# FUNÇÃO PARA INTEGRAÇÃO COM O PIPELINE (Coletor.py)
# ================================================================

def executar_coleta_mt5_v2(manter_aberto: bool = False):
    if not conectar_mt5():
        return {
            "versao_coletor": "2.2",
            "timestamp": agora(),
            "mt5": {"conectado": False},
            "ativos": {},
            "status": "OFFLINE",
        }

    dados = {
        "versao_coletor": "2.2",
        "timestamp": agora(),
        "mt5": {
            "conectado": True,
            "versao": mt5.version()
        },
        "ativos": {},
        "status": "OK"
    }

    try:
        timestamp = dados["timestamp"]

        print()
        print("=" * 70)
        print("📊 COLETOR MT5 v2.2 (integração pipeline)")
        print("=" * 70)
        print(f"🕒 Coleta: {timestamp}")

        for nome_ativo, configuracao in ATIVOS.items():
            print(f"\n➡️  Coletando {nome_ativo} ({configuracao['descricao']})...")
            dados["ativos"][nome_ativo] = coletar_ativo(nome_ativo, configuracao)

        print()
        print("=" * 70)

        arquivo_historico = salvar_json(dados)

        print()
        print("💾 Arquivo atual:")
        print(f"   {ARQUIVO_ATUAL}")
        print()
        print("📚 Histórico:")
        print(f"   {arquivo_historico}")

        return dados

    except Exception as erro:
        print()
        print("❌ ERRO DURANTE A COLETA v2.2")
        print(f"   {erro}")
        try:
            versao_mt5 = mt5.version()
        except Exception:
            versao_mt5 = None
        return {
            "versao_coletor": "2.2",
            "timestamp": agora(),
            "mt5": {"conectado": True, "versao": versao_mt5},
            "ativos": dados.get("ativos", {}),
            "status": "ERRO",
            "erro": str(erro),
        }

    finally:
        if not manter_aberto:
            mt5.shutdown()
            print()
            print("🔌 MT5 desconectado.")
            print()


# ================================================================
# MAIN (execução direta)
# ================================================================

def main():
    executar_coleta_mt5_v2()

if __name__ == "__main__":
    main()
