# Migração de contrato — WIN

Registro do que foi feito para o WIN e do caminho a seguir para o WDO.

---

## 1. O problema

O app estava travado em contratos vencidos porque o código decidia o contrato
"ativo" por **data de expiração** (menor expiração primeiro). Isso falha na
janela de rolagem: o contrato antigo ainda não expirou oficialmente, mas o
mercado já migrou a liquidez para o próximo.

Exemplo (16/12/2026, WIN):

| Contrato | Volume D1 (real) |
|---|---|
| WINZ26 (expira 16/12) | ~840 mil |
| WING27 (expira 17/02/2027) | ~7,3 milhões |

Razão ~8,7x a favor do WING27 — mas o código escolhia WINZ26 porque a
expiração dele ainda não tinha passado.

---

## 2. Diagnóstico (fonte de dados)

O MT5 da Genial expõe vários campos de volume. Testamos todos:

| Campo | Comportamento | Serve para decisão? |
|---|---|---|
| `symbol_info.session_volume` | sempre 0.0 | ❌ não |
| `symbol_info.volume` | minúsculo (1, 2, 9...) | ❌ não |
| `tick.volume` / `tick.volume_real` | último tick, oscila a cada segundo | ❌ não |
| `rates D1.real_volume` | volume financeiro real da barra | ✅ sim |
| `rates D1.tick_volume` | número de ticks da barra | ✅ fallback |

**Conclusão**: usar `real_volume` da barra D1 (fallback `tick_volume`).

**Pegadinha encontrada**: `copy_rates_from_pos(..., TIMEFRAME_D1, 0, 2)`
devolve as barras em ordem crescente de tempo, e a última (`rates[-1]`) já é
a barra **fechada** do pregão anterior — não há barra "em formação" de hoje
no retorno. Por isso a regra usa `rates[-1]`, não `rates[-2]`.

---

## 3. O que foi alterado

Arquivo: `Coletor_MT5_v2_2.py`. Nada mais foi tocado (WDO e DI1 ficaram como estavam).

### 3.1 Nova constante

    RAZAO_MIGRACAO_WIN = 3.0

Limiar da regra: o próximo contrato precisa ter ≥ 3x o volume D1 do atual.

### 3.2 Nova função `_volume_d1_para_migracao(nome)`

Lê as barras D1 do contrato, pega `rates[-1]` (barra fechada mais recente), retorna `real_volume` se > 0, senão `tick_volume`, senão 0.

### 3.3 Nova função `_aplicar_regra_migracao(validos)`

Recebe a lista `validos` já filtrada (expiração futura, preço > 0) e ordenada por expiração (menor primeiro). Pega `validos[0]` (atual) e `validos[1]` (próximo). Se `vol_proximo / vol_atual >= 3.0`, reordena colocando o próximo em primeiro e loga:

    🔄 Migração de liquidez detectada: WINZ26 (vol D1 837770) → WING27 (vol D1 7279004), razão 8.7 >= 3.0

O aviso vai para `print()` e `logger.info()` (aparece no console e no log de execução, desde que o logging esteja em nível INFO).

### 3.4 Chamada em `selecionar_contrato`

Logo após `if not validos: return None, []`:

    if prefixo == "WIN":
        validos = _aplicar_regra_migracao(validos)

Só roda para WIN. WDO e DI1 não são afetados.

### 3.5 O que NÃO foi alterado

- `ATIVOS["WIN"]["criterio"]` continua `"expiracao"` — a regra de migração é um passo adicional, não substitui o critério de ordenação.
- `_monta_info` não foi tocado (não carrega volume D1; a regra busca na hora).
- WDO e DI1: comportamento original.

---

## 4. Como validamos

1. **Diagnóstico de volume** (`_diag_volume_win.py`): imprimiu todos os campos de volume dos contratos WIN. Confirmou que `session_volume` é sempre 0 e que `real_volume` D1 é o único confiável.
2. **Diagnóstico da regra** (`_regraMigração.py`): mostrou que a regra estava pegando `rates[-2]` (14/12) em vez de `rates[-1]` (15/12) — daí a razão 0,04 e o "não dispara". Corrigido para `rates[-1]`.
3. **Execução do `Coletor_MT5_v2_2.py`**: log confirmou `Contrato principal: WING27` e a linha de migração.
4. **Execução do `Coletor.py`**: log confirmou `✅ Last WIN via MT5: 166265.0 (WING27)` e os ativos `B3_AJUSTE_WIN` / `B3_FECHAMENTO_WIN` preenchidos e aprovados na validação — ou seja, a BRAPI respondeu para WING27, sem usar o fallback `WINV26`.

---

## 5. O que ficou pendente

### 5.1 `Coletor.py` — fallback hardcoded

`_descobrir_contrato_win()` e `_descobrir_contrato_wdo()` têm fallback `"WINV26"` / `"WDOU26"` quando o JSON do MT5 não tem o dado. Hoje não foi usado, mas se o JSON sumir/vier vazio, o Coletor consulta a BRAPI com contrato vencido. Opções discutidas: (A) trocar o fallback por cálculo por data, (B) remover o fallback (não coleta naquele ciclo), (C) centralizar a regra de contrato ativo num módulo único.

### 5.2 WDO — próxima rolagem

Ver seção 6.

### 5.3 DI1

Usa `criterio="volume"`, mas com a fonte de volume errada (`session_volume`/`tick.volume`). Mesmo problema do WIN.

### 5.4 Outros scripts com hardcode

O scanner `_scanner_contratos.py` listou 25 ocorrências em 11 arquivos. Os de fallback/candidatos (`analisar_rompimento_10h.py`, `pages/4_⚡_WINFUT_Intraday.py`, `ferramentas/debug/diag_orb_10h.py`) ainda não foram tratados.

---

## 6. Norte para o WDO

### 6.1 Diferença de calendário

O WIN vence só em **meses pares** (letras G, J, M, Q, V, Z). O WDO, pelo que o log de hoje sugere (`WDOF27` vigente em dezembro/2026 — F = janeiro), **vence todo mês**. Confirmar antes de implementar: se o WDO vence todo mês, o conjunto de candidatos e a regra de migração precisam refletir isso.

### 6.2 Estado atual (16/12/2026)

O log do `Coletor_MT5_v2_2.py` mostrou **só um contrato WDO vigente**:

    📌 WDO
       Contrato principal: WDOF27
       Contratos vigentes:
          • WDOF27 | Volume: 1.0

Com `len(validos) < 2`, a regra `_aplicar_regra_migracao` não tem o que comparar e não faz nada (retorna `validos` intacto). Ou seja: **hoje a regra não teria efeito para o WDO** — e isso é esperado, não é bug.

### 6.3 O que verificar antes de aplicar

1. **Confirmar o calendário do WDO** (todo mês vs meses pares).
2. **Ver se o MT5 expõe mais de um contrato WDO** em algum momento (hoje só expõe um). Se nunca expõe dois, a regra de razão não tem como funcionar para o WDO — aí a estratégia muda (ex.: usar `criterio="volume"` puro, ou outra fonte para descobrir o próximo contrato).
3. **Rodar o diagnóstico de volume para WDO** (adaptar `_diag_volume_win.py` para `WDO*`) para confirmar que `real_volume` D1 também é a fonte confiável para o WDO.

### 6.4 Caminho provável

Se o WDO tiver o mesmo comportamento do WIN (dois contratos vivos na janela de rolagem, `real_volume` D1 confiável):

1. Generalizar `_aplicar_regra_migracao` para aceitar `prefixo` (hoje só roda para WIN via `if prefixo == "WIN"`).
2. Adicionar `if prefixo in ("WIN", "WDO")` em `selecionar_contrato`.
3. Ajustar a constante de razão se necessário (o WDO pode ter dinâmica diferente — validar com dados reais antes de fixar K).
4. Validar com o mesmo roteiro da seção 4 (diagnóstico → execução → log).

---

## 7. Arquivos envolvidos

| Arquivo | Papel |
|---|---|
| `Coletor_MT5_v2_2.py` | **alterado** — regra de migração do WIN |
| `Coletor.py` | não alterado — lê o contrato do JSON do MT5 |
| `_diag_volume_win.py` | diagnóstico de volume (temporário) |
| `_regraMigração.py` | diagnóstico da regra (temporário) |
| `_scanner_contratos.py` | scanner de hardcodes (temporário) |
| `Coletas/Dados_MT5_v2_2.json` | saída do MT5 v2.2 — `contrato_principal` |
| `Coletas/DadosAtivosUnificados.json` | saída do Coletor — `WIN_FUT` etc. |
