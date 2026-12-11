# AUDITORIA QUANTITATIVA DIARIA - WINFUT (2026-12-11)
- Janela: 08:59:45 as 12:29:38 (777 amostras)
- Amplitude WIN: Min 165670 (08:59) | Max 167250 (10:02) | Range 1580 pts
- Extremos Spread: Min -220.8 pts (09:00) | Max +2010.7 pts (10:00)
- Eventos: 22 (10 Disparados | 12 Bloqueados)

## 1. Sinais Disparados (DISPARADO)
| # | Hora | Regime | Direcao | Entrada | Justo | Spread | WDO / DI31 | MFE (Favor) | MAE (Calor) | SMC | Veredito |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 09:02:05 | ADR-PRE | VENDA_WIN | 165670 | 165041 | +628.6 | -0.39% / -5.0bps | +0 (0.0m) | -1580 (60.5m) | DIVERGENTE / BAIXA / Livre (MTF: DIVERGENTE BAIXA / M1: BAIXA) | LATERAL (MFE +0 | MAE -1580) |
| 2 | 10:07:56 | ADR-FALLBACK | VENDA_WIN | 166790 | 165673 | +1116.6 | -0.66% / -3.0bps | +915 (43.2m) | -30 (1.0m) | PULLBACK / ALTA / OB_VENDA (166635-167240), OB_COMPRA (166775-166975) | ALVO CHEIO (+915 pts em 43.2m) |
| 3 | 10:23:16 | B3-REAL | VENDA_WIN | 166760 | 166107 | +653.4 | -0.53% / -2.0bps | +885 (27.9m) | -5 (0.2m) | REVERSAO_MICRO_MEDIO / BAIXA / OB_VENDA (166635-167240), FVG_VENDA (166775-166885) | ALVO CHEIO (+885 pts em 27.9m) |
| 4 | 10:39:08 | B3-REAL | VENDA_WIN | 166630 | 165815 | +814.6 | -0.45% / -3.0bps | +755 (12.0m) | 0 (0.0m) | REVERSAO_MICRO_MEDIO / BAIXA / OB_VENDA (166635-167240) | ALVO CHEIO (+755 pts em 12.0m) |
| 5 | 10:54:38 | B3-REAL | VENDA_WIN | 166090 | 165063 | +1027.4 | -0.29% / -3.0bps | +75 (86.5m) | -540 (60.5m) | REVERSAO_MICRO_MEDIO / BAIXA / FVG_COMPRA (165725-166580) | STOPADO (-540 pts em 60.5m) |
| 6 | 11:10:11 | B3-REAL | VENDA_WIN | 166225 | 165214 | +1010.7 | -0.48% / -3.0bps | +210 (71.0m) | -405 (45.0m) | REVERSAO_MICRO_MEDIO / BAIXA / FVG_COMPRA (165725-166580), FVG_VENDA (166235-166355) | STOPADO (-405 pts em 45.0m) |
| 7 | 11:30:09 | B3-REAL | VENDA_WIN | 166475 | 165375 | +1100.4 | -0.54% / -4.0bps | +460 (51.0m) | -155 (25.0m) | CONFLITO_MACRO / ALTA / FVG_COMPRA (165725-166580) | ALVO CHEIO (+460 pts em 51.0m) |
| 8 | 11:46:09 | B3-REAL | VENDA_WIN | 166320 | 165308 | +1011.5 | -0.36% / -4.0bps | +305 (35.0m) | -310 (9.0m) | CONFLITO_MACRO / ALTA / FVG_COMPRA (165725-166580) | STOPADO (-310 pts em 9.0m) |
| 9 | 12:02:09 | B3-REAL | VENDA_WIN | 166250 | 165158 | +1091.6 | -0.38% / -4.0bps | +235 (19.0m) | -170 (2.5m) | CONFLITO_MACRO / ALTA / FVG_COMPRA (165725-166580) | PARCIAL (+235 pts | calor -170) |
| 10 | 12:18:09 | B3-REAL | VENDA_WIN | 166135 | 165205 | +929.9 | -0.52% / -6.0bps | +120 (3.0m) | -170 (10.0m) | REVERSAO_MICRO_MEDIO / BAIXA / FVG_COMPRA (165725-166580) | LATERAL (MFE +120 | MAE -170) |

Assertividade Disparos: 5/10 (50.0%)

## 2. Desempenho por Regime
| Regime | Disparos | Positivos | Win Rate | MFE Medio | MAE Medio |
|---|---|---|---|---|---|
| ADR-PRE | 1 | 0 | 0.0% | +0 | -1580 |
| ADR-FALLBACK | 1 | 1 | 100.0% | +915 | -30 |
| B3-REAL | 8 | 4 | 50.0% | +381 | -219 |

## 3. Eficiencia das Travas (Janela 30 min)
- BLOQUEADO_SPREAD: 8x
- BLOQUEADO_SMC_MTF: 4x

| Hora | Trava | Direcao | Preco | Spread | Motivo | 30m Seguintes (Favor / Contra) | Avaliacao |
|---|---|---|---|---|---|---|---|
| 09:17:18 | BLOQUEADO_SPREAD | VENDA_WIN | 166835 | +1482.7 | Spread anômalo (+1483 pts > 1200 pts) | +75 / -225 | NEUTRO (+75 / -225) |
| 09:19:25 | BLOQUEADO_SMC_MTF | VENDA_WIN | 166820 | +1089.3 | Venda bloqueada contra SMC MTF ALINHADO_FORTE ALTA | +60 / -285 | NEUTRO (+60 / -285) |
| 09:19:35 | BLOQUEADO_SPREAD | VENDA_WIN | 166815 | +1525.0 | Spread anômalo (+1525 pts > 1200 pts) | +55 / -290 | NEUTRO (+55 / -290) |
| 09:20:15 | BLOQUEADO_SMC_MTF | VENDA_WIN | 166785 | +1020.4 | Venda bloqueada contra SMC MTF ALINHADO_FORTE ALTA | +25 / -320 | NEUTRO (+25 / -320) |
| 09:20:25 | BLOQUEADO_SPREAD | VENDA_WIN | 166785 | +1544.6 | Spread anômalo (+1545 pts > 1200 pts) | +25 / -320 | NEUTRO (+25 / -320) |
| 09:26:50 | BLOQUEADO_SPREAD | VENDA_WIN | 166960 | +1505.8 | Spread anômalo (+1506 pts > 1600 pts) | +155 / -210 | NEUTRO (+155 / -210) |
| 09:40:33 | BLOQUEADO_SMC_MTF | VENDA_WIN | 166890 | +1131.4 | Venda bloqueada contra SMC MTF ALINHADO_FORTE ALTA | +290 / -360 | SALVOU STOP (-360 pts) |
| 09:45:53 | BLOQUEADO_SPREAD | VENDA_WIN | 166935 | +1217.3 | Spread anômalo (+1217 pts > 1600 pts) | +335 / -315 | SALVOU STOP (-315 pts) |
| 09:46:33 | BLOQUEADO_SMC_MTF | VENDA_WIN | 166935 | +1192.9 | Venda bloqueada contra SMC MTF ALINHADO_FORTE ALTA | +335 / -315 | SALVOU STOP (-315 pts) |
| 09:46:43 | BLOQUEADO_SPREAD | VENDA_WIN | 166985 | +1316.1 | Spread anômalo (+1316 pts > 1600 pts) | +385 / -265 | SALVOU STOP (-265 pts) |
| 09:52:03 | BLOQUEADO_SPREAD | VENDA_WIN | 167145 | +1528.1 | Spread anômalo (+1528 pts > 1600 pts) | +545 / -105 | PERDEU ALVO (+545 pts) |
| 10:02:27 | BLOQUEADO_SPREAD | VENDA_WIN | 167225 | +1918.2 | Spread anômalo (+1918 pts > 1600 pts) | +1115 / -25 | PERDEU ALVO (+1115 pts) |

Eficiencia das Travas: 10/12 (83.3%)