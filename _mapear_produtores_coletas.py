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
    r"|\bshutil\.move\s*\("
    r"|\b_salvar_cache\s*\("
    r"|\b_escrever_json_atomico\s*\("
    r"|\bFileHandler\s*\("
    r"|\bRotatingFileHandler\s*\("
    r"|\bTimedRotatingFileHandler\s*\("
    r"|\bbasicConfig\s*\([^)]*filename\s*="
    r"|\bstdout\s*="
    r"|\bstderr\s*="
    r")",
    re.IGNORECASE | re.DOTALL,
)

# Captura definição de constante/variável recebendo caminho/string (ex.: LOG_FILE = ...)
PADRAO_ATRIBUICAO = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=", re.MULTILINE)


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
    """Gera termos literais e prefixos dinâmicos (logs com data e caches de candles)."""
    nome = rel_coleta.name
    stem = rel_coleta.stem
    ext = rel_coleta.suffix.lower()

    termos = [nome]

    # Cache de candles (candles_WING27_1m.json, etc.)
    if re.match(r"^candles_[A-Z0-9$]+_\d+m\.json$", nome, re.IGNORECASE):
        termos.extend(["candles_", "_salvar_cache", "obter_candles_multi_tf", "obter_candles"])

    # Remove datas do nome para achar f-strings de log/relatório
    # Ex.: pipeline_2026-12-19.log -> pipeline_
    stem_sem_data = re.sub(r"[-_]?\d{4}[-_]?\d{2}[-_]?\d{2}.*$", "", stem)
    stem_sem_data = re.sub(r"[-_]?\d{8}.*$", "", stem_sem_data)
    if stem_sem_data and stem_sem_data != stem and len(stem_sem_data) >= 4:
        termos.append(stem_sem_data)

    # Para arquivos .log / .out / .err, também procura o prefixo sem extensão
    if ext in {".log", ".out", ".err"} and len(stem) >= 4:
        termos.append(stem)

    vistos: Set[str] = set()
    return [t for t in termos if not (t in vistos or vistos.add(t))]


def analisar_script(txt: str, linhas: List[str], termo: str) -> Tuple[bool, bool]:
    """
    Detecta se o script referencia 'termo' e se escreve nele:
    - Na própria linha ou janela (+/- 5 linhas)
    - Ou via constante/variável definida com esse termo e usada em escrita depois.
    """
    encontrado = False
    eh_escrita = False
    variaveis_associadas: Set[str] = set()

    for i, linha in enumerate(linhas):
        if termo not in linha:
            continue
        encontrado = True

        ini = max(0, i - 5)
        fim = min(len(linhas), i + 6)
        bloco = "\n".join(linhas[ini:fim])
        if PADRAO_ESCRITA.search(bloco):
            eh_escrita = True
            break

        m = PADRAO_ATRIBUICAO.match(linha)
        if m:
            variaveis_associadas.add(m.group(1))

    # Segunda passada: se o termo foi atribuído a uma constante (ex.: ARQUIVO_LOG),
    # verifica se essa constante aparece próxima de uma escrita.
    if encontrado and not eh_escrita and variaveis_associadas:
        for i, linha in enumerate(linhas):
            if any(re.search(rf"\b{re.escape(var)}\b", linha) for var in variaveis_associadas):
                ini = max(0, i - 4)
                fim = min(len(linhas), i + 5)
                bloco = "\n".join(linhas[ini:fim])
                if PADRAO_ESCRITA.search(bloco):
                    eh_escrita = True
                    break

    return encontrado, eh_escrita


def mapear_produtores() -> List[Dict[str, str]]:
    arquivos = listar_arquivos_coletas()
    scripts = listar_scripts_python()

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
                f, w = analisar_script(txt, linhas, t)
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

    w_arq = min(max(len("ARQUIVO (Coletas/)"), max(len(r["arquivo_coletas"]) for r in linhas)), 48)
    w_st = max(len("STATUS"), max(len(r["status"]) for r in linhas))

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