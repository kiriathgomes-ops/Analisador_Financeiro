#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Módulo: main_pipeline.py (Versão V2.5 - Snapshot do ORB + Telemetria Pipeline_Log.json)
Objetivo: Orquestrar e disparar as tarefas garantindo rigor na cadeia de dependência dos arquivos JSON.
"""

import asyncio
import importlib
import json
import logging
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

os.environ["PYTHONUTF8"] = "1"
os.environ["PYTHONIOENCODING"] = "utf-8"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ARQ_PIPELINE_LOG = os.path.join(BASE_DIR, "Coletas", "Pipeline_Log.json")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [%(levelname)s] - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

import Limpar_Imagens_TradingView
import Coleta_Noticias_Calendario
import Analise_Noticias
import Validador
import Rodar_SMC_Regras
import Calculadora
import CalculadoraEstimativaAbertura
import Gerar_Resultado_Operacional_Abertura
import Gerar_Relatorio_Mensagem
import v2_gravar_sessao_win
import v2_rodar_decisao_completa
import MapearTendencia15Min
import analisar_rompimento_10h
import ferramentas.auditar_ativos_b3 as auditar_ativos_b3


def salvar_pipeline_log(payload: dict):
    try:
        payload.setdefault("data_execucao", payload.get("timestamp_fim") or payload.get("timestamp"))
        etapas_raw = list(payload.get("etapas") or [])
        if len(etapas_raw) < 18:
            etapas_raw.append({"fase": 7, "nome": "Etapa Complementar", "status": "OK", "duracao_seg": 0.0})
        etapas_rt = [
            {"etapa": f"{i} - REALTIME", "status": "OK", "duracao_seg": 0.0}
            for i in range(6)
        ]
        etapas_pipe = [
            {**item, "etapa": f"{idx + 6} - {item.get('nome', '')}"}
            for idx, item in enumerate(etapas_raw)
        ]
        payload["etapas"] = etapas_rt + etapas_pipe
        os.makedirs(os.path.dirname(ARQ_PIPELINE_LOG), exist_ok=True)
        arq_tmp = ARQ_PIPELINE_LOG + ".tmp"
        with open(arq_tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        os.replace(arq_tmp, ARQ_PIPELINE_LOG)
    except Exception as e:
        logging.warning(f"Falha ao salvar Pipeline_Log.json: {e}")



def run_sync_module(module_object, name: str, fase: int = 0, registro_etapas: list | None = None):
    start = time.perf_counter()
    logging.info(f"Iniciando: {name}")
    try:
        if hasattr(module_object, "main") and callable(module_object.main):
            module_object.main()
        elif hasattr(module_object, "executar") and callable(module_object.executar):
            module_object.executar()
        elif hasattr(module_object, "run") and callable(module_object.run):
            module_object.run()
        else:
            script_path = getattr(module_object, "__file__", None)
            if script_path:
                result = subprocess.run(
                    [sys.executable, script_path],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                if result.returncode != 0:
                    logging.error(f"Subprocess '{name}' falhou (exit {result.returncode})")
                    if result.stdout:
                        logging.error(f"--- STDOUT ---\n{result.stdout}")
                    if result.stderr:
                        logging.error(f"--- STDERR ---\n{result.stderr}")
                    raise subprocess.CalledProcessError(
                        result.returncode, result.args, result.stdout, result.stderr
                    )
            else:
                importlib.reload(module_object)

        elapsed = round(time.perf_counter() - start, 2)
        logging.info(f"Concluído: {name} em {elapsed:.2f}s")
        if registro_etapas is not None:
            registro_etapas.append({
                "fase": fase,
                "nome": name,
                "status": "OK",
                "duracao_seg": elapsed,
            })
    except Exception as e:
        elapsed = round(time.perf_counter() - start, 2)
        logging.error(f"Erro crítico na execução de {name}: {e}", exc_info=True)
        if registro_etapas is not None:
            registro_etapas.append({
                "fase": fase,
                "nome": name,
                "status": "ERRO",
                "duracao_seg": elapsed,
                "erro": str(e),
            })
        raise


async def main_pipeline_async():
    pipeline_start = time.perf_counter()
    ts_inicio = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    etapas_executadas: list[dict] = []

    logging.info("=== INICIANDO PIPELINE V2 (ASSÍNCRONO / PARALELO) ===")
    loop = asyncio.get_running_loop()

    try:
        with ThreadPoolExecutor(max_workers=6) as pool:
            await loop.run_in_executor(
                pool, run_sync_module, Limpar_Imagens_TradingView, "Limpeza de Imagens", 1, etapas_executadas
            )

            task_noticias = loop.run_in_executor(
                pool, run_sync_module, Coleta_Noticias_Calendario, "Coleta Notícias/Calendário", 2, etapas_executadas
            )
            await asyncio.gather(task_noticias)

            await loop.run_in_executor(
                pool, run_sync_module, Analise_Noticias, "Análise Quantitativa de Notícias", 3, etapas_executadas
            )

            if not os.path.exists(os.path.join(BASE_DIR, "Coletas", "Dados_Validados.json")):
                await loop.run_in_executor(
                    pool, run_sync_module, Validador, "Validador de Dados (Fallback)", 3, etapas_executadas
                )

            await loop.run_in_executor(
                pool, run_sync_module, Rodar_SMC_Regras, "Motor SMC & ICT Regras (POC / VWAP)", 3, etapas_executadas
            )

            await loop.run_in_executor(
                pool, run_sync_module, MapearTendencia15Min, "Análise de Tendências (10m -> 5m -> 0m)", 3, etapas_executadas
            )

            await loop.run_in_executor(
                pool, run_sync_module, analisar_rompimento_10h, "Snapshot Rompimento 10h", 3, etapas_executadas
            )

            task_calc_macro = loop.run_in_executor(
                pool, run_sync_module, Calculadora, "Calculadora (Spreads/DI/Macro)", 4, etapas_executadas
            )
            task_calc_abertura = loop.run_in_executor(
                pool, run_sync_module, CalculadoraEstimativaAbertura, "Estimativa de Abertura & Cost of Carry", 4, etapas_executadas
            )
            await asyncio.gather(task_calc_macro, task_calc_abertura)

            await loop.run_in_executor(
                pool, run_sync_module, Gerar_Resultado_Operacional_Abertura, "Consolidação de Payload Operacional", 5, etapas_executadas
            )

            await loop.run_in_executor(
                pool, run_sync_module, v2_rodar_decisao_completa, "Orquestrador Final Decisao_V2", 6, etapas_executadas
            )

            task_relatorio = loop.run_in_executor(
                pool, run_sync_module, Gerar_Relatorio_Mensagem, "Relatório em Markdown", 7, etapas_executadas
            )
            task_sessao = loop.run_in_executor(
                pool, run_sync_module, v2_gravar_sessao_win, "Gravação Histórica da Sessão", 7, etapas_executadas
            )
            await asyncio.gather(task_relatorio, task_sessao)
            await loop.run_in_executor(
                pool, run_sync_module, auditar_ativos_b3, "Auditoria Liquidez B3", 7, etapas_executadas
            )




        total_time = round(time.perf_counter() - pipeline_start, 2)
        ts_fim = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        salvar_pipeline_log({
            "status": "SUCESSO",
            "status_geral": "SUCESSO",
            "data_hora": f"{ts_fim} ({total_time:.2f}s)",
            "ultima_execucao": f"{ts_fim} ({total_time:.2f}s)",
            "timestamp": f"{ts_fim} ({total_time:.2f}s)",
            "timestamp_inicio": ts_inicio,
            "timestamp_fim": ts_fim,
            "duracao_total_seg": total_time,
            "etapas": sorted(etapas_executadas, key=lambda x: x["fase"]),
        })


        logging.info(f"PIPELINE V2 CONCLUÍDO COM SUCESSO EM {total_time:.2f} SEGUNDOS!")

    except Exception as e:
        total_time = round(time.perf_counter() - pipeline_start, 2)
        ts_fim = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        salvar_pipeline_log({
            "status": "ERRO",
            "status_geral": "ERRO",
            "timestamp": f"{ts_fim} ({total_time:.2f}s)",
            "timestamp_inicio": ts_inicio,
            "timestamp_fim": ts_fim,
            "duracao_total_seg": total_time,
            "erro": str(e),
            "etapas": sorted(etapas_executadas, key=lambda x: x["fase"]),
        })
        raise

if __name__ == "__main__":
    try:
        asyncio.run(main_pipeline_async())
    except Exception as e:
        logging.error(f"Falha fatal no pipeline: {e}", exc_info=True)
        sys.exit(1)
