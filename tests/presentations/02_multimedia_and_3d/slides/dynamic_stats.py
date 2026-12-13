"""Dynamic Python slide rendering build-time HTML metrics."""


def render(ctx):
    esc = ctx["escape_html"]
    title = esc(ctx["slide_title"])
    deck = esc(ctx["config"].title)
    return f"""
<div class="ia-custom-html">
  <h2>{title}</h2>
  <p>Generated dynamically by Python at build time for <strong>{deck}</strong>.</p>
  <div class="ia-columns">
    <div class="ia-col"><h3>Air-Gapped</h3><p>Zero CDN or external network dependencies.</p></div>
    <div class="ia-col"><h3>Portable</h3><p>Single-file HTML with external video files.</p></div>
  </div>
</div>
"""
