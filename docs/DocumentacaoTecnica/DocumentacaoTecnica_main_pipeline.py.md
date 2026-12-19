# Documentação Técnica — `main_pipeline.py`

> **Módulo:** Orquestrador V2.5 assíncrono/paralelo do pipeline analítico  
> **Status da auditoria:** Auditado, corrigido e validado em execução direta e via `Agendador.py --once`  
> **Localização:** `E:\ProjetosPython\Analisador_Financeiro\main_pipeline.py`

## 1. Papel e Cadeia de Execução
Executa em `asyncio` + `ThreadPoolExecutor(max_workers=6)` as etapas analíticas e de saída sobre os artefatos coletados:
1. `Limpar_Imagens_TradingView`
2. `Coleta_Noticias_Calendario`
3. `Analise_Noticias`
4. Fallback de `Validador` (apenas se `Dados_Validados.json` não existir)
5. `Rodar_SMC_Regras`
6. `MapearTendencia15Min`
7. `analisar_rompimento_10h`
8. Paralelo: `Calculadora` + `CalculadoraEstimativaAbertura`
9. `Gerar_Resultado_Operacional_Abertura`
10. `v2_rodar_decisao_completa`
11. Paralelo: `Gerar_Relatorio_Mensagem` + `v2_gravar_sessao_win`
12. `ferramentas.auditar_ativos_b3`

## 2. Telemetria e Saídas
- Grava `Coletas/Pipeline_Log.json` via `{ARQ_PIPELINE_LOG}.{pid}.tmp` + `os.replace`.
- Atualiza artefatos como `Relatorio_Executivo.md`, `snapshot_rompimento_10h.txt` e `Coletas/Historico_Aberturas/YYYY-MM-DD.json`.

## 3. Correções Aplicadas e Backlog
- Escrita atômica com PID em `salvar_pipeline_log()`.
- Remoção da `"Etapa Complementar"` sintética quando `len(etapas_raw) < 18`.
- `timeout=120` no fallback de `subprocess.run` em `run_sync_module()`.
- *Backlog conhecido:* `Rodar_SMC_Regras` reportou `WIN$` não encontrado no MT5 (`smc_stale`) durante a validação fora do pregão.