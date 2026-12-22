from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def limpar_texto(txt: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = re.sub(r"\{[^}]+\}", "{x}", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt[:110]


def extrair_ui_pagina(codigo: str) -> dict:
    linhas = codigo.splitlines()

    titulos: list[str] = []
    metricas: list[str] = []
    graficos: list[str] = []
    tabelas: list[str] = []
    componentes_html: list[str] = []
    textos_curtos: list[str] = []
    arquivos_dados: set[str] = set()

    for m in re.finditer(r"""['"]([^'"\n]+\.(?:json|csv|parquet|sqlite|db))['"]""", codigo, re.I):
        arquivos_dados.add(Path(m.group(1)).name)

    padroes = [
        ("titulo", r"""st\.(?:title|header|subheader)\(\s*[fFrR]?["'](.+?)["']"""),
        ("metrica", r"""st\.metric\(\s*[fFrR]?["'](.+?)["']"""),
        ("grafico", r"""(?:title|yaxis_title|xaxis_title)\s*[:=]\s*[fFrR]?["'](.+?)["']"""),
        ("texto", r"""st\.(?:caption|info|warning|error|success)\(\s*[fFrR]?["'](.+?)["']"""),
    ]

    for categoria, rx in padroes:
        for m in re.finditer(rx, codigo, re.S):
            val = limpar_texto(m.group(1))
            if not val:
                continue
            if categoria == "titulo" and val not in titulos:
                titulos.append(val)
            elif categoria == "metrica" and val not in metricas:
                metricas.append(val)
            elif categoria == "grafico" and val not in graficos:
                graficos.append(val)
            elif categoria == "texto" and val not in textos_curtos:
                textos_curtos.append(val)

    for fn in ("dataframe", "table", "data_editor"):
        if re.search(rf"\bst\.{fn}\b", codigo):
            tabelas.append(f"st.{fn}")

    for fn in ("plotly_chart", "bar_chart", "line_chart", "area_chart", "altair_chart"):
        if re.search(rf"\bst\.{fn}\b", codigo):
            graficos.append(f"st.{fn}")

    if "mini_velocimetro" in codigo:
        componentes_html.append("mini_velocimetro")
    if "components.html" in codigo:
        componentes_html.append("components.html")

    # Captura colunas explícitas em dicts/listas de tabela ou st.column_config
    colunas_cfg = sorted(
        set(
            limpar_texto(m.group(1))
            for m in re.finditer(r"""st\.column_config\.[A-Za-z0-9_]+\(\s*["']([^"']{2,60})["']""", codigo)
        )
    )

    return {
        "linhas": len(linhas),
        "titulos": titulos[:12],
        "metricas": metricas[:20],
        "graficos": graficos[:15],
        "tabelas": sorted(set(tabelas)),
        "colunas_cfg": colunas_cfg[:20],
        "componentes_html": sorted(set(componentes_html)),
        "textos_curtos": textos_curtos[:15],
        "arquivos_dados": sorted(arquivos_dados),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Extrai resumo do que cada página renderiza na UI.")
    parser.add_argument("--pasta", default="pages", help="Pasta das páginas")
    parser.add_argument("--out", default="Coletas/mapa_ui_pages.json", help="Arquivo JSON de saída")
    args = parser.parse_args()

    pasta = Path(args.pasta)
    if not pasta.exists():
        raise SystemExit(f"Pasta não encontrada: {pasta}")

    arquivos = sorted(p for p in pasta.rglob("*.py") if "__pycache__" not in p.parts)
    paginas = {}
    for arq in arquivos:
        codigo = arq.read_text(encoding="utf-8", errors="replace")
        paginas[arq.stem] = extrair_ui_pagina(codigo)

    payload = {
        "total_paginas": len(paginas),
        "paginas": paginas,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Mapeadas {len(paginas)} páginas em: {out}")
    for nome, info in paginas.items():
        print(
            f"- {nome}: {len(info['metricas'])} métricas | "
            f"{len(info['graficos'])} gráficos | {len(info['tabelas'])} tabelas"
        )


if __name__ == "__main__":
    main()