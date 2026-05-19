# generate_pdfs.py
# Uses Gemini API to enhance markdown content, then exports as styled PDFs.

import os
import re
import markdown2
from dotenv import load_dotenv
import google.generativeai as genai

load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel("gemini-1.5-flash")

# ── Professional CSS styling ──────────────────────────────────────────────────
CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

* { box-sizing: border-box; margin: 0; padding: 0; }

body {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    font-size: 13px;
    line-height: 1.7;
    color: #1a1a2e;
    background: #ffffff;
    padding: 50px 60px;
    max-width: 960px;
    margin: 0 auto;
}

/* ── Header ── */
.doc-header {
    background: linear-gradient(135deg, #0f3460 0%, #16213e 50%, #0f3460 100%);
    color: white;
    padding: 40px 50px;
    margin: -50px -60px 50px -60px;
    border-bottom: 4px solid #e94560;
}

.doc-header h1 {
    font-size: 26px;
    font-weight: 700;
    color: white;
    border: none;
    margin: 0 0 8px 0;
    padding: 0;
}

.doc-header .subtitle {
    font-size: 13px;
    color: #a8b4c8;
    margin: 0;
}

.doc-header .meta {
    margin-top: 16px;
    font-size: 12px;
    color: #7a8fa6;
    display: flex;
    gap: 20px;
    flex-wrap: wrap;
}

.doc-header .badge {
    background: rgba(233, 69, 96, 0.2);
    border: 1px solid #e94560;
    color: #e94560;
    padding: 2px 10px;
    border-radius: 12px;
    font-size: 11px;
    font-weight: 600;
}

/* ── Headings ── */
h1 {
    font-size: 22px;
    font-weight: 700;
    color: #0f3460;
    border-bottom: 3px solid #e94560;
    padding-bottom: 10px;
    margin: 40px 0 20px 0;
}

h2 {
    font-size: 17px;
    font-weight: 600;
    color: #16213e;
    border-bottom: 2px solid #e8eaf6;
    padding-bottom: 8px;
    margin: 35px 0 15px 0;
}

h3 {
    font-size: 14px;
    font-weight: 600;
    color: #0f3460;
    margin: 25px 0 10px 0;
}

h4 {
    font-size: 13px;
    font-weight: 600;
    color: #333;
    margin: 18px 0 8px 0;
}

/* ── Code ── */
code {
    font-family: 'JetBrains Mono', 'Courier New', monospace;
    font-size: 11.5px;
    background: #f0f4ff;
    border: 1px solid #d0d8f0;
    border-radius: 4px;
    padding: 2px 6px;
    color: #c7254e;
}

pre {
    background: #0f1923;
    border-radius: 8px;
    padding: 20px 24px;
    margin: 15px 0;
    overflow-x: auto;
    border-left: 4px solid #e94560;
}

pre code {
    font-family: 'JetBrains Mono', 'Courier New', monospace;
    font-size: 11px;
    color: #e8eaf6;
    background: none;
    border: none;
    padding: 0;
    line-height: 1.6;
}

/* ── Tables ── */
table {
    width: 100%;
    border-collapse: collapse;
    margin: 20px 0;
    font-size: 12px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.08);
    border-radius: 8px;
    overflow: hidden;
}

thead tr {
    background: linear-gradient(135deg, #0f3460, #16213e);
    color: white;
}

th {
    padding: 12px 16px;
    text-align: left;
    font-weight: 600;
    font-size: 11.5px;
    letter-spacing: 0.5px;
    text-transform: uppercase;
}

td {
    padding: 10px 16px;
    border-bottom: 1px solid #e8eaf6;
    color: #2d3748;
}

tbody tr:nth-child(even) {
    background: #f7f9ff;
}

tbody tr:hover {
    background: #eef2ff;
}

td code {
    font-size: 11px;
}

/* ── Blockquotes ── */
blockquote {
    border-left: 4px solid #e94560;
    background: #fff5f7;
    margin: 15px 0;
    padding: 12px 20px;
    border-radius: 0 6px 6px 0;
    color: #4a5568;
    font-style: italic;
}

/* ── Lists ── */
ul, ol {
    padding-left: 28px;
    margin: 10px 0;
}

li {
    margin: 5px 0;
    color: #2d3748;
}

li strong {
    color: #0f3460;
}

/* ── Horizontal rule ── */
hr {
    border: none;
    border-top: 2px solid #e8eaf6;
    margin: 35px 0;
}

/* ── Links ── */
a {
    color: #e94560;
    text-decoration: none;
    font-weight: 500;
}

/* ── Paragraphs ── */
p {
    margin: 10px 0;
    color: #2d3748;
}

strong {
    color: #0f3460;
    font-weight: 600;
}

/* ── Alert boxes ── */
.alert-critical { background: #fff5f5; border-left: 4px solid #e53e3e; padding: 10px 15px; margin: 8px 0; border-radius: 0 4px 4px 0; }
.alert-high { background: #fffaf0; border-left: 4px solid #ed8936; padding: 10px 15px; margin: 8px 0; border-radius: 0 4px 4px 0; }
.alert-medium { background: #f0fff4; border-left: 4px solid #38a169; padding: 10px 15px; margin: 8px 0; border-radius: 0 4px 4px 0; }

/* ── Page breaks ── */
h1 { page-break-before: auto; }
h2 { page-break-after: avoid; }
pre { page-break-inside: avoid; }
table { page-break-inside: avoid; }

/* ── Footer ── */
@page {
    margin: 1.5cm 2cm;
    @bottom-center {
        content: "Drone Security Analyst Agent — FlytBase Assignment | Prathamesh Patil";
        font-size: 9px;
        color: #999;
        font-family: 'Inter', sans-serif;
    }
    @bottom-right {
        content: "Page " counter(page) " of " counter(pages);
        font-size: 9px;
        color: #999;
        font-family: 'Inter', sans-serif;
    }
}
"""


def read_file(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def md_to_html(md_content: str, title: str, subtitle: str) -> str:
    """Convert markdown to styled HTML."""
    html_body = markdown2.markdown(
        md_content,
        extras=[
            "tables",
            "fenced-code-blocks",
            "code-friendly",
            "header-ids",
            "strike",
            "task_list",
        ]
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<style>{CSS}</style>
</head>
<body>
<div class="doc-header">
    <h1>{title}</h1>
    <p class="subtitle">{subtitle}</p>
    <div class="meta">
        <span class="badge">FlytBase AI Engineer Assignment</span>
        <span>Prathamesh Patil</span>
        <span>May 2026</span>
        <span>github.com/PrathaMesh3056/sentinel-agent</span>
    </div>
</div>
{html_body}
</body>
</html>"""


def export_pdf(html_content: str, output_path: str, label: str):
    """Try multiple PDF engines."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # Save HTML for debugging
    html_path = output_path.replace(".pdf", ".html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"  HTML saved to {html_path}")

    # Try weasyprint
    try:
        from weasyprint import HTML
        HTML(string=html_content).write_pdf(output_path)
        print(f"  [OK] {label} -> {output_path} (weasyprint)")
        return
    except Exception as e:
        print(f"  [FAIL] weasyprint: {e}")

    # Try pdfkit
    try:
        import pdfkit
        options = {
            "encoding": "UTF-8",
            "enable-local-file-access": None,
            "quiet": "",
            "page-size": "A4",
            "margin-top": "15mm",
            "margin-bottom": "15mm",
            "margin-left": "20mm",
            "margin-right": "20mm",
        }
        pdfkit.from_string(html_content, output_path, options=options)
        print(f"  [OK] {label} -> {output_path} (pdfkit)")
        return
    except Exception as e:
        print(f"  [FAIL] pdfkit: {e}")

    print(f"""
  [WARN] PDF generation failed for {label}.
  The HTML file is ready at: {html_path}
  Open it in Chrome -> Ctrl+P -> Save as PDF -> set margins to None.
  Save as: {output_path}
""")


def main():
    print("Reading project files...")
    readme = read_file("README.md")
    report = read_file("docs/report.md")

    print("Converting to styled HTML...")

    readme_html = md_to_html(
        readme,
        title="Sentinel Agent — Code Documentation",
        subtitle="Technical setup, architecture, and API reference"
    )

    report_html = md_to_html(
        report,
        title="Drone Security Analyst Agent — Technical Report",
        subtitle="Approach, design decisions, results, and AI tool usage"
    )

    print("Exporting PDFs...")

    export_pdf(
        readme_html,
        "docs/code_documentation.pdf",
        "Code Documentation"
    )

    export_pdf(
        report_html,
        "docs/writeup_documentation.pdf",
        "Write-up Documentation"
    )

    print("""
[OK] Done. Check docs/ folder:
  -> docs/code_documentation.pdf      Upload as: Code Documentation
  -> docs/writeup_documentation.pdf   Upload as: Write-up Documentation

If PDFs are blank or unstyled, open the .html files in Chrome:
  docs/code_documentation.html
  docs/writeup_documentation.html
Then Ctrl+P -> Save as PDF -> Margins: None -> Save.
""")


if __name__ == "__main__":
    main()
