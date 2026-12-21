# Documentação Técnica — `_ict_overlays.py`

> **Módulo:** Overlays Visuais e Badge do Checklist ICT (Streamlit / Plotly)
>
> **Status da auditoria:** ✅ Revisado diretamente contra o código (`_ict_overlays.py`)
>
> **Localização:** `E:\ProjetosPython\Analisador_Financeiro\_ict_overlays.py`

## 1. O que é e Papel na Arquitetura

O `_ict_overlays.py` é o módulo auxiliar de apresentação usado pelas páginas de monitoramento (ex.: `7.2 WIN vs SP500`). Ele lê os caches JSON consolidados em `cache/`, renderiza o cabeçalho de status do checklist diário (com toggle para ligar/desligar marcações automáticas) e aplica linhas horizontais (`add_hline`) nos gráficos Plotly do `US500` e do `WING27`.

## 2. O que Lê e De Onde Lê

* **Diretório padrão:** `cache/` relativo ao diretório do próprio módulo (`Path(__file__).resolve().parent / "cache"`), podendo ser sobrescrito via `cache_dir`.
* **Arquivos carregados por `load_ict_caches()`:**
  * `london_levels_win_us500.json` → chave `"london"`
  * `win_levels_WING27.json` → chave `"win"`
  * `checklist_ict_daily.json` → chave `"checklist"`

## 3. Como Funciona (Funções Principais)

1. **`_read_json(path: Path) -> dict[str, Any]`**: lê JSON em UTF-8; retorna `{}` se o arquivo não existir ou em caso de `OSError` / `json.JSONDecodeError` (ou se a raiz não for `dict`).
2. **`load_ict_caches(cache_dir=None)`**: retorna um dicionário consolidado com as três chaves (`"london"`, `"win"`, `"checklist"`).
3. **`render_checklist_badge_and_toggle(checklist_data, toggle_key="ict_show_auto_levels") -> bool`**:
   * Seleciona a sessão do dia atual em BRT (`America/Sao_Paulo`); se não existir, cai para a última sessão disponível em `sessions`.
   * Conta quantos itens estão com `checked is True` (exibido como `"{done}/12"`).
   * Calcula `risk_ok` exigindo que os IDs `"10"`, `"11"` e `"12"` estejam marcados.
   * Exibe 3 colunas no Streamlit: métrica `Checklist ICT`, métrica `Risco / Janela` (`"APTO"` ou `"PENDENTE"`) e o `st.toggle("Mostrar marcações automáticas", value=True)`.
4. **`apply_us500_london_lines(fig, london_data, session_date=None) -> go.Figure`**:
   * Busca `daily[session_date]` (se informado) ou `latest` (com data `latest_session_date`).
   * **Regra estrita (sem fallback):** se `entry` não for `dict` ou `entry.get("status") != "ok"`, retorna `fig` sem adicionar linhas.
   * Quando `status == "ok"`, plota:
     * `london_high` → `"London High"` (`#38bdf8`, `dot`, `1.4`)
     * `london_low` → `"London Low"` (`#f59e0b`, `dot`, `1.4`)
     * `london_mid` → `"London EQ"` (`#94a3b8`, `dash`, `1.4`)
   * Formata a anotação com sufixo `(MM-DD)` e duas casas decimais (`{val:.2f}`) em `top left`.
5. **`apply_win_levels_lines(fig, win_data, session_date=None) -> go.Figure`**:
   * Busca `daily[session_date]` ou `latest`.
   * Se `prev_day.status == "ok"`, plota `pdh` (`"PDH"`) e `pdl` (`"PDL"`) em linha sólida (`#e2e8f0`, `1.6`, sem casas decimais).
   * Se `range_0900_1000.status == "ok"`, plota `high` (`"09–10 H"`, `#22d3ee`, `dot`) e `low` (`"09–10 L"`, `#fbbf24`, `dot`), anotados em `bottom left`.

## 4. Rastreabilidade de Dependências e Fluxo de I/O

* **Imports:** `json`, `datetime`, `pathlib`, `typing`, `zoneinfo`, `plotly.graph_objects`, `streamlit`.
* **Escrita em disco:** nenhuma (módulo apenas de leitura e renderização).
* **Produtores upstream:** `_london_levels.py` (`london_levels_win_us500.json`), gerador de níveis WIN (`win_levels_WING27.json`) e `pages/6.1_checklist_ict.py` (`checklist_ict_daily.json`).

## 5. Tratamento de Erros e Blindagens Aplicadas

* **Falha silenciosa controlada em leitura JSON:** `_read_json()` evita quebrar a página se algum cache estiver ausente ou corrompido.
* **Sem fallback temporal para Londres:** `apply_us500_london_lines()` exige explicitamente `status == "ok"`.
* **Checagem de tipo numérico:** valida `isinstance(val, (int, float))` antes de chamar `fig.add_hline(...)`.

## 6. Pontos de Atenção (Observações Forenses)

1. **Total fixo no badge:** `st.metric("Checklist ICT", f"{done}/12")` assume 12 itens (hardcoded).
2. **Docstring vs implementação em `apply_win_levels_lines`:** a docstring menciona *"1ª vela de 5m"*, mas o código atual plota apenas `prev_day` (`PDH`/`PDL`) e `range_0900_1000` (`09–10 H` / `09–10 L`).
3. **Sem fallback de sessão para WIN/US500:** quando `session_date` é passado e não existe em `daily`, o gráfico simplesmente não recebe as linhas daquela seção.