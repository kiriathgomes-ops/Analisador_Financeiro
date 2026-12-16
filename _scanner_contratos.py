"""
Scanner de contratos WIN/WDO codificados manualmente.
Lê o .gitignore da raiz via pathspec e varre o projeto em busca de
referências fixas a contratos (ex.: WINZ26, WDOG27).

Uso:
    python scanner_contratos.py
    python scanner_contratos.py /caminho/do/projeto

Requisito:
    pip install pathspec
"""

import os
import re
import sys
from pathlib import Path

try:
    import pathspec
except ImportError:
    print("ERRO: dependência 'pathspec' não instalada.")
    print("Instale com: pip install pathspec")
    sys.exit(1)


# Padrões: WIN + letra + 2 dígitos | WDO + letra + 2 dígitos
CONTRACT_PATTERN = re.compile(r'\b(?:WIN|WDO)[A-Z]\d{2}\b')

# Extensões a verificar (.txt de fora, conforme decidido)
EXTENSIONS = ('.py', '.pyw', '.json', '.yaml', '.yml', '.toml', '.cfg', '.ini')

# Diretórios sempre ignorados, independente do .gitignore
ALWAYS_IGNORE_DIRS = {'__pycache__', '.git'}


def load_gitignore_spec(root: Path):
    """Carrega o .gitignore da raiz (se existir) como pathspec."""
    gitignore = root / '.gitignore'
    if not gitignore.is_file():
        print(f"AVISO: .gitignore não encontrado em {root}. Nada será ignorado além do padrão.\n")
        return pathspec.PathSpec.from_lines('gitwildmatch', [])
    with gitignore.open('r', encoding='utf-8') as f:
        lines = f.read().splitlines()
    return pathspec.PathSpec.from_lines('gitwildmatch', lines)


def is_ignored(path: Path, root: Path, spec) -> bool:
    """Retorna True se o caminho (relativo à raiz) casa com o .gitignore."""
    try:
        rel = path.relative_to(root)
    except ValueError:
        return False
    # pathspec espera caminho com barras normais
    rel_str = rel.as_posix()
    # Se for diretório, testa com barra no final também (git trata diferente)
    if path.is_dir():
        return spec.match_file(rel_str + '/') or spec.match_file(rel_str)
    return spec.match_file(rel_str)


def scan_file(fpath: Path):
    """Retorna lista de ocorrências (linha, contrato, trecho) num arquivo."""
    findings = []
    try:
        with fpath.open('r', encoding='utf-8', errors='ignore') as f:
            for lineno, line in enumerate(f, 1):
                for match in CONTRACT_PATTERN.finditer(line):
                    findings.append({
                        'line': lineno,
                        'contract': match.group(),
                        'content': line.strip()[:120],
                    })
    except Exception as e:
        print(f"  (erro ao ler {fpath}: {e})")
    return findings


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    root = root.resolve()

    if not root.is_dir():
        print(f"ERRO: diretório não encontrado: {root}")
        sys.exit(1)

    print(f"Raiz da varredura: {root}")
    spec = load_gitignore_spec(root)
    print("Varredura iniciada...\n")

    results = {}  # fpath -> lista de findings
    files_scanned = 0
    files_skipped = 0

    for dirpath, dirnames, filenames in os.walk(root):
        dirpath_p = Path(dirpath)

        # Poda diretórios: os always-ignore + os que casam com .gitignore
        kept_dirs = []
        for d in dirnames:
            if d in ALWAYS_IGNORE_DIRS:
                continue
            full = dirpath_p / d
            if is_ignored(full, root, spec):
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for fname in filenames:
            fpath = dirpath_p / fname
            if fpath.suffix not in EXTENSIONS:
                files_skipped += 1
                continue
            if is_ignored(fpath, root, spec):
                files_skipped += 1
                continue
            files_scanned += 1
            findings = scan_file(fpath)
            if findings:
                results[fpath] = findings

    # Relatório
    total = sum(len(v) for v in results.values())
    print("=" * 70)
    print(f"RESULTADO: {total} ocorrência(s) em {len(results)} arquivo(s)")
    print(f"Arquivos varridos: {files_scanned} | pulados: {files_skipped}")
    print("=" * 70)
    print()

    if not results:
        print("Nenhum contrato WIN/WDO codificado manualmente encontrado.")
        return

    for fpath, findings in sorted(results.items()):
        try:
            rel = fpath.relative_to(root).as_posix()
        except ValueError:
            rel = str(fpath)
        print(f"{rel}  ({len(findings)} ocorrência(s))")
        for f in findings:
            print(f"  L{f['line']:>4}  {f['contract']}  | {f['content']}")
        print()


if __name__ == '__main__':
    main()