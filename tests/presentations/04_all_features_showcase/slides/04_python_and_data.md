# Python HTML, Dynamic CSV Table & D3 Charts

::: columns 1:1
### Build-Time Python HTML (` ```python-html `)

```python-html
rows = read_csv("data/metrics.csv")
total_rev = sum(int(r["Revenue"]) for r in rows)
min_lat = min(int(r["LatencyMs"]) for r in rows)
cards = (
    f"<div class='ia-columns'>"
    f"<div class='ia-col'><strong>Total Revenue</strong><div style='font-size:1.6rem;color:#38bdf8'>${total_rev}k</div></div>"
    f"<div class='ia-col'><strong>Best Latency</strong><div style='font-size:1.6rem;color:#34d399'>{min_lat} ms</div></div>"
    f"</div>"
)
html = f"<div class='ia-kpi-summary'>{cards}</div>"
```

### Interactive CSV Table

```csv-table
file: data/metrics.csv
title: Quarterly Metrics
pageSize: 4
```
|||
### D3.js Bar Chart & Word Cloud

```d3-bar
file: data/metrics.csv
x: Quarter
y: Revenue
title: Quarterly Revenue ($k)
height: 220
```

```d3-wordcloud
file: data/keywords.yaml
width: 460
height: 190
```
:::
