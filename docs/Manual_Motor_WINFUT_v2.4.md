# 🎯 Manual Operacional — Ecossistema WINFUT v2.4

**Arquitetura:** Arbitragem Estatística · Paridade Cambial ADR/BOVA11 · Curva DI31 · Sniper OCR de Leilão · Circuit-Breakers · SMC Multi-Timeframe

---

## 1. Visão Geral dos 4 Pilares

O sistema opera através de quatro módulos desacoplados que se comunicam em tempo real via arquivos JSON/CSV na pasta `Coletas/`:

1. **`Agendador.py` + `Coletor.py` (Coleta & Orquestração):**
   - Atualiza 38 ativos globais e locais via MetaTrader 5 (Genial), TradingView e Yahoo Finance.
   - **Modo Turbo (`08h55` às `10h30`):** Coleta a cada **10 segundos**.
   - **Modo Pregão (`10h31` às `17h55`):** Coleta a cada **30 segundos**.
   - **Pipeline Analítico (`main_pipeline.py`):** Roda em paralelo a cada **5 minutos** sem disputar conexão com o MT5, atualizando notícias, SMC Multi-Timeframe (`M15`, `M5`, `M1`) e níveis institucionais (`POC` e `VWAP`).

2. **`win_abertura_sniper.py` (Leitor OCR de Leilão):**
   - Monitora via visão computacional (`OpenCV` + `Tesseract`) a **barra azul de leilão** no book do MetaTrader 5.
   - Grava `Coletas/status_leilao_win.json` (`em_leilao: true/false` e `preco_teorico`) para impedir que o motor dispare sinais falsos antes da abertura real do book.

3. **`winfut_engine.py` v2.4 (Cérebro Decisório):**
   - Calcula o **Preço Justo do WINFUT**, mede o **Spread Operacional**, aplica os **Circuit-Breakers Macro/Locais** e a validação **SMC**, dispara alertas no terminal e grava:
     - `Coletas/Sinais_Log.jsonl` (eventos de disparo e bloqueio);
     - `Coletas/Snapshots_Sinais/` (fotografia completa dos 38 ativos no segundo exato do evento);
     - `Coletas/spread_historico.csv` (telemetria contínua de todos os ciclos).

4. **`pages/5.4_🎯_Motor_WINFUT.py` (Terminal Visual Streamlit):**
   - Painel web com atualização automática a cada **5 segundos** exibindo placar ao vivo, termômetro de spread, plano de execução na boleta, validador de rompimento (Setup 10h00), semáforo dos *Circuit-Breakers*, seletor SMC (`Observador` / `Filtro Ativo`) e inspetor de caixa-preta.

---

## 2. Rotina Diária de Inicialização (08h40 BRT)

1. **MetaTrader 5:** Confirmar login ativo na corretora e os símbolos **`WINZ26`**, **`WDOF27`**, **`BOVA11`** e **`DI1F31`** visíveis na *Observação de Mercado*.
2. **Terminal 1 (Coleta):** `python Agendador.py`
3. **Terminal 2 (Motor):** `python winfut_engine.py`
4. **Terminal 3 (Leilão):** `python win_abertura_sniper.py`
5. **Navegador (Painel):** `streamlit run app_home.py` e abrir a página **`5.4_🎯_Motor_WINFUT`**.

---

## 3. Como o Preço Justo e o Spread São Calculados

$$\text{Spread (pts)} = \text{WIN}_{\text{Atual}} - \text{WIN}_{\text{Justo}}$$

- **Spread Negativo (`<= -Gatilho`):** O WINFUT está **barato/descontado** em relação aos fundamentos → Viés de **Compra (`COMPRA_WIN`)**.
- **Spread Positivo (`>= +Gatilho`):** O WINFUT está **caro/sobrecomprado** em relação aos fundamentos → Viés de **Venda (`VENDA_WIN`)**.

### Comutação Automática de Fonte por Horário

| Janela Horária | Modo Ativo | Fonte Principal | Gatilho de Disparo | Zona Morta | Stop Técnico |
| :--- | :---: | :--- | :---: | :---: | :---: |
| **`08h55` às `09h59`** | `[ADR-PRE]` | ADRs NY (`VALE`, `PBR`, `ITUB`, `BBD`, `EWZ`) convertidos para BRL via `WDO` + fallbacks (`DI31`, `Minério`, `Petróleo`, `S&P500`) | **`±250 pts`** | **`±60 pts`** | **`250 pts`** |
| **`10h00` às `17h55`** | `[B3-REAL]` | **`BOVA11` ao vivo via MT5** (fallback: carteira ponderada de 8 *Blue Chips* B3) | **`±160 pts`** | **`±40 pts`** | **`180 pts`** |

---

## 4. Regras de Disparo, Histerese e Trava de Repetição

1. **Trava de Leilão (`08h55`–`09h15`):** Enquanto `status_leilao_win.json` indicar `em_leilao: true`, o motor segura qualquer disparo e exibe `Teórico vs Justo` no terminal e no banner amarelo do painel.
2. **Histerese de Confirmação (`5 segundos` / 2 ciclos):** Quando o spread rompe o gatilho pela primeira vez, o motor imprime `⏳ GATILHO ARMADO` e aguarda a atualização seguinte para confirmar que a distorção não foi um *spike* isolado de 1 segundo.
3. **Trava Anti-Metralhadora (`sinal_ativo`):**
   - Após disparar um sinal (ex.: `COMPRA_WIN`), o motor **trava novos disparos na mesma direção** para não repetir ordens enquanto você já está posicionado.
   - **Quando o motor rearma?** Somente quando o spread **converge para a Zona Morta** (`±60 pts` pré-10h ou `±40 pts` pós-10h) ou quando o mercado inverte para o lado oposto (`>= +Gatilho`).
## 5. Circuit-Breakers e Seletor SMC (`Observador` vs `Filtro Ativo`)

### Circuit-Breakers Macro e Locais (Sempre Ativos)

- **Filtro Fiscal Local (Bloqueia `COMPRA_WIN`):** Dispara `BLOQUEADO_ESTRESSE` quando o Dólar sobe forte (`WDO > +0.60%`) e os juros longos abrem (`DI31 >= +12 bps`) **sem** alta do dólar global (`DXY <= 0%`) ou dos juros americanos (`US10Y <= 0%`), indicando risco fiscal/político doméstico.
- **Filtro Risk-Off Global (Bloqueia `COMPRA_WIN`):** Dispara `BLOQUEADO_MACRO` se `SP500 < -1.0%`, `NASDAQ < -1.2%` ou `VIX > +8.0%`.
- **Filtro Forte Risk-On Global (Bloqueia `VENDA_WIN`):** Dispara `BLOQUEADO_MACRO` se `SP500 > +1.0%`, `NASDAQ > +1.2%` e `VIX < -6.0%`.

### Seletor SMC no Painel Streamlit (`Coletas/config_motor.json`)

Você pode alternar o comportamento do SMC em tempo real direto pelo botão no painel (sem reiniciar o terminal):

- **`👁️ Observador (Apenas Log)`:** O motor apenas registra no terminal e no `Sinais_Log.jsonl` se o preço está tocando algum *Order Block*, *FVG* ou liquidez (`BSL`/`SSL`), **sem bloquear** o disparo.
- **`🛡️ Filtro Ativo (Bloqueia OB/MTF)`:**
  - Bloqueia **`COMPRA_WIN`** se o preço estiver tocando um **Order Block de Venda (`M5`)** (margem de ±30 pts) **ou** se `M15`, `M5` e `M1` estiverem todos alinhados em **`BAIXA`**.
  - Bloqueia **`VENDA_WIN`** se o preço estiver tocando um **Order Block de Compra (`M5`)** (margem de ±30 pts) **ou** se `M15`, `M5` e `M1` estiverem todos alinhados em **`ALTA`**.

---

## 6. Validador de Rompimentos (Setup 10h00)

Exibido no painel logo abaixo do Plano de Boleta, cruza os **4 motores institucionais** (`BOVA11`, `DI31`, `WDO` e `SP500`) para validar rompimentos gráficos (como a vela das 10h00):

- **4/4 ou 3/4 a favor:** `🟢 FLUXO ALINHADO PARA COMPRA` (ou `🔴 FLUXO ALINHADO PARA VENDA`) — rompimento técnico com respaldo institucional completo.
- **2/4 (Misto):** `🟡 FLUXO DIVIDIDO / CAUTELA` — exigir volume alto ou realizar parcial curta no rompimento.

---

## 7. Gestão de Risco e Execução na Boleta

1. **Ordem Limite:** Posicionar a ordem **15 pontos atrás** do último negócio (`WIN - 15` na Compra / `WIN + 15` na Venda) para evitar *slippage* e capturar spread no book.
2. **Alvo Parcial (55% do spread):** Realizar metade ou 60% do lote ao capturar 55% da distorção e mover o stop do restante para o **preço de entrada (*breakeven*)**.
3. **Alvo Final:** Convergência do spread na **Zona Morta** (`WIN Justo ± 40 pts` após as 10h00).
4. **Stop Técnico e Stop Time:** Stop técnico calculado automaticamente na boleta (`180 pts` pós-10h / `250 pts` pré-10h) ou encerramento manual se o spread não convergir em **15 a 20 minutos**.

---

## 8. Comandos Rápidos de Auditoria no Fechamento

- **Resumo completo de disparos e bloqueios do dia:**
  ```powershell
  python _relatorio_dia.py
  ```
- **Estatística real do spread pós-10h (`BOVA11` ao vivo):**
  ```powershell
  python -c "import pandas as pd; df=pd.read_csv('Coletas/spread_historico.csv', sep=';'); print(df[df['modo']=='B3-REAL']['spread_pts'].describe())"
  ```
## 9. Sniper de Leilão (`win_abertura_sniper.py`)

Como o MetaTrader 5 não expõe o preço teórico do leilão de abertura via API oficial antes das `09h00`, o Sniper utiliza visão computacional para extrair essa leitura direto do book visual:

- **Detecção da Barra Azul (HSV):** Monitora a região calibrada em `config_regiao.json` (`top`, `left`, `width`, `height`) e identifica a tarja azul característica do leilão da B3 no MT5.
- **OCR com Âncora no Ponto (`Tesseract`):** Quando a barra azul está ativa, recorta a região, binariza o texto e extrai o **Preço Teórico de Abertura**, calculando em tempo real:
  - **Gap do Ajuste e Gap do Fechamento** (em pontos e direção);
  - **Distância para a POC do dia anterior**;
  - **Microfluxo / Aceleração** (variação acumulada das ofertas teóricas) e **Veredito** (`CONFIRMAÇÃO` vs `ALERTA DE FINTA`).
- **Ponte com o Motor (`Coletas/status_leilao_win.json`):** Publica `em_leilao: true` enquanto a barra azul está visível e `em_leilao: false` no milissegundo em que o book abre, liberando os disparos do `winfut_engine.py` sem atraso.
- **Histórico Diário:** Grava todas as leituras em `Coletas/coleta_preco_teorico_historico/` com rotação automática por data.

---

## 10. Orquestração do Pipeline Analítico (`main_pipeline.py` V2.4)

Disparado em segundo plano pelo `Agendador.py` a cada **5 minutos** (`~2,5s` de execução total), o pipeline processa os dados já coletados pelo `Coletor.py` sem disputar conexão com o MT5:

1. **Fase 1 (`Limpar_Imagens_TradingView`):** Limpeza e manutenção de arquivos temporários.
2. **Fase 2 (`Coleta_Noticias_Calendario`):** Atualiza o calendário econômico e manchetes do dia (o `Coletor.py` de cotações roda exclusivamente no `Agendador.py` para evitar conflito no MT5).
3. **Fase 3 (Análise & Estrutura):**
   - `Analise_Noticias` + `Validador` (38 ativos);
   - `Rodar_SMC_Regras`: Calcula *Order Blocks*, *Fair Value Gaps*, Liquidez (`BSL`/`SSL`), `POC` e `VWAP` nos tempos gráficos **`15m`**, **`5m`** e **`1m`**, gerando `AnaliseGraficaSMC_MTF.json` e `AnaliseGraficaSMC_Regras*.json`;
   - `MapearTendencia15Min` + `analisar_rompimento_10h` (snapshot do *Opening Range Breakout* das 10h00).
4. **Fases 4 a 7 (Calculadoras, Decisão V2 e Relatórios):**
   - `Calculadora` (spreads/DI/macro) + `CalculadoraEstimativaAbertura` (*Cost of Carry* DI/252);
   - `v2_rodar_decisao_completa`: Consolida o veredito institucional (`Decisao_V2.json`);
   - `Gerar_Relatorio_Mensagem` (`Relatorio_Executivo.md`) + `v2_gravar_sessao_win` (`Historico_Aberturas/`).

---

## 11. Solução Rápida de Problemas (*Troubleshooting*)

| Sintoma | Causa Provável | Como Resolver |
| :--- | :--- | :--- |
| **`BOVA11` não atualiza após `10h00`** | Símbolo oculto na *Observação de Mercado* do MT5 | Abrir o MT5, pressionar `Ctrl + U`, buscar `BOVA11` e clicar em **Mostrar**. |
| **Motor preso em `EM LEILÃO (Sniper)` após `09h05`** | O `win_abertura_sniper.py` foi fechado abruptamente com `em_leilao: true` | Apagar `Coletas/status_leilao_win.json` ou rodar o Sniper novamente (após `09h15` o motor ignora a trava automaticamente). |
| **Card SMC não aparece no painel** | `main_pipeline.py` ainda não rodou o primeiro ciclo do dia | Aguardar o ciclo de 5 min do `Agendador.py` ou rodar `python Rodar_SMC_Regras.py` manualmente. |
| **Painel Streamlit não reflete alteração de código** | Cache de sessão do navegador | Pressionar **`R`** com a aba do navegador focada ou reiniciar o `streamlit run`. |

