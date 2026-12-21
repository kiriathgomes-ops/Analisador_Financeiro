# Documentação Técnica — `_london_levels.py`

> **Módulo:** Cálculo e Exportação de Níveis da Sessão de Londres (US500)
>
> **Status da auditoria:** ✅ Revisado diretamente contra o código (`_london_levels.py`)
>
> **Localização:** `E:\ProjetosPython\Analisador_Financeiro\_london_levels.py`

## 1. O que é e Papel na Arquitetura

O `_london_levels.py` processa os arquivos de candles do `US500` em `Coletas/cache/`, calcula os níveis da janela de Londres (`04:00–09:00` BRT) por pregão e por timeframe (`5m`, `15m`, `1m`), e exporta o cache consolidado `cache/london_levels_win_us500.json` de forma atômica.

## 2. O que Lê e De Onde Lê

* **Execução direta (`__main__`):** varre `Coletas/cache/` com o padrão `candles_US500_*.*` (suportando `.parquet`, `.feather`, `.csv` e `.json`).
* **Saída:** `cache/london_levels_win_us500.json`.
* **Fuso horário:** `America/Sao_Paulo` (`BRT_TZ`).
* **Janela padrão:** `start_time=04:00`, `end_time=09:00` (`inclusive_end=False` por padrão).

## 3. Como Funciona (Fluxo Top-Down)

1. **`LondonSessionLevels` (dataclass frozen):** estrutura imutável com `session_date`, `window_start`, `window_end`, `london_high`, `london_low`, `london_mid`, `london_range`, `candle_count`, `first_timestamp`, `last_timestamp`, `status` (`"ok"` | `"empty_window"` | `"missing_columns"`) e `source_file`.
2. **`_normalize_timestamp_column(df)`**:
   * Aceita `DatetimeIndex` ou colunas `("time", "timestamp", "datetime", "date", "hora")`.
   * Se numérico, detecta unidade `"ms"` (`max > 1e12`) ou `"s"` em UTC; senão converte via `pd.to_datetime(..., errors="coerce")`.
   * Localiza ou converte para `America/Sao_Paulo`.
3. **`_resolve_ohlc_columns(df)`**: localiza máxima em `("high", "max", "máxima", "High")` e mínima em `("low", "min", "mínima", "Low")`.
4. **`_infer_timeframe(path)`**: extrai o timeframe (`1m`, `5m`, `15m`, `30m`, `60m`, `h1`, `d1`) a partir do nome do arquivo; senão retorna `"unknown"`.
5. **`_load_candle_file(path)`**: carrega Parquet, Feather, CSV ou JSON (aceitando lista direta ou dict com chaves `"candles"`, `"data"`, `"rates"`, `"items"`, ou mapa orientado por índice).
6. **`calcular_london_levels_df(...)`**: filtra o pregão alvo e a janela `[04:00, 09:00)`, calcula `london_high`, `london_low`, `london_mid` (arredondado em 6 casas) e `london_range` (6 casas). Retorna `status="empty_window"` quando não há velas válidas na janela.
7. **`calcular_historico_london_df(...)`**: percorre todas as datas únicas do DataFrame e calcula os níveis diários para cada pregão.
8. **`exportar_london_levels_json(...)`**:
   * Consolida os resultados por timeframe (`by_timeframe`).
   * Para cada data, escolhe o primeiro timeframe com `status == "ok"` seguindo `preferred_timeframes=("5m", "15m", "1m")`.
   * Grava atomicamente via `_write_json_atomic()` (`tempfile.mkstemp` no mesmo diretório + `os.replace`).

## 4. Rastreabilidade de Dependências e Fluxo de I/O

* **Imports:** `json`, `os`, `tempfile`, `dataclasses`, `datetime`, `pathlib`, `typing`, `zoneinfo`, `pandas`.
* **Entrada padrão (`__main__`):** `Coletas/cache/candles_US500_*.*`.
* **Saída padrão (`__main__`):** `cache/london_levels_win_us500.json`.
* **Consumidores downstream:** `_ict_overlays.py` (para plotar `London High`, `London Low` e `London EQ` no `US500`) e `_smoke_test_ict_cache.py`.

## 5. Schema JSON de Saída (`london_levels_win_us500.json`)

```json
{
  "generated_at": "YYYY-MM-DDTHH:MM:SS-03:00",
  "timezone": "America/Sao_Paulo",
  "contracts": {
    "win": "WING27",
    "reference": "US500",
    "alignment": "aligned_win"
  },
  "window": {
    "start": "04:00",
    "end": "09:00"
  },
  "latest_session_date": "YYYY-MM-DD",
  "latest": {
    "active_timeframe": "5m",
    "levels": {
      "london_high": 0.0,
      "london_low": 0.0,
      "london_mid": 0.0,
      "london_range": 0.0
    },
    "status": "ok",
    "source_file": "candles_US500_5m.json",
    "by_timeframe": {
      "5m": {},
      "15m": {},
      "1m": {}
    }
  },
  "daily": {}
}
```

## 6. Tratamento de Erros e Blindagens Aplicadas

* **Escrita atômica segura:** `tempfile.mkstemp` + `os.replace` com limpeza garantida no `finally`, evitando leitura parcial pelo Streamlit.
* **Normalização temporal robusta:** suporta epoch em segundos/milissegundos, strings ISO e índices `DatetimeIndex`, sempre normalizados para BRT.
* **Prioridade de qualidade:** se um arquivo tiver `status != "ok"` e outro do mesmo timeframe tiver `status == "ok"`, o registro `"ok"` prevalece.

## 7. Pontos de Atenção (Observações Forenses)

1. **Rótulo `"alignment": "aligned_win"`:** o payload grava `"aligned_win"` fixo mesmo quando o `__main__` lê os arquivos brutos `candles_US500_*.*`.
2. **Deslocamento de horário do broker:** como a janela `04:00–09:00` depende do timestamp salvo nos arquivos brutos de `US500`, qualquer offset vindo do terminal MT5 reflete diretamente na faixa de Londres calculada.
3. **Status `"missing_columns"`:** citado no comentário da dataclass, mas `_resolve_ohlc_columns()` levanta `KeyError` em vez de retornar um objeto com esse status.