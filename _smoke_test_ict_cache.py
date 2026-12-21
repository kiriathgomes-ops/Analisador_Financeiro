from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BRT = ZoneInfo("America/Sao_Paulo")


def _fail(msg: str) -> None:
    print(f"[FAIL] {msg}")


def _ok(msg: str) -> None:
    print(f"[OK]   {msg}")


def check_london_levels(path: Path) -> bool:
    if not path.exists():
        _fail(f"Arquivo ausente: {path}")
        return False

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        _fail(f"JSON inválido em {path}: {exc}")
        return False

    for key in ("generated_at", "timezone", "contracts", "latest", "daily"):
        if key not in data:
            _fail(f"Chave ausente em london_levels: {key}")
            return False

    if data.get("timezone") != "America/Sao_Paulo":
        _fail(f"Timezone inesperado: {data.get('timezone')}")
        return False

    contracts = data.get("contracts") or {}
    if contracts.get("win") != "WING27" or contracts.get("reference") != "US500":
        _fail(f"Contratos inesperados: {contracts}")
        return False

    daily = data.get("daily") or {}
    if not isinstance(daily, dict) or not daily:
        _fail("Mapa 'daily' vazio em london_levels.")
        return False

    latest = data.get("latest") or {}
    levels = latest.get("levels") or {}
    high = levels.get("london_high")
    low = levels.get("london_low")
    mid = levels.get("london_mid")
    rng = levels.get("london_range")

    status = latest.get("status")
    tf = latest.get("active_timeframe")
    _ok(f"London latest_date={data.get('latest_session_date')} tf={tf} status={status}")

    if status == "ok":
        if not (isinstance(high, (int, float)) and isinstance(low, (int, float))):
            _fail(f"Níveis numéricos inválidos: high={high}, low={low}")
            return False
        if high < low:
            _fail(f"london_high ({high}) < london_low ({low})")
            return False
        if rng is not None and rng <= 0:
            _fail(f"london_range inválido: {rng}")
            return False
        _ok(f"Níveis: H={high} | L={low} | EQ={mid} | Range={rng}")
    else:
        print(f"[WARN] Último pregão sem janela completa de Londres (status={status}).")

    return True


def check_checklist_store(path: Path) -> bool:
    if not path.exists():
        _fail(f"Arquivo ausente: {path}")
        return False

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        _fail(f"JSON inválido em {path}: {exc}")
        return False

    sessions = data.get("sessions")
    if not isinstance(sessions, dict) or not sessions:
        _fail("Nenhuma sessão encontrada em checklist_ict_daily.json.")
        return False

    today_key = datetime.now(BRT).date().isoformat()
    chosen_key = today_key if today_key in sessions else sorted(sessions.keys())[-1]
    session = sessions[chosen_key]

    items = session.get("items")
    if not isinstance(items, list) or len(items) != 12:
        _fail(
            f"Esperados 12 itens na sessão {chosen_key}, "
            f"encontrado: {len(items) if isinstance(items, list) else 'N/A'}"
        )
        return False

    ids = [str(it.get("id")) for it in items]
    expected_ids = [str(i) for i in range(1, 13)]
    if ids != expected_ids:
        _fail(f"IDs fora do padrão esperado: {ids}")
        return False

    checked_ids = [str(it.get("id")) for it in items if it.get("checked") is True]
    risk_ready = all(x in checked_ids for x in ("10", "11", "12"))

    _ok(
        f"Checklist sessão={chosen_key} | marcados={len(checked_ids)}/12 "
        f"| risco_apto={risk_ready} | updated_at={session.get('updated_at')}"
    )
    return True


def main() -> int:
    root = Path(__file__).resolve().parent
    base = Path(sys.argv[1]) if len(sys.argv) > 1 else (root / "cache")
    london_ok = check_london_levels(base / "london_levels_win_us500.json")
    checklist_ok = check_checklist_store(base / "checklist_ict_daily.json")

    if london_ok and checklist_ok:
        _ok("SMOKE TEST APROVADO.")
        return 0

    _fail("SMOKE TEST FALHOU.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())