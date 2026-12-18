# ============================================================
# ARQUIVO: Agendador.py (Modo Turbo + Daemon MT5 Estrangeiro)
# ============================================================
import argparse
import os
import subprocess
import sys
import time
from datetime import datetime, time as dt_time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPT_PIPELINE = os.path.join(BASE_DIR, "main_pipeline.py")
SCRIPT_COLETOR = os.path.join(BASE_DIR, "Coletor.py")
SCRIPT_ESTRANGEIRO = os.path.join(BASE_DIR, "Coletor_Estrangeiro_CMvA.py")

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
processo_estrangeiro_atual = None


def garantir_coletor_estrangeiro() -> None:
    """Garante que o daemon Coletor_Estrangeiro_CMvA.py esteja ativo em segundo plano."""
    global processo_estrangeiro_atual
    if not os.path.exists(SCRIPT_ESTRANGEIRO):
        return

    if processo_estrangeiro_atual is None or processo_estrangeiro_atual.poll() is not None:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Subindo daemon MT5 Estrangeiro em segundo plano...")
        processo_estrangeiro_atual = subprocess.Popen(
            [sys.executable, SCRIPT_ESTRANGEIRO],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # Pequena pausa na primeira subida para gerar o JSON inicial antes do Coletor.py
        time.sleep(2.5)


def encerrar_daemon_estrangeiro() -> None:
    """Encerra o processo filho do coletor estrangeiro de forma limpa ao sair."""
    global processo_estrangeiro_atual
    if processo_estrangeiro_atual is not None and processo_estrangeiro_atual.poll() is None:
        processo_estrangeiro_atual.terminate()
        try:
            processo_estrangeiro_atual.wait(timeout=5)
        except Exception:
            processo_estrangeiro_atual.kill()


def iniciar_agendador(once: bool = False):
    global ultimo_disparo_pipeline_ts, processo_pipeline_atual

    print("============================================================")
    print("AGENDADOR TURBO INICIADO")
    print(f"JANELA TURBO (08:55-10:30): Coletor a cada {INTERVALO_TURBO_SEG}s")
    print(f"JANELA NORMAL (10:31-17:55): Coletor a cada {INTERVALO_NORMAL_SEG}s")
    print("PIPELINE COMPLETO: Assincrono a cada 5 minutos")
    print("DAEMON MT5 ESTRANGEIRO: Monitorado automaticamente")
    print("============================================================")

    if once:
        print(f"\n[{datetime.now().strftime('%H:%M:%S')}] [--once] Rodando ciclo unico...")
        try:
            garantir_coletor_estrangeiro()
            subprocess.run([sys.executable, SCRIPT_COLETOR], check=True)
            subprocess.run([sys.executable, SCRIPT_PIPELINE], check=True)
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Ciclo unico concluido.")
        except subprocess.CalledProcessError as e:
            print(f"Erro na execucao: {e}")
        finally:
            encerrar_daemon_estrangeiro()
        return

    try:
        while True:
            inicio_ciclo = time.time()
            agora = datetime.now()
            hora_atual = agora.time()

            if agora.weekday() >= 5:
                print(f"[{agora.strftime('%H:%M:%S')}] Fim de semana. Aguardando...   ", end="\r")
                time.sleep(30)
                continue

            # Mantém o coletor estrangeiro vivo em processo isolado antes de rodar o Coletor.py
            garantir_coletor_estrangeiro()

            # Define o intervalo dinâmico de coleta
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
                print(f"[{agora.strftime('%H:%M:%S')}] [{modo}] Rodando Coletor.py...")
                subprocess.run([sys.executable, SCRIPT_COLETOR], check=True)

                # Dispara o pipeline baseado em TEMPO (a cada 300 segundos)
                agora_ts = time.time()
                if (agora_ts - ultimo_disparo_pipeline_ts) >= 300:
                    if processo_pipeline_atual is None or processo_pipeline_atual.poll() is not None:
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] Disparando main_pipeline.py em paralelo...")
                        processo_pipeline_atual = subprocess.Popen(
                            [sys.executable, SCRIPT_PIPELINE],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL
                        )
                        ultimo_disparo_pipeline_ts = agora_ts
                    else:
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] ⚠️ Pipeline anterior ainda rodando. Pulando...")

            except Exception as e:
                print(f"Erro na execucao: {e}")

            # Desconta o tempo gasto pelo Coletor para manter o ritmo exato
            tempo_gasto = time.time() - inicio_ciclo
            espera = max(1.0, intervalo - tempo_gasto)
            time.sleep(espera)

    except KeyboardInterrupt:
        print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Encerrando Agendador...")
    finally:
        encerrar_daemon_estrangeiro()


if __name__ == "__main__":
    _parser = argparse.ArgumentParser()
    _parser.add_argument("--once", action="store_true", help="Executa 1 ciclo imediato")
    _args = _parser.parse_args()
    iniciar_agendador(once=_args.once)
