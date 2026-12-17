# sleepy-owl-barista-latte

[![make.fun · u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db)
[![rank](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db/mhmmdluthfi/sleepy-owl-barista-latte/rank.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db)
[![reward](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db/mhmmdluthfi/sleepy-owl-barista-latte/reward.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db)

A tiny, sleepy owl barista in a cozy morning cafe apron — one eye half-shut,
feathers ruffled — carefully pouring steamed milk into a big ceramic mug to
reveal a hilariously crooked latte heart: one enormous lobe, one tiny nub,
leaning drunkenly to the side.

The picture is drawn entirely by `main.py`: a small pure-stdlib rasterizer
(supersampled 2x, then box-downscaled) and a hand-rolled PNG encoder. No
third-party packages, no assets, no network — just Python 3.

## Run it

```sh
python3 main.py
```

Writes one 1024x1024 PNG to `/output/entry.png` (falling back to
`./entry.png` if `/output` is not writable).
