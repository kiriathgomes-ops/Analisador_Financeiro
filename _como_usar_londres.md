Para quem opera a abertura do WINFUT às 09h00, a observação principal é separar leitura de contexto de gatilho de arbitragem:
Antes das 10h00 (modo ADR-PRE), o WIN_JUSTO não é um "ímã" confiável para operar contra o preço quando o spread passa de 1.000 pts. Ele serve muito mais para validar se o gap de abertura tem respaldo externo do que para apostar em reversão imediata.
O que observar às 09h00 com esse tipo de spread
1.	Quem está liderando o movimento:
Nos seus dados das 09h43, WIN_FUT (-1,26%) e EWZ (-1,33%) estavam alinhados na queda, enquanto o WIN_JUSTO (169.425) ficou mais alto por causa de PETR_ADR positivo (+1,27%) e da fórmula de paridade usando variacao_pct antes da liquidez plena.
o	Regra prática: se WIN_FUT, EWZ e SP500_FUT apontam na mesma direção, não compre contra o gap só porque o spread está em -1.295 ou -1.655 pts.
2.	A trava BLOQUEADO_SPREAD (> 1.200 pts) protege a boleta:
Na abertura das 09h00, mantenha esse bloqueio ativo. Se quiser operar a abertura, use sua leitura de estrutura (SMC/ICT, liquidez, MSS/FVG e alinhamento com US500/Londres) em vez de tentar arbitrar o spread sintético.
3.	Janela 09h00–10h00 vs. 10h00+:
o	09h00–09h59 (ADR-PRE): use o spread apenas como termômetro (ex.: se o futuro abre caindo forte e os ADRs começam a acelerar para baixo junto, o fluxo é direcional, não distorção).
o	A partir das 10h00 (B3-REAL): quando pelo menos 7 das 8 blue chips saem do leilão, o preço justo passa a refletir a carteira à vista real — aí sim o spread volta a ser uma métrica operacional confiável para o motor.
Em resumo: na abertura das 09h00, spread extremo em ADR-PRE é alerta de cautela (e possível tendência/gap real), não sinal de compra contra o movimento. Se quiser, ajustamos o 5.4_🎯_Motor_WINFUT.py para exibir exatamente essa distinção visualmente no card de bloqueio antes das 10h00.





Para usar o S&P 500 (US500 / ES1!) e a sessão de Londres na abertura do WING27 às 09h00 BRT dentro do seu fluxo ICT, a ideia é tratar Londres como o mapa de liquidez externa antes da B3 abrir e usar o US500 para validar direção e divergência SMT.
1. O que marcar antes das 09h00 BRT
No US500 (via cache_candles_sp500.py / _london_levels.py), foque na janela de Londres (04:00–09:00 BRT):
•	Máxima de Londres (LH): principal pool de liquidez compradora (BSL).
•	Mínima de Londres (LL): principal pool de liquidez vendedora (SSL).
•	Posição do preço às 08h55–09h00: veja se o US500 está rompendo Londres com força, varrendo um extremo (sweep) ou comprimido no meio do range.
No WING27 (via _win_levels.py), marque a referência local da B3 (máxima/mínima do dia anterior, ajuste e primeiro range da abertura) para cruzar com o US500.
2. Como ler na abertura das 09h00 BRT (3 cenários)
•	Tendência alinhada (Risk-On / Risk-Off): se o US500 rompe e sustenta acima da máxima de Londres (LH) e o WING27 abre forte para cima, procure apenas compras em retração (FVG / Order Block). Se o US500 perde a mínima de Londres (LL) com força, evite caçar fundo no WING27.
•	Divergência SMT (o gatilho mais limpo):
o	SMT de Baixa: US500 faz topo mais alto (ou varre LH de Londres e rejeita), enquanto o WING27 não renova topo → sinal de fraqueza relativa para buscar MSS (quebra de estrutura) de baixa + FVG no M1/M5.
o	SMT de Alta: US500 varre LL de Londres e rejeita, enquanto o WING27 segura fundo mais alto → sinal de absorção para buscar MSS de alta + FVG.
•	Londres lateral / sem direção: se o US500 estiver preso no meio do range 04:00–09:00, não force entrada nos primeiros minutos; espere a captura de liquidez das 10h00 (abertura do à vista B3) ou a janela de NY (11h30–12h45 BRT, onde entram o Judas Swing e a Silver Bullet).
3. Checklist rápido de execução (09h00)
1.	Conferir o extremo de Londres no US500 (LH / LL) antes do leilão terminar.
2.	Observar a reação na primeira varredura (houve sweep com rejeição ou rompimento com deslocamento?).
3.	Validar SMT entre US500 e WING27.
4.	Exigir confirmação no gráfico: MSS + FVG no M5/M1 antes de entrar.
5.	Gestão fixa: stop técnico de até 250 pts e alvo de 300 pts (ou parcial na liquidez oposta).
Regra de ouro com o seu motor
Antes das 10h00, o ADR-PRE pode mostrar spreads distorcidos (como -1.295 ou -1.655 pts). Use o alinhamento US500 + Londres + SMT para ler a intenção real do fluxo — e mantenha o bloqueio BLOQUEADO_SPREAD ativo no motor para não misturar estratégia de estrutura com arbitragem sintética.
