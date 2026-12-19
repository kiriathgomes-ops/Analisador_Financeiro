from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Dict, List, Set, Tuple

# ==============================================================================
# CONFIGURAÇÕES
# ==============================================================================
BASE_DIR = Path(__file__).resolve().parent
COLETAS_DIR = BASE_DIR / "Coletas"
OUT_CSV = BASE_DIR / "auditoria" / "tabela_produtores_coletas.csv"

IGNORAR_PASTAS = {
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".git",
    "node_modules",
    "auditoria",
}

PADRAO_ESCRITA = re.compile(
    r"("
    r"\bopen\s*\([^)]*['\"][wax][+b]?['\"]"
    r"|\bjson\.dump\s*\("
    r"|\bto_csv\s*\("
    r"|\bto_parquet\s*\("
    r"|\bwrite_text\s*\("
    r"|\bwrite_bytes\s*\("
    r"|\bos\.replace\s*\("
    r"|\b_salvar_cache\s*\("
    r"|\b_escrever_json_atomico\s*\("
    r"|\bshutil\.move\s*\("
    r")",
    re.IGNORECASE,
)


def listar_arquivos_coletas() -> List[Path]:
    if not COLETAS_DIR.exists():
        raise FileNotFoundError(f"Pasta não encontrada: {COLETAS_DIR}")
    arquivos = [p for p in COLETAS_DIR.rglob("*") if p.is_file()]
    return sorted(arquivos, key=lambda p: str(p.relative_to(COLETAS_DIR)).lower())


def listar_scripts_python() -> List[Path]:
    scripts: List[Path] = []
    for p in BASE_DIR.rglob("*.py"):
        if any(parte in IGNORAR_PASTAS for parte in p.parts):
            continue
        if p.resolve() == Path(__file__).resolve():
            continue
        scripts.append(p)
    return sorted(scripts, key=lambda p: str(p.relative_to(BASE_DIR)).lower())


def padroes_de_busca(rel_coleta: Path) -> List[str]:
    """Gera termos de busca para o arquivo (inclui padrão dinâmico de cache de candles)."""
    nome = rel_coleta.name
    termos = [nome]

    # Caso especial: candles_WING27_1m.json, candles_WINZ26_5m.json, etc.
    if re.match(r"^candles_[A-Z0-9$]+_\d+m\.json$", nome, re.IGNORECASE):
        termos.extend(["candles_", "_salvar_cache", "obter_candles_multi_tf", "obter_candles"])

    # Deduplica preservando ordem
    vistos: Set[str] = set()
    return [t for t in termos if not (t in vistos or vistos.add(t))]


def analisar_script(texto: str, linhas: List[str], termo: str) -> Tuple[bool, bool, List[int]]:
    """
    Retorna (encontrado, eh_escrita, lista_de_linhas).
    Considera 'escrita' se o termo aparecer em uma linha ou janela próxima (+/- 3 linhas)
    de uma operação de gravação.
    """
    encontrado = False
    eh_escrita = False
    nums_linha: List[int] = []

    for i, linha in enumerate(linhas):
        if termo in linha:
            encontrado = True
            nums_linha.append(i + 1)
            ini = max(0, i - 3)
            fim = min(len(linhas), i + 4)
            bloco = "\n".join(linhas[ini:fim])
            if PADRAO_ESCRITA.search(bloco):
                eh_escrita = True

    return encontrado, eh_escrita, nums_linha


def mapear_produtores() -> List[Dict[str, str]]:
    arquivos = listar_arquivos_coletas()
    scripts = listar_scripts_python()

    # Pré-carrega scripts em memória para rodar rápido
    cache_scripts: List[Tuple[str, str, List[str]]] = []
    for sp in scripts:
        rel_s = str(sp.relative_to(BASE_DIR))
        try:
            txt = sp.read_text(encoding="utf-8", errors="ignore")
            cache_scripts.append((rel_s, txt, txt.splitlines()))
        except Exception:
            continue

    linhas_tabela: List[Dict[str, str]] = []

    for arq in arquivos:
        rel_c = arq.relative_to(COLETAS_DIR)
        termos = padroes_de_busca(rel_c)

        produtores: List[str] = []
        leitores_ou_mencoes: List[str] = []

        for rel_s, txt, linhas in cache_scripts:
            if not any(t in txt for t in termos):
                continue

            achou = False
            escreveu = False
            for t in termos:
                f, w, _ = analisar_script(txt, linhas, t)
                if f:
                    achou = True
                if w:
                    escreveu = True

            if achou:
                if escreveu:
                    produtores.append(rel_s)
                else:
                    leitores_ou_mencoes.append(rel_s)

        if produtores:
            status = "PRODUTOR_DETECTADO"
        elif leitores_ou_mencoes:
            status = "APENAS_MENCAO_OU_LEITURA"
        else:
            status = "ORFAO_SEM_REFERENCIA"

        linhas_tabela.append(
            {
                "arquivo_coletas": str(rel_c).replace("\\", "/"),
                "status": status,
                "produtores_provaveis": "; ".join(produtores) if produtores else "-",
                "outros_scripts_que_referenciam": (
                    "; ".join(leitores_ou_mencoes) if leitores_ou_mencoes else "-"
                ),
            }
        )

    return linhas_tabela


def imprimir_tabela(linhas: List[Dict[str, str]]) -> None:
    if not linhas:
        print("Nenhum arquivo encontrado em Coletas/.")
        return

    w_arq = max(len("ARQUIVO (Coletas/)"), max(len(r["arquivo_coletas"]) for r in linhas))
    w_st = max(len("STATUS"), max(len(r["status"]) for r in linhas))
    w_arq = min(w_arq, 48)

    sep = f"+-{'-' * w_arq}-+-{'-' * w_st}-+-{'-' * 45}-+"
    print(sep)
    print(f"| {'ARQUIVO (Coletas/)':<{w_arq}} | {'STATUS':<{w_st}} | {'PRODUTORES PROVAVEIS':<45} |")
    print(sep)
    for r in linhas:
        arq = r["arquivo_coletas"]
        if len(arq) > w_arq:
            arq = "..." + arq[-(w_arq - 3) :]
        prod = r["produtores_provaveis"]
        if len(prod) > 45:
            prod = prod[:42] + "..."
        print(f"| {arq:<{w_arq}} | {r['status']:<{w_st}} | {prod:<45} |")
    print(sep)


def salvar_csv(linhas: List[Dict[str, str]]) -> None:
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "arquivo_coletas",
                "status",
                "produtores_provaveis",
                "outros_scripts_que_referenciam",
            ],
            delimiter=";",
        )
        writer.writeheader()
        writer.writerows(linhas)
    print(f"\nTabela completa salva em: {OUT_CSV.relative_to(BASE_DIR)}")


def main() -> None:
    linhas = mapear_produtores()
    imprimir_tabela(linhas)
    salvar_csv(linhas)


if __name__ == "__main__":
    main()