# Advanced Authoring & Air-Gapped Extensions

::: columns 2:1
### Build-Time Python HTML & Highlighted Code

```python-html
rows = read_csv("data/quarterly.csv")
items = "".join(
    f"<li><strong>{escape_html(next(iter(r.values())))}</strong>: {escape_html(list(r.values())[1])}</li>"
    for r in rows
)
html = f"<div class='ia-kpi-box'><h4>Dynamic KPIs from CSV ({len(rows)} rows)</h4><ul>{items}</ul></div>"
```

```python {2-3} linenos
def build_deck(source_dir: str) -> str:
    # Build-time Pygments highlighting with line focus
    return f"Autonomous HTML5 deck from {source_dir}"
```
|||
### Embedded Video & Offline Math

```video
src: media/sample.mp4
poster: media/pixel-banner.png
caption: Autonomous Embedded Player (Autoplay + Loop)
layout: center
width: 100%
aspect: 16/9
autoplay: true
loop: true
muted: true
playback_rate: 1.0
```

Inline math $E = mc^2$ and display math:

$$\int_0^\infty e^{-x^2}\,dx = \frac{\sqrt{\pi}}{2}$$
:::

::: fragment zoom
All diagrams, math fonts, syntax highlighting, and video player controls work **100% offline**.
:::

::: notes
Highlight that Python snippets run at build time, KaTeX fonts are inlined, and video files stay external even in single-file mode.
:::
