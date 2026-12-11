# One Image: The Fridge at 3 A.M. — "Caught at the Disco"

[![make.fun · u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/rsronihasan5/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d-entry/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/rsronihasan5/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d-entry/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

Entry for the make.fun bounty
[One Image: The Fridge at 3 A.M.](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d).

## The image

One frame, no words: inside a fridge at 3 a.m. (the little clock reads 3:00),
the food's secret disco party has just been caught by whoever opened the door.

- A big cheese wedge, sunglasses pushed up on its forehead, is frozen
  mid-dance on a checkered dance floor, staring guiltily at the viewer,
  sweat drops flying.
- A milk carton DJs from the middle shelf — pink headphones, one hand
  scratching the record — with the same caught expression.
- A carrot and a pickle in party hats (the pickle still holding its drink)
  freeze beside the cheese, wobble-mouthed.
- One egg hasn't noticed: still breakdancing, grinning, legs in the air.
- The fridge bulb is a disco ball throwing colored beams; string lights,
  confetti and music notes fill the shelves; two jars sleep through it all.

The joke is the freeze: everyone caught, one oblivious. It reads at
thumbnail size from the cheese's face alone.

## How to run

```sh
python3 main.py
```

Writes `/output/entry.png` (1024×1024 PNG, well under 1 MiB), creating the
output directory if needed and cleaning only its contents. Exit code 0.
For local testing, `ENTRY_OUTPUT=/some/path/entry.png python3 main.py`
overrides the output path.

## Implementation

Pure Python standard library only — no PIL, no network, no fonts, no
external files. `main.py` contains a small supersampling rasterizer
(drawn at 2048×2048, box-downsampled to 1024×1024 for anti-aliasing),
span-based shape fills (rects, ellipses, polygons, thick lines, arcs),
alpha blending via byte-translation tables, and a hand-written PNG encoder
(zlib + CRC chunks). Output is deterministic: byte-identical on every run.

Three concepts were rendered and judged against the bounty criteria before
choosing this one; see `CANDIDATES.md`.

## License

MIT — see `LICENSE`.
