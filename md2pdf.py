#!/usr/bin/env python3
"""Convert Markdown to PDF with Playwright + MathJax (improved)."""

import re, os, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

SRC = Path(__file__).parent / "研究文档.md"
OUT = Path(__file__).parent / "研究文档.pdf"

# ── read source ──────────────────────────────────────────────────────
md = SRC.read_text("utf-8")

# ── pre-process ──────────────────────────────────────────────────────
def replace_mermaid(md_text: str) -> str:
    lines = md_text.split("\n")
    out = []
    in_mermaid = False
    for line in lines:
        if line.strip() == "```mermaid":
            in_mermaid = True
            continue
        if in_mermaid and line.strip() == "```":
            in_mermaid = False
            continue
        if not in_mermaid:
            out.append(line)
    return "\n".join(out)

md = replace_mermaid(md)

# ── convert MD to HTML ───────────────────────────────────────────────
# Headers
md = re.sub(r'^###### (.+)', r'<h6>\1</h6>', md, flags=re.M)
md = re.sub(r'^##### (.+)', r'<h5>\1</h5>', md, flags=re.M)
md = re.sub(r'^#### (.+)', r'<h4>\1</h4>', md, flags=re.M)
md = re.sub(r'^### (.+)', r'<h3>\1</h3>', md, flags=re.M)
md = re.sub(r'^## (.+)', r'<h2>\1</h2>', md, flags=re.M)
md = re.sub(r'^# (.+)', r'<h1>\1</h1>', md, flags=re.M)

# Inline formatting
md = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', md)
md = re.sub(r'\*(.+?)\*', r'<em>\1</em>', md)
md = re.sub(r'`([^`]+)`', r'<code>\1</code>', md)
md = re.sub(r'!\[.*?\]\(.*?\)', '', md)
md = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', md)
md = re.sub(r'^---+$', '<hr>', md, flags=re.M)
md = re.sub(r'\[\^([^\]]+)\]', r'<sup class="fnref">[\1]</sup>', md)

def wrap_lists(html: str) -> str:
    """Wrap consecutive <li> tags in <ul>."""
    html = re.sub(r'(<li>(?:(?!</?li|<table).)*</li>\s*)+', lambda m: f"<ul>{m.group(0)}</ul>", html)
    return html

lines = md.split("\n")
html_parts = []
in_table = False
in_code = False
in_math = False
in_para = False

i = 0
while i < len(lines):
    line = lines[i]

    # code blocks
    if line.strip().startswith("```"):
        if in_code:
            html_parts.append("</code></pre></div>")
            in_code = False
        else:
            html_parts.append('<div class="code-block"><pre><code>')
            in_code = True
        i += 1
        continue
    if in_code:
        html_parts.append(line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") + "\n")
        i += 1
        continue

    # math blocks
    if line.strip().startswith("$$"):
        if in_math:
            html_parts.append("\n$$")
            html_parts.append("</div>")
            in_math = False
        else:
            html_parts.append('<div class="math-block">')
            html_parts.append("$$")
            in_math = True
        i += 1
        continue
    if in_math:
        html_parts.append(line)
        i += 1
        continue

    # empty line
    if line.strip() == "":
        if in_para:
            html_parts.append("</p>")
            in_para = False
        i += 1
        continue

    # tables
    if line.strip().startswith("|") and line.strip().endswith("|"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.match(r'^:?-+:?$', c) for c in cells):
            i += 1
            continue
        if not in_table:
            html_parts.append("<table>")
            in_table = True
        html_parts.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
        i += 1
        continue
    if in_table:
        html_parts.append("</table>")
        in_table = False

    # HR / headings
    stripped = line.strip()
    if stripped in ("<hr>",) or stripped.startswith("<h"):
        html_parts.append(line)
        i += 1
        continue

    # lists
    if re.match(r'^(\s*)[-*]\s+', line) or re.match(r'^\s*\d+\.\s+', line):
        content = re.sub(r'^(\s*)[-*\d]+\.?\s+', '', line)
        html_parts.append(f"<li>{content}</li>")
        i += 1
        continue

    # paragraph text
    if line.strip():
        if not in_para:
            html_parts.append("<p>")
            in_para = True
        html_parts.append(line + " ")
        i += 1
        continue

    i += 1

if in_para: html_parts.append("</p>")
if in_table: html_parts.append("</table>")
if in_code: html_parts.append("</code></pre></div>")
if in_math: html_parts.append("</div>")

body = "\n".join(html_parts)

# Wrap lists
body = wrap_lists(body)

# Footnote definitions
body = re.sub(
    r'<p>\s*\[\^(.*?)\]:\s*(.*?)</p>',
    r'<p class="footnote"><sup class="fn">[\1]</sup> \2</p>',
    body
)

# Clean empty paragraphs
body = re.sub(r'<p>\s*</p>', '', body)
body = re.sub(r'<li><p>(.*?)</p></li>', r'<li>\1</li>', body)

# ── HTML template ────────────────────────────────────────────────────
html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>大模型推理优化成本评价框架</title>
<style>
  @page {{
    size: A4;
    margin: 22mm 24mm 22mm 24mm;
    @bottom-center {{
      content: counter(page) " / " counter(pages);
      font-size: 9pt;
      color: #888;
      font-family: "PingFang SC", "Microsoft YaHei", sans-serif;
    }}
  }}
  body {{
    font-family: "PingFang SC", "Microsoft YaHei", "Noto Sans SC", "Hiragino Sans GB", sans-serif;
    font-size: 10.5pt;
    line-height: 1.75;
    color: #1a1a1a;
    orphans: 2;
    widows: 2;
  }}
  h1 {{ font-size: 18pt; text-align: center; margin: 0 0 18pt 0; padding-bottom: 10pt;
       border-bottom: 2px solid #2563eb; color: #1e3a5f; page-break-before: avoid; page-break-after: avoid; }}
  h2 {{ font-size: 15pt; margin-top: 20pt; margin-bottom: 8pt; padding-bottom: 5pt;
       border-bottom: 1px solid #cbd5e1; color: #1e3a5f; page-break-after: avoid; }}
  h3 {{ font-size: 12pt; margin-top: 14pt; margin-bottom: 6pt; color: #334155; page-break-after: avoid; }}
  h4 {{ font-size: 11pt; margin-top: 10pt; margin-bottom: 4pt; color: #475569; page-break-after: avoid; }}
  h5, h6 {{ font-size: 10.5pt; margin-top: 8pt; margin-bottom: 3pt; color: #64748b; }}
  p {{ margin: 4pt 0; text-align: justify; }}
  a {{ color: #2563eb; text-decoration: none; }}
  strong {{ color: #1e293b; }}
  code {{ font-family: "SF Mono", "Fira Code", monospace; font-size: 9pt;
         background: #f1f5f9; padding: 1px 4px; border-radius: 3px; color: #dc2626; }}
  .code-block {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 5px;
                 margin: 8pt 0; padding: 8pt 10pt; page-break-inside: avoid; }}
  .code-block pre {{ margin: 0; font-family: "SF Mono", "Fira Code", monospace; font-size: 8.5pt;
                     line-height: 1.45; white-space: pre-wrap; word-break: break-all; }}
  .code-block code {{ background: none; padding: 0; color: #1e293b; font-size: 8.5pt; }}
  table {{ width: 100%; border-collapse: collapse; margin: 8pt 0; font-size: 9pt; page-break-inside: auto; }}
  th {{ background: #f1f5f9; font-weight: 600; text-align: left; padding: 5pt 7pt;
        border: 1px solid #cbd5e1; color: #1e3a5f; }}
  td {{ padding: 4pt 7pt; border: 1px solid #cbd5e1; vertical-align: top; }}
  tr {{ page-break-inside: avoid; }}
  tr:nth-child(even) {{ background: #fafbfc; }}
  ul, ol {{ margin: 3pt 0; padding-left: 20pt; }}
  li {{ margin: 1pt 0; }}
  hr {{ border: none; border-top: 1px solid #e2e8f0; margin: 12pt 0; }}
  .math-block {{ text-align: center; margin: 10pt 0; padding: 6pt 0; page-break-inside: avoid; }}
  .footnote {{ font-size: 8.5pt; color: #64748b; margin: 2pt 0; line-height: 1.4; }}
  .fnref {{ color: #2563eb; font-size: 7.5pt; }}
  .fn {{ color: #64748b; font-weight: 600; }}
  sup {{ font-size: 7.5pt; }}
  mjx-container[jax="SVG"] {{ direction: ltr; }}
</style>
<script>
window.MathJax = {{
  tex: {{
    inlineMath: [['$', '$']],
    displayMath: [['$$', '$$']],
    processEscapes: true
  }},
  svg: {{ fontCache: 'global', scale: 0.92 }},
  options: {{ enableMenu: false, ignoreHtmlClass: 'tex2jax_ignore' }},
  startup: {{
    pageReady: function() {{
      return MathJax.startup.defaultPageReady().then(function() {{
        document.title = 'rendered';
      }});
    }}
  }}
}};
</script>
<script async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-svg.js"></script>
</head>
<body>
{body}
</body>
</html>
"""

# ── write temp file and render ───────────────────────────────────────
tmp = Path(tempfile.mkdtemp()) / "doc.html"
tmp.write_text(html, "utf-8")

print("Rendering PDF with Playwright + MathJax...")
print(f"Temp HTML: {tmp}")

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.goto(tmp.as_uri(), wait_until="networkidle")

    # Wait for MathJax to finish (title changes to 'rendered')
    try:
        page.wait_for_function("document.title === 'rendered'", timeout=90000)
        print("MathJax rendering complete.")
    except Exception as e:
        print(f"MathJax wait: {e}")

    page.wait_for_timeout(2000)

    page.pdf(
        path=str(OUT),
        format="A4",
        margin={"top": "22mm", "bottom": "24mm", "left": "24mm", "right": "24mm"},
        print_background=True,
        display_header_footer=True,
        header_template="",
        footer_template='<div style="font-size:9pt;color:#888;text-align:center;width:100%;font-family:sans-serif;">'
                        '<span class="pageNumber"></span></div>'
    )
    browser.close()

print(f"\nPDF saved:  {OUT}")
print(f"File size:  {OUT.stat().st_size / 1024:.0f} KB")
