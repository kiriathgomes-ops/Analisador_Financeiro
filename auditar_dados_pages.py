from __future__ import annotations

import argparse
import ast
import json
import re
from collections import defaultdict
from pathlib import Path

CONCEITOS_DADOS: dict[str, list[str]] = {
    "ajuste": [r"\bajuste\b", r"win_ajuste", r"wdo_ajuste", r"b3_ajuste"],
    "fechamento_b3": [r"fechamento", r"prev_close", r"b3_fechamento"],
    "vwap": [r"\bvwap\b"],
    "poc": [r"\bpoc\b", r"value_area", r"\bvah\b", r"\bval\b"],
    "gap_leilao": [r"\bgap\b", r"leil[aã]o", r"pre[cç]o\s*te[oó]rico", r"estimativa.*abertura"],
    "vix": [r"\bvix\b", r"tvc:vix"],
    "dxy": [r"\bdxy\b", r"dxy_h7"],
    "spread": [r"\bspread\b"],
    "win_fut": [r"\bwin_fut\b", r"\bwing27\b", r"\bwinz26\b", r"mini\s*[ií]ndice"],
    "wdo_fut": [r"\bwdo_fut\b", r"\bwdof27\b", r"mini\s*d[oó]lar"],
    "di1_curva": [r"\bdi1\b", r"curva\s*de\s*juros", r"di1f202"],
    "adrs_ewz": [r"\badr\b", r"\bewz\b", r"vale_adr", r"petr_adr", r"itub_adr", r"bbas_adr", r"bbd_adr", r"b3_adr"],
    "macro_ext": [r"sp500", r"nasdaq", r"crude_oil", r"wti", r"\bgold\b", r"iron_ore", r"usd_brl", r"usd_mxn"],
    "smc_mtf": [r"\bsmc\b", r"\bmtf\b", r"order\s*block", r"\bfvg\b", r"liquidez"],
    "mfe_mae_diario": [r"\bmfe\b", r"\bmae\b", r"di[aá]rio", r"payoff", r"drawdown"],
}


def extrair_textos_ui(codigo: str) -> list[str]:
    textos: list[str] = []
    padroes = [
        r"""st\.(?:metric|header|subheader|caption|write|info|warning|error|success)\(\s*([fFrR]?["'])(.+?)\1""",
        r"""(?:title|label|name|yaxis_title|xaxis_title)\s*[:=]\s*([fFrR]?["'])(.+?)\1""",
        r"""<(?:h[1-6]|th|td|div|span|p)[^>]*>([^<]{3,120})</""",
    ]
    for pat in padroes:
        for m in re.finditer(pat, codigo, re.S | re.I):
            limpo = re.sub(r"<[^>]+>", " ", m.group(m.lastindex or 1))
            limpo = re.sub(r"\{[^}]+\}", "{x}", limpo)
            limpo = re.sub(r"\s+", " ", limpo).strip()
            if len(limpo) >= 3:
                textos.append(limpo)
    return textos


def extrair_chaves_dados(codigo: str) -> set[str]:
    chaves: set[str] = set()
    for m in re.finditer(r"""\.get\(\s*["']([A-Za-z0-9_.-]{2,50})["']""", codigo):
        chaves.add(m.group(1))
    try:
        tree = ast.parse(codigo)
        for node in ast.walk(tree):
            if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
                val = node.slice.value
                if re.fullmatch(r"[A-Za-z0-9_.:-]{2,40}", val):
                    chaves.add(val)
    except SyntaxError:
        pass
    return chaves


def auditar_dados_pages(pasta_pages: Path) -> dict:
    arquivos = sorted(p for p in pasta_pages.rglob("*.py") if "__pycache__" not in p.parts)

    por_conceito: dict[str, list[str]] = defaultdict(list)
    por_chave: dict[str, list[str]] = defaultdict(list)
    por_texto_ui: dict[str, list[str]] = defaultdict(list)
    resumo_paginas: dict[str, dict] = {}

    for arq in arquivos:
        rel = arq.relative_to(pasta_pages.parent).as_posix()
        codigo = arq.read_text(encoding="utf-8", errors="replace")
        baixo = codigo.lower()

        conceitos_arq: list[str] = []
        for conceito, regexes in CONCEITOS_DADOS.items():
            if any(re.search(rx, baixo, re.I) for rx in regexes):
                conceitos_arq.append(conceito)
                por_conceito[conceito].append(rel)

        chaves = sorted(extrair_chaves_dados(codigo))
        for ch in chaves:
            por_chave[ch].append(rel)

        textos = extrair_textos_ui(codigo)
        for tx in set(textos):
            por_texto_ui[tx.lower()].append(rel)

        resumo_paginas[rel] = {
            "conceitos": conceitos_arq,
            "qtd_chaves": len(chaves),
            "qtd_textos_ui": len(set(textos)),
        }

    conceitos_repetidos = {
        k: sorted(set(v)) for k, v in sorted(por_conceito.items()) if len(set(v)) >= 2
    }
    chaves_repetidas = {
        k: sorted(set(v))
        for k, v in sorted(por_chave.items(), key=lambda item: (-len(set(item[1])), item[0]))
        if len(set(v)) >= 3
    }
    textos_repetidos = {
        k: sorted(set(v))
        for k, v in sorted(por_texto_ui.items(), key=lambda item: (-len(set(item[1])), item[0]))
        if len(set(v)) >= 2
    }

    # Matriz de sobreposição de conceitos entre pares de páginas
    pares = []
    nomes = sorted(resumo_paginas.keys())
    for i, a in enumerate(nomes):
        ca = set(resumo_paginas[a]["conceitos"])
        for b in nomes[i + 1 :]:
            cb = set(resumo_paginas[b]["conceitos"])
            comuns = sorted(ca & cb)
            if len(comuns) >= 3:
                pares.append({
                    "pagina_a": a,
                    "pagina_b": b,
                    "qtd_comuns": len(comuns),
                    "conceitos": comuns,
                })
    pares.sort(key=lambda x: (-x["qtd_comuns"], x["pagina_a"], x["pagina_b"]))

    return {
        "total_paginas": len(arquivos),
        "conceitos_repetidos": conceitos_repetidos,
        "pares_sobreposicao_conceitos": pares[:30],
        "chaves_repetidas_3plus": dict(list(chaves_repetidas.items())[:60]),
        "textos_ui_repetidos": dict(list(textos_repetidos.items())[:60]),
        "resumo_paginas": resumo_paginas,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Audita dados/indicadores repetidos exibidos entre páginas.")
    parser.add_argument("--pasta", default="pages", help="Pasta das páginas")
    parser.add_argument("--json-out", default="Coletas/auditoria_dados_pages.json", help="Arquivo de saída")
    args = parser.parse_args()

    pasta = Path(args.pasta)
    if not pasta.exists():
        raise SystemExit(f"Pasta não encontrada: {pasta}")

    rel = auditar_dados_pages(pasta)
    out = Path(args.json_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rel, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== DADOS / CONCEITOS REPETIDOS ENTRE PÁGINAS ===")
    for conceito, pags in rel["conceitos_repetidos"].items():
        nomes = [Path(p).stem for p in pags]
        print(f"- {conceito} ({len(pags)}): {', '.join(nomes)}")

    print("\n=== TOP PARES COM MAIS DADOS EM COMUM ===")
    for item in rel["pares_sobreposicao_conceitos"][:12]:
        a = Path(item["pagina_a"]).stem
        b = Path(item["pagina_b"]).stem
        print(f"- {item['qtd_comuns']:2d} | {a}  <-->  {b}  [{', '.join(item['conceitos'])}]")

    print("\n=== RÓTULOS / TEXTOS DE UI REPETIDOS ===")
    for texto, pags in list(rel["textos_ui_repetidos"].items())[:20]:
        nomes = [Path(p).stem for p in pags]
        print(f"- \"{texto}\" ({len(pags)}): {', '.join(nomes)}")

    print(f"\nRelatório salvo em: {out}")


if __name__ == "__main__":
    main()