# Padrão de Validação e Qualidade de Dados — `DadosAtivosUnificados.json`

Este documento define o contrato de validação, integridade, faixas operacionais e *staleness* (idade do dado) aplicado antes que o Motor WINFUT calcule `win_justo`, `spread` e acione os *circuit breakers*.

O objetivo é eliminar falsos sinais e spreads anômalos causados por dados corrompidos, referências de contrato defasadas, falhas de escala ou cotações congeladas — mantendo **100% dos limiares fora do código-fonte**, em arquivo de configuração externo.

---

## 1. Arquitetura Modular Recomendada

Separe a validação em três peças pequenas e desacopladas do painel Streamlit e do motor de decisão:

1. **Arquivo de configuração (`config/regras_validacao.json` ou `.toml`):** armazena faixas de preço, variações máximas, TTL por classe de ativo, quóruns mínimos e tolerâncias de relógio.
2. **Módulo validador (`validador_coleta.py`):** módulo puro (sem efeitos colaterais de UI), que recebe o dicionário carregado do JSON + `regras` + `agora` e retorna um relatório estruturado por ativo (`ok`, `motivos`, `idade_seg`, `status`).
3. **Camada de consumo (`winfut_engine.py` / `5.4_🎯_Motor_WINFUT.py`):** consulta o relatório do validador para decidir entre liberar o cálculo, acionar *fallback* controlado ou bloquear a operação.

---

## 2. Configuração Externa (Sem *Hardcode*)

Exemplo de `config/regras_validacao.json`:

```json
{
  "versao_schema": "1.0",
  "timezone": "America/Sao_Paulo",
  "tolerancia_futuro_seg": 5,
  "spread_anomalo_max_pts": 1200.0,
  "quorum_minimo_blue_chips": 7,
  "peso_minimo_b3_real": 0.70,
  "classes": {
    "win_core": {
      "ativos": ["WIN_FUT"],
      "min_preco": 50000.0,
      "max_preco": 300000.0,
      "max_var_pct": 12.0,
      "max_idade_seg": 30,
      "critico": true
    },
    "wdo_core": {
      "ativos": ["WDO_FUT"],
      "min_preco": 3.0,
      "max_preco": 8.0,
      "max_var_pct": 8.0,
      "max_idade_seg": 30,
      "critico": true
    },
    "referencias_ajuste": {
      "ativos": ["WIN_AJUSTE", "WIN_FECHAMENTO_B3", "WDO_AJUSTE", "WDO_FECHAMENTO_B3"],
      "min_preco": 1.0,
      "max_preco": 300000.0,
      "max_var_pct": 15.0,
      "exigir_sessao_valida": true,
      "critico": true
    },
    "juros_di": {
      "ativos": ["DI1_2031"],
      "min_preco": 1.0,
      "max_preco": 40.0,
      "max_var_bps": 150.0,
      "max_idade_seg": 180,
      "critico": false
    },
    "b3_blue_chips": {
      "ativos": ["VALE3", "PETR4", "ITUB4", "BBDC4", "WEGE3", "BBAS3", "AXIA3", "B3SA3", "BOVA11"],
      "min_preco": 0.5,
      "max_preco": 500.0,
      "max_var_pct": 20.0,
      "max_book_spread_pct": 2.5,
      "max_idade_seg": 60,
      "critico": false
    },
    "adrs_ny": {
      "ativos": ["VALE_ADR", "PETR_ADR", "ITUB_ADR", "BBD_ADR", "EWZ"],
      "min_preco": 0.5,
      "max_preco": 300.0,
      "max_var_pct": 20.0,
      "max_premarket_change_pct": 25.0,
      "max_idade_seg": 300,
      "critico": false
    },
    "macro_global": {
      "ativos": ["SP500_FUT", "NASDAQ_FUT", "DXY", "IRON_ORE", "CRUDE_OIL", "US10Y"],
      "min_preco": 0.1,
      "max_preco": 50000.0,
      "max_var_pct": 10.0,
      "max_idade_seg": 300,
      "critico": false
    },
    "volatilidade": {
      "ativos": ["VIX"],
      "min_preco": 5.0,
      "max_preco": 150.0,
      "max_var_pct": 60.0,
      "max_idade_seg": 300,
      "critico": false
    }
  }
}
```

> **Nota:** Ajuste `min_preco` e `max_preco` de `WDO_FUT` conforme a unidade gravada pelo seu coletor (ex.: `5.850` vs. `5850.0`).

---

## 3. Camadas de Validação

### 3.1. Schema e Tipos Estruturais
- A raiz do JSON deve ser um `dict` contendo a chave `ativos` (`dict` não vazio).
- Nenhum campo numérico (`preco`, `variacao_pct`, `premarket_change`, `premarket_volume`, `prev_close`, `bid`, `ask`) pode ser `bool`, `NaN`, `+Inf`, `-Inf` ou string não numérica.
- Strings vazias devem ser normalizadas para `None` antes da validação.
- Campos `preco` de ativos operáveis devem ser estritamente maiores que zero (`> 0`).
- **Coerência de Book (Ações B3):** quando `bid` e `ask` estiverem presentes, validar:
  - `bid > 0` e `ask > bid` (evita book cruzado / leilão);
  - `(ask - bid) / bid * 100 <= max_book_spread_pct`.

### 3.2. Faixas de Variação e Unidade
- Validar `preco` dentro de `[min_preco, max_preco]` da classe do ativo.
- Validar `abs(variacao_pct) <= max_var_pct`.
- Validar `abs(premarket_change) <= max_premarket_change_pct` e `premarket_volume >= 0` quando usados na janela pré-mercado.
- Para `DI1_2031`, validar `prev_close > 0` e `abs(var_di_bps) <= max_var_bps`.
- **Sanidade de série/contrato:** se o payload fornecer metadado de vencimento (`contrato` / `serie`), garantir que `WIN_FUT` e `WIN_AJUSTE` pertençam ao mesmo vencimento (idem para `WDO_FUT` e `WDO_AJUSTE`).

### 3.3. Timestamp e *Staleness* (Idade do Dado)
- Converter todo `timestamp` para `datetime` *timezone-aware* em `America/Sao_Paulo` (aceitar ISO-8601 ou epoch em segundos/milissegundos).
- Rejeitar timestamps futuros além da tolerância (`idade_seg < -tolerancia_futuro_seg`).
- Rejeitar ativos com `idade_seg > max_idade_seg` definido para sua classe.
- Para referências estáticas (`WIN_AJUSTE`, `WDO_AJUSTE`, `*_FECHAMENTO_B3`), validar a data da sessão (pregão atual ou último dia útil anterior).

---

## 4. Política de Quarentena e Ação do Motor

| Tipo de Falha | Status Gerado | Ação no Pipeline |
| :--- | :--- | :--- |
| JSON ausente, corrompido ou sem `ativos` | `BLOQUEADO_SCHEMA` | Suspender ciclo e registrar erro no log |
| Ativo **crítico** (`WIN_FUT`, `WDO_FUT`, ajuste) inválido ou vencido | `BLOQUEADO_DADO_INVALIDO` / `BLOQUEADO_STALE` | Bloquear boleta e cálculo de sinal; **não** reutilizar último preço bom indefinidamente |
| Ação B3 fora de faixa, vencida ou em leilão | `QUARENTENA_ATIVO` | Excluir da cesta (`peso_val`); se cair abaixo de `quorum_minimo_blue_chips` ou `peso_minimo_b3_real`, acionar fallback ADR |
| ADR / Macro / DI inválido ou vencido | `QUARENTENA_ATIVO` | Ignorar apenas aquela chave e aplicar fallback previsto no motor, registrando no log |
| `abs(spread) > spread_anomalo_max_pts` | `BLOQUEADO_SPREAD` | Bloquear operação e gravar no snapshot os 3 maiores contribuidores do desvio (`ajuste_win`, `var_wdo`, `ibov_final`) |

---

## 5. Diagnóstico Rápido de `BLOQUEADO_SPREAD`

Quando ocorrer bloqueio como `Spread anômalo (-1655 pts > 1200 pts)`, verifique nesta ordem:

1. **Snapshot / Log:** abrir o arquivo correspondente em `Coletas/Snapshots_Sinais/` para inspecionar a fotografia exata dos ativos no segundo do bloqueio.
2. **Referência de Ajuste:** comparar `WIN_FUT.preco` com `WIN_AJUSTE` e `WIN_FECHAMENTO_B3` (descartar troca de contrato ou unidade errada).
3. **Motor do `ibov_final`:** checar se o modo ativo estava em `B3-REAL` ou `ADR-PRE`/`ADR-FALLBACK` e se algum ativo entrou com `variacao_pct` ou `premarket_change` extremo.
4. **Sincronia Temporal:** verificar se o timestamp de `WIN_FUT` está próximo ao de `WDO_FUT` e das blue chips/ADRs.

---

## 6. Checklist de Integração no Código

- [ ] Criar `config/regras_validacao.json` no repositório.
- [ ] Carregar as regras uma única vez (com cache ou recarga controlada quando o arquivo mudar).
- [ ] Rodar `validar_coleta(dados, regras, agora)` logo após `carregar_dados_unificados()`.
- [ ] Gravar no `Sinais_Log.jsonl` a lista de `ativos_em_quarentena` e `motivos` sempre que houver bloqueio ou fallback.
- [ ] Manter `spread_anomalo_max_pts` no arquivo de configuração — nunca alterar o limite apenas para mascarar erro de dado.