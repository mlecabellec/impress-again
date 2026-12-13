# Markdown-Native Animations

::: animate fade-up delay=150ms duration=500ms
<div id="anim-banner" class="ia-badge">Zero-Dependency CSS + Native WAAPI Animations</div>
:::

::: columns 1:1
### Incremental Lists & Synced Fragments

::: incremental fade-left
- Zero external JS animation libraries
- Works 100% offline & respects `prefers-reduced-motion`
- Flattens cleanly under `@media print`
:::

::: fragment 1 zoom-in
Synced callout revealed on click step **1**.
:::
|||
### Stepped Code Focus & SVG Walkthrough

```python {1-2 | 4-5 | all} linenos
def animate_slide(step):
    step.reveal_fragments()

    # Step 2 highlights this block
    return step.run_waapi_timeline()
```

::: svg-steps circle | rect | all
![Interactive SVG Steps](media/badge.svg)
:::
:::

```timeline
- target: "#anim-banner"
  on: enter
  effect: pulse
  duration: 700
  delay: 250
- target: "#anim-banner"
  on: "click:1"
  effect: shake
  duration: 400
```

::: notes
Click Space / Right Arrow to step through the incremental list, synced fragment, stepped code focus, and SVG highlight steps.
:::
