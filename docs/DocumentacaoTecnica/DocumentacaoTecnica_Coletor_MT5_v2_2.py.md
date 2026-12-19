# Documentação Técnica — `Coletor_MT5_v2_2.py`

> **Módulo:** Coletor MetaTrader 5 B3 (Mini Índice, Mini Dólar e DI Futuro)
>
> **Status da auditoria:** ✅ Validado em produção (`Coletor_MT5_v2_2.py`)
>
> **Localização:** `E:\ProjetosPython\Analisador_Financeiro\Coletor_MT5_v2_2.py`

## 1. O que é e Papel na Arquitetura

O `Coletor_MT5_v2_2.py` é o módulo responsável por coletar **ao vivo** via IPC os contratos futuros vigentes da B3 diretamente no terminal MetaTrader 5 da **Genial Investimentos**. Ele não possui loop próprio: atua tanto em execução direta quanto importado pelo `Coletor.py` (com `manter_aberto=True` para reaproveitar a sessão IPC na leitura das ações B3).

## 2. O que Coleta e De Onde Coleta

* **Fonte:** Terminal MetaTrader 5 da Genial Investimentos (`path=CAMINHO_MT5_GENIAL`, importado de `config.py` com fallback seguro caso o import falhe).
* **Ativos coletados (`ATIVOS`):**
  * **`WIN`** (`Mini Índice B3`) — critério de seleção: `expiracao` + regra de migração de liquidez (`RAZAO_MIGRACAO_WIN = 3.0`).
  * **`WDO`** (`Mini Dólar B3`) — critério de seleção: `expiracao`.
  * **`DI1`** (`DI Futuro B3`) — critério de seleção: `volume`.
* **Campos extraídos por ativo:** `bid`, `ask`, `last`, `volume`, `spread`, OHLC `D1` (`open`, `high`, `low`, `close`, `volume_d1`), `prev_close` / `session_close`, `change_percent`, `preco_teorico`, `vencimento`, `market_book` (`bids`, `asks`, `quantidade_niveis`, `disponivel`) e lista de `contratos_vigentes`.

## 3. Como Funciona (Fluxo Top-Down)

1. **`main()` / `executar_coleta_mt5_v2(manter_aberto=False)`**: ponto de entrada.
2. **`conectar_mt5()`**: inicializa `mt5.initialize(path=CAMINHO_MT5_GENIAL)`, verifica `terminal_info().connected`, lê `account_info()` e `version()`. Se offline, encerra com `mt5.shutdown()` e retorna dict com `status: "OFFLINE"`.
3. **`selecionar_contrato(prefixo, criterio)`**:
   * Chama **`obter_contratos(prefixo)`** em 3 estágios:
     1. Filtro rápido por grupo (`{prefixo}*`, `*{prefixo}*`).
     2. Candidatos explícitos (meses B3 `FGHJKMNQUVXZ` + ano atual/próximo + `WIN$`/`WDO$`/`DI1F27..29`).
     3. Fallback completo via `mt5.symbols_get()`.
   * Descarta opções (`C`/`P`), símbolos com `$`/`@`, vencidos ou sem preço (`bid`/`ask`/`last <= 0`).
   * Ordena por `expiracao` ou `_volume_efetivo` (`session_volume` ou `volume`).
   * Para `WIN`, aplica **`_aplicar_regra_migracao()`** usando **`_volume_d1_para_migracao()`** (`RAZAO_MIGRACAO_WIN = 3.0` sobre o volume D1).
4. **`coletar_ativo(nome_ativo, configuracao)`**:
   * Lê tick atual (`mt5.symbol_info_tick`), barras D1 (`copy_rates_from_pos(..., TIMEFRAME_D1, 0, 3)`), `session_close` como `prev_close` (com fallback para fechamento da penúltima barra D1) e calcula `change_percent`.
   * Chama **`obter_preco_teorico(nome)`** (ignora sentinela `INT64_MIN` / valores `<= 0` ou `> 9999999`).
   * Chama **`obter_book(nome)`** (`market_book_add` → `market_book_get` → `market_book_release`).
5. **`salvar_json(dados)`**:
   * Grava atomicamente via **`_escrever_json_atomico()`** usando arquivo temporário com PID (`{caminho}.{os.getpid()}.tmp` + `os.replace`).
   * Dispara **`_rotacionar_historico()`** compactando arquivos com mais de `DIAS_RETENCAO_RAW = 7` dias em `Coletas/Historico_MT5/arquivo/YYYY-MM.zip`.
6. **Encerramento:** no `finally`, executa `mt5.shutdown()` apenas se `manter_aberto=False`.

## 4. Rastreabilidade de Dependências e Fluxo de I/O

* **Depende de (imports):**
  * `config.py` → `CAMINHO_MT5_GENIAL` (com fallback hardcoded + `logger.warning`).
  * `MetaTrader5` (comunicação IPC com o terminal Windows da Genial).
  * Stdlib: `json`, `logging`, `os`, `datetime`, `zipfile`, `glob`.
* **Lê de outros scripts:** não lê JSONs de outros módulos.
* **Arquivos de saída:**
  * Atual: `Coletas/Dados_MT5_v2_2.json`
  * Histórico bruto: `Coletas/Historico_MT5/MT5_v2_2_YYYYMMDD_HHMMSS_ffffff.json`
  * Arquivo compactado (rotação > 7 dias): `Coletas/Historico_MT5/arquivo/YYYY-MM.zip`
* **Consumidores downstream:**
  * `Coletor.py` (importa `executar_coleta_mt5_v2(manter_aberto=True)` e reutiliza a sessão IPC da Genial para coletar as ações B3).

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
    "WIN": { "ativo": "WIN", "contrato_principal": "WING27", "bid": 0.0, "ask": 0.0, "last": 0.0, "volume": 0.0, "spread": 0.0, "open": 0.0, "high": 0.0, "low": 0.0, "close": 0.0, "volume_d1": 0.0, "prev_close": 0.0, "change_percent": 0.0, "session_close": 0.0, "preco_teorico": null, "vencimento": "...", "market_book": { "disponivel": false, "quantidade_niveis": 0, "bids": [], "asks": [] }, "contratos_vigentes": [], "status": "OK" },
    "WDO": { "...": "..." },
    "DI1": { "...": "..." }
  },
  "status": "OK"
}
```

## 6. Tratamento de Erros e Blindagens Aplicadas

* **Isolamento multi-terminal:** `mt5.initialize(path=CAMINHO_MT5_GENIAL)` impede anexo acidental ao terminal da IC Markets Global.
* **Escrita atômica segura:** sufixo `.{os.getpid()}.tmp` evita colisão entre execuções concorrentes no Windows.
* **Retorno estruturado em exceção:** em falha inesperada, `executar_coleta_mt5_v2` retorna `dict` com `"status": "ERRO"` e `"erro": str(erro)` (em vez de `None`).
* **7 pontos com `logger.warning`:** conversão de `expiration_time`, `symbols_get(group=...)`, leitura de `price_theoretical`, fallback de OHLC por índice, fallback de `prev_close` por índice, `mtime` na rotação de histórico e erro inesperado em `obter_book`.

## 7. Pontos de Atenção (Observações Forenses)

1. **`_volume_d1_para_migracao` (preservado sem alteração):** o código atual lê `rates[-1]` conforme decisão operacional mantida na auditoria.
2. **`DI1` e critério `volume`:** em testes fora do pregão, `DI1F27` foi eleito principal mesmo havendo vencimentos mais longos (`DI1F28`, `DI1F29`) com maior `volume` de tick; comportamento a monitorar em pregão aberto.
3. **Precisão de ponto flutuante no `spread`:** no `DI1`, `ask - bid` pode gerar resíduo IEEE 754 (ex.: `0.0009999999999994458`).
4. **Logs sem handler próprio:** `logger.warning` depende da configuração de logging do processo chamador (`Coletor.py`/`Agendador.py`).

## 8. Evidência de Validação Real

* **Terminal validado:** `Genial Investimentos Corretora de Valores Mobiliários S.A.` (versão `(500, 6410, '12 Dec 2026')`, conta `4807017`).
* **Contratos resolvidos:** `WING27` (36.308 vol), `WDOF27` (2.506 vol) e `DI1F27` (19 contratos vigentes listados), todos com `status: "OK"` e `mt5.conectado: true`.
* **Comportamento fora do pregão:** `preco_teorico: null` e `market_book.disponivel: false` (esperado).