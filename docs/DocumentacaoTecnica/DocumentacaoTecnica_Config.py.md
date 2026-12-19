# Documentação Técnica — `config.py`

> **Módulo:** Configuração central do `Analisador_Financeiro`  
> **Status da auditoria:** ✅ Validado em produção (`config.py`)  
> **Localização:** `E:\ProjetosPython\Analisador_Financeiro\config.py`

---

## 1. O que é e Papel na Arquitetura

O `config.py` é a **fonte única da verdade (Single Source of Truth)** de toda a camada de configuração do sistema. Ele não coleta dados de mercado nem executa loops; sua função é centralizar e expor:

- Diretórios e caminhos canônicos de arquivos JSON (entradas e saídas do pipeline).
- Caminhos isolados dos dois terminais MetaTrader 5 (Genial Investimentos e IC Markets Global).
- Listas de tickers por fonte (TradingView, Finnhub, MT5 B3 e MT5 Estrangeiro).
- Mapeamentos entre tickers brutos de API/corretora e IDs internos estáveis.
- Pesos e limiares da estimativa de abertura e do `NOVO_MOTOR`.
- Janelas temporais, timeouts HTTP, tolerância de *staleness* e flags de migração V1 → V2.

---

## 2. Como Funciona (Efeitos Colaterais na Importação)

Ao ser importado por qualquer script do projeto, o módulo executa automaticamente:

1. Resolve `BASE_DIR` (`Path(__file__).resolve().parent`) e o insere em `sys.path[0]` se ainda não estiver presente.
2. Carrega variáveis de ambiente de `BASE_DIR / ".env"` via `python-dotenv` (opcional; registra `logger.warning` se indisponível).
3. Tenta importar `get_groq_client` e `key_manager` de `utils.KeyManager` (opcional; define `None` se indisponível).
4. Garante a existência das pastas `COLETAS_DIR` e `LOGS_DIR` (`mkdir(parents=True, exist_ok=True)`).

---

## 3. Rastreabilidade de Dependências e Fluxo de I/O

* **Não coleta dados diretamente:** não realiza requisições HTTP nem abre sessão IPC com o MetaTrader 5.
* **Lê de fora:** apenas o arquivo `.env` na raiz do projeto (`FINNHUB_API_KEY` e demais chaves gerenciadas pelo `KeyManager`).
* **Dependências internas (importa):** `utils.KeyManager` (opcional).
* **Arquivos/pastas que cria na importação:** `Coletas/` e `logs/`.
* **Consumidores diretos na camada de coleta/orquestração:**
  * `Coletor_MT5_v2_2.py` → consome `CAMINHO_MT5_GENIAL`.
  * `Coletor_Estrangeiro_CMvA.py` → consome `CAMINHO_MT5_ESTRANGEIRO`, `FILE_MT5_ESTRANGEIRO` e mapeamentos estrangeiros.
  * `Coletor.py` → consome `FILE_*`, listas de tickers, timeouts, `MT5_ESTRANGEIRO_STALE_SEG` e mapeamentos.
  * `Agendador.py` → consome `SCRIPT_COLETOR_ESTRANGEIRO` e janelas temporais.
  * `Validador.py` e demais módulos do pipeline/pages → consomem `FILE_UNIFICADO`, `FILE_VALIDADOS`, `FILE_DECISAO_V2`, mapas derivados (`MAPEAMENTO_TICKERS_INVERSO`, `MAPA_B3_PARA_ADR`) e pesos.

---

## 4. Caminhos e Arquivos JSON

| Constante | Caminho / Arquivo | Função |
| :--- | :--- | :--- |
| `COLETAS_DIR` | `Coletas/` | Diretório principal de JSONs |
| `LOGS_DIR` | `logs/` | Diretório de logs |
| `HISTORICO_MT5_DIR` | `Coletas/Historico_MT5/` | Histórico bruto de coletas MT5 |
| `FILE_RAM` | `Coletas/Coleta_ram.json` | Snapshot volátil de coleta |
| `FILE_UNIFICADO` | `Coletas/DadosAtivosUnificados.json` | Base unificada consumida pelo pipeline |
| `FILE_MT5_V2` | `Coletas/Dados_MT5_v2_2.json` | Saída atual do `Coletor_MT5_v2_2.py` |
| `FILE_MT5_ESTRANGEIRO` | `Coletas/Dados_MT5_Estrangeiro.json` | Saída do daemon `Coletor_Estrangeiro_CMvA.py` |
| `FILE_VALIDADOS` | `Coletas/Dados_Validados.json` | Saída após validação (`Validador.py`) |
| `ARQUIVOS_ROM` | `Coleta_rom-0.json` … `Coleta_rom-55.json` | Rotação temporal (12 slots, intervalo de 5 min) |
| `FILE_LAST_TICK_CONGELADO` | `Coletas/LastTick_Congelado.json` | Referência congelada fora do pregão |
| `FILE_DECISAO_V2` | `Coletas/Decisao_V2.json` | Saída oficial de decisão (V2) |

---

## 5. Isolamento dos Terminais MetaTrader 5

| Constante | Caminho |
| :--- | :--- |
| `CAMINHO_MT5_GENIAL` | `C:\Program Files\Genial Investimentos MetaTrader 5\terminal64.exe` |
| `CAMINHO_MT5_ESTRANGEIRO` | `C:\Program Files\MetaTrader 5 - Global\terminal64.exe` |
| `SCRIPT_COLETOR_ESTRANGEIRO` | `BASE_DIR / "Coletor_Estrangeiro_CMvA.py"` |

---

## 6. Janelas Temporais e Timeouts

| Constante | Valor | Uso |
| :--- | :--- | :--- |
| `JANELA_AJUSTE_INICIO` / `FIM` | `19:00:00` – `08:50:00` | Janela overnight / ajuste oficial B3 |
| `HORA_PREGAO_INICIO` / `FIM` | `09:00:00` – `18:25:00` | Pregão cheio WIN (`WIN_LAST_TICK` apenas fora dela) |
| `JANELA_LEILAO_INICIO` / `FIM` | `08:50:00` – `09:05:00` | Janela de leilão |
| `TIMEOUT_TRADINGVIEW` | `10s` | Timeout HTTP scanner TradingView |
| `TIMEOUT_FINNHUB` | `5s` | Timeout HTTP Finnhub |
| `TIMEOUT_BACEN` | `10s` | Timeout HTTP PTAX Bacen |
| `TIMEOUT_TRADINGVIEW_CALENDARIO` | `15s` | Timeout HTTP calendário TradingView |
| `MAX_TENTATIVAS_MT5` | `3` | Limite de tentativas MT5 |
| `TICK_STALE_SEG` | `120s` | Idade máxima para tick considerado fresco |
| `MT5_ESTRANGEIRO_STALE_SEG` | `30s` | Idade máxima de `Dados_MT5_Estrangeiro.json` antes de fallback para TradingView |

---

## 7. Ativos e Mapeamentos

- **`TICKERS_TRADINGVIEW`** (13 tickers): `DI1F2027`, `DI1F2029`, `DI1F2031`, `VIX`, `FEF1!` (minério), `CL1!` (petróleo), `ES1!` (S&P fallback), `NQ1!` (Nasdaq fallback), `DXY`, `USDMXN`, `GOLD`, `USDBRL`, `US10Y`.
- **`ATIVOS_FINNHUB`** (7 ativos): `EWZ`, `VALE`, `PBR`, `ITUB`, `BDORY`, `BBD`, `BOLSY`.
- **`ATIVOS_MT5_B3`** (9 ativos): `VALE3`, `PETR4`, `ITUB4`, `BBAS3`, `BBDC4`, `B3SA3`, `AXIA3`, `WEGE3`, `BOVA11`.
- **`IDS_MT5_ESTRANGEIRO`** (7 IDs prioritários em tempo real): `SP500_FUT`, `NASDAQ_FUT`, `CRUDE_OIL`, `GOLD`, `USD_MXN`, `VIX`, `DXY`.
- **`MAPEAMENTO_MT5_ESTRANGEIRO`**: `US500 → SP500_FUT`, `USTEC → NASDAQ_FUT`, `XTIUSD → CRUDE_OIL`, `XAUUSD → GOLD`, `USDMXN → USD_MXN`.
- **`MAPEAMENTO_TICKERS` / `MAPEAMENTO_TICKERS_INVERSO`**: conversão bidirecional entre ticker bruto e ID interno.
- **`ADRS_COMPOSTO`** e **`MAPA_B3_PARA_ADR`**: apoio para arbitragem e cesta de ADRs.

---

## 8. Pesos e Limiares

- **`PESOS_ESTIMATIVA_ABERTURA`**: `ewz` (0.30), `cesta_adrs` (0.35), `sp500_fut` (0.20), `cesta_commodities` (0.15).
- **`PESOS_NOVO_MOTOR`**: `mercado_externo` (0.35), `adrs_brasileiras` (0.25), `vix` (0.10), `tendencia` (0.15), `gap_intensidade` (0.10), `noticias_impacto` (0.05).
- **`MODIFICADOR_MTF`** e **`CONFIANCA_MINIMA_FINAL`** (`45.0`).
- **`SCORE_LIMIARES`**, **`GAP_LIMIARES_PTS`** e **`PESO_ESTRELAS`**.

---

## 9. Helpers Expostos

- `esta_na_janela_ajuste() -> bool`
- `esta_no_pregao() -> bool`
- `esta_fora_do_pregao() -> bool`
- `caminho_json(nome: str) -> Path`
- `id_interno(ticker_bruto: str) -> str`
- `_as_str(p: Path) -> str`

---

## 10. Achados da Auditoria Forense

1. **Resolvido em produção:** `CAMINHO_MT5_ESTRANGEIRO` corrigido para `r"C:\Program Files\MetaTrader 5 - Global\terminal64.exe"` (eliminado `\t` literal antes de `erminal64.exe`).
2. **Resolvido em produção:** `CAMINHO_MT5_GENIAL` adicionado explicitamente para isolar o terminal da Genial.
3. **Ponto de atenção:** `MAPEAMENTO_TICKERS_INVERSO` sobrescreve chaves silenciosamente se dois tickers brutos apontarem para o mesmo `id_interno`.
4. **Pendências de auditoria relacionadas:** `utils/KeyManager.py` e os consumidores diretos (`Coletor_Estrangeiro_CMvA.py`, `Coletor.py`, `Validador.py`, `Agendador.py`).