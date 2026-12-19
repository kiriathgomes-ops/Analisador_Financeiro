# Documentação Técnica — `Coleta_Noticias_Calendario.py`

> **Módulo:** Coletor de Calendário Econômico (TradingView API)
> **Status da auditoria:** Auditado, corrigido e validado lado a lado (`Coleta_Noticias_Calendario.py` vs. `Coleta_Noticias_Calendario copy.py`)
> **Localização:** `E:\ProjetosPython\Analisador_Financeiro\Coleta_Noticias_Calendario.py`

## 1. Papel e Fluxo
Consulta a API pública de calendário econômico do TradingView para `BR` (`BRL`) e `US` (`USD`), aplica classificação por importância e palavras-chave (2 e 3 estrelas), converte horários para Brasília (`BRT`, UTC-3) e grava dois arquivos em `Coletas/`:
- `Noticias_Calendario_0900.json`: alerta específico para eventos brasileiros de 3 estrelas às `09:00`.
- `Noticias_Calendario.json`: lista consolidada de eventos de 2 e 3 estrelas.

## 2. Parâmetros e Execução
- Suporta `--data YYYY-MM-DD` ou argumento posicional; sem argumento, usa a data atual em `BRT`.
- Integra-se opcionalmente ao `COLETAS_DIR` definido em `config.py`, com fallback para `BASE_DIR/Coletas`.

## 3. Correções Aplicadas
- **Escrita atômica com PID (`_salvar_json_atomico`):** Gravação em `{caminho}.{pid}.tmp` + `os.replace` nos dois JSONs de saída.
- **Diagnóstico em `processar_eventos`:** Substituição do `except Exception: continue` silencioso por `logger.warning` com o título do evento.
- **Fuso horário consistente:** Conversão via `astimezone(BRT)` após normalização explícita de UTC.

## 4. Resultado da Validação (19/12/2026)
- Execuções original e editada alinhadas: `0` eventos brutos no sábado, `Alerta 3 Estrelas BR às 09:00 : NÃO 🟢` e ambos os JSONs atualizados sem regressão.