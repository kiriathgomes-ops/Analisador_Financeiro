# Documentação Técnica — `Validador.py`

> **Módulo:** Fase 3 — Validação, sanitização e padronização de ativos  
> **Status da auditoria:** Auditado, corrigido e validado (38/38 aprovados, sem regressão vs. original)  
> **Localização:** `E:\ProjetosPython\Analisador_Financeiro\Validador.py`

## 1. Papel e Fluxo
Lê `FILE_ROM0` (`Coleta_rom-0.json`), aplica `validar_item()` com mapeamento de `MAPEAMENTO_TICKERS` do `config.py`, separa aprovados e rejeições e grava `FILE_VALIDADOS` (`Dados_Validados.json`).

## 2. Schema de Saída
- `metadata_validacao`: `timestamp_validacao`, `arquivo_origem`, `total_recebidos`, `total_aprovados`, `total_rejeitados`.
- `ativos_validados`: lista de dicts sanitizados (`ativo_id`, `ticker_original`, `fonte`, `timestamp_coleta`, `close`, `previous_close`, `open`, `high`, `low`, `change_percent`, `volume`, `change_daily`, `premarket_change`, `premarket_close` e extras numéricos opcionais).
- `relatorio_rejeicoes`: lista de `{ativo, motivo}`.

## 3. Correções Aplicadas
- Escrita atômica com PID (`{FILE_OUTPUT}.{pid}.tmp`) antes de `os.replace`.
- `_to_float_safe()` rejeita `bool` e valores não-finitos (`NaN`/`inf`).
- Tratamento com `logger.warning` e retorno limpo em falhas de leitura/gravação.