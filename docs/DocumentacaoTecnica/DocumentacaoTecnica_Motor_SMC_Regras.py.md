# Documentação Técnica — `Motor_SMC_Regras.py`

> **Módulo:** Motor de regras SMC/ICT sem IA — Versão 3.5  
> **Status da auditoria:** Auditado, corrigido e validado em execução multi-TF  
> **Localização:** `E:\ProjetosPython\Analisador_Financeiro\Motor_SMC_Regras.py`

## 1. Papel e Comportamento
Processa listas/DataFrames de candles OHLCV para identificar estrutura de mercado segundo Smart Money Concepts (SMC) e ICT sem dependência de LLM:
- **Níveis institucionais (`calcular_poc_vwap`):** POC e VWAP do pregão anterior com `tick_size` por ativo (`WIN: 5.0`, `WDO: 0.5`).
- **Estrutura (`detectar_swings`, `detectar_bos_choch`):** Swings (`HIGH`, `LOW`, `HIGH_EQ`, `LOW_EQ`), `BOS`, `CHOCH` e `bias_direcional` (`ALTA`, `BAIXA`, `LATERAL`).
- **Zonas e liquidez (`detectar_fvg`, `detectar_order_blocks`, `detectar_liquidez`):** FVGs abertos/preenchidos, Order Blocks validados por expansão/BOS/CHOCH e deduplicados, além de pools de liquidez `BSL`/`SSL`.
- **Plano operacional (`calcular_entrada_stop_alvos`, `calcular_confianca`):** Sugestão de entrada, stop (com piso mínimo e ATR), alvos com `rr_minimo = 1.5`, score de confiança (`0–100`) e checagem de divergência macro em `Metricas_Calculadas.json`.
- **Stale detection (`_calcular_stale`):** Marca `stale = True` (`candle_antigo` / `sem_candles`) quando o último candle ultrapassa `stale_idade_max_min = 15.0`.

## 2. Entradas e Saídas
- **Entrada:** Candles via `analisar_smc(dados_candles, ativo, timeframe, config)` ou coleta direta MT5 via `carregar_mt5()`.
- **Saída principal:** `Coletas/AnaliseGraficaSMC_Regras.json` (ou caminho customizado via `salvar_resultado()`).
- **Histórico opcional (`--historico`):** Cópias em `Coletas/Historico_SMC/SMC_YYYYMMDD_HHMMSS.json`.

## 3. Correções Aplicadas (v3.5)
- **Conversão de fuso em `carregar_mt5`:** Substituição de `.replace(tzinfo=BRT)` por `.astimezone(BRT)` no timestamp UTC dos candles.
- **Resolução do contrato vigente (`_contrato_vigente_mt5` / `_candidatos_simbolo`):** Prioriza `ativos.WIN.contrato_principal` (ex.: `WING27`) lido de `Coletas/Dados_MT5_v2_2.json` antes de testar símbolos contínuos (`WIN$`, `WIN$N`, `WIN@N`, `WIN`, `WINc`) e vencimentos.
- **Escrita atômica com PID (`salvar_resultado`):** Gravação em `{caminho.name}.{pid}.tmp` + `os.replace` tanto no arquivo principal quanto no histórico.
- **Guarda numérica (`_to_float`):** Rejeita `bool` e valores não finitos (`NaN`/`inf`).