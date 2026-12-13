# 4-Layer Markdown-Native Animations

::: animate zoom-in delay=100ms duration=550ms
<div id="showcase-anim-hero" class="ia-badge">Layer 2: Automatic Entrance Animation + Layer 4: WAAPI Timeline</div>
:::

::: columns 1:1
### Layer 1: Incremental Lists & Synced Fragments

::: incremental fade-left
- Appears on click #1 (`fade-left`)
- Appears on click #2 (`fade-left`)
- Appears on click #3 (`fade-left`)
:::

::: fragment 1 zoom-in
**Synced Fragment (Step 1)**: Reveals simultaneously with click step 1!
:::

::: fragment 1 highlight
**Synced Highlight (Step 1)**: Highlighted in sync on click step 1!
:::
|||
### Layer 3: Stepped Code Focus & SVG Walkthrough

```python {1-2 | 4-5 | 7 | all} linenos
def present_slide(deck, slide_id):
    step = deck.goto(slide_id)

    # Click advances line focus cleanly
    step.run_animations()

    return step.status("ready")
```

::: svg-steps circle | rect | all
![SVG Step Highlighting](media/badge.svg)
:::
:::

```timeline
- target: "#showcase-anim-hero"
  on: enter
  effect: pulse
  duration: 650
  delay: 300
- target: "#showcase-anim-hero"
  on: "click:1"
  effect: shake
  duration: 420
```

::: notes
Demonstrate pressing Space / Right Arrow repeatedly on this slide: first the synced Step 1 fragments + WAAPI shake fire, then incremental list items, then the Pygments code highlight steps through lines 1-2 -> 4-5 -> 7 -> all, then SVG elements highlight one by one!
:::
