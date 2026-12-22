# -*- coding: utf-8 -*-
"""
validador_coleta.py
Validação modular de schema, faixas de variação, book e timestamp
para Coletas/DadosAtivosUnificados.json usando limiares externos (regras_coleta.json).
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class RegraAtivo:
    classe: str
    min_preco: float
    max_preco: float
    max_var_pct: float
    max_idade_seg: float
    exigir_book: bool = False
    max_spread_book_pct: Optional[float] = None
    max_premarket_pct: Optional[float] = None
    max_di_bps: Optional[float] = None


@dataclass
class ResultadoAtivo:
    chave: str
    valido: bool
    motivos: List[str] = field(default_factory=list)
    idade_seg: Optional[float] = None


@dataclass
class RelatorioValidacao:
    bloqueado_core: bool
    motivos_bloqueio: List[str]
    ativos_validos: Dict[str, Dict[str, Any]]
    quarentena: Dict[str, List[str]]
    resultados: Dict[str, ResultadoAtivo]
    alertas: List[str] = field(default_factory=list)

    def resumo_curto(self) -> str:
        status = "BLOQUEADO" if self.bloqueado_core else "OK"
        return (
            f"[{status}] válidos={len(self.ativos_validos)} "
            f"| quarentena={len(self.quarentena)} "
            f"| alertas={len(self.alertas)}"
        )


def carregar_regras(caminho_regras: Path | str = "regras_coleta.json") -> Dict[str, Any]:
    path = Path(caminho_regras)
    if not path.exists():
        raise FileNotFoundError(f"Arquivo de regras não encontrado: {path}")
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def _eh_numero_valido(valor: Any) -> bool:
    return (
        not isinstance(valor, bool)
        and isinstance(valor, (int, float))
        and math.isfinite(float(valor))
    )


def _parse_timestamp(ts_raw: Any, tz: ZoneInfo) -> Optional[datetime]:
    if ts_raw is None or ts_raw == "":
        return None
    try:
        if isinstance(ts_raw, (int, float)) and not isinstance(ts_raw, bool):
            val = float(ts_raw)
            if val > 1e12:  # epoch em milissegundos
                val /= 1000.0
            return datetime.fromtimestamp(val, tz=timezone.utc).astimezone(tz)
        texto = str(ts_raw).strip()
        if not texto:
            return None
        dt = datetime.fromisoformat(texto.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=tz)
        return dt.astimezone(tz)
    except Exception:
        return None


def _resolver_regra(chave: str, config: Dict[str, Any]) -> Optional[RegraAtivo]:
    ativos_cfg = config.get("ativos", {})
    defaults = config.get("defaults_por_classe", {})
    spec = ativos_cfg.get(chave)
    if not spec:
        return None

    classe = spec.get("classe")
    base = dict(defaults.get(classe, {}))
    if not base:
        return None
    base.update({k: v for k, v in spec.items() if k != "classe"})

    return RegraAtivo(
        classe=classe,
        min_preco=float(base["min_preco"]),
        max_preco=float(base["max_preco"]),
        max_var_pct=float(base["max_var_pct"]),
        max_idade_seg=float(base["max_idade_seg"]),
        exigir_book=bool(base.get("exigir_book", False)),
        max_spread_book_pct=(
            float(base["max_spread_book_pct"])
            if base.get("max_spread_book_pct") is not None
            else None
        ),
        max_premarket_pct=(
            float(base["max_premarket_pct"])
            if base.get("max_premarket_pct") is not None
            else None
        ),
        max_di_bps=(
            float(base["max_di_bps"])
            if base.get("max_di_bps") is not None
            else None
        ),
    )


def validar_ativo(
    chave: str,
    payload: Any,
    regra: RegraAtivo,
    agora: datetime,
    tz: ZoneInfo,
    tolerancia_futuro_seg: float = 5.0,
    ts_fallback_global: Optional[datetime] = None,
) -> ResultadoAtivo:
    motivos: List[str] = []

    if not isinstance(payload, dict):
        return ResultadoAtivo(chave=chave, valido=False, motivos=["payload_nao_dict"])

    preco = payload.get("preco")
    if not _eh_numero_valido(preco) or float(preco) <= 0.0:
        motivos.append("preco_invalido")
    else:
        preco_f = float(preco)
        if not (regra.min_preco <= preco_f <= regra.max_preco):
            motivos.append(
                f"preco_fora_faixa({preco_f} fora de [{regra.min_preco}, {regra.max_preco}])"
            )

    var_pct = payload.get("variacao_pct")
    if var_pct is not None:
        if not _eh_numero_valido(var_pct):
            motivos.append("variacao_pct_invalida")
        elif abs(float(var_pct)) > regra.max_var_pct:
            motivos.append(
                f"variacao_pct_fora_faixa({float(var_pct):+.2f}% > ±{regra.max_var_pct:.2f}%)"
            )

    pre_chg = payload.get("premarket_change")
    if pre_chg is not None and regra.max_premarket_pct is not None:
        if not _eh_numero_valido(pre_chg):
            motivos.append("premarket_change_invalido")
        elif abs(float(pre_chg)) > regra.max_premarket_pct:
            motivos.append(
                f"premarket_change_fora_faixa({float(pre_chg):+.2f}% > ±{regra.max_premarket_pct:.2f}%)"
            )

    pre_vol = payload.get("premarket_volume")
    if pre_vol is not None and (not _eh_numero_valido(pre_vol) or float(pre_vol) < 0.0):
        motivos.append("premarket_volume_invalido")

    if regra.exigir_book:
        bid = payload.get("bid")
        ask = payload.get("ask")
        if not _eh_numero_valido(bid) or not _eh_numero_valido(ask):
            motivos.append("book_ausente_ou_invalido")
        else:
            bid_f, ask_f = float(bid), float(ask)
            if bid_f <= 0.0 or ask_f <= bid_f:
                motivos.append(f"book_cruzado_ou_zerado(bid={bid_f}, ask={ask_f})")
            elif regra.max_spread_book_pct is not None:
                spread_pct = ((ask_f - bid_f) / bid_f) * 100.0
                if spread_pct > regra.max_spread_book_pct:
                    motivos.append(
                        f"spread_book_anomalo({spread_pct:.2f}% > {regra.max_spread_book_pct:.2f}%)"
                    )

    if regra.max_di_bps is not None:
        prev = payload.get("prev_close") or payload.get("fechamento_anterior")
        if _eh_numero_valido(preco) and _eh_numero_valido(prev) and float(prev) > 0.0:
            di_bps = (float(preco) - float(prev)) * 100.0
            if abs(di_bps) > regra.max_di_bps:
                motivos.append(f"di_bps_fora_faixa({di_bps:+.1f} bps)")

    ts_ativo = _parse_timestamp(payload.get("timestamp") or payload.get("timestamp_coleta"), tz) or ts_fallback_global
    idade_seg: Optional[float] = None
    if ts_ativo is None:
        if regra.classe != "referencia_estatica":
            motivos.append("sem_timestamp")
    else:
        idade_seg = (agora - ts_ativo).total_seconds()
        if idade_seg < -tolerancia_futuro_seg:
            motivos.append(f"timestamp_futuro({idade_seg:.1f}s)")
        elif idade_seg > regra.max_idade_seg:
            motivos.append(f"dado_vencido({idade_seg:.1f}s > {regra.max_idade_seg:.1f}s)")

    return ResultadoAtivo(
        chave=chave,
        valido=(len(motivos) == 0),
        motivos=motivos,
        idade_seg=idade_seg,
    )


def filtrar_dados_unificados(
    dados: Dict[str, Any],
    config: Dict[str, Any],
    agora: Optional[datetime] = None,
) -> RelatorioValidacao:
    """
    Valida a estrutura de DadosAtivosUnificados.json, separa ativos válidos
    e em quarentena, e sinaliza se algum ativo core invalida o cálculo do motor.
    """
    tz = ZoneInfo(config.get("timezone_padrao", "America/Sao_Paulo"))
    agora_dt = (agora.astimezone(tz) if agora and agora.tzinfo else (agora.replace(tzinfo=tz) if agora else datetime.now(tz)))
    tolerancia_futuro = float(config.get("tolerancia_futuro_seg", 5.0))

    if not isinstance(dados, dict) or not isinstance(dados.get("ativos"), dict) or not dados["ativos"]:
        return RelatorioValidacao(
            bloqueado_core=True,
            motivos_bloqueio=["schema_raiz_invalido_ou_ativos_vazios"],
            ativos_validos={},
            quarentena={},
            resultados={},
        )

    meta = dados.get("metadata") if isinstance(dados.get("metadata"), dict) else {}
    ts_global = _parse_timestamp(
        dados.get("timestamp")
        or dados.get("atualizado_em")
        or meta.get("timestamp_coleta")
        or meta.get("timestamp"),
        tz,
    )
    ativos_brutos: Dict[str, Any] = dados["ativos"]
    ativos_validos: Dict[str, Dict[str, Any]] = {}
    quarentena: Dict[str, List[str]] = {}
    resultados: Dict[str, ResultadoAtivo] = {}
    alertas: List[str] = []

    for chave, payload in ativos_brutos.items():
        regra = _resolver_regra(chave, config)
        if regra is None:
            # Ativo não mapeado nas regras: mantém com alerta para não quebrar extensões
            if isinstance(payload, dict):
                ativos_validos[chave] = payload
            alertas.append(f"ativo_sem_regra:{chave}")
            continue

        res = validar_ativo(
            chave=chave,
            payload=payload,
            regra=regra,
            agora=agora_dt,
            tz=tz,
            tolerancia_futuro_seg=tolerancia_futuro,
            ts_fallback_global=ts_global,
        )
        resultados[chave] = res
        if res.valido:
            ativos_validos[chave] = payload
        else:
            quarentena[chave] = res.motivos

    motivos_bloqueio: List[str] = []
    for core in config.get("papeis_core", []):
        if core not in ativos_validos:
            detalhe = ",".join(quarentena.get(core, ["ausente"]))
            motivos_bloqueio.append(f"{core}:{detalhe}")

    tem_ref_win = any(k in ativos_validos for k in ("WIN_AJUSTE", "WIN_FECHAMENTO_B3"))
    tem_ref_wdo = any(k in ativos_validos for k in ("WDO_AJUSTE", "WDO_FECHAMENTO_B3"))
    if not tem_ref_win:
        alertas.append("referencia_win_ausente_ou_invalida")
    if not tem_ref_wdo:
        alertas.append("referencia_wdo_ausente_ou_invalida")

    return RelatorioValidacao(
        bloqueado_core=(len(motivos_bloqueio) > 0),
        motivos_bloqueio=motivos_bloqueio,
        ativos_validos=ativos_validos,
        quarentena=quarentena,
        resultados=resultados,
        alertas=alertas,
    )
