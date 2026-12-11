# Graph Report - Analisador_Financeiro  (2026-12-11)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 1151 nodes · 2845 edges · 59 communities (41 shown, 18 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 60 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `95f28e28`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- os
- datetime
- motor_previsao.py
- win_session_builder.py
- sys
- Motor_SMC_Regras.py
- 4_⚡_WINFUT_Intraday.py
- 1_⚡_Dashboard_Leilao_AoVivo.py
- cache_candles.py
- Coletor.py
- 2_🎯_Setup_Abertura.py
- metatrader5
- minerador.py
- pesos
- pandas
- re
- Inventario_Coletas V2.py
- 7_🔬_Analise_Tendencia.py
- json
- analisar_rompimento_10h.py
- 5_📡_Ativos_Monitorados.py
- streamlit
- 3_⚡_Monitor_Abertura_Leilao.py
- SessionHistoryService
- pathlib
- 3_page_cockpit_pregao.py
- TestMapasCentralizados
- gerar_docs.py
- gerar_dump_completo.py
- Inventario_Coletas.py
- 2_analise_detalhada.py
- v2_orchestrator.py
- Gerar_Relatorio_Mensagem.py
- audit_camada2.py
- V2Orchestrator
- collections
- 9.5_📈_Historico_Macro.py
- KeyManager
- analisar_historico_v2.py
- 7.3_📥_Gerador_Profit_Pro.py
- argparse
- MapearTendencia15Min.py
- Gerar_Mapa_Fluxo.py
- investigar_fantasmas.py
- 1_dashboard_v2.py
- 8.3_🔑_Status_Chaves.py
- _relatorio_dia.py
- 7.5_📅_Noticias.py

## God Nodes (most connected - your core abstractions)
1. `WinSession` - 21 edges
2. `analisar_smc()` - 20 edges
3. `OpeningScenarioEngine` - 17 edges
4. `WinSessionBuilder` - 17 edges
5. `main()` - 16 edges
6. `SetupService` - 15 edges
7. `Candle` - 15 edges
8. `ConfigSMC` - 15 edges
9. `executar_pipeline_coleta()` - 15 edges
10. `LeilaoService` - 14 edges

## Surprising Connections (you probably didn't know these)
- `_obter_abertura_leilao()` --calls--> `LeilaoService`  [EXTRACTED]
  NOVO_MOTOR_PREVISAO_ABERTURA/dados/coletor_dados.py → v2/core/services/leilao_service.py
- `carregar_candles_mt5()` --calls--> `obter_candles()`  [EXTRACTED]
  pages/7.1_📊_SMC_Regras.py → cache_candles.py
- `V2Orchestrator` --uses--> `PredictionService`  [INFERRED]
  v2/core/engines/v2_orchestrator.py → v2/core/services/prediction_service.py
- `carregar_leilao_ocr()` --calls--> `LeilaoService`  [EXTRACTED]
  pages/1_⚡_Dashboard_Leilao_AoVivo.py → v2/core/services/leilao_service.py
- `main()` --calls--> `gerar_cenario_abertura()`  [EXTRACTED]
  v2_gravar_sessao_win.py → v2/core/engines/opening_scenario_engine.py

## Import Cycles
- None detected.

## Communities (59 total, 18 thin omitted)

### Community 0 - "os"
Cohesion: 0.06
Nodes (39): _deletar(), _human(), main(), _tamanho_pasta(), _zipar(), gerar_arvore(), classificar_categoria(), coletar_arquivos() (+31 more)

### Community 1 - "datetime"
Cohesion: 0.06
Nodes (13): DecisionContext, AtivoSnapshot, MarketContext, NewsContext, PredictionContext, VisionContext, ConfluenceEngine, DecisionEngine (+5 more)

### Community 2 - "motor_previsao.py"
Cohesion: 0.06
Nodes (28): analisar_ajuste(), atualizar_analise_pos_abertura(), _calcular_probabilidades(), gerar_cenarios(), classificar_gap(), carregar_configuracoes(), executar_previsao(), PrevisaoAberturaOrquestrador (+20 more)

### Community 3 - "win_session_builder.py"
Cohesion: 0.08
Nodes (25): ComportamentosPossiveis, Distancias, EconomicNewsContext, GapInfo, MarketContextWIN, NiveisPivot, OpeningScenario, PrecosReferencia (+17 more)

### Community 4 - "sys"
Cohesion: 0.06
Nodes (27): iniciar_tunel(), localizar_cloudflared(), main(), verificar_streamlit(), calcular_abertura_win(), _carregar_cache_var(), carregar_niveis_institucionais_smc(), _carregar_ohlc_ontem_lasttick() (+19 more)

### Community 5 - "Motor_SMC_Regras.py"
Cohesion: 0.10
Nodes (41): obter_candles_multi_tf(), contar_flips(), main(), rodar_slices(), analisar_smc(), aplicar_lookback(), _calcular_atr(), calcular_confianca() (+33 more)

### Community 6 - "4_⚡_WINFUT_Intraday.py"
Cohesion: 0.10
Nodes (43): buscar_metrica(), buscar_metrica_rom5(), _calc_blue_chips(), _calc_di(), _calc_macro(), calcular_score_intraday(), carregar_dados_absolutos(), extrair_valor_objeto() (+35 more)

### Community 7 - "1_⚡_Dashboard_Leilao_AoVivo.py"
Cohesion: 0.08
Nodes (17): _calc_aberturas(), _calc_vies_macro(), _carregar_dados_base(), carregar_estimativa_calculada(), carregar_historico_csv_recente(), carregar_json(), carregar_leilao_ocr(), _cor_voto() (+9 more)

### Community 8 - "cache_candles.py"
Cohesion: 0.09
Nodes (23): _arquivar_contratos_antigos(), _base_symbol(), _cache_path(), _detectar_gaps(), _fetch_mt5(), invalidar_cache(), _ler_cache(), limpar_arquivo_antigo() (+15 more)

### Community 9 - "Coletor.py"
Cohesion: 0.09
Nodes (24): _build_session(), capturar_last_do_mt5(), coletar_ajuste_brapi(), coletar_ajuste_oficial(), coletar_bacen_ptax(), coletar_di1_mt5(), coletar_finnhub(), _um() (+16 more)

### Community 10 - "2_🎯_Setup_Abertura.py"
Cohesion: 0.13
Nodes (22): calcular_ind_adrs_rom5(), calcular_ind_externo_rom5(), carregar_json_absoluto(), carregar_rom5(), ConfigSetup09, _extrair_duplo(), _extrair_p(), _fmt() (+14 more)

### Community 11 - "metatrader5"
Cohesion: 0.14
Nodes (21): agora(), coletar_ativo(), conectar_mt5(), _escrever_json_atomico(), executar_coleta_mt5_v2(), main(), obter_book(), obter_contratos() (+13 more)

### Community 12 - "minerador.py"
Cohesion: 0.16
Nodes (19): analisar(), carregar_tickers(), classificar_camada(), detectar_anomalias(), deve_ignorar(), extrair_campos_json(), gerar_markdown(), inventariar_campos() (+11 more)

### Community 13 - "pesos"
Cohesion: 0.08
Nodes (24): configuracoes_motor, direcao_limiares, margem_faixa_padrao, max_gap_realista, absoluto, ajuste_confluente, gap_limiares_pct, extremo (+16 more)

### Community 14 - "pandas"
Cohesion: 0.15
Nodes (17): _calc_situacao_atual(), _calcular_acao(), carregar_json(), _cor_valor(), _cor_vies(), _detectar_cenario(), _direcao_macro(), _get_preco() (+9 more)

### Community 15 - "re"
Cohesion: 0.17
Nodes (13): colapsar_parenteses_multilinea(), construir_tabela_simbolos(), deve_ignorar(), escanear_codigo(), extrair_json_literal(), gerar_mermaid(), main(), resolver_expr_path() (+5 more)

### Community 16 - "Inventario_Coletas V2.py"
Cohesion: 0.18
Nodes (20): _banner(), _campos_do_bloco(), _classificar_item_ram(), _clip(), detectar_problemas(), _diff_bloco(), _diff_campos(), _diff_ram() (+12 more)

### Community 17 - "7_🔬_Analise_Tendencia.py"
Cohesion: 0.18
Nodes (19): _buscar_valor(), _calc_adrs_br(), _calc_compostos(), _calc_mercado_externo(), _calc_momentum(), carregar_coleta_rom(), carregar_todas_coletas(), _cor_status() (+11 more)

### Community 18 - "json"
Cohesion: 0.17
Nodes (13): calcular_metricas(), carregar_dados_validados(), carregar_json(), gerar_relatorio(), main(), audit_mt5(), audit_ram(), audit_unificado() (+5 more)

### Community 19 - "analisar_rompimento_10h.py"
Cohesion: 0.21
Nodes (17): bloco_ativos(), linha(), bloco_decisao(), bloco_estimativa(), bloco_metricas(), bloco_risco_orb(), bloco_smc(), bloco_vela10() (+9 more)

### Community 20 - "5_📡_Ativos_Monitorados.py"
Cohesion: 0.20
Nodes (12): buscar_valor(), calcular_media_categoria(), carregar_json_defensivo(), carregar_rom_dict(), _carregar_tudo(), mini_velocimetro(), _render_abas_categorias(), _abs_var_rom0() (+4 more)

### Community 21 - "streamlit"
Cohesion: 0.24
Nodes (12): render_home_page(), _bloco_cenarios(), _bloco_estruturas(), _bloco_parametros(), carregar_candles_mt5(), carregar_json_defensivo(), _grafico_m1(), _grafico_m15() (+4 more)

### Community 22 - "3_⚡_Monitor_Abertura_Leilao.py"
Cohesion: 0.25
Nodes (15): calcular_ewz_rom5(), calcular_ind_adrs_rom5(), calcular_ind_externo_rom5(), calcular_spread_rom5(), carregar_json_defensivo(), carregar_rom5(), _get_var_rom5(), mini_velocimetro() (+7 more)

### Community 23 - "SessionHistoryService"
Cohesion: 0.18
Nodes (4): _historico_dir(), _raiz_projeto(), _serializar(), SessionHistoryService

### Community 24 - "pathlib"
Cohesion: 0.15
Nodes (4): _as_str(), caminho_json(), id_interno(), carregar_json_defensivo()

### Community 25 - "3_page_cockpit_pregao.py"
Cohesion: 0.20
Nodes (8): _buscar_var_universal(), _carregar_json_absoluto(), _carregar_tudo(), _extrair_valor_objeto(), _render_bloco_mercado(), _render_bloco_smc(), render_body(), _render_sidebar()

### Community 27 - "gerar_docs.py"
Cohesion: 0.28
Nodes (7): _arvore_rec(), _e_pasta_compacta(), gerar_arvore(), gerar_inventario(), _ignorar(), main(), _walk_dir()

### Community 28 - "gerar_dump_completo.py"
Cohesion: 0.32
Nodes (8): _arvore_categoria(), _bloco_arquivo(), _e_pasta_compacta(), gerar_categoria(), _ignorar_arquivo(), _ignorar_dir(), _listar_arquivos(), main()

### Community 29 - "Inventario_Coletas.py"
Cohesion: 0.31
Nodes (11): _banner(), _clip(), exportar_json(), exportar_markdown(), imprimir_detalhado(), imprimir_resumo(), main(), _render_md() (+3 more)

### Community 30 - "2_analise_detalhada.py"
Cohesion: 0.29
Nodes (8): carregar_json_cached(), _estilo_row_variacao(), _estilo_variacao(), _f(), render_body(), _render_secao_engine(), _render_secao_mercado(), _snapshot()

### Community 31 - "v2_orchestrator.py"
Cohesion: 0.29
Nodes (4): analisar_noticias_lote(), classificar_risco(), executar_v2(), main()

### Community 32 - "Gerar_Relatorio_Mensagem.py"
Cohesion: 0.29
Nodes (7): _calcular_derivados(), _carregar_estado(), carregar_json(), executar(), get_num_fmt(), get_preco_str(), get_var_str()

### Community 33 - "audit_camada2.py"
Cohesion: 0.47
Nodes (8): audit_decisao(), audit_estimativa(), audit_metricas(), audit_resultado(), audit_smc(), _fmt_ts(), _load(), main()

### Community 36 - "9.5_📈_Historico_Macro.py"
Cohesion: 0.33
Nodes (5): carregar_json_defensivo(), _cor_direcao(), _extrair_vix(), _render_historico(), _estilizar()

### Community 38 - "analisar_historico_v2.py"
Cohesion: 0.39
Nodes (5): analisar_grupo(), carregar_amostras(), _extrair_hora(), filtrar(), main()

### Community 39 - "7.3_📥_Gerador_Profit_Pro.py"
Cohesion: 0.32
Nodes (4): carregar_json_defensivo(), construir_bloco_ntsl(), formatar_linha_ntsl(), obter_tempo_ntsl()

### Community 40 - "argparse"
Cohesion: 0.48
Nodes (4): analisar(), carregar_amostras(), main(), percentil()

### Community 41 - "MapearTendencia15Min.py"
Cohesion: 0.38
Nodes (3): analisar_arquivos_e_gerar_comparativo(), carregar_e_mapear_coleta(), determinar_tendencia()

### Community 42 - "Gerar_Mapa_Fluxo.py"
Cohesion: 0.60
Nodes (3): extrair_jsons_referenciados(), extrair_scripts_do_main_pipeline(), gerar_mapa()

### Community 43 - "investigar_fantasmas.py"
Cohesion: 0.60
Nodes (5): classificar(), classificar_campo(), deve_ignorar(), main(), procurar_em_projeto()

### Community 44 - "1_dashboard_v2.py"
Cohesion: 0.47
Nodes (3): carregar_json_defensivo(), formatar_status_ctx(), _render_dashboard()

## Knowledge Gaps
- **18 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Should `os` be split into smaller, more focused modules?**
  _Cohesion score 0.05594679186228482 - nodes in this community are weakly interconnected._
- **Should `datetime` be split into smaller, more focused modules?**
  _Cohesion score 0.057511737089201875 - nodes in this community are weakly interconnected._
- **Should `motor_previsao.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06398390342052314 - nodes in this community are weakly interconnected._
- **Should `win_session_builder.py` be split into smaller, more focused modules?**
  _Cohesion score 0.07787698412698413 - nodes in this community are weakly interconnected._
- **Should `sys` be split into smaller, more focused modules?**
  _Cohesion score 0.05961426066627703 - nodes in this community are weakly interconnected._
- **Should `Motor_SMC_Regras.py` be split into smaller, more focused modules?**
  _Cohesion score 0.103424178895877 - nodes in this community are weakly interconnected._
- **Should `4_⚡_WINFUT_Intraday.py` be split into smaller, more focused modules?**
  _Cohesion score 0.09577677224736049 - nodes in this community are weakly interconnected._