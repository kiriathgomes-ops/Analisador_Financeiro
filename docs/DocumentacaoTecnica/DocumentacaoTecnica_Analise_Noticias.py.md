# Documentação Técnica — `Analise_Noticias.py`

> **Módulo:** Compilador Quantitativo de Impacto Macro — v2.5
> **Status da auditoria:** Auditado, corrigido e validado lado a lado (`Analise_Noticias.py` vs. `Analise_Noticias copy.py`)
> **Localização:** `E:\ProjetosPython\Analisador_Financeiro\Analise_Noticias.py`

## 1. Papel e Regras de Risco
Consome `FILE_NOTICIAS_CALENDARIO` (aceitando `calendario_eventos.eventos` ou `eventos`), aplica `PESO_ESTRELAS` do `config.py`, agrega pontuações por horário e avalia:
- Alerta de evento brasileiro (`BRL`) de 3 estrelas às `09:00`.
- Eventos de 3 estrelas em outros horários.
- Concentração de 2 ou mais eventos de 2 estrelas no mesmo slot.
- `risco_abertura_WIN` quando `impacto_total >= 10`.
- Classificação global e por slot: `EXTREMO` (>= 15), `ALTO` (>= 9), `ATENÇÃO` (>= 4) e `BAIXO` (< 4).

## 2. Saída e Fallback
- Grava `FILE_NOTICIAS_IMPACTO` (`Coletas/Noticias_Impacto_Dia.json`) preservando `metadata`, `resumo`, `alertas` e `horarios`.
- Em ausência do calendário bruto ou falha crítica, grava payload neutro (`BAIXO`) para não interromper o `main_pipeline.py`.

## 3. Correções Aplicadas
- **Escrita atômica com PID (`_salvar_json_atomico`):** Aplicada no fallback de arquivo ausente, na gravação principal e no tratamento de exceção crítica.
- **Coerção segura (`_to_int_safe`):** Evita que um campo `importancia` inválido derrube o processamento do lote.
- **Logging estruturado:** Registro de avisos e erros críticos via `logging` mantendo o schema JSON.

## 4. Resultado da Validação (19/12/2026)
- Execuções original e editada alinhadas: `0 pontos`, classificação `BAIXO`, `Risco de Abertura WIN : 🟢 SEGURO` e `Noticias_Impacto_Dia.json` atualizado.