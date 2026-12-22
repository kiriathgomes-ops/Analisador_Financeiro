from __future__ import annotations

import argparse
import ast
import json
import math
import re
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path


def normalizar_linha(linha: str) -> str:
    sem_comentario = re.sub(r"#.*$", "", linha).strip()
    return re.sub(r"\s+", " ", sem_comentario)


def extrair_imports_e_json(codigo: str) -> tuple[set[str], set[str], set[str]]:
    arquivos_json: set[str] = set()
    chaves_config: set[str] = set()
    funcoes_defs: set[str] = set()

    for m in re.finditer(r"""['"]([^'"\n]+\.(?:json|csv|parquet|sqlite|db))['"]""", codigo, re.I):
        arquivos_json.add(Path(m.group(1)).name)

    try:
        tree = ast.parse(codigo)
    except SyntaxError:
        return arquivos_json, chaves_config, funcoes_defs

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcoes_defs.add(node.name)
        elif isinstance(node, ast.ImportFrom) and node.module == "config":
            for alias in node.names:
                chaves_config.add(alias.name)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if re.search(r"\.(json|csv|parquet|sqlite|db)$", node.value, re.I):
                arquivos_json.add(Path(node.value).name)

    return arquivos_json, chaves_config, funcoes_defs


def tokens_tfidf(linhas_norm: list[str]) -> Counter[str]:
    texto = " ".join(linhas_norm)
    palavras = re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", texto)
    return Counter(palavras)


def cosseno_tf(a: Counter[str], b: Counter[str], df: Counter[str], n_docs: int) -> float:
    vocab = set(a) | set(b)
    if not vocab:
        return 0.0

    def peso(cnt: Counter[str], term: str) -> float:
        tf = cnt.get(term, 0)
        if tf == 0:
            return 0.0
        idf = math.log((1 + n_docs) / (1 + df[term])) + 1.0
        return (1.0 + math.log(tf)) * idf

    dot = sum(peso(a, t) * peso(b, t) for t in vocab)
    norm_a = math.sqrt(sum(peso(a, t) ** 2 for t in vocab))
    norm_b = math.sqrt(sum(peso(b, t) ** 2 for t in vocab))
    return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0


def shingles_linhas(linhas_norm: list[str], tamanho: int = 5) -> dict[tuple[str, ...], list[int]]:
    filtradas = [(idx + 1, l) for idx, l in enumerate(linhas_norm) if len(l) >= 12]
    mapa: dict[tuple[str, ...], list[int]] = defaultdict(list)
    for i in range(len(filtradas) - tamanho + 1):
        janela = tuple(l for _, l in filtradas[i : i + tamanho])
        mapa[janela].append(filtradas[i][0])
    return mapa


def auditar_pages(pasta_pages: Path, min_bloco: int = 5, limiar_sim: float = 0.45) -> dict:
    arquivos = sorted(p for p in pasta_pages.rglob("*.py") if "__pycache__" not in p.parts)
    dados_arq: dict[str, dict] = {}

    for arq in arquivos:
        rel = arq.relative_to(pasta_pages.parent).as_posix()
        codigo = arq.read_text(encoding="utf-8", errors="replace")
        linhas_raw = codigo.splitlines()
        linhas_norm = [normalizar_linha(l) for l in linhas_raw]
        jsons, cfg_refs, funcs = extrair_imports_e_json(codigo)
        dados_arq[rel] = {
            "linhas": len(linhas_raw),
            "linhas_norm": linhas_norm,
            "tf": tokens_tfidf(linhas_norm),
            "shingles": shingles_linhas(linhas_norm, tamanho=min_bloco),
            "jsons": sorted(jsons),
            "config_refs": sorted(cfg_refs),
            "funcs": sorted(funcs),
        }

    n_docs = len(dados_arq)
    df: Counter[str] = Counter()
    for info in dados_arq.values():
        df.update(info["tf"].keys())

    # 1. Similaridade par a par + blocos repetidos
    pares_similares = []
    blocos_repetidos = []

    for a, b in combinations(dados_arq.keys(), 2):
        info_a, info_b = dados_arq[a], dados_arq[b]
        sim = cosseno_tf(info_a["tf"], info_b["tf"], df, n_docs)

        sh_a, sh_b = info_a["shingles"], info_b["shingles"]
        inter = sorted(set(sh_a) & set(sh_b), key=lambda k: (-len(k), k))
        linhas_comuns = sum(len(k) for k in inter)

        if sim >= limiar_sim or inter:
            pares_similares.append({
                "pagina_a": a,
                "pagina_b": b,
                "similaridade_tfidf": round(sim, 3),
                "blocos_compartilhados": len(inter),
                "linhas_em_blocos_estimadas": linhas_comuns,
            })

        for janela in inter[:15]:
            blocos_repetidos.append({
                "pagina_a": a,
                "linhas_a": sh_a[janela][:3],
                "pagina_b": b,
                "linhas_b": sh_b[janela][:3],
                "tamanho_bloco": len(janela),
                "amostra": " | ".join(janela[:2])[:180],
            })

    pares_similares.sort(key=lambda x: (-x["similaridade_tfidf"], -x["blocos_compartilhados"]))

    # 2. JSONs lidos/referenciados em múltiplas páginas
    mapa_json: dict[str, list[str]] = defaultdict(list)
    for pagina, info in dados_arq.items():
        for j in info["jsons"]:
            mapa_json[j].append(pagina)
    jsons_compartilhados = {k: v for k, v in sorted(mapa_json.items()) if len(v) >= 2}

    # 3. Funções com o mesmo nome em páginas diferentes
    mapa_funcs: dict[str, list[str]] = defaultdict(list)
    for pagina, info in dados_arq.items():
        for fn in info["funcs"]:
            if not fn.startswith("_") or fn in {"_fmt", "_safe_float", "_load_json"}:
                mapa_funcs[fn].append(pagina)
    funcs_duplicadas = {k: sorted(v) for k, v in sorted(mapa_funcs.items()) if len(v) >= 2}

    return {
        "total_paginas": n_docs,
        "resumo_paginas": {
            p: {
                "linhas": info["linhas"],
                "qtd_funcs": len(info["funcs"]),
                "jsons": info["jsons"],
            }
            for p, info in dados_arq.items()
        },
        "pares_similares": pares_similares,
        "blocos_repetidos": blocos_repetidos[:60],
        "jsons_compartilhados": jsons_compartilhados,
        "funcs_duplicadas": funcs_duplicadas,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Audita informações repetidas entre páginas Streamlit.")
    parser.add_argument("--pasta", default="pages", help="Pasta das páginas (padrão: pages)")
    parser.add_argument("--min-bloco", type=int, default=5, help="Tamanho mínimo de bloco idêntico")
    parser.add_argument("--limiar", type=float, default=0.45, help="Limiar de similaridade TF-IDF")
    parser.add_argument("--json-out", default="Coletas/auditoria_pages.json", help="Arquivo de saída JSON")
    args = parser.parse_args()

    pasta = Path(args.pasta)
    if not pasta.exists():
        raise SystemExit(f"Pasta não encontrada: {pasta}")

    relatorio = auditar_pages(pasta, min_bloco=args.min_bloco, limiar_sim=args.limiar)
    out = Path(args.json_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Páginas analisadas: {relatorio['total_paginas']}")
    print("\n--- TOP PARES SIMILARES ---")
    for item in relatorio["pares_similares"][:15]:
        print(
            f"{item['similaridade_tfidf']:.3f} | blocos={item['blocos_compartilhados']:2d} | "
            f"{item['pagina_a']}  <-->  {item['pagina_b']}"
        )

    print("\n--- FUNÇÕES COM MESMO NOME EM >= 2 PÁGINAS ---")
    for fn, pags in list(relatorio["funcs_duplicadas"].items())[:20]:
        print(f"{fn}: {', '.join(pags)}")

    print("\n--- ARQUIVOS DE DADOS COMPARTILHADOS POR >= 2 PÁGINAS ---")
    for arq, pags in relatorio["jsons_compartilhados"].items():
        print(f"{arq} ({len(pags)}): {', '.join(pags)}")

    print(f"\nRelatório completo salvo em: {out}")


if __name__ == "__main__":
    main()