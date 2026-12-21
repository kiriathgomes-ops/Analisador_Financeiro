# Documentação Técnica — `Coletor_MT5_v2_2.py`

> **Módulo:** Coletor MetaTrader 5 B3 (Mini Índice, Mini Dólar e DI Futuro)
>
> **Status da auditoria:** ⚠️ Revisado contra o código (`Coletor_MT5_v2_2.py`) — divergências menores corrigidas na doc
>
> **Localização:** `E:\ProjetosPython\Analisador_Financeiro\Coletor_MT5_v2_2.py`

## 1. O que é e Papel na Arquitetura

O `Coletor_MT5_v2_2.py` coleta **ao vivo** via IPC os contratos futuros vigentes da B3 diretamente no terminal MetaTrader 5 da **Genial Investimentos**. Não possui loop próprio: pode ser executado diretamente ou importado pelo `Coletor.py` com `manter_aberto=True` para reaproveitar a sessão IPC na leitura das ações B3.

## 2. O que Coleta e De Onde Coleta

- **Fonte:** Terminal MetaTrader 5 da Genial Investimentos (`path=CAMINHO_MT5_GENIAL`, importado de `config.py` com fallback hardcoded e `logger.warning`).
- **Ativos (`ATIVOS`):**
  - **`WIN`** (`Mini Índice B3`) — critério `expiracao` + regra de migração (`RAZAO_MIGRACAO_WIN = 3.0`).
  - **`WDO`** (`Mini Dólar B3`) — critério `expiracao`.
  - **`DI1`** (`DI Futuro B3`) — critério `volume`.
- **Campos extraídos por ativo:** `ativo`, `descricao`, `contrato_principal`, `timestamp`, `bid`, `ask`, `last`, `volume`, `spread`, OHLC `D1` (`open`, `high`, `low`, `close`, `volume_d1`), `prev_close`, `change_percent`, `session_close`, `preco_teorico`, `vencimento`, `market_book` (`disponivel`, `quantidade_niveis`, `bids`, `asks`), `contratos_vigentes` e `status`.

## 3. Como Funciona (Fluxo Top-Down)

1. **`main()` / `executar_coleta_mt5_v2(manter_aberto=False)`**: ponto de entrada. Se `conectar_mt5()` retornar `False`, devolve `{"versao_coletor": "2.2", "timestamp": ..., "mt5": {"conectado": False}, "ativos": {}, "status": "OFFLINE"}`.
2. **`conectar_mt5()`**: executa `mt5.initialize(path=CAMINHO_MT5_GENIAL)`, verifica `terminal_info().connected`, lê `account_info()` e `version()`. Se desconectado, tenta `mt5.shutdown()` e retorna `False`.
3. **`selecionar_contrato(prefixo, criterio)`**:
   - Chama **`obter_contratos(prefixo)`** em 3 estágios:
     1. Filtro rápido por grupo (`{prefixo}*`, `*{prefixo}*`).
     2. Candidatos explícitos (meses B3 `FGHJKMNQUVXZ` + ano atual/próximo + `WIN$`/`WDO$`/`DI1F27..29`).
     3. Fallback completo via `mt5.symbols_get()`.
   - Filtra opções (`C`/`P`), símbolos com `$`/`@`, vencidos ou sem preço (`bid`, `ask` e `last` `<= 0`).
   - Ordena por `expiracao` ou `_volume_efetivo` (`session_volume` ou `volume`).
   - Para `WIN`, aplica **`_aplicar_regra_migracao()`** com **`_volume_d1_para_migracao()`** (`RAZAO_MIGRACAO_WIN = 3.0`).
4. **`coletar_ativo(nome_ativo, configuracao)`**:
   - Lê tick (`symbol_info_tick`), barras D1 (`copy_rates_from_pos(..., TIMEFRAME_D1, 0, 3)`), `prev_close` via `symbol_info().session_close` (com fallback para `rates[-2]["close"]` / índice `[4]`) e calcula `change_percent`.
   - Chama **`obter_preco_teorico(nome)`** (descarta `<= 0` ou `> 9999999`, incluindo sentinela `INT64_MIN`).
   - Chama **`obter_book(nome)`** (`market_book_add` → `market_book_get` → `market_book_release`).
5. **`salvar_json(dados)`**:
   - Escreve atomicamente via **`_escrever_json_atomico()`** (`{caminho}.{os.getpid()}.tmp` + `os.replace`).
   - Dispara **`_rotacionar_historico()`** compactando arquivos com mais de `DIAS_RETENCAO_RAW = 7` dias em `Coletas/Historico_MT5/arquivo/YYYY-MM.zip`.
6. **Encerramento:** no `finally`, chama `mt5.shutdown()` apenas quando `manter_aberto=False`.

## 4. Rastreabilidade de Dependências e Fluxo de I/O

- **Imports:** `config.py` (`CAMINHO_MT5_GENIAL`), `MetaTrader5`, `json`, `logging`, `os`, `datetime` (e `zipfile`, `glob`, `timedelta` dentro de `_rotacionar_historico`).
- **Leitura externa:** não lê JSONs de outros módulos.
- **Saídas:**
  - Atual: `Coletas/Dados_MT5_v2_2.json`
  - Histórico bruto: `Coletas/Historico_MT5/MT5_v2_2_YYYYMMDD_HHMMSS_ffffff.json`
  - Arquivo compactado (rotação > 7 dias): `Coletas/Historico_MT5/arquivo/YYYY-MM.zip`
- **Consumidor downstream:** `Coletor.py` via `executar_coleta_mt5_v2(manter_aberto=True)`.

## 5. Schema JSON de Saída (`Dados_MT5_v2_2.json`)

```json
{
  "versao_coletor": "2.2",
  "timestamp": "YYYY-MM-DDTHH:MM:SS.mmm",
  "mt5": {
    "conectado": true,
    "versao": [500, 6410, "12 Dec 2026"]
  },
  "ativos": {
    "WIN": {
      "ativo": "WIN",
      "descricao": "Mini Índice B3",
      "contrato_principal": "WING27",
      "timestamp": "YYYY-MM-DDTHH:MM:SS.mmm",
      "bid": 0.0,
      "ask": 0.0,
      "last": 0.0,
      "volume": 0.0,
      "spread": 0.0,
      "open": 0.0,
      "high": 0.0,
      "low": 0.0,
      "close": 0.0,
      "volume_d1": 0.0,
      "prev_close": 0.0,
      "change_percent": 0.0,
      "session_close": 0.0,
      "preco_teorico": null,
      "vencimento": null,
      "market_book": { "disponivel": false, "quantidade_niveis": 0, "bids": [], "asks": [] },
      "contratos_vigentes": [],
      "status": "OK"
    },
    "WDO": {},
    "DI1": {}
  },
  "status": "OK"
}
```

## 6. Tratamento de Erros e Blindagens Aplicadas

- **Isolamento multi-terminal:** `mt5.initialize(path=CAMINHO_MT5_GENIAL)` evita anexo acidental a outro terminal MT5.
- **Escrita atômica:** `{caminho}.{os.getpid()}.tmp` + `os.replace`.
- **Retorno em exceção:** `executar_coleta_mt5_v2` devolve `status: "ERRO"` com `"erro": str(erro)` e `ativos` parciais.
- **Logging (`logger.warning` — 9 chamadas no código):**
  1. Fallback de `CAMINHO_MT5_GENIAL`
  2. `mt5.shutdown()` sem conexão em `conectar_mt5`
  3. Conversão de `expiration_time` em `_monta_info`
  4. `symbols_get(group=...)` em `obter_contratos`
  5. Leitura de `price_theoretical` em `obter_preco_teorico`
  6. Fallback de OHLC por índice em `coletar_ativo`
  7. Fallback de `prev_close` por índice em `coletar_ativo`
  8. Leitura de `mtime` em `_rotacionar_historico`
  9. Erro inesperado e `market_book_release` em `obter_book`

## 7. Pontos de Atenção (Observações Forenses)

1. **`_volume_d1_para_migracao`:** lê `rates[-1]` apesar do comentário mencionar barra fechada anterior.
2. **`DI1` por volume:** monitorar eleição de vencimento em pregão aberto.
3. **Precisão IEEE 754:** `spread = ask - bid` sem arredondamento.
4. **Handlers de log:** dependem do processo chamador (`Coletor.py` / `Agendador.py`).

## 8. Evidência de Validação Real (Registro Externo)

- Manter apenas o último log/snapshot de execução real anexado à revisão (não inferível apenas pelo código-fonte).