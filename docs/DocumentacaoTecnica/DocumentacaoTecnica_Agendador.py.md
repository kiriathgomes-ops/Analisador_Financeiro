# Documentação Técnica — `Agendador.py`

> **Módulo:** Orquestrador de cadência por janela, coleta one-shot e disparo assíncrono do pipeline  
> **Status da auditoria:** Auditado, corrigido e validado via `python Agendador.py --once`  
> **Localização:** `E:\ProjetosPython\Analisador_Financeiro\Agendador.py`

## 1. Papel e Comportamento
Coordena a atualização sob demanda do `Coletor_Estrangeiro_CMvA.py`, a execução síncrona de `Coletor.py` e o disparo assíncrono de `main_pipeline.py` a cada 300s.

## 2. Janelas e Modos
- **TURBO-10s (`08:55–10:30`):** intervalo de 10s.
- **PREGAO-30s (`10:31–17:55`):** intervalo de 30s.
- **STANDBY-5m (demais horários):** intervalo de 300s.
- **Fim de semana:** pausa de 30s.
- **`--once`:** executa 1 ciclo completo (`atualizar_coletor_estrangeiro(forcar=True)` → `Coletor.py` → `main_pipeline.py`) e propaga código de saída em caso de erro.

## 3. Correções Aplicadas
- Integração com `config.py` (`FILE_MT5_ESTRANGEIRO`, `LOGS_DIR`, `MT5_ESTRANGEIRO_STALE_SEG`) com fallback local.
- Substituição do controle de daemon persistente do estrangeiro por execução one-shot condicionada à idade do JSON.
- Redirecionamento de `stdout`/`stderr` dos subprocessos para `logs/` (`coletor_estrangeiro_agendador.log` e `main_pipeline_agendador.log`) e logging do próprio agendador em `logs/agendador.log`.
- Encerramento limpo de `processo_pipeline_atual` no `finally` ao sair do loop.