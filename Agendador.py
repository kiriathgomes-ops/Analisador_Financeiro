# ============================================================
# ARQUIVO: Agendador.py (Modo Turbo + Coleta Estrangeiro One-Shot)
# ============================================================
import argparse
import logging
import os
import subprocess
import sys
import time
from datetime import datetime, time as dt_time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPT_PIPELINE = os.path.join(BASE_DIR, "main_pipeline.py")
SCRIPT_COLETOR = os.path.join(BASE_DIR, "Coletor.py")
SCRIPT_ESTRANGEIRO = os.path.join(BASE_DIR, "Coletor_Estrangeiro_CMvA.py")

try:
    from config import (
        FILE_MT5_ESTRANGEIRO,
        LOGS_DIR,
        MT5_ESTRANGEIRO_STALE_SEG,
    )
    ARQUIVO_ESTRANGEIRO = os.fspath(FILE_MT5_ESTRANGEIRO)
    PASTA_LOGS = os.fspath(LOGS_DIR)
    STALE_ESTRANGEIRO_SEG = float(MT5_ESTRANGEIRO_STALE_SEG)
except Exception:
    ARQUIVO_ESTRANGEIRO = os.path.join(BASE_DIR, "Coletas", "Dados_MT5_Estrangeiro.json")
    PASTA_LOGS = os.path.join(BASE_DIR, "logs")
    STALE_ESTRANGEIRO_SEG = 30.0

os.makedirs(PASTA_LOGS, exist_ok=True)
LOG_PIPELINE = os.path.join(PASTA_LOGS, "main_pipeline_agendador.log")
LOG_ESTRANGEIRO = os.path.join(PASTA_LOGS, "coletor_estrangeiro_agendador.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(os.path.join(PASTA_LOGS, "agendador.log"), encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

# Janelas Operacionais
HORA_INICIO_TURBO = dt_time(8, 55)
HORA_FIM_TURBO = dt_time(10, 30)
HORA_FIM_OPERACAO = dt_time(17, 55)

INTERVALO_TURBO_SEG = 10      # 08:55 às 10:30 -> Coleta a cada 10s
INTERVALO_NORMAL_SEG = 30     # 10:31 às 17:55 -> Coleta a cada 30s
INTERVALO_FORA_SEG = 300      # Fora do pregão -> Coleta a cada 5 min

# Variáveis de Controle dos Processos
ultimo_disparo_pipeline_ts = 0
processo_pipeline_atual = None
_handle_log_pipeline = None


def _fechar_log_pipeline() -> None:
    global _handle_log_pipeline
    if _handle_log_pipeline is not None:
        try:
            _handle_log_pipeline.close()
        except Exception:
            pass
        _handle_log_pipeline = None


def encerrar_pipeline_atual() -> None:
    """Encerra o subprocesso do pipeline de forma limpa ao sair do agendador."""
    global processo_pipeline_atual
    if processo_pipeline_atual is not None and processo_pipeline_atual.poll() is None:
        logger.info("Encerrando main_pipeline.py em andamento...")
        processo_pipeline_atual.terminate()
        try:
            processo_pipeline_atual.wait(timeout=5)
        except Exception:
            processo_pipeline_atual.kill()
    processo_pipeline_atual = None
    _fechar_log_pipeline()


def atualizar_coletor_estrangeiro(forcar: bool = False) -> None:
    """Executa Coletor_Estrangeiro_CMvA.py (one-shot) se o JSON estiver ausente/vencido."""
    if not os.path.exists(SCRIPT_ESTRANGEIRO):
        return

    if not forcar and os.path.exists(ARQUIVO_ESTRANGEIRO):
        idade = time.time() - os.path.getmtime(ARQUIVO_ESTRANGEIRO)
        if idade <= STALE_ESTRANGEIRO_SEG:
            return

    logger.info("Atualizando MT5 Estrangeiro (one-shot)...")
    try:
        with open(LOG_ESTRANGEIRO, "a", encoding="utf-8") as flog:
            flog.write(f"\n=== {datetime.now().isoformat()} ===\n")
            subprocess.run(
                [sys.executable, SCRIPT_ESTRANGEIRO],
                check=True,
                stdout=flog,
                stderr=subprocess.STDOUT,
            )
    except subprocess.CalledProcessError as e:
        logger.warning("Coletor Estrangeiro falhou (veja %s): %s", LOG_ESTRANGEIRO, e)


def disparar_pipeline_async() -> None:
    global processo_pipeline_atual, _handle_log_pipeline
    if processo_pipeline_atual is not None and processo_pipeline_atual.poll() is None:
        logger.warning("Pipeline anterior ainda rodando. Pulando...")
        return

    _fechar_log_pipeline()
    _handle_log_pipeline = open(LOG_PIPELINE, "a", encoding="utf-8")
    _handle_log_pipeline.write(f"\n=== {datetime.now().isoformat()} ===\n")
    _handle_log_pipeline.flush()

    logger.info("Disparando main_pipeline.py em paralelo (log: %s)...", LOG_PIPELINE)
    processo_pipeline_atual = subprocess.Popen(
        [sys.executable, SCRIPT_PIPELINE],
        stdout=_handle_log_pipeline,
        stderr=subprocess.STDOUT,
    )


def iniciar_agendador(once: bool = False):
    global ultimo_disparo_pipeline_ts, processo_pipeline_atual

    logger.info("============================================================")
    logger.info("AGENDADOR TURBO INICIADO")
    logger.info("JANELA TURBO (08:55-10:30): Coletor a cada %ss", INTERVALO_TURBO_SEG)
    logger.info("JANELA NORMAL (10:31-17:55): Coletor a cada %ss", INTERVALO_NORMAL_SEG)
    logger.info("PIPELINE COMPLETO: Assincrono a cada 5 minutos")
    logger.info("MT5 ESTRANGEIRO: Sob demanda (one-shot)")
    logger.info("============================================================")

    if once:
        logger.info("[--once] Rodando ciclo unico...")
        try:
            atualizar_coletor_estrangeiro(forcar=True)
            subprocess.run([sys.executable, SCRIPT_COLETOR], check=True)
            subprocess.run([sys.executable, SCRIPT_PIPELINE], check=True)
            logger.info("[--once] Ciclo unico concluido.")
        except subprocess.CalledProcessError as e:
            logger.error("Erro na execucao (--once): %s", e)
            sys.exit(e.returncode or 1)
        return

    try:
        while True:
            inicio_ciclo = time.time()
            agora = datetime.now()
            hora_atual = agora.time()

            if processo_pipeline_atual is not None and processo_pipeline_atual.poll() is not None:
                rc = processo_pipeline_atual.returncode
                if rc != 0:
                    logger.warning("main_pipeline.py encerrou com codigo %s (veja %s)", rc, LOG_PIPELINE)
                processo_pipeline_atual = None
                _fechar_log_pipeline()

            if agora.weekday() >= 5:
                print(f"[{agora.strftime('%H:%M:%S')}] Fim de semana. Aguardando...   ", end="\r")
                time.sleep(30)
                continue

            # Garante snapshot fresco do MT5 Estrangeiro em sequência antes do Coletor.py
            atualizar_coletor_estrangeiro(forcar=False)

            if HORA_INICIO_TURBO <= hora_atual <= HORA_FIM_TURBO:
                intervalo = INTERVALO_TURBO_SEG
                modo = "TURBO-10s"
            elif HORA_FIM_TURBO < hora_atual <= HORA_FIM_OPERACAO:
                intervalo = INTERVALO_NORMAL_SEG
                modo = "PREGAO-30s"
            else:
                intervalo = INTERVALO_FORA_SEG
                modo = "STANDBY-5m"

            try:
                logger.info("[%s] Rodando Coletor.py...", modo)
                subprocess.run([sys.executable, SCRIPT_COLETOR], check=True)

                agora_ts = time.time()
                if (agora_ts - ultimo_disparo_pipeline_ts) >= 300:
                    disparar_pipeline_async()
                    ultimo_disparo_pipeline_ts = agora_ts

            except Exception as e:
                logger.error("Erro na execucao: %s", e)

            tempo_gasto = time.time() - inicio_ciclo
            espera = max(1.0, intervalo - tempo_gasto)
            time.sleep(espera)

    except KeyboardInterrupt:
        logger.info("Encerrando Agendador...")
    finally:
        encerrar_pipeline_atual()


if __name__ == "__main__":
    _parser = argparse.ArgumentParser()
    _parser.add_argument("--once", action="store_true", help="Executa 1 ciclo imediato")
    _args = _parser.parse_args()
    iniciar_agendador(once=_args.once)
