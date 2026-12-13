# Autonomous Video Player, Columns & Offline Math

::: columns 3:2
### Embedded Autonomous Video Player (` ```video `)

```video
src: media/sample.mp4
poster: media/poster.png
caption: Custom Embedded Player (Autoplay + Loop + Muted + 1.25x)
layout: center
fit: contain
width: 100%
aspect: 16/9
autoplay: true
loop: true
muted: true
playback_rate: 1.25
```
|||
### Inline Video Attrs & Offline KaTeX Math

![Inline Compact Clip](media/sample.mp4){width=95% loop muted}

Euler's identity $e^{i\pi} + 1 = 0$ and Gaussian integral:

$$\int_{-\infty}^{\infty} e^{-x^2}\,dx = \sqrt{\pi}$$
:::

::: notes
Note that video files remain external in assets/media/ even in --single-file mode, while KaTeX fonts and the poster image are base64-inlined for full air-gapped portability.
:::
