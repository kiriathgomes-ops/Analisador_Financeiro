# Documentação Técnica — `Coletor_Estrangeiro_CMvA.py`

> **Módulo:** Coletor one-shot do MT5 Estrangeiro (IC Markets Global)  
> **Status da auditoria:** Auditado, corrigido e validado em execução real (one-shot + `--once`)  
> **Localização:** `E:\ProjetosPython\Analisador_Financeiro\Coletor_Estrangeiro_CMvA.py`

## 1. Papel e Comportamento
Executa **uma coleta por chamada** (sem loop infinito) conectando-se ao terminal MetaTrader 5 da IC Markets Global via `executar_coleta_estrangeiro(manter_aberto=False)`. Resolve contratos vigentes de `VIX` e `DXY` por ordenação de vencimento e filtro de tick, coleta tick e D1 dos ativos mapeados e encerra a sessão MT5 ao final (salvo quando `manter_aberto=True`).

## 2. Integração e Dependências
- **Configuração centralizada:** Importa `CAMINHO_MT5_ESTRANGEIRO` e `FILE_MT5_ESTRANGEIRO` do `config.py` (com fallback local caso executado isoladamente).
- **Chamadores:** `Agendador.py` (sob demanda quando o JSON está ausente/vencido ou forçado em `--once`), `Coletor.py` (consumidor do JSON) ou execução manual/page.
- **Conversão temporal:** Converte timestamps do servidor (`Europe/Athens`) para `America/Sao_Paulo`.

## 3. Ativos Coletados
- **Fixos (`ATIVOS_FIXOS`):** `SP500_FUT` (`US500`), `NASDAQ_FUT` (`USTEC`), `CRUDE_OIL` (`XTIUSD`), `GOLD` (`XAUUSD`), `USD_MXN` (`USDMXN`).
- **Dinâmicos (`PREFIXOS_FUTUROS`):** `VIX` (`VIX_*`), `DXY` (`DXY_*`).

## 4. Saída e Schema JSON
- **Arquivo:** `Coletas/Dados_MT5_Estrangeiro.json` gravado atomicamente via `{caminho}.{pid}.tmp` + `os.replace`.
- **Chaves raiz:** `fonte`, `atualizado_em_br`, `timestamp_epoch`, `total_ativos`, `ativos`.
- **Campos por ativo:** `id`, `simbolo_mt5`, `fonte`, `preco`, `bid`, `ask`, `open`, `high`, `low`, `fechamento_anterior`, `variacao_pct`, `timestamp_tick_br`, `timestamp_epoch`.

## 5. Correções Aplicadas e Observações
- Remoção do loop eterno em favor de execução one-shot no padrão do `Coletor_MT5_v2_2.py`.
- Centralização de caminhos via `config.py`.
- Escrita atômica com PID e `try/except` no ciclo de coleta.
- *Observação operacional:* Fora do pregão/fim de semana, o `timestamp_tick_br` reflete o último tick do mercado exterior, enquanto o `mtime` do arquivo reflete a coleta sob demanda.