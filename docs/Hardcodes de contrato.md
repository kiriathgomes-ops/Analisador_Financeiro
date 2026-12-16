# Hardcodes de contrato — Procedimento realizado

Registro do que foi feito no projeto para eliminar referências fixas
a contratos vencidos (WIN/WDO), como foi feito, e o que falta.

---

## 1. Contexto e objetivo

O app estava com referências fixas a contratos (ex.: `WINV26`, `WINZ26`,
`WDOU26`) espalhadas em scripts e páginas. O objetivo foi:

1. **Corrigir a causa raiz no WIN**: o coletor escolhia o contrato por data
   de expiração e ficava preso no contrato antigo durante a rolagem.
2. **Mapear hardcodes** em todo o projeto (respeitando `.gitignore`).
3. **Limpar** o que fosse seguro, sem quebrar comportamento.

---

## 2. Ferramentas criadas

| Arquivo | Papel | Status |
|---|---|---|
| `_scanner_contratos.py` | Varre o projeto (lê `.gitignore` via `pathspec`) procurando `WIN[A-Z]\d{2}` e `WDO[A-Z]\d{2}` | temporário |
| `_diag_volume_win.py` | Diagnóstico: imprime todos os campos de volume do MT5 para contratos WIN | temporário |
| `_regraMigração.py` | Diagnóstico: mostra qual barra D1 a regra de migração está lendo | temporário |

Requisito do scanner: `pip install pathspec`.

---

## 3. Correção do WIN (`Coletor_MT5_v2_2.py`)

### 3.1 O problema

`selecionar_contrato` ordenava por **data de expiração** (menor primeiro).
Na rolagem, o contrato antigo ainda não expirou oficialmente, mas o mercado
já migrou a liquidez. Exemplo (16/12/2026):

| Contrato | Volume D1 (real) |
|---|---|
| WINZ26 (expira 16/12) | ~840 mil |
| WING27 (expira 17/02/2027) | ~7,3 milhões |

Razão ~8,7x a favor do WING27, mas o código escolhia WINZ26.

### 3.2 O que foi alterado

- Constante `RAZAO_MIGRACAO_WIN = 3.0` (próximo precisa ter ≥ 3x o volume D1 do atual).
- Função `_volume_d1_para_migracao(nome)`: pega `rates[-1]` da D1 (barra fechada mais recente), retorna `real_volume` se > 0, senão `tick_volume`.
- Função `_aplicar_regra_migracao(validos)`: se `vol_proximo / vol_atual >= 3.0`, reordena colocando o próximo em primeiro; loga com `print` e `logger.info`.
- Em `selecionar_contrato`, após `if not validos: return None, []`:

      if prefixo == "WIN":
          validos = _aplicar_regra_migracao(validos)

Só WIN. WDO e DI1 não foram tocados.

### 3.3 Pegadinha encontrada e corrigida

`copy_rates_from_pos(..., TIMEFRAME_D1, 0, 2)` devolve as barras em ordem
crescente de tempo, e a última (`rates[-1]`) já é a barra fechada de ontem —
não há barra em formação de hoje no retorno. A primeira versão usava
`rates[-2]` (14/12 em vez de 15/12) e dava razão 0,04 (não disparava).
Corrigido para `rates[-1]`.

### 3.4 Fonte de volume — o que o diagnóstico mostrou

| Campo | Comportamento | Usado? |
|---|---|---|
| `symbol_info.session_volume` | sempre 0.0 | não |
| `symbol_info.volume` | minúsculo (1, 2, 9...) | não |
| `tick.volume` / `tick.volume_real` | último tick, oscila | não |
| `rates D1.real_volume` | volume financeiro real | **sim** |
| `rates D1.tick_volume` | número de ticks | fallback |

### 3.5 Validação

- `Coletor_MT5_v2_2.py`: log confirmou `Contrato principal: WING27` e a linha de migração (razão 8.7 >= 3.0).
- `Coletor.py`: log confirmou `✅ Last WIN via MT5: 166265.0 (WING27)`; `B3_AJUSTE_WIN` e `B3_FECHAMENTO_WIN` preenchidos e aprovados (BRAPI respondeu para WING27, sem usar fallback).
---

## 4. Limpeza de hardcodes

### 4.1 O que já saiu

| Arquivo | O que saiu | Observação |
|---|---|---|
| `Coletor_MT5_v2_2.py` | `WINV26`, `WINZ26`, `WDOU26`, `WDOV26` dos candidatos explícitos | mantidos só `WIN$` e `WDO$` (contínuos) |
| `cache_candles.py` | comentários com `WINV26` | cosmético |
| `pages/4_⚡_WINFUT_Intraday.py` | `WINV26` em L515 | restam `WDOU26` L280-282 |
| `v2/core/contracts/win_session.py` | `WINV26` em comentário | cosmético |

**Atenção**: algumas substituições apenas trocaram um hardcode antigo por
um mais novo (ex.: `WINZ26` → `WING27` em `diag_orb_10h.py` e
`teste_runtime_mt5.py`). Isso não resolve o problema de fundo — esses
arquivos continuam com contrato fixo e vão envelhecer de novo na próxima
rolagem.

### 4.2 Histórico do scanner (evolução)

- 1ª rodada: **25 ocorrências em 11 arquivos** (incluía `_scanner_contratos.py` e diagnósticos).
- Rodada após correção do WIN: **31 em 12** (entraram os diagnósticos temporários).
- Após limpar `Coletor_MT5_v2_2.py`: **27 em 11**.
- Após ajustes pontuais: **24 em 9**, depois **23 em 9**.

---

## 5. O que falta (situação atual)

### 5.1 Crítico — decisão tomada: manter por enquanto

- `Coletor.py` L374 (`return "WINZ26"`) e L386 (`return "WDOU26"`) — fallback quando o JSON do MT5 não tem o contrato.
  - Discussão feita: (A) cálculo por data, (B) retornar vazio e o caller checar, (C) centralizar em `config.py`.
  - **Decisão atual**: manter como está. Quando o JSON do MT5 não existir, o Coletor volta a consultar contrato vencido na BRAPI.

### 5.2 Operacional — listas de candidatos/fallback

- `analisar_rompimento_10h.py` L35: `SIMBOLOS_MT5_FALLBACK = ["WINV26", "WINZ26", "WIN$"]`
- `pages/4_⚡_WINFUT_Intraday.py` L280-282: `["WDO", "WDOU26", "WDO$"]` (três chamadas)

### 5.3 Debug

- `ferramentas/debug/diag_orb_10h.py` L89: `["WING27", "WIN$", "WINV26"]` (agora com contrato mais novo, ainda hardcode)

### 5.4 Cosmético — comentário/docstring

- `ferramentas/Inventario_Coletas.py` L255 (`WINV26`)
- `Inventario_Coletas V2.py` L303 (`WINZ26`)
- `ferramentas/teste_runtime_mt5.py` L7 (`WING27`, `WDOF27`)

### 5.5 Ruído — diagnósticos temporários

- `_regraMigração.py` (6 ocorrências)
- `_scanner_contratos.py` (2 ocorrências no docstring)

Quando o trabalho terminar, esses dois podem ser apagados ou movidos para
`ferramentas/debug/`.

---

## 6. Pendências por frente

### 6.1 WDO — mesma correção do WIN

O WDO tem o mesmo tipo de rolagem, mas hoje o MT5 expôs **só um contrato
vigente** (`WDOF27`, vol 1.0). Com `len(validos) < 2`, a regra de migração
não tem o que comparar. Antes de aplicar:

1. Confirmar o calendário do WDO (vence todo mês? o log sugere que sim, já que `WDOF27` é janeiro/2027).
2. Ver se o MT5 chega a expor dois contratos WDO na janela de rolagem.
3. Adaptar o diagnóstico de volume para `WDO*` e confirmar que `real_volume` D1 também é confiável para o WDO.
4. Generalizar `_aplicar_regra_migracao` para aceitar `prefixo` (hoje só WIN).
5. Ajustar `K` se necessário, com base em dados reais.

### 6.2 DI1

Usa `criterio="volume"`, mas com a fonte de volume errada
(`session_volume`/`tick.volume`). Mesmo problema do WIN — a correção de fonte
de volume se aplica.

### 6.3 `Coletor.py` — fallback hardcoded

Ver 5.1. Decisão adiada.

### 6.4 Páginas e scripts com listas de candidatos

Ver 5.2 e 5.3. Limpeza relativamente simples, mas exige ver o contexto de
cada uso (como `buscar_metrica` trata a lista).

---

## 7. Roteiro resumido para concluir

1. Decidir o destino do fallback do `Coletor.py` (manter / Opção B / Opção C).
2. Limpar `analisar_rompimento_10h.py`, `pages/4_⚡_WINFUT_Intraday.py`, `diag_orb_10h.py`.
3. Ajustar cosméticos (`Inventario_Coletas.py`, `Inventario_Coletas V2.py`, `teste_runtime_mt5.py`).
4. Remover ou mover os diagnósticos temporários (`_regraMigração.py`, `_scanner_contratos.py`).
5. Rodar o scanner uma última vez e confirmar que sobrou só o que é intencional.
6. Replicar a regra de migração para o WDO (seção 6.1).
7. Corrigir a fonte de volume do DI1 (seção 6.2).
---

## 8. Arquivos envolvidos

| Arquivo | Papel |
|---|---|
| `Coletor_MT5_v2_2.py` | **alterado** — regra de migração do WIN; candidatos limpos |
| `Coletor.py` | não alterado (fallback mantido por decisão) — lê contrato do JSON do MT5 |
| `_scanner_contratos.py` | scanner de hardcodes (temporário) |
| `_diag_volume_win.py` | diagnóstico de volume (temporário) |
| `_regraMigração.py` | diagnóstico da regra (temporário) |
| `Coletas/Dados_MT5_v2_2.json` | saída do MT5 v2.2 — `contrato_principal` |
| `Coletas/DadosAtivosUnificados.json` | saída do Coletor — `WIN_FUT` etc. |

---

## 9. Referência rápida — o que funciona hoje

- `Coletor_MT5_v2_2.py` escolhe `WING27` para WIN na rolagem (regra de migração com `real_volume` D1).
- `Coletor.py` lê `WING27` do JSON e consulta a BRAPI corretamente.
- WDO e DI1 mantêm o comportamento original (sem a regra de migração).
- Hardcodes restantes estão mapeados neste documento (seções 5.1 a 5.5).



Estado atual, resumido:

WIN — corrigido e validado (Coletor_MT5_v2_2 escolhe WING27, Coletor.py lê certo, BRAPI responde para WING27).

Hardcodes — mapeados e documentados (seções 5.1–5.5 do .md).

Pendências — Coletor.py fallback (adiado), WDO, DI1, listas de candidatos, cosméticos, diagnósticos temporários.

