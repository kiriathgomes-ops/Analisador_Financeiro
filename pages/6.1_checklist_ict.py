from __future__ import annotations

import json
import os
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import streamlit as st

BRT_TZ = ZoneInfo("America/Sao_Paulo")

DEFAULT_CATEGORIES: list[str] = [
    "Pré-Mercado (08:30–08:55 BRT)",
    "Janela 1: Futuro (09:00–09:45)",
    "Janela 2: À Vista (10:00–10:45)",
    "Janela 3: NY / Silver Bullet (11:30–12:45)",
    "Gatilho e Risco (Antes do Clique)",
]

DEFAULT_ITEMS: list[dict[str, Any]] = [
    {
        "id": "1",
        "category": "Pré-Mercado (08:30–08:55 BRT)",
        "label": "Marcar PDH, PDL e Ajuste no WING27",
        "sublines": ["Apenas níveis principais do dia anterior"],
        "checked": False,
    },
    {
        "id": "2",
        "category": "Pré-Mercado (08:30–08:55 BRT)",
        "label": "Marcar London High e London Low no US500",
        "sublines": ["Referência de liquidez da madrugada (até a abertura de NY)"],
        "checked": False,
    },
    {
        "id": "3",
        "category": "Pré-Mercado (08:30–08:55 BRT)",
        "label": "Checar notícias de alto impacto dos EUA",
        "sublines": ["Payroll, CPI, Fed, ISM — ajustar expectativa de volatilidade"],
        "checked": False,
    },
    {
        "id": "4",
        "category": "Janela 1: Futuro (09:00–09:45)",
        "label": "Marcar máxima e mínima da 1ª vela de 5m e do range de 15m",
        "sublines": ["Evitar perseguir gap direto em cima de PDH/PDL ou Ajuste"],
        "checked": False,
    },
    {
        "id": "5",
        "category": "Janela 1: Futuro (09:00–09:45)",
        "label": "Encerrar novas entradas entre 09:45 e 10:00",
        "sublines": ["Mercado costuma travar esperando a abertura do à vista"],
        "checked": False,
    },
    {
        "id": "6",
        "category": "Janela 2: À Vista (10:00–10:45)",
        "label": "Marcar máxima e mínima da janela 09:00–10:00",
        "sublines": ["Alvo clássico do Judas Swing da abertura das ações"],
        "checked": False,
    },
    {
        "id": "7",
        "category": "Janela 2: À Vista (10:00–10:45)",
        "label": "Aguardar varredura + devolução com FVG entre 10:05 e 10:45",
        "sublines": ["Limpar marcações internas do 1m após 10:45"],
        "checked": False,
    },
    {
        "id": "8",
        "category": "Janela 3: NY / Silver Bullet (11:30–12:45)",
        "label": "Apenas observar o Judas Swing de NY (11:30–12:00)",
        "sublines": ["Deixar US500 e WING27 varrerem liquidez sem antecipar entrada"],
        "checked": False,
    },
    {
        "id": "9",
        "category": "Janela 3: NY / Silver Bullet (11:30–12:45)",
        "label": "Checar Divergência SMT no Monitor WIN x US500 (--alinhar-win)",
        "sublines": ["Confirmar alinhamento ou divergência entre topos/fundos"],
        "checked": False,
    },
    {
        "id": "10",
        "category": "Gatilho e Risco (Antes do Clique)",
        "label": "Liquidez varrida + MSS no 1m + FVG de deslocamento",
        "sublines": ["Entrada no reteste do FVG — nunca no rompimento esticado"],
        "checked": False,
    },
    {
        "id": "11",
        "category": "Gatilho e Risco (Antes do Clique)",
        "label": "Stop técnico cabe dentro de 250 pts (alvo fixo 300 pts)",
        "sublines": ["Se precisar de mais que 250 pts, pular a operação"],
        "checked": False,
    },
    {
        "id": "12",
        "category": "Gatilho e Risco (Antes do Clique)",
        "label": "Fora da janela 16:00–17:00 BRT",
        "sublines": ["Sem entradas no fechamento"],
        "checked": False,
    },
]

HUD_CSS = """
<style>
.hud-banner {
    background: linear-gradient(135deg, #0b1220 0%, #111c33 100%);
    border: 1px solid #1e3a5f;
    border-left: 4px solid #38bdf8;
    border-radius: 8px;
    padding: 14px 18px;
    margin-bottom: 14px;
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}
.hud-title {
    color: #e2e8f0;
    font-size: 1.05rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    margin: 0;
}
.hud-sub {
    color: #94a3b8;
    font-size: 0.82rem;
    margin-top: 4px;
}
.hud-cat-hdr {
    color: #38bdf8;
    font-size: 0.85rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    border-bottom: 1px solid #1e293b;
    padding-bottom: 4px;
    margin: 16px 0 8px 0;
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}
.hud-subline {
    color: #94a3b8;
    font-size: 0.82rem;
    margin: -4px 0 8px 28px;
}
.hud-done {
    color: #64748b;
    text-decoration: line-through;
}
</style>
"""


def _resolve_store_path(base_dir: Path | None = None) -> Path:
    root = base_dir or Path(__file__).resolve().parent.parent
    return root / "cache" / "checklist_ict_daily.json"


def _load_store(store_path: Path) -> dict[str, Any]:
    if not store_path.exists():
        return {"sessions": {}}
    try:
        data = json.loads(store_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("sessions"), dict):
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"sessions": {}}


def _save_store_atomic(store_path: Path, payload: dict[str, Any]) -> None:
    store_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(store_path.parent),
        prefix=f".{store_path.stem}_",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        os.replace(tmp_name, store_path)
    finally:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)


def _fresh_session_items() -> list[dict[str, Any]]:
    return [
        {
            "id": item["id"],
            "category": item["category"],
            "label": item["label"],
            "sublines": list(item.get("sublines", [])),
            "checked": False,
        }
        for item in DEFAULT_ITEMS
    ]


def _normalize_session_items(raw_items: Any) -> tuple[list[dict[str, Any]], bool]:
    default_by_id = {item["id"]: item for item in DEFAULT_ITEMS}
    fallback_cat = DEFAULT_CATEGORIES[0] if DEFAULT_CATEGORIES else "Geral"
    normalized: list[dict[str, Any]] = []
    changed = False

    if not isinstance(raw_items, list):
        return _fresh_session_items(), True

    for idx, raw in enumerate(raw_items):
        if not isinstance(raw, dict):
            changed = True
            continue
        item = dict(raw)
        item_id = str(item.get("id") or default_by_id.get(str(idx + 1), {}).get("id") or idx + 1)
        if item.get("id") != item_id:
            item["id"] = item_id
            changed = True

        template = default_by_id.get(item_id, {})
        category = item.get("category") or template.get("category") or fallback_cat
        if item.get("category") != category:
            item["category"] = category
            changed = True

        label = item.get("label") or template.get("label") or f"Item {item_id}"
        if item.get("label") != label:
            item["label"] = label
            changed = True

        sublines = item.get("sublines")
        if not isinstance(sublines, list):
            sublines = list(template.get("sublines", []))
            item["sublines"] = sublines
            changed = True

        checked = bool(item.get("checked", False))
        if item.get("checked") is not checked:
            item["checked"] = checked
            changed = True

        normalized.append(item)

    return normalized, changed


def _get_or_init_session(store: dict[str, Any], session_key: str) -> tuple[dict[str, Any], bool]:
    sessions: dict[str, Any] = store.setdefault("sessions", {})
    changed = False
    if session_key not in sessions or not isinstance(sessions[session_key], dict):
        sessions[session_key] = {
            "updated_at": datetime.now(BRT_TZ).isoformat(),
            "notes": "",
            "items": _fresh_session_items(),
        }
        return sessions[session_key], True

    session = sessions[session_key]
    normalized_items, items_changed = _normalize_session_items(session.get("items"))
    session["items"] = normalized_items
    if items_changed:
        changed = True
    if not isinstance(session.get("notes"), str):
        session["notes"] = "" if session.get("notes") is None else str(session.get("notes"))
        changed = True
    return session, changed


def render_checklist_page(store_path: Path | None = None) -> None:
    st.markdown(HUD_CSS, unsafe_allow_html=True)

    path = store_path or _resolve_store_path()
    store = _load_store(path)

    today_brt = datetime.now(BRT_TZ).date()
    existing_dates = sorted(store.get("sessions", {}).keys(), reverse=True)
    date_options = [today_brt.isoformat()] + [
        d for d in existing_dates if d != today_brt.isoformat()
    ]

    st.markdown(
        """
        <div class="hud-banner">
            <div class="hud-title">HUD // CHECKLIST DIÁRIO ICT — WING27 × US500</div>
            <div class="hud-sub">Alvo fixo: 300 pts · Stop técnico máx.: 250 pts · Fuso: America/Sao_Paulo (BRT)</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_date, col_filter, col_actions = st.columns([1.2, 1.8, 1.4])
    with col_date:
        selected_date = st.selectbox("Pregão (BRT)", options=date_options, index=0)
    with col_filter:
        cat_filter = st.selectbox(
            "Janela / Filtro",
            options=["Todas as janelas"] + DEFAULT_CATEGORIES,
            index=0,
        )
    with col_actions:
        st.write("")
        c_reset, c_all = st.columns(2)
        reset_clicked = c_reset.button("Limpar", use_container_width=True)
        check_all_clicked = c_all.button("Marcar tudo", use_container_width=True)

    session, normalized_dirty = _get_or_init_session(store, selected_date)
    items: list[dict[str, Any]] = session["items"]

    dirty = normalized_dirty
    if reset_clicked:
        for item in items:
            item["checked"] = False
        dirty = True
    elif check_all_clicked:
        for item in items:
            item["checked"] = True
        dirty = True

    total_count = len(items)
    done_count = sum(1 for item in items if item.get("checked"))
    pct = (done_count / total_count) if total_count else 0.0

    by_id = {str(item.get("id")): bool(item.get("checked")) for item in items}
    risk_ok = all(by_id.get(req_id, False) for req_id in ("10", "11", "12"))
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Concluídos", f"{done_count}/{total_count}")
    m2.metric("Progresso", f"{pct * 100:.0f}%")
    m3.metric("Risco / Janela", "APTO" if risk_ok else "PENDENTE")
    m4.metric("Arquivo", path.name)

    st.progress(pct)

    visible_categories = (
        DEFAULT_CATEGORIES if cat_filter == "Todas as janelas" else [cat_filter]
    )
    fallback_cat = DEFAULT_CATEGORIES[0] if DEFAULT_CATEGORIES else "Geral"

    for category in visible_categories:
        cat_items = [
            it for it in items if (it.get("category") or fallback_cat) == category
        ]
        if not cat_items:
            continue

        cat_done = sum(1 for it in cat_items if it.get("checked"))
        st.markdown(
            f'<div class="hud-cat-hdr">{category} · {cat_done}/{len(cat_items)}</div>',
            unsafe_allow_html=True,
        )

        for item in cat_items:
            widget_key = f"chk_{selected_date}_{item['id']}"
            prev_val = bool(item.get("checked", False))
            new_val = st.checkbox(
                item["label"],
                value=prev_val,
                key=widget_key,
            )
            if new_val != prev_val:
                item["checked"] = new_val
                dirty = True

            for sub in item.get("sublines", []):
                css_cls = "hud-subline hud-done" if new_val else "hud-subline"
                st.markdown(f'<div class="{css_cls}">↳ {sub}</div>', unsafe_allow_html=True)

    st.divider()
    notes_val = st.text_area(
        "Notas da sessão (SMT, varreduras, contexto do dia)",
        value=session.get("notes", ""),
        height=90,
        key=f"notes_{selected_date}",
    )
    if notes_val != session.get("notes", ""):
        session["notes"] = notes_val
        dirty = True

    if dirty or not path.exists():
        session["updated_at"] = datetime.now(BRT_TZ).isoformat()
        _save_store_atomic(path, store)

    st.caption(
        f"Última gravação: {session.get('updated_at', '—')} · Persistido em {path}"
    )


if __name__ == "__main__":
    st.set_page_config(
        page_title="Checklist ICT — WING27 x US500",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    render_checklist_page()