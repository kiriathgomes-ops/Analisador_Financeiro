# Documentação Técnica — `cache_candles.py`

> **Módulo:** Cache incremental de candles do MetaTrader 5  
> **Status da auditoria:** Auditado, corrigido e validado lado a lado (`cache_candles.py` vs. `cache_candles copy.py`)  
> **Localização:** `E:\ProjetosPython\Analisador_Financeiro\cache_candles.py`

## 1. Papel e Armazenamento
Reduz o custo de coleta de candles do MT5 mantendo histórico incremental em disco por contrato e timeframe (`Coletas/cache/candles_{CONTRATO}_{TF}m.json`), com limite de `1500` candles por TF, detecção de gaps internos e arquivamento de contratos antigos em `Coletas/cache/_arquivo/` (retenção de 30 dias).

## 2. API Pública
- `obter_candles(symbol="WIN$", tf_min=5, qtd=200)` → `(candles, contrato_real)`
- `obter_candles_multi_tf(symbol="WIN$", tf_qtd=None)` → `{tf_min: (candles, contrato_real)}`
- `invalidar_cache(symbol="WIN$", tf_min=None)` → número de arquivos removidos
- `limpar_arquivo_antigo()` → remove arquivos antigos de `_arquivo/`

## 3. Correções Aplicadas
- **Inicialização com fallback (`_inicializar_mt5`):** Tenta `mt5.initialize()` padrão e, em caso de falha, recorre a `CAMINHO_MT5_GENIAL` do `config.py`.
- **Resolução de símbolo (`_resolver_simbolo_mt5` / `_candidatos_simbolo`):** Testa o símbolo recebido, o `contrato_principal` de `Dados_MT5_v2_2.json` (`WING27`) e os aliases contínuos (`WIN$`, `WIN$N`, `WIN@N`, `WIN`, `WINc`).
- **Fallback para cache em disco (`_ler_cache_fallback`):** Quando o MT5 não inicializa, não encontra o símbolo ou não retorna candles, reaproveita o cache local em `Coletas/cache/` sem derrubar o pipeline SMC.
- **Correção de fuso (`_rate_para_dict`):** Substituição de `.replace(tzinfo=BRT)` por `.astimezone(BRT)`.
- **Escrita atômica com PID (`_salvar_cache`):** Gravação em `{path.name}.{pid}.tmp` + `os.replace`.

## 4. Resultado da Validação Comparativa
- **Saída idêntica ao original:** `WING27`, `200` candles, janela `2026-12-17T11:15:00-03:00` → `2026-12-18T18:30:00-03:00`, último close `168005.0`.
- **Ganho operacional:** Fora do pregão/fim de semana, evita fetch incremental desnecessário (`1331` candles no original pelo gap de `1321 min`) e responde direto pelo cache em disco (`1500` candles armazenados).