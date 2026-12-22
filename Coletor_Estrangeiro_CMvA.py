import json
import logging
import os
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import MetaTrader5 as mt5

logger = logging.getLogger(__name__)

# ==============================================================================
# CONFIGURAÇÕES GERAIS
# ==============================================================================
PASTA_BASE = os.path.dirname(os.path.abspath(__file__))
PASTA_COLETAS = os.path.join(PASTA_BASE, "Coletas")

try:
    from config import CAMINHO_MT5_ESTRANGEIRO as CAMINHO_MT5_GLOBAL
    from config import FILE_MT5_ESTRANGEIRO as _FILE_MT5_ESTRANGEIRO
    from config import IDS_MT5_ESTRANGEIRO as _IDS_MT5_ESTRANGEIRO
    from config import MAPEAMENTO_MT5_ESTRANGEIRO as _MAP_MT5_ESTRANGEIRO
    ARQUIVO_SAIDA = os.fspath(_FILE_MT5_ESTRANGEIRO)
except Exception as e:
    logger.warning("[ESTRANGEIRO] Fallback de config.py aplicado: %s", e)
    CAMINHO_MT5_GLOBAL = r"C:\Program Files\MetaTrader 5 - Global\terminal64.exe"
    ARQUIVO_SAIDA = os.path.join(PASTA_COLETAS, "Dados_MT5_Estrangeiro.json")
    _IDS_MT5_ESTRANGEIRO = ["SP500_FUT", "NASDAQ_FUT", "CRUDE_OIL", "GOLD", "USD_MXN", "DXY"]
    _MAP_MT5_ESTRANGEIRO = {
        "US500": "SP500_FUT",
        "USTEC": "NASDAQ_FUT",
        "XTIUSD": "CRUDE_OIL",
        "XAUUSD": "GOLD",
        "USDMXN": "USD_MXN",
    }

FUSO_SERVIDOR = ZoneInfo("Europe/Athens")
FUSO_BRASILIA = ZoneInfo("America/Sao_Paulo")

# Ativos contínuos (Spot/CFD) que nunca mudam de ticker na IC Markets
ATIVOS_FIXOS = {
    "SP500_FUT": "US500",
    "NASDAQ_FUT": "USTEC",
    "CRUDE_OIL": "XTIUSD",
    "GOLD": "XAUUSD",
    "USD_MXN": "USDMXN",
}

# Prefixos de contratos futuros que mudam conforme vencimento mensal/trimestral
PREFIXOS_FUTUROS = {
    "VIX": "VIX_",
    "DXY": "DXY_",
}

# Ordem cronológica dos códigos de meses futuros (CME/ICE)
ORDEM_MESES_FUTUROS = {
    "F": 1, "G": 2, "H": 3, "J": 4, "K": 5, "M": 6,
    "N": 7, "Q": 8, "U": 9, "V": 10, "X": 11, "Z": 12,
}


def converter_tempo_mt5_para_br(timestamp_mt5: int) -> datetime:
    """Converte o timestamp do servidor (EET: GMT+2/GMT+3) para Brasília (GMT-3)."""
    dt_ingenuo = datetime.fromtimestamp(timestamp_mt5, tz=timezone.utc).replace(tzinfo=None)
    return dt_ingenuo.replace(tzinfo=FUSO_SERVIDOR).astimezone(FUSO_BRASILIA)


def salvar_json_atomico(caminho: str, dados: dict) -> None:
    """Grava arquivo temporário com PID e substitui atomicamente para evitar leitura corrompida."""
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    tmp = f"{caminho}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)
    os.replace(tmp, caminho)


def _chave_ordenacao_contrato(simbolo: str) -> tuple:
    """
    Ordena contratos no padrão PREFIXO_MY (ex: VIX_F7, DXY_H7) por (ano, mês)
    para escolher o vencimento mais próximo ativo.
    """
    try:
        sufixo = simbolo.split("_", 1)[1]
        letra_mes = sufixo[0].upper()
        ano_digito = int(sufixo[1:])
        return (ano_digito, ORDEM_MESES_FUTUROS.get(letra_mes, 99))
    except Exception:
        return (99, 99)


def resolver_simbolos_vigentes() -> dict:
    """Monta o dicionario final respeitando config.py."""
    ids_permitidos = set(_IDS_MT5_ESTRANGEIRO or [])
    base_fixos = {v: k for k, v in (_MAP_MT5_ESTRANGEIRO or {}).items()} or dict(ATIVOS_FIXOS)
    mapa_final = {k: v for k, v in base_fixos.items() if not ids_permitidos or k in ids_permitidos}
    mapa_final = dict(ATIVOS_FIXOS)
    for simbolo in mapa_final.values():
        mt5.symbol_select(simbolo, True)

    todos_simbolos = mt5.symbols_get() or []

    for id_interno, prefixo in PREFIXOS_FUTUROS.items():
        if ids_permitidos and id_interno not in ids_permitidos:
            continue

        candidatos = [
            s.name for s in todos_simbolos
            if s.name.upper().startswith(prefixo.upper())
            and "CFD" not in s.name.upper()
        ]
        # Fallback caso todos tenham sufixo _CFD
        if not candidatos:
            candidatos = [
                s.name for s in todos_simbolos
                if s.name.upper().startswith(prefixo.upper())
            ]

        candidatos.sort(key=_chave_ordenacao_contrato)

        for cand in candidatos:
            mt5.symbol_select(cand, True)

        time.sleep(1.0)

        escolhido = None
        agora_epoch = int(time.time())

        for cand in candidatos:
            tick = mt5.symbol_info_tick(cand)
            info = mt5.symbol_info(cand)
            # Verifica se tem cotação válida e se o contrato não expirou (tick atualizado nos últimos 3 dias)
            if tick and info and tick.bid > 0:
                idade_tick = abs(agora_epoch - int(tick.time))
                if idade_tick < 3 * 86400:
                    escolhido = cand
                    break

        if escolhido:
            mapa_final[id_interno] = escolhido
        elif candidatos:
            mapa_final[id_interno] = candidatos[-1]

    return mapa_final

def coletar_ciclo(mapa_ativos: dict) -> dict:
    """Coleta tick e D1 de todos os ativos mapeados e monta o payload padronizado."""
    agora_br = datetime.now(FUSO_BRASILIA)
    ts_coleta_iso = agora_br.replace(tzinfo=None).isoformat()
    ativos_coletados = {}

    for id_interno, simbolo in mapa_ativos.items():
        tick = mt5.symbol_info_tick(simbolo)
        info = mt5.symbol_info(simbolo)
        rates_d1 = mt5.copy_rates_from_pos(simbolo, mt5.TIMEFRAME_D1, 0, 2)

        if not tick or not info or tick.bid <= 0:
            continue

        preco = float(tick.last) if tick.last > 0 else round((tick.bid + tick.ask) / 2, 6)

        # Prioriza o fechamento oficial do candle D1 anterior; usa session_close como fallback
        fech_ant = 0.0
        if rates_d1 is not None and len(rates_d1) >= 2:
            fech_ant = float(rates_d1[-2]["close"])
        if fech_ant <= 0 and getattr(info, "session_close", 0.0) > 0:
            fech_ant = float(info.session_close)

        # Variação diária total (contra fechamento anterior)
        variacao_diaria_pct = ((preco - fech_ant) / fech_ant * 100.0) if fech_ant > 0 else 0.0
        variacao_diaria_abs = (preco - fech_ant) if fech_ant > 0 else 0.0

        if rates_d1 is not None and len(rates_d1) >= 1:
            d1_atual = rates_d1[-1]
            abertura = float(d1_atual["open"])
            maxima = float(d1_atual["high"])
            minima = float(d1_atual["low"])
        else:
            abertura = maxima = minima = preco

        # Variação desde a abertura da sessão atual (movimento overnight / pré-abertura)
        variacao_abertura_pct = ((preco - abertura) / abertura * 100.0) if abertura > 0 else 0.0

        hora_tick_br = converter_tempo_mt5_para_br(int(tick.time))
        ts_tick_iso = hora_tick_br.replace(tzinfo=None).isoformat()

        ativos_coletados[id_interno] = {
            "id": id_interno,
            "simbolo_mt5": simbolo,
            "fonte": "MT5_ICMARKETS",
            "preco": round(preco, 6),
            "bid": round(float(tick.bid), 6),
            "ask": round(float(tick.ask), 6),
            "open": round(abertura, 6),
            "high": round(maxima, 6),
            "low": round(minima, 6),
            "fechamento_anterior": round(fech_ant, 6),
            "variacao_pct": round(variacao_diaria_pct, 4),
            "variacao_diaria_pct": round(variacao_diaria_pct, 4),
            "variacao_diaria_abs": round(variacao_diaria_abs, 6),
            "variacao_abertura_pct": round(variacao_abertura_pct, 4),
            "timestamp_tick_br": ts_tick_iso,
            "timestamp_epoch": int(hora_tick_br.timestamp()),
        }

    return {
        "fonte": "MT5_ICMARKETS_GLOBAL",
        "atualizado_em_br": ts_coleta_iso,
        "timestamp_epoch": int(agora_br.timestamp()),
        "total_ativos": len(ativos_coletados),
        "ativos": ativos_coletados,
    }


def executar_coleta_estrangeiro(manter_aberto: bool = False) -> dict | None:
    """Executa exatamente 1 ciclo de coleta do MT5 Estrangeiro e grava o JSON."""
    if not mt5.initialize(path=CAMINHO_MT5_GLOBAL):
        print(f"[ERRO] Falha ao inicializar MT5 Estrangeiro: {mt5.last_error()}")
        return None

    try:
        mapa_ativos = resolver_simbolos_vigentes()
        payload = coletar_ciclo(mapa_ativos)
        salvar_json_atomico(ARQUIVO_SAIDA, payload)

        print(f"[OK] Contratos mapeados: {mapa_ativos}")
        print(f"[OK] Gravando em: {ARQUIVO_SAIDA}")
        print(f"[OK] Coleta concluída ({payload['total_ativos']} ativos) em {payload['atualizado_em_br']}")
        return payload

    except Exception as e:
        logger.warning("[ESTRANGEIRO] Falha na coleta: %s", e)
        print(f"[AVISO] Falha na coleta: {e}")
        return None

    finally:
        if not manter_aberto:
            mt5.shutdown()


def main():
    executar_coleta_estrangeiro()


if __name__ == "__main__":
    main()
