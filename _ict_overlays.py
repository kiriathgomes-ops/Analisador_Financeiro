from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import plotly.graph_objects as go
import streamlit as st

BRT = ZoneInfo("America/Sao_Paulo")


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def load_ict_caches(cache_dir: Path | None = None) -> dict[str, dict[str, Any]]:
    base = cache_dir or (Path(__file__).resolve().parent / "cache")
    return {
        "london": _read_json(base / "london_levels_win_us500.json"),
        "win": _read_json(base / "win_levels_WING27.json"),
        "checklist": _read_json(base / "checklist_ict_daily.json"),
    }


def render_checklist_badge_and_toggle(
    checklist_data: dict[str, Any],
    toggle_key: str = "ict_show_auto_levels",
) -> bool:
    """Exibe o badge do checklist e o toggle de marcações automáticas no topo do monitor."""
    sessions = checklist_data.get("sessions") or {}
    today_key = datetime.now(BRT).date().isoformat()
    chosen_key = today_key if today_key in sessions else (sorted(sessions.keys())[-1] if sessions else None)

    done = 0
    risk_ok = False
    if chosen_key:
        items = sessions[chosen_key].get("items") or []
        done = sum(1 for it in items if it.get("checked") is True)
        checked_ids = {str(it.get("id")) for it in items if it.get("checked") is True}
        risk_ok = all(i in checked_ids for i in ("10", "11", "12"))

    col_b1, col_b2, col_toggle = st.columns([1.2, 1.2, 1.6])
    with col_b1:
        st.metric("Checklist ICT", f"{done}/12")
    with col_b2:
        st.metric("Risco / Janela", "APTO" if risk_ok else "PENDENTE")
    with col_toggle:
        show_levels = st.toggle(
            "Mostrar marcações automáticas",
            value=True,
            key=toggle_key,
        )
    return show_levels


def apply_us500_london_lines(
    fig: go.Figure,
    london_data: dict[str, Any],
    session_date: str | None = None,
) -> go.Figure:
    """Plota London High, London Low e EQ (50%) apenas quando o pregão tiver status 'ok'."""
    daily = london_data.get("daily") or {}
    entry = daily.get(session_date) if session_date else london_data.get("latest")
    used_date = session_date or london_data.get("latest_session_date")

    if not isinstance(entry, dict) or entry.get("status") != "ok":
        return fig

    levels = entry.get("levels") or {}
    specs = [
        ("london_high", "London High", "#38bdf8", "dot"),
        ("london_low", "London Low", "#f59e0b", "dot"),
        ("london_mid", "London EQ", "#94a3b8", "dash"),
    ]
    suffix = f" ({used_date[5:]})" if isinstance(used_date, str) and len(used_date) >= 10 else ""
    for key, label, color, dash in specs:
        val = levels.get(key)
        if isinstance(val, (int, float)):
            fig.add_hline(
                y=val,
                line_dash=dash,
                line_color=color,
                line_width=1.4,
                annotation_text=f"{label}{suffix} {val:.2f}",
                annotation_position="top left",
            )
    return fig


def apply_win_levels_lines(
    fig: go.Figure,
    win_data: dict[str, Any],
    session_date: str | None = None,
) -> go.Figure:
    """Plota PDH/PDL, 1ª vela de 5m e range 09:00–10:00 no gráfico do WING27."""
    daily = win_data.get("daily") or {}
    entry = daily.get(session_date) if session_date else win_data.get("latest")
    if not entry:
        return fig

    prev_day = entry.get("prev_day") or {}
    if prev_day.get("status") == "ok":
        for key, label, color in (
            ("pdh", "PDH", "#e2e8f0"),
            ("pdl", "PDL", "#e2e8f0"),
        ):
            val = prev_day.get(key)
            if isinstance(val, (int, float)):
                fig.add_hline(
                    y=val,
                    line_dash="solid",
                    line_color=color,
                    line_width=1.6,
                    annotation_text=f"{label} {val:.0f}",
                    annotation_position="top left",
                )

    r_0910 = entry.get("range_0900_1000") or {}
    if r_0910.get("status") == "ok":
        for key, label, color in (
            ("high", "09–10 H", "#22d3ee"),
            ("low", "09–10 L", "#fbbf24"),
        ):
            val = r_0910.get(key)
            if isinstance(val, (int, float)):
                fig.add_hline(
                    y=val,
                    line_dash="dot",
                    line_color=color,
                    line_width=1.3,
                    annotation_text=f"{label} {val:.0f}",
                    annotation_position="bottom left",
                )

    return fig