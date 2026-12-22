# Relatório de Auditoria — Páginas (`pages/`) e Sobreposição de UI

**Escopo:** Análise das 20 páginas Streamlit em `pages/` (sem alterar o pipeline de coleta nem `config.py`).  
**Objetivo:** Mapear duplicações de código, helpers repetidos e sobreposição de métricas exibidas na tela (`UI/Render`), orientando um enxugamento visual seguro.

---

## 1. Resumo Executivo

* **Duplicação de código:** Não há cópia integral de páginas, mas existe forte repetição de componentes visuais e helpers de I/O:
  * `mini_velocimetro` está duplicado em **5 páginas** (`2`, `3`, `4`, `5`, `7`).
  * `carregar_json_defensivo` está duplicado em **8 páginas** (além de `carregar_json` em outras 2).
  * O par `3_⚡_Monitor_Abertura_Leilao.py` ↔ `5_📡_Ativos_Monitorados.py` concentra **27 blocos idênticos**, todos referentes ao `mini_velocimetro`.
  * Os helpers de cálculo ROM-5 (`calcular_ind_adrs_rom5`, `calcular_ind_externo_rom5`, `carregar_rom5`) estão duplicados entre `2_🎯_Setup_Abertura.py` e `3_⚡_Monitor_Abertura_Leilao.py`.
* **Sobreposição de dados exibidos (`UI/Render`):**
  * `VIX` é renderizado em **7 páginas**.
  * `GAP_LEILAO` é renderizado em **5 páginas**.
  * `AJUSTE` e `ADRS_EWZ` são renderizados em **4 páginas** cada.
  * `POC` e `VWAP` são renderizados em **3 páginas** cada.
  * `5.4_🎯_Motor_WINFUT` acumula todos os 6 conceitos principais simultaneamente.

---

## 2. Duplicações de Código e Arquivos Compartilhados

### 2.1 Funções com mesmo nome em múltiplas páginas
| Função | Qtd. Páginas | Páginas afetadas |
| :--- | :---: | :--- |
| `carregar_json_defensivo` | 8 | `3_⚡_Monitor_Abertura_Leilao`, `5_📡_Ativos_Monitorados`, `7.1_SMC_Regras`, `7.3_📥_Gerador_Profit_Pro`, `7.5_📅_Noticias`, `8.1_🗺️_Mapa_da_Aplicacao`, `8.2_🔢_Calculadora`, `9.5_📈_Historico_Macro` |
| `render_body` | 7 | `1`, `2`, `3`, `4`, `5`, `6`, `7` |
| `mini_velocimetro` | 5 | `2_🎯_Setup_Abertura`, `3_⚡_Monitor_Abertura_Leilao`, `4_⚡_WINFUT_Intraday`, `5_📡_Ativos_Monitorados`, `7_🔬_Analise_Tendencia` |
| `carregar_json` | 2 | `1_⚡_Dashboard_Leilao_AoVivo`, `6_📈_Matriz_de_Influencia` |
| `calcular_ind_adrs_rom5` | 2 | `2_🎯_Setup_Abertura`, `3_⚡_Monitor_Abertura_Leilao` |
| `calcular_ind_externo_rom5` | 2 | `2_🎯_Setup_Abertura`, `3_⚡_Monitor_Abertura_Leilao` |
| `carregar_rom5` | 2 | `2_🎯_Setup_Abertura`, `3_⚡_Monitor_Abertura_Leilao` |

### 2.2 JSONs mais compartilhados
* `AnaliseGraficaSMC_Regras.json` (8 páginas)
* `AnaliseGraficaSMC_MTF.json` (5 páginas)
* `DadosAtivosUnificados.json` (5 páginas)
* `Coleta_rom-5.json` (4 páginas)
* `Decisao_V2.json` (4 páginas)
* `AnaliseGraficaSMC_Regras_M1.json` (4 páginas)
* `AnaliseGraficaSMC_Regras_M15.json` (3 páginas)
* `EstimativaAbertura.json` (3 páginas)
* `Dados_Validados.json` (2 páginas)
* `Resultado_Calculadora_Operacional_Abertura.json` (2 páginas)

---

## 3. Onde Cada Métrica Aparece na Tela (`UI/Render` vs. Referência)

| Conceito | UI/Render (Exibido na tela) | Apenas Referência / Auxiliar | Onde deve ficar como destaque |
| :--- | :--- | :--- | :--- |
| **`GAP_LEILAO`** | `1`, `2`, `5.4`, `7.1`, `8.2` (5) | `3`, `6.1`, `6`, `7.4`, `7`, `99` (6) | `1_⚡_Dashboard_Leilao_AoVivo` e `2_🎯_Setup_Abertura` |
| **`AJUSTE`** | `1`, `2`, `5.4`, `9.5` (4) | `5`, `6.1`, `6`, `7.4`, `7` (5) | `2_🎯_Setup_Abertura` e `9.5_📈_Historico_Macro` |
| **`POC`** | `1`, `2`, `5.4` (3) | `3`, `4`, `7.1`, `7.3`, `7.4`, `7` (6) | `5.4_🎯_Motor_WINFUT` (compacto no `2`) |
| **`VWAP`** | `2`, `4`, `5.4` (3) | `7.1`, `7.3`, `7.4` (3) | `4_⚡_WINFUT_Intraday` e `5.4_🎯_Motor_WINFUT` |
| **`ADRS_EWZ`** | `2`, `3`, `4`, `5.4` (4) | `1`, `5`, `6`, `7.4`, `7` (5) | `5_📡_Ativos_Monitorados` e `6_📈_Matriz_de_Influencia` |
| **`VIX`** | `2`, `3`, `4`, `5.4`, `5`, `6`, `7` (7) | `7.4`, `9.5` (2) | `5_📡_Ativos_Monitorados` e `6_📈_Matriz_de_Influencia` (chip no `2`) |

---

## 4. Matriz de Exibição por Página (`pages/`)

| Página | Linhas | Métricas / Cartões na UI | Gráficos / Tabelas / HTML | Fontes principais | Papel / Sobreposição |
| :--- | :---: | :--- | :--- | :--- | :--- |
| `1_⚡_Dashboard_Leilao_AoVivo` | 512 | `Ajuste B3`, `Último Fechamento`, `POC Ontem`, `Distância da POC` | 1 gráfico, `st.dataframe` | `EstimativaAbertura.json`, `DadosAtivosUnificados.json`, `AnaliseGraficaSMC_*` | Leilão ao vivo; repete `Ajuste` e `POC` da `2` e `5.4` |
| `2_🎯_Setup_Abertura` | 860 | `Preço Atual (MT5)`, `Distância do Ajuste`, `POC Ontem` | 4 gráficos, `mini_velocimetro` | `Decisao_V2.json`, `Coleta_rom-5.json`, `EstimativaAbertura.json`, `DadosAtivosUnificados.json` | Pré-abertura 09:00; forte overlap com `1`, `3` e `5.4` |
| `3_⚡_Monitor_Abertura_Leilao` | 561 | `Preço Teórico do Leilão`, `Último Preço`, `Viés Consolidado V2` | 1 gráfico, `st.dataframe`, `mini_velocimetro` | `Coleta_rom-5.json` | Monitor de leilão; duplica `mini_velocimetro` e fluxo externo/ADRs |
| `4_⚡_WINFUT_Intraday` | 600 | `Status da Curva`, `Impacto Bolsa` | 1 gráfico, `mini_velocimetro` | `DadosAtivosUnificados.json`, `Decisao_V2.json`, `Resultado_SMC.json` | Intraday; mistura macro/ADRs/VIX com leitura SMC/ICT |
| `5.4_🎯_Motor_WINFUT` | 639 | *(nenhuma `st.metric`)* | 1 gráfico, `st.dataframe`, `components.html` | `DadosAtivosUnificados.json`, `status_leilao_win.json`, `AnaliseGraficaSMC_*` | Hub v2.5; acumula leilão, arbitragem, DI e SMC |
| `5_📡_Ativos_Monitorados` | 701 | *(nenhuma `st.metric`)* | 1 gráfico, `st.dataframe`, `st.table`, `mini_velocimetro` | `Coleta_rom-0.json`, `Coleta_rom-5.json` | Auditoria multimercado; 27 blocos iguais ao `mini_velocimetro` da `3` |
| `6.1_checklist_ict` | 395 | *(nenhuma `st.metric`)* | 1 gráfico | `checklist_ict_daily.json` | Checklist WING27 × US500 (isolado) |
| `6_📈_Matriz_de_Influencia` | 724 | *(nenhuma `st.metric`)* | 5 gráficos | `DadosAtivosUnificados.json`, `Decisao_V2.json`, `AnaliseGraficaSMC_Regras.json` | Correlação e pesos; concentra gráficos estáticos/históricos |
| `7.1_SMC_Regras` | 471 | *(nenhuma `st.metric`)* | 3 gráficos | `AnaliseGraficaSMC_*`, `Dados_Validados.json` | Estrutura M1/M5/M15, OB, FVG e liquidez |
| `7.2_📊_WIN_vs_SP500` | 534 | *(nenhuma `st.metric`)* | 3 gráficos | `candles_*_alinhado_win_*.json` | Comparativo WIN × US500 em BRT |
| `7.2_🤖_IA_SpikeImagem` | 270 | *(nenhuma `st.metric`)* | 1 gráfico | `AnaliseSpike_IA_Expert.json` | Visão/SMC via Groq (isolado) |
| `7.3_📥_Gerador_Profit_Pro` | 182 | *(nenhuma `st.metric`)* | 1 gráfico | `AnaliseGraficaSMC_Regras*.json` | Exportação NTSL (isolado) |
| `7.4_🤖_IA_Spike_Texto` | 295 | *(nenhuma `st.metric`)* | 1 gráfico | 10 JSONs (SMC, ROM, Decisão, Notícias, Calc.) | Resumo textual via Groq; consome quase tudo do ecossistema |
| `7.5_📅_Noticias` | 100 | *(nenhuma `st.metric`)* | 1 gráfico, `st.dataframe` | *(via pipeline/módulo)* | Calendário econômico |
| `7_🔬_Analise_Tendencia` | 650 | *(nenhuma `st.metric`)* | 1 gráfico, `mini_velocimetro` | `Coleta_rom-{minutos}.json` | Histograma 12 coletas rolantes; repete `mini_velocimetro` e VIX/ADRs |
| `8.1_🗺️_Mapa_da_Aplicacao` | 116 | *(nenhuma `st.metric`)* | 1 gráfico | `Mapa_Fluxo.json`, `Pipeline_Log.json` | Governança e logs do pipeline |
| `8.2_🔢_Calculadora` | 96 | *(nenhuma `st.metric`)* | 1 gráfico | *(sem JSON fixo)* | Dimensionamento e R:R |
| `8.3_🔑_Status_Chaves` | 94 | *(nenhuma `st.metric`)* | 1 gráfico, `st.dataframe` | *(memória/env)* | Auditoria de credenciais |
| `9.5_📈_Historico_Macro` | 252 | `Total de Sessões`, `Última Sessão`, `Desvio Médio` | 2 gráficos, `st.dataframe` | `*.json` (`Historico_Aberturas/`) | Série histórica de fechamentos/ajustes |
| `99_🗺️_Mapa_Mina` | 409 | *(nenhuma `st.metric`)* | 1 gráfico, `st.dataframe` | `mapa_fluxo.json`, `mapa_mina.json` | Auditoria de campos e órfãos |

---

## 5. Plano Recomendado de Enxugamento (Ordem Segura)

1. **Centralizar componentes e helpers:** Criar `ui/componentes_comuns.py` com `mini_velocimetro` e `carregar_json_defensivo`, substituindo as cópias nas páginas `2`, `3`, `4`, `5`, `7` e nos utilitários.
2. **Consolidar cálculos ROM-5:** Unificar `calcular_ind_adrs_rom5`, `calcular_ind_externo_rom5` e `carregar_rom5` em módulo compartilhado usado por `2_🎯_Setup_Abertura.py` e `3_⚡_Monitor_Abertura_Leilao.py`.
3. **Limpar `VIX` duplicado:** Manter `TVC:VIX` como cartão principal em `5_📡_Ativos_Monitorados` e `6_📈_Matriz_de_Influencia` (e chip compacto em `2_🎯_Setup_Abertura`), removendo gauges redundantes de `3`, `4` e `7`.
4. **Reposicionar `ADRS_EWZ`:** Concentrar a tabela completa na `5_📡_Ativos_Monitorados` e reduzir o bloco em `3` e `4` a um indicador agregado.
5. **Desafogar `5.4_🎯_Motor_WINFUT` e `1_⚡_Dashboard_Leilao_AoVivo`:** Deixar `Ajuste B3` e `POC Ontem` como métricas principais no `2_🎯_Setup_Abertura` e na série (`9.5`), mantendo apenas delta/referência no leilão (`1`) e resumo estrutural no motor (`5.4`).