import json
import os
import re

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ARQUIVO_UNIFICADO = os.path.join(BASE_DIR, "Coletas", "DadosAtivosUnificados.json")
ARQUIVO_VALIDADO = os.path.join(BASE_DIR, "Coletas", "Dados_Validados.json")
ARQUIVO_ESTRANGEIRO = os.path.join(BASE_DIR, "Coletas", "Dados_MT5_Estrangeiro.json")

ISO_REGEX = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(\.\d+)?$")


def validar_unificado(caminho: str):
    print(f"\n=== AUDITANDO {os.path.basename(caminho)} ===")
    if not os.path.exists(caminho):
        print(f"⚠️ Arquivo não encontrado: {caminho}")
        return

    with open(caminho, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Detecta automaticamente onde estão os ativos no JSON
    bruto = (
        data.get("coletas")
        or data.get("ativos_validados")
        or data.get("ativos")
        or data.get("dados")
        or (data if isinstance(data, list) else [])
    )
    if isinstance(bruto, dict):
        coletas = [
            {"ativo": k, **v} if isinstance(v, dict) else {"ativo": k}
            for k, v in bruto.items()
        ]
    else:
        coletas = bruto

    if not coletas:
        chaves = list(data.keys()) if isinstance(data, dict) else type(data)
        print(f"❌ Lista de ativos vazia! Chaves encontradas na raiz: {chaves}")
        return

    # Busca timestamp global no metadata caso não venha por item
    meta = data.get("metadata_coleta") or data.get("metadata_validacao") or data.get("metadata") or {}
    ts_global = meta.get("timestamp_coleta") or meta.get("timestamp") or data.get("atualizado_em") or ""

    print(f"Total de ativos no JSON: {len(coletas)} | TS Global: {ts_global or 'N/A'}")
    if "relatorio_rejeicoes" in data and data["relatorio_rejeicoes"]:
        print(f"⚠️ Rejeições registradas no Validador: {len(data['relatorio_rejeicoes'])}")
        for rej in data["relatorio_rejeicoes"]:
            print("   ->", rej)

    erros = []
    avisos = []

    for item in coletas:
        ativo = item.get("ativo") or item.get("id") or "SEM_NOME"
        fonte = item.get("fonte") or item.get("fonte_coleta") or "SEM_FONTE"
        ts = (
            item.get("timestamp")
            or item.get("timestamp_coleta")
            or item.get("timestamp_tick")
            or ts_global
        )
        status = item.get("status")
        dados = item.get("dados_reais") if isinstance(item.get("dados_reais"), dict) else item

        # 1. Status e Preço
        if status is not None and status != "OK":
            erros.append(f"[{ativo}] Status diferente de OK: {status}")

        close = (
            dados.get("close")
            if dados.get("close") is not None
            else (dados.get("preco") if dados.get("preco") is not None else dados.get("valor"))
        )
        if close is None or float(close) <= 0:
            erros.append(f"[{ativo}] Preço close inválido/zerado: {close}")

        # 2. Formato de Timestamp
        if not ts or not ISO_REGEX.match(str(ts)):
            avisos.append(f"[{ativo}] ({fonte}) Timestamp ausente ou fora do formato: '{ts}' (chaves: {list(item.keys())})")

        # 3. Checagem específica para ativos estrangeiros MT5_ICMARKETS
        if "MT5_ICMARKETS" in str(fonte):
            var_d = dados.get("change_daily") if dados.get("change_daily") is not None else dados.get("variacao_diaria")
            var_pre = dados.get("premarket_change") if dados.get("premarket_change") is not None else dados.get("variacao_pre")
            if var_d is None:
                erros.append(f"[{ativo}] Variação diária (change_daily) está None")
            if var_pre is None:
                avisos.append(f"[{ativo}] Variação pré/abertura (premarket_change) está None")

    if not erros:
        print("✅ NENHUM ERRO CRÍTICO ENCONTRADO! Estrutura, preços e variações OK.")
    else:
        print(f"❌ {len(erros)} ERRO(S) ENCONTRADO(S):")
        for e in erros:
            print("  -", e)

    if avisos:
        print(f"⚠️ {len(avisos)} AVISO(S):")
        for a in avisos[:5]:
            print("  -", a)
        if len(avisos) > 5:
            print(f"  ... e mais {len(avisos) - 5} aviso(s).")


def validar_estrangeiro(caminho: str):
    print(f"\n=== AUDITANDO {os.path.basename(caminho)} ===")
    if not os.path.exists(caminho):
        print(f"⚠️ Arquivo não encontrado: {caminho}")
        return

    with open(caminho, "r", encoding="utf-8") as f:
        data = json.load(f)

    ativos = data.get("ativos", {})
    print(f"Total de ativos estrangeiros: {len(ativos)}")

    for id_ativo, info in ativos.items():
        var_d = info.get("variacao_diaria_pct", info.get("variacao_pct"))
        var_ab = info.get("variacao_abertura_pct")
        ts = info.get("timestamp_tick_br", "")
        iso_ok = "✅" if ISO_REGEX.match(str(ts)) else "❌"
        print(
            f"  {iso_ok} {id_ativo:<12} | Preço: {info.get('preco'):<10} | "
            f"Var Diária: {var_d}% | Var Abertura: {var_ab}% | TS: {ts}"
        )


if __name__ == "__main__":
    validar_unificado(ARQUIVO_UNIFICADO)
    validar_unificado(ARQUIVO_VALIDADO)
    validar_estrangeiro(ARQUIVO_ESTRANGEIRO)
