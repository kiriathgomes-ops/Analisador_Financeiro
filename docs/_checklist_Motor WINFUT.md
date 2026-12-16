# Checklist Operacional Definitivo — Motor WINFUT (`winfut_engine.py` v2.2)

- **Ambiente:** `E:\ProjetosPython\Analisador_Financeiro`
- **Arquitetura:** `Agendador.py` + `Coletor.py` (v2.9.4) + `Coletor_MT5_v2_2.py` + `winfut_engine.py` (v2.2)
- **Status:** Auditado e Validado em Produção

---

## 1. Rotina Pré-Pregão (`08h40` às `08h55` BRT)

- [ ] **MetaTrader 5 (Genial Investimentos):** Aberto, logado (`Conta 4807017`) e com os ativos vigentes visíveis na Observação de Mercado (`WINZ26`, `WDOF27`, `DI1F31` e ações `VALE3`, `PETR4`, `ITUB4`, `BBDC4`, `BBAS3`, `ELET3`, `WEGE3`, `B3SA3`).
- [ ] **Terminal 1 — Coleta (`Agendador.py`):** Iniciar `python Agendador.py` e confirmar a entrada no **Modo Turbo** (ciclos de `10s` entre `08h55` e `10h30`).
- [ ] **Terminal 2 — Motor (`winfut_engine.py` v2.2):** Iniciar `python winfut_engine.py` e validar o banner `Motor WINFUT v2.2 (Chaves Reais B3/MT5 + DI1_2031 + Circuit-Breakers) Iniciado...`.
- [ ] **Validação do Primeiro Ciclo (`08h55`):** Conferir no terminal se `WIN_AJUSTE`, `WDO_AJUSTE` e `DI1_2031` foram carregados sem mensagens de `[AVISO]`.

---

## 2. Cronograma das Janelas Operacionais

| Janela Horária | Modo Ativo no Motor | Fonte Principal do Preço Justo | Frequência de Coleta | Cuidados Operacionais |
| :--- | :--- | :--- | :--- | :--- |
| **`08h55 – 08h59`** | `[ADR-PRE]` | ADRs (`VALE`, `PBR`, `ITUB`, `BBD`) + `EWZ` (Pre-Market) | `10s` (Turbo) | Leilão de abertura do WINFUT (`09h00`). Apenas observar formação do book. |
| **`09h00 – 09h59`** | `[ADR-PRE]` | ADRs + `EWZ` convertidos para BRL via paridade do `WDO` | `10s` (Turbo) | Alta eficiência na abertura. Se `premarket_volume < 5.000` (ADRs) ou `< 15.000` (EWZ), aciona fallback (`IRON_ORE`, `CRUDE_OIL`, `DI1_2031`, `SP500_FUT`). |
| **`10h00 – 10h30`** | `[B3-REAL]` | **100% Ações Reais da B3 (MT5 tempo real)** | `10s` (Turbo) | Comutação automática às `10h00`. Enquanto `< 70%` da carteira abrir do leilão, mantém `[ADR-FALLBACK]`. |
| **`10h31 – 11h29`** | `[B3-REAL]` | **100% Ações Reais da B3 (MT5 tempo real)** | `30s` (Regular) | Elimina o *delay* de 15 minutos da NYSE no TradingView gratuito. |
| **`11h30 – 17h55`** | `[B3-REAL]` | **100% Ações Reais da B3 (MT5 tempo real)** | `30s` (Regular) | Abertura regular da NYSE (`11h30`) monitorada via *Circuit-Breakers* (`SP500_FUT`, `NASDAQ_FUT`, `VIX`). |

---

## 3. Fórmulas Matemáticas & Mapeamento do JSON (`v2.2`)

### 3.1. Chaves Oficiais do `DadosAtivosUnificados.json`
- **Referências de Ajuste (BRAPI -> Fallback MT5):** `WIN_AJUSTE` (`WIN_FECHAMENTO_B3`) e `WDO_AJUSTE` (`WDO_FECHAMENTO_B3`).
- **Contratos Futuros (MT5):** `WIN_FUT`, `WDO_FUT` e `DI1_2031`.
- **Macro & Commodities (TradingView):** `SP500_FUT`, `NASDAQ_FUT`, `VIX`, `DXY`, `TVC:US10Y`, `IRON_ORE`, `CRUDE_OIL`.
- **ADRs & ETF (TradingView):** `VALE_ADR`, `PETR_ADR`, `ITUB_ADR`, `BBD_ADR`, `EWZ`.
- **Carteira à Vista B3 (MT5):** `VALE3`, `PETR4`, `ITUB4`, `BBDC4`, `BBAS3`, `ELET3`, `WEGE3`, `B3SA3`.

### 3.2. Equações do Preço Justo e Spread
- **Variação Cambial (`WDO`):**
  $$\text{Var}_{\text{WDO}} = \left(\frac{\text{WDO}_{\text{Atual}}}{\text{WDO}_{\text{Ajuste}}}\right) - 1$$
- **Paridade Cambial ADR -> BRL (`08h55` às `09h59`):**
  $$\text{Var}_{\text{BRL}} = \left((1 + \text{Var}_{\text{USD}}) \times (1 + \text{Var}_{\text{WDO}})\right) - 1$$
  - *Pesos `[ADR-PRE]`:* **30%** Commodities (`55% VALE_ADR + 45% PETR_ADR`) + **25%** Bancos (`60% ITUB_ADR + 40% BBD_ADR`) + **45%** Domésticas (`EWZ`).
- **Carteira Ponderada B3 (`10h00` às `17h55` — `[B3-REAL]`):**
  - **Commodities (30%):** `VALE3` (`16,5%`) + `PETR4` (`13,5%`).
  - **Bancos (25%):** `ITUB4` (`12,0%`) + `BBDC4` (`7,0%`) + `BBAS3` (`6,0%`).
  - **Domésticas / Industriais (45%):** `ELET3` (`15,0%`) + `WEGE3` (`15,0%`) + `B3SA3` (`15,0%`).
- **Juros Longos (`DI1_2031` em Basis Points Reais):**
  $$\text{Var}_{\text{DI (bps)}} = (\text{Taxa}_{\text{Atual}} - \text{Taxa}_{\text{Anterior}}) \times 100$$
- **WIN Justo e Spread Operacional:**
  $$\text{WIN}_{\text{Justo}} = \text{WIN}_{\text{Ajuste}} \times (1 + \text{IBOV}_{\text{Sintético}})$$
  $$\text{Spread} = \text{WIN}_{\text{Atual}} - \text{WIN}_{\text{Justo}}$$
  - `Spread <= -250 pts`: WINFUT **barato** frente ao justo $\rightarrow$ Gatilho de **`COMPRA_WIN`**.
  - `Spread >= +250 pts`: WINFUT **caro** frente ao justo $\rightarrow$ Gatilho de **`VENDA_WIN`**.

---

## 4. Parâmetros de Disparo e Circuit-Breakers

- **Gatilho de Entrada:** `|Spread| >= 250 pts` sustentado por **histerese contínua de `5,0 segundos`**.
- **Zona Morta (Reset de Ciclo):** `|Spread| <= 60 pts` (libera o motor para um novo sinal na mesma direção).
- **Trava 1 — `BLOQUEADO_ESTRESSE` (Estresse Fiscal Local):**
  - Bloqueia **`COMPRA_WIN`** se: `WDO > +0,60%` **E** `DI1_2031 >= +12,0 bps` **E** `DXY <= 0,0%` **E** `US10Y <= 0,0%`.
- **Trava 2 — `BLOQUEADO_MACRO` (Assimetria Global):**
  - Bloqueia **`COMPRA_WIN`** se: `SP500_FUT < -1,0%` **OU** `NASDAQ_FUT < -1,2%` **OU** `VIX > +8,0%`.
  - Bloqueia **`VENDA_WIN`** se: `SP500_FUT > +1,0%` **E** `NASDAQ_FUT > +1,2%` **E** `VIX < -6,0%`.

---

## 5. Protocolo de Reação aos Alertas no Terminal

1. **`SINAL DISPARADO -> COMPRA_WIN` ou `VENDA_WIN`:**
   - [ ] Confirmar que o horário não está a menos de 2 minutos de indicadores críticos (Payroll, CPI, Copom, FOMC).
   - [ ] Verificar liquidez e spread de book no MT5 (`Spread <= 10 pts`).
   - [ ] Executar a operação na direção indicada buscando o fechamento do spread em direção ao `WIN Justo`.
2. **`BLOQUEADO_ESTRESSE` ou `BLOQUEADO_MACRO`:**
   - [ ] **Abortar imediatamente** a entrada na direção bloqueada, mesmo que o spread esteja acima de `400 pts`.
   - [ ] Não operar contra o fluxo institucional ou contra queda/alta forte dos índices americanos.

---

## 6. Gestão de Risco & Saída da Operação

- **Alvo Parcial (Realização 1):** `50%` a `60%` da distorção capturada (ex.: spread de `300 pts` $\rightarrow$ parcial em `+150` a `+180 pts`), movendo o stop do restante para o preço de entrada (*breakeven*).
- **Alvo Final (Convergência):** Entrada do spread na **Zona Morta (`±60 pts`)** ou próxima à linha do `WIN Justo`.
- **Stop Técnico de Distorção:** `250` a `300 pts` contra o preço de entrada (ou rompimento de máxima/mínima relevante do dia com aceleração do `WDO` contra a posição).
- **Stop Time (Exaustão de Arbitragem):** Se após **15 a 20 minutos** o spread não convergir para a zona morta, encerrar a posição a mercado.
- **Limite de Perda Diária (Circuit-Breaker Financeiro):** Encerrar o dia imediatamente ao atingir o *loss* máximo diário pré-definido (ou após 2 stops consecutivos na mesma janela).

---

## 7. Auditoria e Logs Pós-Pregão (`18h00`)

- **Histórico de Eventos:** `Coletas/Sinais_Log.jsonl` (uma linha JSON por disparo ou bloqueio).
- **Snapshots Completos:** `Coletas/Snapshots_Sinais/snapshot_YYYYMMDD_HHMMSS_TIPO_DIRECAO.json` (estado integral dos 37 ativos no exato segundo do evento).
