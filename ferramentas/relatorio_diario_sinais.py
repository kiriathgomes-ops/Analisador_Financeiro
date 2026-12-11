import csv
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR) if os.path.basename(SCRIPT_DIR).lower() == "ferramentas" else SCRIPT_DIR

DIR_SINAIS = os.path.join(BASE_DIR, "Coletas", "Sinais_Log")
DIR_SPREAD = os.path.join(BASE_DIR, "Coletas", "spread_historico")
DIR_SAIDA = os.path.join(BASE_DIR, "Coletas", "Relatorios_Sinais")

STOP_TECNICO_PTS = 200.0
ALVO_PARCIAL_PTS = 150.0
ALVO_CHEIO_PTS = 300.0
JANELA_AVALIACAO_BLOQUEIO_MIN = 30

def _parse_ts(ts_str: str):
    if not ts_str:
        return None
    limpo = str(ts_str).strip().replace("Z", "")
    try:
        return datetime.fromisoformat(limpo)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S"):
        try:
            return datetime.strptime(limpo, fmt)
        except ValueError:
            continue
    return None

def carregar_spread_csv(caminho_csv: str) -> list:
    serie = []
    if not os.path.exists(caminho_csv):
        return serie
    with open(caminho_csv, "r", encoding="utf-8") as f:
        primeira_linha = f.readline()
        delim = ";" if ";" in primeira_linha else ","
        f.seek(0)
        leitor = csv.DictReader(f, delimiter=delim)
        for row in leitor:
            dt = _parse_ts(row.get("timestamp") or "")
            if not dt:
                continue
            try:
                win_fut = float(row.get("win_atual") or 0)
                win_justo = float(row.get("win_justo") or 0)
                spread = float(row.get("spread_pts") or (win_fut - win_justo))
                regime = (row.get("modo") or "N/A").strip()
                di_bps = float(row.get("di_bps") or 0)
                wdo_pct = float(row.get("wdo_pct") or 0)
                if win_fut > 0:
                    serie.append({
                        "dt": dt,
                        "win_fut": win_fut,
                        "win_justo": win_justo,
                        "spread": spread,
                        "regime": regime,
                        "di_bps": di_bps,
                        "wdo_pct": wdo_pct,
                    })
            except (ValueError, TypeError):
                continue
    serie.sort(key=lambda x: x["dt"])
    return serie

def carregar_sinais_jsonl(caminho_jsonl: str) -> list:
    eventos = []
    if not os.path.exists(caminho_jsonl):
        return eventos
    with open(caminho_jsonl, "r", encoding="utf-8") as f:
        for linha in f:
            linha = linha.strip()
            if not linha:
                continue
            try:
                obj = json.loads(linha)
                dt = _parse_ts(obj.get("timestamp_evento") or obj.get("timestamp") or "")
                if dt:
                    obj["_dt"] = dt
                    eventos.append(obj)
            except json.JSONDecodeError:
                continue
    eventos.sort(key=lambda x: x["_dt"])
    return eventos

def _formatar_smc(smc_val) -> str:
    if isinstance(smc_val, dict):
        ver = smc_val.get("veredito_mtf") or smc_val.get("alinhamento") or ""
        dir_dom = smc_val.get("direcao_dominante") or ""
        zona = smc_val.get("zona_ativa") or smc_val.get("zona") or ""
        partes = [str(p).replace("|", "/") for p in (ver, dir_dom, zona) if p]
        return " / ".join(partes) if partes else "-"
    return str(smc_val).replace("|", "/") if smc_val else "-"


def analisar_trajetoria(dt_inicio: datetime, entrada: float, direcao: str, serie: list, limite_minutos=None) -> dict:
    futuros = [
        p for p in serie
        if p["dt"] >= dt_inicio and (limite_minutos is None or p["dt"] <= dt_inicio + timedelta(minutes=limite_minutos))
    ]
    if not futuros:
        return {"mfe": 0.0, "mae": 0.0, "min_mfe": 0.0, "min_mae": 0.0, "regime": "N/A", "di_bps": 0.0, "wdo_pct": 0.0}

    p0 = futuros[0]
    mfe = 0.0
    mae = 0.0
    dt_mfe = dt_inicio
    dt_mae = dt_inicio

    for p in futuros:
        diff = (p["win_fut"] - entrada) if "COMPRA" in direcao else (entrada - p["win_fut"])
        if diff > mfe:
            mfe = diff
            dt_mfe = p["dt"]
        if diff < mae:
            mae = diff
            dt_mae = p["dt"]

    return {
        "mfe": round(mfe, 1),
        "mae": round(mae, 1),
        "min_mfe": round((dt_mfe - dt_inicio).total_seconds() / 60.0, 1),
        "min_mae": round((dt_mae - dt_inicio).total_seconds() / 60.0, 1),
        "regime": p0["regime"],
        "di_bps": p0["di_bps"],
        "wdo_pct": p0["wdo_pct"],
    }

def gerar_relatorio(data_str=None):
    if not data_str:
        data_str = datetime.now().strftime("%Y-%m-%d")

    arq_jsonl = os.path.join(DIR_SINAIS, f"{data_str}.jsonl")
    arq_csv = os.path.join(DIR_SPREAD, f"{data_str}.csv")

    eventos = carregar_sinais_jsonl(arq_jsonl)
    serie = carregar_spread_csv(arq_csv)

    if not eventos:
        print(f"Nenhum evento encontrado em: {arq_jsonl}")
        return
    if not serie:
        print(f"Historico de spread vazio ou ausente em: {arq_csv}")
        return

    disparados = [ev for ev in eventos if str(ev.get("tipo") or "").upper() == "DISPARADO"]
    bloqueados = [ev for ev in eventos if ev not in disparados]

    max_win = max(serie, key=lambda x: x["win_fut"])
    min_win = min(serie, key=lambda x: x["win_fut"])
    max_sp = max(serie, key=lambda x: x["spread"])
    min_sp = min(serie, key=lambda x: x["spread"])

    linhas = [
        f"# AUDITORIA QUANTITATIVA DIARIA - WINFUT ({data_str})",
        f"- Janela: {serie[0]['dt'].strftime('%H:%M:%S')} as {serie[-1]['dt'].strftime('%H:%M:%S')} ({len(serie)} amostras)",
        f"- Amplitude WIN: Min {min_win['win_fut']:.0f} ({min_win['dt'].strftime('%H:%M')}) | Max {max_win['win_fut']:.0f} ({max_win['dt'].strftime('%H:%M')}) | Range {max_win['win_fut'] - min_win['win_fut']:.0f} pts",
        f"- Extremos Spread: Min {min_sp['spread']:+.1f} pts ({min_sp['dt'].strftime('%H:%M')}) | Max {max_sp['spread']:+.1f} pts ({max_sp['dt'].strftime('%H:%M')})",
        f"- Eventos: {len(eventos)} ({len(disparados)} Disparados | {len(bloqueados)} Bloqueados)",
        "",
        "## 1. Sinais Disparados (DISPARADO)",
        "| # | Hora | Regime | Direcao | Entrada | Justo | Spread | WDO / DI31 | MFE (Favor) | MAE (Calor) | SMC | Veredito |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]

    stats_regime = defaultdict(lambda: {"qtd": 0, "wins": 0, "mfe_sum": 0.0, "mae_sum": 0.0})
    vitorias = 0

    for idx, ev in enumerate(disparados, 1):
        dt = ev["_dt"]
        direcao = str(ev.get("direcao") or "N/A").upper()
        entrada = float(ev.get("win_atual") or 0)
        justo = float(ev.get("win_justo") or 0)
        spread = float(ev.get("spread_pts") or (entrada - justo))
        smc_txt = _formatar_smc(ev.get("smc"))

        traj = analisar_trajetoria(dt, entrada, direcao, serie)
        mfe, mae = traj["mfe"], traj["mae"]
        regime = traj["regime"]

        if abs(mae) >= STOP_TECNICO_PTS and traj["min_mae"] < traj["min_mfe"]:
            veredito = f"STOPADO ({mae:.0f} pts em {traj['min_mae']}m)"
            ganhou = False
        elif mfe >= ALVO_CHEIO_PTS:
            veredito = f"ALVO CHEIO (+{mfe:.0f} pts em {traj['min_mfe']}m)"
            ganhou = True
        elif mfe >= ALVO_PARCIAL_PTS:
            veredito = f"PARCIAL (+{mfe:.0f} pts | calor {mae:.0f})"
            ganhou = True
        else:
            veredito = f"LATERAL (MFE +{mfe:.0f} | MAE {mae:.0f})"
            ganhou = mfe > abs(mae)

        if ganhou:
            vitorias += 1

        st_r = stats_regime[regime]
        st_r["qtd"] += 1
        st_r["wins"] += 1 if ganhou else 0
        st_r["mfe_sum"] += mfe
        st_r["mae_sum"] += mae

        macro_txt = f"{traj['wdo_pct']:+.2f}% / {traj['di_bps']:+.1f}bps"
        linhas.append(
            f"| {idx} | {dt.strftime('%H:%M:%S')} | {regime} | {direcao} | {entrada:.0f} | {justo:.0f} | {spread:+.1f} | "
            f"{macro_txt} | +{mfe:.0f} ({traj['min_mfe']}m) | {mae:.0f} ({traj['min_mae']}m) | {smc_txt} | {veredito} |"
        )

    taxa_acerto = (vitorias / len(disparados) * 100.0) if disparados else 0.0
    linhas.append("")
    linhas.append(f"Assertividade Disparos: {vitorias}/{len(disparados)} ({taxa_acerto:.1f}%)")
    linhas.append("")
    linhas.append("## 2. Desempenho por Regime")
    linhas.append("| Regime | Disparos | Positivos | Win Rate | MFE Medio | MAE Medio |")
    linhas.append("|---|---|---|---|---|---|")
    for reg, d in stats_regime.items():
        wr = (d["wins"] / d["qtd"] * 100.0) if d["qtd"] else 0.0
        linhas.append(f"| {reg} | {d['qtd']} | {d['wins']} | {wr:.1f}% | +{d['mfe_sum']/d['qtd']:.0f} | {d['mae_sum']/d['qtd']:.0f} |")

    linhas.append("")
    linhas.append(f"## 3. Eficiencia das Travas (Janela {JANELA_AVALIACAO_BLOQUEIO_MIN} min)")
    contagem_travas = Counter(str(b.get("tipo") or "BLOQUEADO") for b in bloqueados)
    for trava, qtd in contagem_travas.most_common():
        linhas.append(f"- {trava}: {qtd}x")

    if bloqueados:
        linhas.append("")
        linhas.append("| Hora | Trava | Direcao | Preco | Spread | Motivo | 30m Seguintes (Favor / Contra) | Avaliacao |")
        linhas.append("|---|---|---|---|---|---|---|---|")
        salvou = 0
        for b in bloqueados:
            dt = b["_dt"]
            trava = str(b.get("tipo") or "BLOQUEADO")
            direcao = str(b.get("direcao") or "N/A").upper()
            entrada = float(b.get("win_atual") or 0)
            spread = float(b.get("spread_pts") or 0)
            motivo = str(b.get("motivo") or "-")[:55]
            traj30 = analisar_trajetoria(dt, entrada, direcao, serie, limite_minutos=JANELA_AVALIACAO_BLOQUEIO_MIN)

            if abs(traj30["mae"]) >= STOP_TECNICO_PTS and traj30["min_mae"] <= traj30["min_mfe"]:
                aval = f"SALVOU STOP ({traj30['mae']:.0f} pts)"
                salvou += 1
            elif traj30["mfe"] >= ALVO_CHEIO_PTS:
                aval = f"PERDEU ALVO (+{traj30['mfe']:.0f} pts)"
            else:
                aval = f"NEUTRO (+{traj30['mfe']:.0f} / {traj30['mae']:.0f})"
                salvou += 1

            linhas.append(
                f"| {dt.strftime('%H:%M:%S')} | {trava} | {direcao} | {entrada:.0f} | {spread:+.1f} | {motivo} | "
                f"+{traj30['mfe']:.0f} / {traj30['mae']:.0f} | {aval} |"
            )
        efic = (salvou / len(bloqueados) * 100.0)
        linhas.append("")
        linhas.append(f"Eficiencia das Travas: {salvou}/{len(bloqueados)} ({efic:.1f}%)")

    relatorio_texto = "\n".join(linhas)
    os.makedirs(DIR_SAIDA, exist_ok=True)
    arq_md = os.path.join(DIR_SAIDA, f"auditoria_{data_str}.md")
    arq_tmp = f"{arq_md}.tmp"
    with open(arq_tmp, "w", encoding="utf-8") as f:
        f.write(relatorio_texto)
    os.replace(arq_tmp, arq_md)

    print(relatorio_texto)
    print(f"\nRelatorio salvo em: {arq_md}")

if __name__ == "__main__":
    data_arg = sys.argv[1] if len(sys.argv) > 1 else None
    gerar_relatorio(data_arg)

