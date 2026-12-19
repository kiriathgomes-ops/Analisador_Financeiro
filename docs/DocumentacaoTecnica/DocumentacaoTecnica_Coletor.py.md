# Documentação Técnica — `Coletor.py`

> **Módulo:** Coletor Turbo v2.9.6 (HTTP Paralelo + MT5 Genial + Integração MT5 Estrangeiro)  
> **Status da auditoria:** Auditado, corrigido e validado (38/38 aprovados, sem regressão vs. original)  
> **Localização:** `E:\ProjetosPython\Analisador_Financeiro\Coletor.py`

## 1. Papel e Comportamento
Executa `executar_pipeline_coleta()` em paralelo (`ThreadPoolExecutor`) e em sequência com o MT5 B3 para consolidar cotações, ajustes, curva DI1, `WIN_FUT`/`WDO_FUT` e ticks congelados fora do pregão.

## 2. Fontes e Etapas
- **Rotação de memória:** `executar_rotacao_memoria(is_ram)` rotaciona a fila `ROM` a cada 120s (ou grava em `Coleta_ram.json` com `--ram`).
- **Coleta paralela:** `coletar_bacen_ptax()`, `coletar_ajuste_brapi()`, `coletar_ajuste_oficial()`, `coletar_tradingview()` e `coletar_finnhub()`.
- **MT5 Estrangeiro:** `coletar_mt5_estrangeiro()` valida frescor por `mtime` contra `MT5_ESTRANGEIRO_STALE_SEG` (30s) e substitui os equivalentes do TV quando válido; caso contrário, mantém fallback TV.
- **MT5 B3 (Genial):** Chama `Coletor_MT5_v2_2.executar_coleta_mt5_v2(manter_aberto=True)`, coleta ações B3 reutilizando a sessão e executa `mt5.shutdown()` no `finally`.
- **Pós-processamento:** Grava `arquivo_destino`, `Coleta_ram.json` (quando não `--ram`), `DadosAtivosUnificados.json` e dispara `Validador.executar_validacao()`.

## 3. Correções Aplicadas
- `_salvar_json_atomico`: arquivo temporário com PID (`{caminho}.{pid}.tmp`) antes de `os.replace`.
- `_descobrir_contrato_win()` / `_descobrir_contrato_wdo()`: remoção dos fallbacks defasados `WINZ26` e `WDOU26`; retorna `None` e pula a consulta BRAPI quando não há contrato vigente no MT5.
- `coletar_finnhub()`: registro explícito de `logger.warning` no `except` em vez de silenciar falhas.