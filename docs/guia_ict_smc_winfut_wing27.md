# Guia Operacional Completo ICT/SMC — WINFUT (WING27)

**Versão:** Consolidada (Parte 1 + Módulo Complementar — 18/12/2026)  
**Foco:** Abertura B3, Correlação com Nova York (S&P 500), Divergência SMT, Notícias dos EUA, Setup Silver Bullet e Estudo de Caso Real.  
**Gestão Fixa de Referência:** Alvo de **300 pts** (R\$ 60,00/contrato) | Stop de **250 pts** (R\$ 50,00/contrato).  
**Base de Fuso Horário Atual:** Inverno nos EUA (`EST`, UTC-5) vs. Brasília (`BRT`, UTC-3) → **NY está 2 horas atrás de Brasília**.

---

## Sumário

1. [Mapa Completo de Horários do Pregão (BRT)](#1-mapa-completo-de-horários-do-pregão-brt)
2. [Como os 30 Minutos de NY (11:30–12:00 BRT) Funcionam na Prática](#2-como-os-30-minutos-de-ny-11301200-brt-funcionam-na-prática)
3. [Conceito Silver Bullet (ICT) e Leitura de Estrutura](#3-conceito-silver-bullet-ict-e-leitura-de-estrutura)
4. [Correlação e Divergência SMT (S&P 500 vs. WINFUT)](#4-correlação-e-divergência-smt-sp-500-vs-winfut)
5. [Europa (Londres) e Notícias Americanas de Alto Impacto](#5-europa-londres-e-notícias-americanas-de-alto-impacto)
6. [Checklist Pré-Entrada — Silver Bullet 12:00 BRT (WING27)](#6-checklist-pré-entrada--silver-bullet-1200-brt-wing27)
7. [Estudo de Caso Real — Pregão de 18/12/2026 (M5 e M1)](#7-estudo-de-caso-real--pregão-de-18122026-m5-e-m1)
8. [Rotina de Treino Diário Pós-Janela (12:45 BRT)](#8-rotina-de-treino-diário-pós-janela-1245-brt)

---

## 1. Mapa Completo de Horários do Pregão (BRT)

| Horário (BRT) | Evento / Janela | Função no Operacional | O que observar (ICT/SMC) |
| :--- | :--- | :--- | :--- |
| **08:45** | Pré-mercado (Europa / Londres) | **Apenas contexto** | Londres abre por volta das 05:00 BRT (inverno europeu) e **não gera gatilho direto**. Olhe apenas se a Europa está positiva/negativa e onde estão as máximas/mínimas da madrugada no futuro do S&P 500 (`ES1!`). |
| **09:00 – 09:30** | **Abertura do Futuro WIN** | **Contexto e Marcação** | Formação da faixa inicial (*Initial Balance*), leilão e busca do Ajuste Diário. Liquidez puramente local; marque o primeiro topo e fundo do dia. |
| **10:00 – 11:00** | **Abertura à Vista B3 (Ações)** | **Janela 1 — Execução Local** | Entrada do dinheiro real em Vale, Petrobras e bancos. Dispara *sweeps* nos extremos formados entre 09:00 e 10:00, seguidos de *displacement* e criação de FVG no M1. |
| **11:30 – 12:00** | **Abertura NY (NYSE/Nasdaq)** | **Observação (*Judas Swing*)** | **Tire a mão do mouse.** Os robôs de arbitragem sincronizam o WIN com o S&P 500/Nasdaq, gerando pavios longos e falsos rompimentos. Marque a máxima e a mínima das 10:00–11:30 e veja qual lado NY decide varrer. |
| **12:00 – 12:45** | **ICT Silver Bullet Manhã** (10h–11h NY) | **Janela 2 — Execução NY** | Após a finta das 11:30–12:00, o preço tende a entregar o deslocamento real com FVG limpo no M1/M5. **Regra de corte:** após **12:45 BRT**, evite novas entradas devido ao esvaziamento do almoço brasileiro. |
| **16:00 – 17:00** | ICT Silver Bullet Tarde (14h–15h NY) | **Descartada** | *Fora do operacional:* baixa liquidez no WINFUT e pior relação risco/retorno comparada à manhã. |

### Ajuste Rápido para Horário de Verão dos EUA (`EDT`, Março a Novembro)

Quando os EUA entrarem no horário de verão (`EDT`, UTC-4), a diferença cai para **1 hora** atrás de Brasília:

* **Abertura NY:** 10:30 BRT (em vez de 11:30)
* **Silver Bullet Manhã:** 11:00 – 12:00 BRT (em vez de 12:00 – 13:00)
* **Silver Bullet Tarde:** 15:00 – 16:00 BRT *(permanece descartada)*

---

## 2. Como os 30 Minutos de NY (11:30–12:00 BRT) Funcionam na Prática

Essa meia hora entre a abertura da bolsa americana e o início do Silver Bullet é o clássico ***Judas Swing*** (a finta institucional antes do movimento real):

1. **11:30 – 11:40 BRT (Ruído e arbitragem):** Sincronização algorítmica entre WING27 e S&P 500/Nasdaq; pavios longos para os dois lados.
2. **11:40 – 11:55 BRT (Varredura / *Sweep*):** Movimento rápido para acionar stops de quem ficou posicionado na máxima ou mínima de 10:00–11:30 BRT.
3. **11:55 – 12:00 BRT (Preparação do deslocamento):** Absorção da primeira leva de ordens americanas e formação do *displacement* + FVG que será operado na janela das **12:00 – 12:45 BRT**.

| Padrão Visto no M1 | Comportamento | Ação |
| :--- | :--- | :--- |
| **Falso rompimento (*Sweep*)** | Rompe rápido topo/fundo de 10h–11h30 e volta com candle forte. | **Melhor cenário.** Aguarde o FVG para entrar após as 12:00. |
| **Serra / Chicote (*Chop*)** | Pavios grandes para ambos os lados sem sair do lugar. | **Ficar de fora.** Alto risco de stop de 250 pts por ruído. |
| **Tendência direta (*Drive*)** | S&P 500 e WIN disparam juntos sem olhar para trás. | Não opere contra o fluxo; espere pullback estruturado após as 12:00. |

---

## 3. Conceito Silver Bullet (ICT) e Leitura de Estrutura

O **Silver Bullet** é um setup de alta probabilidade baseado em quatro passos sequenciais:

1. **Sweep de Liquidez:** O preço varre stops acima de um topo recente (para venda) ou abaixo de um fundo recente (para compra).
2. **Displacement (Deslocamento Forte):** Movimento agressivo na direção oposta, com candles de corpo cheio.
3. **Criação de FVG (*Fair Value Gap*):** Deixa um desequilíbrio claro de preço (lacuna entre o pavio do candle 1 e do candle 3).
4. **Retorno ao FVG (Gatilho):** O preço volta para preencher/testar o FVG com rejeição, abrindo a entrada na direção do deslocamento.

### Cenários de Decisão

* **Setup Confirmado:** Preço retorna ao FVG e rejeita com força → Entrada buscando a liquidez oposta (alvo de 300 pts).
* **Invalidação:** Preço rompe e fecha acima do topo (ou abaixo do fundo) do *sweep* com volume → Estrutura quebrada, cancele imediatamente o viés anterior.
* **Continuação Fraca:** Preço lateraliza dentro do FVG sem rejeição clara → Aguardar novo deslocamento (ou encerrar após 12:45 BRT).

---

## 4. Correlação e Divergência SMT (S&P 500 vs. WINFUT)

**O que é SMT (*Smart Money Technique*)?**  
É uma **divergência entre dois ativos correlacionados** que normalmente se movem juntos. Quando um deles rompe um extremo e o outro não consegue acompanhar, isso revela distribuição ou acumulação institucional.

* **Qual gráfico acompanhar:** Deixe aberto lado a lado o **futuro do S&P 500 (`ES1!` ou `MES1!` no TradingView)**, e não o índice à vista (`SPX`), pois o futuro reage em tempo real junto com os robôs de arbitragem do WIN.
* **Regra de uso:** O SMT **não é gatilho de entrada cega** — é um **filtro de confirmação** para validar seu *displacement* + FVG no WING27.
* **Alerta crítico de feed (atraso):** Se o gráfico do `ES1!` exibir o selo **`10 min delayed`** (como no TradingView gratuito), **não utilize para decisão ao vivo** — os candles não correspondem ao minuto atual. Sempre alinhe os horários minuto a minuto se for revisar o histórico.

| S&P 500 (`ES1!`) | WINFUT (`WING27`) | Leitura Institucional |
| :--- | :--- | :--- |
| **Novo Topo (*HH*)** | **Topo mais baixo (*LH*)** | **SMT Baixista:** NY varreu stops acima, mas no Brasil não houve força compradora → Procure FVG de **venda** no WIN. |
| **Novo Fundo (*LL*)** | **Fundo mais alto (*HL*)** | **SMT Altista:** Pânico lá fora foi absorvido aqui → Procure FVG de **compra** no WIN. |
| **Novo Topo (*HH*)** | **Novo Topo (*HH*)** | **Correlação Alinhada:** Sem divergência (força compradora real). |

> **Atenção:** Evite usar SMT em dias de notícia puramente brasileira (Copom, pacote fiscal, balanços pesados de Vale/Petrobras), pois o mercado local pode se descolar de NY.

---

## 5. Europa (Londres) e Notícias Americanas de Alto Impacto

### Abertura da Europa (Londres)
* **Horário:** Por volta das **05:00 BRT** (inverno europeu) ou **04:00 BRT** (verão europeu).
* **Interferência no WIN:** Não entra como janela de execução. Use apenas às **08:45 BRT** como contexto rápido (humor global e extremos da madrugada no `ES1!`).

### Notícias Americanas (BRT — Inverno EUA)

| Notícia Americana | Horário (BRT) | Impacto no WIN | Como Agir (ICT/SMC) |
| :--- | :--- | :--- | :--- |
| **Payroll / CPI / PIB** | **10:30 BRT** | **Altíssimo** (cai no meio da Janela 1) | Não clique antes nem no 1º minuto. Espere 2 a 5 min (10:32–10:35) para usar a notícia como o motor do *sweep* e operar apenas o FVG pós-deslocamento. |
| **ISM Manufatura / Confiança do Consumidor** | **12:00 BRT** | **Moderado/Alto** (virada da Janela 2) | Aguarde os primeiros 2 a 5 min (12:02–12:05) antes de validar a entrada do Silver Bullet. |
| **Decisão de Juros do Fed (FOMC)** | **16:00 BRT** | **Extremo** | Sem impacto no seu operacional, pois a Janela 3 está descartada. |

---

## 6. Checklist Pré-Entrada — Silver Bullet 12:00 BRT (WING27)

### Etapa 1 — Janela & Contexto (11:30–12:00 BRT)
* [ ] Relógio dentro da janela válida (**12:00 às 12:45 BRT**), sem antecipar cliques no ruído de 11:30–11:55.
* [ ] Extremos da manhã (**10:00–11:30 BRT**) marcados no gráfico.
* [ ] Futuro do S&P 500 (`ES1!`) em **tempo real** alinhado com a direção do trade (ou apresentando divergência **SMT** a favor da operação).
* [ ] Sem notícia americana saindo exatamente no minuto do clique (aguardar 2–5 min se houver dado às 12:00).

### Etapa 2 — Estrutura & Gatilho (M1/M5)
* [ ] *Sweep* de liquidez confirmado (*Judas Swing*) com pavio ou fechamento de volta para dentro da faixa.
* [ ] *Displacement* forte + criação de FVG claro no M1.
* [ ] Retorno do preço ao FVG com sinal de rejeição (nunca entrar em lateralização).

### Etapa 3 — Gestão & Execução (300/250 pts)
* [ ] Stop técnico de **250 pts** posicionado após o ponto de invalidação (*sweep*).
* [ ] Alvo de **300 pts** livre de barreiras imediatas até a próxima liquidez.
* [ ] Ordem **OCO** configurada (R\$ 50,00 de risco / R\$ 60,00 de alvo por contrato) — proibido mover o stop no prejuízo.

---

## 7. Estudo de Caso Real — Pregão de 18/12/2026 (M5 e M1)

### Mapa no Gráfico de 5 Minutos (Contexto e Liquidez)
As 5 marcações essenciais do pregão de **18/12/2026** no **WING27 M5**:
1. **09:00 — Máx. Inicial (`~168.050`):** Topo de abertura após *gap* de baixa de ontem; ímã natural da manhã.
2. **10:10 — Sweep Abertura B3 (`~167.750`):** Puxada rápida acima do topo das 09:55 logo após a abertura à vista das 10:00, disparando a perna vendedora da manhã.
3. **10:25 — Fundo da Manhã (`~166.600`):** Mínima relevante formada antes da abertura de NY.
4. **11:05–11:30 — Topo Pré-NY (`~167.350`):** Teto da consolidação antes da entrada da arbitragem americana.
5. **11:40–11:50 — Judas Swing / Sweep NY (`~166.560`):** Varredura de stops abaixo do fundo da manhã (`166.600`), deixando pavio de rejeição.

### Execução e Invalidação no Gráfico de 1 Minuto (Silver Bullet)
As 5 marcações no **WING27 M1**:
1. **Topo do Judas Swing 11:31 (`~167.425`):** Alvo natural de liquidez superior pós-virada.
2. **Sweep Fundo 11:47 (`~166.560`):** Captura de liquidez abaixo do fundo da manhã exatamente enquanto o `ES1!` subia forte (entre 11:40 e 11:53, o S&P 500 foi até `~7.292` — configurando **SMT Altista** no recorte alinhado).
3. **Invalidação Baixista (`~167.115`):** Topo das 11:43 (origem da perna vendedora). Seu rompimento com corpo cheio para cima **cancelou imediatamente** a ideia de venda em `166.900–167.050`.
4. **Displacement Comprador (`12:04–12:08`):** Candles verdes fortes e contínuos rompendo `~167.115` e a VWAP diária (`167.202`), confirmando virada compradora (*Market Structure Shift*).
5. **FVG Altista / Zona de Pullback (`~166.920–167.050`):** Faixa deixada pelo deslocamento comprador — ponto técnico de retorno para entrada de compra (evitando comprar esticado em `167.210`).

---

## 8. Rotina de Treino Diário Pós-Janela (12:45 BRT)

Todos os dias, ao encerrar a **Janela 2 (12:45 BRT)**, reserve **5 minutos** para consolidar a leitura visual:

1. Salve **dois prints** do pregão (`M5` e `M1`) com escala de preço e horário visíveis.
2. Trace as **5 marcações do M5** (máxima inicial, *sweep* 10:00, fundo da manhã, topo pré-NY, *sweep* de NY).
3. Trace as **5 marcações do M1** (topo *Judas Swing*, invalidação, *sweep*, *displacement*, FVG/pullback).
4. Anote no diário de trade:
   * Houve divergência **SMT** com o `ES1!`? (E o feed estava em tempo real?)
   * O setup respeitou a gestão fixa (**300 pts alvo / 250 pts stop**) e a regra de **não operar a Janela 3 (16:00–17:00 BRT)**?

*(Após 10 pregões repetindo esse exercício, o olho passa a identificar sweep + displacement + FVG em tempo real sem depender de indicadores.)*