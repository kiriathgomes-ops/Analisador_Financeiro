# ============================================================
# ARQUIVO: Coleta_Noticias_Calendario.py
# MOTIVO: Coletar eventos econômicos Brasil e EUA (2 e 3 estrelas)
# FONTE: TradingView Economic Calendar API (Sem necessidade de Playwright)
# ============================================================

import json
import logging
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [%(levelname)s] - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# ============================================================
# CONFIGURAÇÕES DE DIRETÓRIOS E ARQUIVOS
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
try:
    from config import COLETAS_DIR as _CFG_COLETAS_DIR
    COLETAS_DIR = os.fspath(_CFG_COLETAS_DIR)
except Exception:
    COLETAS_DIR = os.path.join(BASE_DIR, "Coletas")

FILE_OUTPUT_0900 = os.path.join(COLETAS_DIR, "Noticias_Calendario_0900.json")
FILE_OUTPUT_GERAL = os.path.join(COLETAS_DIR, "Noticias_Calendario.json")

HORA_ALERTA = "09:00"
BRT = timezone(timedelta(hours=-3))


def _salvar_json_atomico(caminho: str, payload: dict) -> None:
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    tmp_path = f"{caminho}.{os.getpid()}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, caminho)


# ============================================================
# CONSULTA À API DO TRADINGVIEW
# ============================================================

def consultar_api_tradingview(data_inicio: str, data_fim: str) -> list:
    """
    Consulta a API pública de calendário econômico do TradingView.
    """
    url = "https://economic-calendar.tradingview.com/events"
    params = f"?from={data_inicio}T00:00:00.000Z&to={data_fim}T23:59:59.000Z&countries=BR,US"

    req = urllib.request.Request(
        url + params,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0",
            "Origin": "https://www.tradingview.com",
            "Referer": "https://www.tradingview.com/",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            if response.getcode() == 200:
                dados = json.loads(response.read().decode("utf-8"))
                return dados.get("result", [])
    except Exception as e:
        logger.warning("[ERRO API TRADINGVIEW] Falha na requisição: %s", e)
        return []

    return []


# ============================================================
# PROCESSAMENTO DOS EVENTOS
# ============================================================

def processar_eventos(eventos_raw: list) -> tuple:
    """
    Processa os eventos brutos da API, aplicando filtros e classificações.
    """
    eventos_geral = []
    eventos_0900 = []

    TERMOS_3_ESTRELAS = [
        "inflation rate", "ipca", "cpi", "ppi",
        "interest rate", "selic", "fed interest rate", "fomc", "copom",
        "non farm payrolls", "unemployment rate",
        "gdp", "pib", "pnad", "caged",
        "core cpi", "pce price index",
    ]

    TERMOS_2_ESTRELAS = [
        "retail sales", "industrial production", "pmi",
        "trade balance", "balance of trade",
        "consumer confidence", "business confidence",
        "s&p global", "fgv", "igp-m",
        "durable goods", "building permits",
    ]

    for item in eventos_raw:
        try:
            country = item.get("country", "")
            if country == "BR":
                moeda = "BRL"
                pais = "Brazil"
            elif country == "US":
                moeda = "USD"
                pais = "United States"
            else:
                continue

            nome_evento = item.get("title", "")
            nome_lower = nome_evento.lower()

            importance_raw = item.get("importance", -1)
            if importance_raw == 1:
                estrelas = 3
            elif importance_raw == 0:
                estrelas = 2
            else:
                estrelas = 1

            if any(term in nome_lower for term in TERMOS_3_ESTRELAS):
                estrelas = 3
            elif estrelas < 2 and any(term in nome_lower for term in TERMOS_2_ESTRELAS):
                estrelas = 2

            if estrelas < 2:
                continue

            date_utc_str = item.get("date", "")
            hora_br = ""
            if date_utc_str:
                dt_utc = datetime.fromisoformat(date_utc_str.replace("Z", "+00:00"))
                if dt_utc.tzinfo is None:
                    dt_utc = dt_utc.replace(tzinfo=timezone.utc)
                dt_br = dt_utc.astimezone(BRT)
                hora_br = dt_br.strftime("%H:%M")

            atual = str(item.get("actual", "")) if item.get("actual") is not None else ""
            previsao = str(item.get("forecast", "")) if item.get("forecast") is not None else ""
            anterior = str(item.get("previous", "")) if item.get("previous") is not None else ""

            item_evento = {
                "hora": hora_br,
                "pais": pais,
                "moeda": moeda,
                "evento": nome_evento,
                "importancia": estrelas,
                "anterior": anterior,
                "previsao": previsao,
                "atual": atual,
            }

            eventos_geral.append(item_evento)

            if pais == "Brazil" and estrelas == 3 and hora_br.startswith(HORA_ALERTA):
                eventos_0900.append(item_evento)

        except Exception as e:
            logger.warning("[CALENDARIO] Falha ao processar evento %s: %s", item.get("title", "<sem titulo>"), e)
            continue

    return eventos_geral, eventos_0900


# ============================================================
# FUNÇÃO PRINCIPAL
# ============================================================

def obter_noticias_hoje(data_alvo: str = None) -> tuple:
    """
    Obtém o calendário econômico para a data alvo (hoje por padrão).
    """
    data_referencia = datetime.now(BRT).strftime("%Y-%m-%d") if data_alvo is None else data_alvo

    logger.info("Coletando calendário via TradingView API para: %s...", data_referencia)

    eventos_raw = consultar_api_tradingview(data_referencia, data_referencia)
    logger.info("[DEBUG] Eventos brutos retornados pela API: %d", len(eventos_raw))

    eventos_geral, eventos_0900 = processar_eventos(eventos_raw)

    timestamp_iso = datetime.now(BRT).isoformat()

    res_0900 = {
        "metadata": {
            "fonte": "TradingView API",
            "timestamp": timestamp_iso,
            "data_referencia": data_referencia,
        },
        "alerta_noticia_0900": {
            "tem_evento_3_estrelas": len(eventos_0900) > 0,
            "quantidade_eventos": len(eventos_0900),
            "eventos": eventos_0900,
        },
    }

    res_geral = {
        "metadata": {
            "fonte": "TradingView API",
            "timestamp": timestamp_iso,
            "data_referencia": data_referencia,
            "filtros": "Brasil e EUA (2 e 3 Estrelas)",
        },
        "calendario_eventos": {
            "quantidade_eventos": len(eventos_geral),
            "eventos": eventos_geral,
        },
    }

    _salvar_json_atomico(FILE_OUTPUT_0900, res_0900)
    _salvar_json_atomico(FILE_OUTPUT_GERAL, res_geral)

    return res_geral, res_0900


# ============================================================
# EXECUÇÃO DIRETA
# ============================================================

if __name__ == "__main__":
    data_argumento = None

    if len(sys.argv) > 1:
        if "--data" in sys.argv:
            idx = sys.argv.index("--data")
            if idx + 1 < len(sys.argv):
                data_argumento = sys.argv[idx + 1]
        else:
            data_argumento = sys.argv[1]

    res_geral, res_0900 = obter_noticias_hoje(data_alvo=data_argumento)

    data_exibida = res_geral["metadata"]["data_referencia"]

    print()
    print("============================================================")
    print(f" CALENDÁRIO ECONÔMICO BRASIL E EUA - TRADINGVIEW ({data_exibida})")
    print("============================================================")
    print(
        f" Total de eventos 2/3★ (BRL/USD): {res_geral['calendario_eventos']['quantidade_eventos']}"
    )

    if res_0900["alerta_noticia_0900"]["tem_evento_3_estrelas"]:
        print(" Alerta 3 Estrelas BR às 09:00 : SIM ⚠️")
    else:
        print(" Alerta 3 Estrelas BR às 09:00 : NÃO 🟢")

    print("============================================================")
    print(f" Arquivo 1 gerado: {FILE_OUTPUT_0900}")
    print(f" Arquivo 2 gerado: {FILE_OUTPUT_GERAL}")
    print("============================================================")
    print()
