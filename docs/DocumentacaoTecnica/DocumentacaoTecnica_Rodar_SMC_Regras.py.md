# Documentação Técnica — `Rodar_SMC_Regras.py`

> **Módulo:** Executor SMC Multi-Timeframe (M1 / M5 / M15) — v3  
> **Status da auditoria:** Auditado, corrigido e validado (`1m`, `5m`, `15m` + `AnaliseGraficaSMC_MTF.json`)  
> **Localização:** `E:\ProjetosPython\Analisador_Financeiro\Rodar_SMC_Regras.py`

## 1. Papel e Fluxo
Orquestra a execução de `Motor_SMC_Regras.analisar_smc()` nos três timeframes (`15m`, `5m`, `1m`) em uma única chamada ao `cache_candles.obter_candles_multi_tf()`.

| Timeframe | Quantidade solicitada | Arquivo de saída |
|---|---|---|
| `15m` | `1000` | `Coletas/AnaliseGraficaSMC_Regras_M15.json` |
| `5m` | `2000` | `Coletas/AnaliseGraficaSMC_Regras.json` |
| `1m` | `1000` | `Coletas/AnaliseGraficaSMC_Regras_M1.json` |

## 2. Confluência Multi-Timeframe (`calcular_confluencia_mtf`)
Combina os vieses e confianças dos três timeframes (pesos `15m: 2.0`, `5m: 1.5`, `1m: 1.0`) para classificar o veredito (`ALINHADO_FORTE`, `PARCIAL`, `PULLBACK`, `REVERSAO_MICRO_MEDIO`, `CONFLITO_MACRO`, `DIVERGENTE` ou `NEUTRO`), calcular `direcao_dominante` e `confianca_ponderada`, e gravar o consolidado em `Coletas/AnaliseGraficaSMC_MTF.json`.

## 3. Correções Aplicadas
- **Resolução dinâmica de contrato (`_resolver_ativo_smc`):** Lê `ativos.WIN.contrato_principal` (ex.: `WING27`) de `Coletas/Dados_MT5_v2_2.json` com fallback para `ATIVO = "WIN$"`.
- **Escrita atômica com PID (`_salvar_mtf`):** Gravação em `{ARQUIVO_MTF.name}.{pid}.tmp` + `os.replace`.

## 4. Resultado da Validação (19/12/2026)
- `15m`: `ALTA` (`85%`) — 1366 candles (`WING27`).
- `5m`: `BAIXA` (`100%`) — 1500 candles (`WING27`).
- `1m`: `ALTA` (`85%`) — 200 candles (`WING27`).
- Consolidado MTF: `veredito_mtf = DIVERGENTE`, `alinhamento = SEM_CONFLUENCIA`, `direcao_dominante = ALTA`, `confianca_ponderada = 90.0`.