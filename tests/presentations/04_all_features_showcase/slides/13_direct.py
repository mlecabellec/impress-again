"""Dedicated Python slide dynamically rendering HTML from CSV & YAML data."""


def render(ctx):
    esc = ctx["escape_html"]
    rows = ctx["read_csv"]("data/metrics.csv")
    keywords = ctx["read_yaml"]("data/keywords.yaml").get("words", [])
    badges = " ".join(
        f'<span class="ia-badge">{esc(item["text"])}</span>' for item in keywords[:6]
    )
    table_rows = "".join(
        f"<tr><td>{esc(r['Quarter'])}</td><td>${esc(r['Revenue'])}k</td><td>{esc(r['LatencyMs'])} ms</td></tr>"
        for r in rows
    )
    return f"""
<div class="ia-custom-html">
  <h2>{esc(ctx['slide_title'])}</h2>
  <p>Rendered at build time by <code>13_direct.py</code> for <strong>{esc(ctx['config'].title)}</strong>.</p>
  <div style="display:flex;flex-wrap:wrap;gap:8px;margin:12px 0;">{badges}</div>
  <table style="width:100%;border-collapse:collapse;margin-top:14px;">
    <thead><tr><th align="left">Quarter</th><th align="left">Revenue</th><th align="left">Latency</th></tr></thead>
    <tbody>{table_rows}</tbody>
  </table>
</div>
"""
