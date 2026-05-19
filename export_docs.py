# export_docs.py
# Converts README.md and docs/report.md to PDFs for FlytBase submission

import os
import sys

def convert_with_weasyprint(md_path: str, pdf_path: str):
    import markdown2
    from weasyprint import HTML
    with open(md_path, "r", encoding="utf-8") as f:
        md_content = f.read()
    html_content = markdown2.markdown(
        md_content,
        extras=["tables", "fenced-code-blocks", "code-friendly"]
    )
    styled_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif;
            font-size: 13px;
            line-height: 1.6;
            color: #1a1a1a;
            max-width: 900px;
            margin: 0 auto;
            padding: 40px 50px;
        }}
        h1 {{
            font-size: 24px;
            font-weight: 700;
            border-bottom: 2px solid #0066cc;
            padding-bottom: 10px;
            margin-top: 40px;
            color: #0066cc;
        }}
        h2 {{
            font-size: 18px;
            font-weight: 600;
            border-bottom: 1px solid #e0e0e0;
            padding-bottom: 6px;
            margin-top: 30px;
            color: #333;
        }}
        h3 {{
            font-size: 15px;
            font-weight: 600;
            margin-top: 20px;
            color: #444;
        }}
        code {{
            background: #f4f4f4;
            border: 1px solid #ddd;
            border-radius: 3px;
            padding: 1px 5px;
            font-family: 'Courier New', Courier, monospace;
            font-size: 12px;
        }}
        pre {{
            background: #f8f8f8;
            border: 1px solid #ddd;
            border-radius: 5px;
            padding: 15px;
            overflow-x: auto;
            font-size: 11px;
            line-height: 1.5;
        }}
        pre code {{
            background: none;
            border: none;
            padding: 0;
        }}
        table {{
            border-collapse: collapse;
            width: 100%;
            margin: 15px 0;
            font-size: 12px;
        }}
        th {{
            background: #0066cc;
            color: white;
            padding: 8px 12px;
            text-align: left;
            font-weight: 600;
        }}
        td {{
            padding: 7px 12px;
            border: 1px solid #ddd;
        }}
        tr:nth-child(even) {{
            background: #f9f9f9;
        }}
        blockquote {{
            border-left: 4px solid #0066cc;
            margin: 15px 0;
            padding: 10px 20px;
            background: #f0f7ff;
            color: #333;
        }}
        a {{
            color: #0066cc;
            text-decoration: none;
        }}
        img {{
            max-width: 100%;
            height: auto;
        }}
        hr {{
            border: none;
            border-top: 1px solid #e0e0e0;
            margin: 30px 0;
        }}
        ul, ol {{
            padding-left: 25px;
        }}
        li {{
            margin: 4px 0;
        }}
        strong {{
            font-weight: 600;
            color: #222;
        }}
        @page {{
            margin: 2cm;
            @bottom-right {{
                content: counter(page);
                font-size: 10px;
                color: #999;
            }}
        }}
    </style>
    </head>
    <body>
    {html_content}
    </body>
    </html>
    """
    HTML(string=styled_html, base_url=os.path.dirname(os.path.abspath(md_path))).write_pdf(pdf_path)


def convert_with_pdfkit(md_path: str, pdf_path: str):
    import markdown2
    import pdfkit
    with open(md_path, "r", encoding="utf-8") as f:
        md_content = f.read()
    html_content = markdown2.markdown(
        md_content,
        extras=["tables", "fenced-code-blocks", "code-friendly"]
    )
    styled_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <style>
        body {{ font-family: Arial, sans-serif; font-size: 13px; line-height: 1.6; color: #1a1a1a; max-width: 900px; margin: 0 auto; padding: 40px; }}
        h1 {{ font-size: 22px; color: #0066cc; border-bottom: 2px solid #0066cc; padding-bottom: 8px; }}
        h2 {{ font-size: 17px; color: #333; border-bottom: 1px solid #ddd; padding-bottom: 5px; margin-top: 25px; }}
        h3 {{ font-size: 14px; color: #444; margin-top: 18px; }}
        code {{ background: #f4f4f4; border: 1px solid #ddd; border-radius: 3px; padding: 1px 5px; font-size: 11px; font-family: monospace; }}
        pre {{ background: #f8f8f8; border: 1px solid #ddd; padding: 12px; font-size: 11px; border-radius: 4px; }}
        pre code {{ background: none; border: none; }}
        table {{ border-collapse: collapse; width: 100%; margin: 12px 0; }}
        th {{ background: #0066cc; color: white; padding: 7px 10px; text-align: left; }}
        td {{ padding: 6px 10px; border: 1px solid #ddd; }}
        tr:nth-child(even) {{ background: #f9f9f9; }}
        hr {{ border: none; border-top: 1px solid #ddd; margin: 25px 0; }}
    </style>
    </head>
    <body>{html_content}</body>
    </html>
    """
    options = {"encoding": "UTF-8", "quiet": ""}
    pdfkit.from_string(styled_html, pdf_path, options=options)


def convert_with_reportlab(md_path: str, pdf_path: str):
    """Simple fallback — plain text PDF if HTML converters unavailable."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Preformatted
    from reportlab.lib import colors

    with open(md_path, "r", encoding="utf-8") as f:
        content = f.read()

    doc = SimpleDocTemplate(pdf_path, pagesize=A4,
                            leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm)
    styles = getSampleStyleSheet()
    story = []

    for line in content.split("\n"):
        if line.startswith("# "):
            story.append(Paragraph(line[2:], styles["Title"]))
        elif line.startswith("## "):
            story.append(Spacer(1, 10))
            story.append(Paragraph(line[3:], styles["Heading2"]))
        elif line.startswith("### "):
            story.append(Paragraph(line[4:], styles["Heading3"]))
        elif line.startswith("```") or line.startswith("    "):
            story.append(Preformatted(line, styles["Code"]))
        elif line.strip() == "":
            story.append(Spacer(1, 6))
        else:
            clean = line.replace("**", "").replace("`", "")
            story.append(Paragraph(clean, styles["Normal"]))

    doc.build(story)


def export(md_path: str, pdf_path: str, label: str):
    print(f"Exporting {label}...")
    os.makedirs(os.path.dirname(pdf_path), exist_ok=True)

    for method_name, method in [
        ("weasyprint", convert_with_weasyprint),
        ("pdfkit", convert_with_pdfkit),
        ("reportlab", convert_with_reportlab),
    ]:
        try:
            method(md_path, pdf_path)
            print(f"  [OK] {label} exported successfully using {method_name}")
            print(f"  -> {pdf_path}")
            return
        except Exception as e:
            print(f"  [FAIL] {method_name} failed: {e}")
            continue

    print(f"  [FAIL] All methods failed for {label}. Install weasyprint or pdfkit.")
    sys.exit(1)


if __name__ == "__main__":
    os.makedirs("docs", exist_ok=True)

    export(
        md_path="README.md",
        pdf_path="docs/code_documentation.pdf",
        label="Code Documentation (README)"
    )

    export(
        md_path="docs/report.md",
        pdf_path="docs/writeup_documentation.pdf",
        label="Write-up Documentation (Report)"
    )

    print("\n[OK] Both PDFs ready for submission:")
    print("  docs/code_documentation.pdf    ← upload as 'Code Documentation'")
    print("  docs/writeup_documentation.pdf ← upload as 'Write-up Documentation'")
