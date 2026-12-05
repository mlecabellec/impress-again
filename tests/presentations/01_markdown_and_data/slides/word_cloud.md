## Topic Word Cloud (YAML Source)

```d3-wordcloud
file: data/topics.yaml
title: Core Capabilities
width: 680
height: 250
```

## Custom D3.js Diagram Script

```d3
const svg = d3.select(container)
  .append("svg")
  .attr("viewBox", `0 0 ${width} 190`)
  .attr("width", "100%")
  .attr("height", 190);

const rings = [
  { r: 70, label: "All Slides", color: "#334155" },
  { r: 48, label: "N-Hops", color: "#0284c7" },
  { r: 24, label: "Active", color: "#38bdf8" }
];

const g = svg.append("g").attr("transform", `translate(${width / 2}, 95)`);
rings.forEach(item => {
  g.append("circle").attr("r", item.r).attr("fill", item.color).attr("opacity", 0.85);
});
g.append("text")
  .attr("text-anchor", "middle")
  .attr("dy", "0.35em")
  .attr("fill", "#0f172a")
  .attr("font-weight", "700")
  .attr("font-size", "12px")
  .text("WASM");
```

[Back to Intro](#intro)
