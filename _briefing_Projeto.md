Briefing Técnico: Pipeline de Coleta e Motor de Arbitragem (WINFUT)
1. Visão Geral da Arquitetura
O projeto consiste em um pipeline de coleta de dados de mercado (B3 e EUA) e um motor matemático que busca ineficiências (arbitragem) no WINFUT durante as aberturas.

Fontes de Dados: MetaTrader 5 (Genial), TradingView (Scanner e Calendário), BRAPI, BACEN e Finnhub.

Fluxo de Dados: O Coletor.py coleta e gera o DadosAtivosUnificados.json. O winfut_engine.py lê esse JSON a cada 10 segundos (nas aberturas) e calcula o "IBOV Sintético" para achar o "WIN Justo".

2. Inventário de Coleta e Limitações (O que temos e o que não temos)
O que É coletado com sucesso:
Futuros (MT5): WIN e WDO (OHLC D1, Last, Bid, Ask, Volume do dia, Contratos vigentes). DI1 (Volume, Bid, Ask).

Macro (TradingView): S&P 500 (ES1!), Nasdaq (NQ1!), VIX, DXY, US10Y, DI1F2027, DI1F2029, DI1F2031, Minério (SGX:FEF1!), Petróleo WTI (CL1!), Ouro.

ADRs (TradingView): VALE, PBR, ITUB, BBD, BDORY, BOLSY, EWZ. Inclui close, variacao_pct, premarket_change, premarket_close e premarket_volume.

Ações B3 (MT5): VALE3, PETR4, ITUB4, BBAS3, BBDC4, B3SA3, ELET3, WEGE3. Inclui last (close), bid, ask, session_close.

Ajustes B3 (BRAPI): B3_AJUSTE_WIN e B3_AJUSTE_WDO (Base oficial do fechamento do dia anterior).

Calendário: Eventos 2★ e 3★ do Brasil e EUA, com horário de Brasília.

Limitações Conhecidas (A Genial não fornece via MT5):
Market Book (Livro de Ofertas): Vem vazio ([]). O terminal até tem a janela, mas o servidor da corretora não envia os níveis.

Preço Teórico (Leilão): O campo price_theoretical retorna o sentinela -9.223...e+16. Foi tratado no código para retornar None.

Volume no MT5 para WIN/WDO: O session_volume vem zerado, mas o tick_volume funciona e é usado como fallback.

3. A Matemática do Motor (winfut_engine.py)
O motor calcula o WIN Justo através de 3 blocos ponderados, aplicando Paridade Cambial (o WDO afeta todas as conversões de USD para BRL).

Fórmula Base: Var_BRL = ((1 + Var_USD) * (1 + Var_WDO)) - 1

Bloco Commodities (Peso 30%): 55% VALE_BRL + 45% PBR_BRL.

Fallback: Se premarket_volume < 5000, usa Minério de Ferro (FEF1! * 0.65) ou Petróleo (CL1! * 0.60).

Bloco Bancos (Peso 25%): 60% ITUB_BRL + 40% BBD_BRL.

Fallback: Se premarket_volume < 5000, usa Juros DI Longo (DI1F2031).

Bloco Doméstico (Peso 45%): EWZ_BRL.

Fallback: Se premarket_volume < 15000, usa S&P 500 + Juros DI Longo.

Cálculo Final: WIN_Justo = WIN_AJUSTE * (1 + IBOV_Sintético).

Gatilho: Se |WIN_Atual - WIN_Justo| > 250 pts, há uma oportunidade.

Bugs Críticos Corrigidos no Motor:
BPS do DI Longo: O TradingView manda a variação em % (ex: 0.92%). O motor não deve multiplicar por 100 (daria 92 bps). Deve-se calcular a taxa anterior (taxa_atual / (1 + var_pct)) e subtrair. Resultado real: 13 bps.

Pré-Market Congelado: O TV não limpa o premarket_close após as 11:30. O motor só lê o pré-market estritamente entre 06:00 e 11:30. Após isso, lê o close regular.

Trava de Horário: O motor só opera entre 08:55 e 17:55 (Seg-Sex). Fora disso, ele hiberna.

4. Filtros de Proteção (Circuit-Breakers)
Mesmo com spread > 250 pts, o motor bloqueia a operação se:

Pânico Macro (Risk-Off): S&P 500 < -1.0% OU Nasdaq < -1.2% OU VIX > +8.0%.

Estresse Fiscal Local: Dólar (WDO) subiu > +0.60% E DI Longo subiu > +12 bps E DXY <= 0 E US10Y <= 0.

Histerese: O sinal precisa persistir por 5 segundos para ser confirmado (evita falsos positivos de milissegundos).

5. Automação e Agendamento (Agendador.py)
O agendador roda em modo Dual/Turbo:

08:55 às 10:30 (Turbo): O Coletor.py roda a cada 10 segundos.

10:31 às 17:55 (Normal): O Coletor.py roda a cada 30 segundos.

Fora do Horário: Roda a cada 5 minutos.

Pipeline Pesado (SMC, Calculadoras, Decisão): Roda via subprocess.Popen em background a cada 5 minutos, para não travar a coleta rápida.

6. Auditoria e Logs
Para cada sinal disparado (ou bloqueado), o motor gera:

Uma linha no Coletas/Sinais_Log.jsonl.

Uma cópia integral do JSON no momento exato do sinal em Coletas/Snapshots_Sinais/snapshot_YYYYMMDD_HHMMSS_STATUS_DIRECAO.json.
Isso permite fazer replay e auditar os números exatos que o motor viu no milissegundo do disparo.

7. Status Atual do Projeto
O pipeline foi testado e está 100% verde no inventário de schema.

O motor foi testado com simulação de estresse (dry-run) e os 3 cenários (Normal, Pânico Macro, Estresse Local) se comportaram perfeitamente, bloqueando ou disparando os sinais conforme programado.

O que estamos fazendo agora: Rodando o Dry-Run ao vivo na abertura do mercado (Segunda-feira, 07/12/2026) para capturar os primeiros logs e snapshots reais com as aberturas do WINFUT (09:00) e da B3 (10:00).

Este documento contém o estado da arte do sistema. Para retomar a conversa, basta ler as seções 3, 4 e 7.

This response is AI-generated, for reference only.

