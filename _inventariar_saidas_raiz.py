from __future__ import annotations

import ast
import csv
import re
from pathlib import Path
from typing import Dict, List, Tuple

BASE_DIR = Path(__file__).resolve().parent
OUT_CSV = BASE_DIR / "auditoria" / "mapa_tipo_gerador.csv"
OUT_MD = BASE_DIR / "auditoria" / "mapa_tipo_gerador.md"

EXT_RE = re.compile(r"\.(?:json|csv|log|md|txt|parquet)\b", re.IGNORECASE)
WRITE_FUNCS = {
    "dump",
    "to_csv",
    "to_parquet",
    "write_text",
    "write_bytes",
    "replace",
    "_salvar_cache",
    "_escrever_json_atomico",
    "FileHandler",
    "RotatingFileHandler",
    "TimedRotatingFileHandler",
}


def _expr_to_str(node: ast.AST, env: Dict[str, str]) -> str:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return env.get(node.id, f"{{{node.id}}}")
    if isinstance(node, ast.Attribute):
        base = _expr_to_str(node.value, env)
        return f"{base}.{node.attr}" if base else node.attr
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return f"{_expr_to_str(node.left, env)}/{_expr_to_str(node.right, env)}"
    if isinstance(node, ast.JoinedStr):
        parts: List[str] = []
        for item in node.values:
            if isinstance(item, ast.Constant):
                parts.append(str(item.value))
            elif isinstance(item, ast.FormattedValue):
                parts.append(f"{{{_expr_to_str(item.value, env)}}}")
        return "".join(parts)
    return ""


def _collect_env(tree: ast.AST) -> Dict[str, str]:
    env: Dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            val = _expr_to_str(node.value, env)
            if val:
                env[node.targets[0].id] = val
    return env


def _normalize_target(raw: str) -> str:
    clean = raw.replace("\\", "/").strip()
    idx = clean.lower().find("coletas/")
    if idx != -1:
        clean = clean[idx:]
    clean = re.sub(r"\.\{pid\}\.tmp$", "", clean)
    clean = re.sub(r"\.tmp$", "", clean)
    return clean


def _classify_type(target: str, call_name: str, mode: str) -> str:
    low = target.lower()
    if low.endswith(".log") or call_name in {"FileHandler", "RotatingFileHandler", "TimedRotatingFileHandler"}:
        return "log"
    if low.endswith(".csv"):
        return "csv"
    if low.endswith(".md"):
        return "md"
    if low.endswith(".parquet"):
        return "parquet"
    if "cache" in low or call_name == "_salvar_cache":
        return "cache_json"
    if low.endswith(".json") or call_name in {"dump", "_escrever_json_atomico"}:
        return "json"
    if mode and "a" in mode:
        return "append"
    return "arquivo"


def _extract_mode(call: ast.Call) -> str:
    if len(call.args) >= 2 and isinstance(call.args[1], ast.Constant) and isinstance(call.args[1].value, str):
        return call.args[1].value
    for kw in call.keywords:
        if kw.arg == "mode" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
            return kw.value.value
    return ""


def _infer_cache_helper_targets(tree: ast.AST, env: Dict[str, str]) -> List[Tuple[str, str, int]]:
    """Fallback para helpers como _cache_path(contrato, tf_min) -> Coletas/cache/candles_{CONTRATO}_{TF}m.json."""
    hits: List[Tuple[str, str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "_cache_path":
            for sub in ast.walk(node):
                if isinstance(sub, ast.JoinedStr):
                    expr = _normalize_target(_expr_to_str(sub, env))
                    if "candles_" in expr:
                        expr = re.sub(r"candles_\{[^}]+\}_\{[^}]+\}m\.json", "candles_{CONTRATO}_{TF}m.json", expr)
                        hits.append(("cache_json", expr, sub.lineno))
    return hits


def analyze_script(py_path: Path) -> List[Tuple[str, str, str, int]]:
    src = py_path.read_text(encoding="utf-8", errors="ignore")
    tree = ast.parse(src, filename=py_path.name)
    env = _collect_env(tree)

    found: Dict[Tuple[str, str], int] = {}

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue

        call_name = node.func.attr if isinstance(node.func, ast.Attribute) else (node.func.id if isinstance(node.func, ast.Name) else "")
        mode = _extract_mode(node)
        is_write = call_name in WRITE_FUNCS or (call_name == "open" and any(ch in mode for ch in ("w", "a", "x")))
        is_basic_log = call_name == "basicConfig" and any(kw.arg == "filename" for kw in node.keywords)

        if not (is_write or is_basic_log):
            continue

        candidates = [_expr_to_str(a, env) for a in node.args]
        for kw in node.keywords:
            if kw.arg in {"filename", "path", "fp", "file"}:
                candidates.append(_expr_to_str(kw.value, env))

        for cand in candidates:
            target = _normalize_target(cand)
            if not target or (not EXT_RE.search(target) and "cache" not in target.lower() and not is_basic_log):
                continue
            tipo = _classify_type(target, call_name, mode)
            key = (tipo, target)
            found[key] = min(found.get(key, node.lineno), node.lineno)

    for tipo, target, line_no in _infer_cache_helper_targets(tree, env):
        key = (tipo, target)
        found[key] = min(found.get(key, line_no), line_no)

    return [
        (py_path.name, tipo, target, line_no)
        for (tipo, target), line_no in sorted(found.items(), key=lambda item: (item[0][0], item[0][1]))
    ]


def main() -> None:
    rows: List[Tuple[str, str, str, int]] = []
    for py_path in sorted(BASE_DIR.glob("*.py"), key=lambda p: p.name.lower()):
        if py_path.name == Path(__file__).name:
            continue
        try:
            rows.extend(analyze_script(py_path))
        except SyntaxError:
            continue

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["script", "tipo", "destino", "linha", "formato_tipo"])
        for script, tipo, destino, linha in rows:
            writer.writerow([script, tipo, destino, linha, f"{tipo}({script} -> {destino})"])

    md_lines = [
        "# Mapa Tipo(script -> destino)",
        "",
        "| Formato | Linha |",
        "| --- | ---: |",
    ]
    for script, tipo, destino, linha in rows:
        print(f"{tipo}({script} -> {destino})  [L{linha}]")
        md_lines.append(f"| `{tipo}({script} -> {destino})` | L{linha} |")

    OUT_MD.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"\nTotal: {len(rows)} | CSV: {OUT_CSV.relative_to(BASE_DIR)} | MD: {OUT_MD.relative_to(BASE_DIR)}")


if __name__ == "__main__":
    main()