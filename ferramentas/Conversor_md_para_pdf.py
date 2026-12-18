from pathlib import Path
import markdown
from xhtml2pdf import pisa


def converter_md_para_pdf(caminho_md: str, caminho_pdf: str | None = None) -> Path:
    arquivo_md = Path(caminho_md)
    if not arquivo_md.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {arquivo_md}")

    arquivo_pdf = Path(caminho_pdf) if caminho_pdf else arquivo_md.with_suffix(".pdf")

    texto_md = arquivo_md.read_text(encoding="utf-8")
    corpo_html = markdown.markdown(
        texto_md,
        extensions=["tables", "fenced_code", "toc", "nl2br"],
    )

    html_completo = f"""
    <!DOCTYPE html>
    <html lang="pt-BR">
    <head>
        <meta charset="utf-8">
        <style>
            @page {{
                size: A4;
                margin: 1.8cm;
            }}
            body {{
                font-family: Helvetica, Arial, sans-serif;
                font-size: 10pt;
                line-height: 1.45;
                color: #1f2937;
            }}
            h1 {{
                font-size: 18pt;
                color: #0f172a;
                border-bottom: 2px solid #0f172a;
                padding-bottom: 4px;
                margin-top: 0;
            }}
            h2 {{
                font-size: 13pt;
                color: #1e3a8a;
                margin-top: 16px;
                border-bottom: 1px solid #cbd5e1;
                padding-bottom: 2px;
            }}
            h3 {{
                font-size: 11pt;
                color: #334155;
                margin-top: 12px;
            }}
            table {{
                width: 100%;
                border-collapse: collapse;
                margin: 10px 0;
                font-size: 9pt;
            }}
            th, td {{
                border: 1px solid #94a3b8;
                padding: 5px 7px;
                text-align: left;
                vertical-align: top;
            }}
            th {{
                background-color: #1e293b;
                color: #ffffff;
            }}
            tr:nth-child(even) td {{
                background-color: #f8fafc;
            }}
            code {{
                font-family: Courier, monospace;
                font-size: 9pt;
                background-color: #f1f5f9;
                padding: 1px 3px;
            }}
            pre {{
                background-color: #f1f5f9;
                padding: 8px;
                border: 1px solid #cbd5e1;
                font-size: 8.5pt;
            }}
            ul, ol {{
                margin-top: 4px;
                margin-bottom: 8px;
            }}
            li {{
                margin-bottom: 3px;
            }}
            hr {{
                border: none;
                border-top: 1px solid #cbd5e1;
                margin: 14px 0;
            }}
        </style>
    </head>
    <body>
        {corpo_html}
    </body>
    </html>
    """

    with open(arquivo_pdf, "wb") as f_pdf:
        status = pisa.CreatePDF(html_completo, dest=f_pdf, encoding="utf-8")

    if status.err:
        raise RuntimeError(f"Erro ao gerar PDF (código: {status.err})")

    return arquivo_pdf


if __name__ == "__main__":
    saida = converter_md_para_pdf("guia_ict_smc_winfut_wing27.md")
    print(f"PDF gerado com sucesso: {saida.resolve()}")