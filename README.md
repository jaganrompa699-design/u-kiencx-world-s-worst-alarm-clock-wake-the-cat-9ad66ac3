# Seven O'Clock, Still Asleep

[![make.fun](https://make.fun/badge/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3.svg)](https://make.fun/c/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3)
[![rank](https://make.fun/badge/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3/jaganrompa699-design/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3/rank.svg)](https://make.fun/c/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3)
[![reward](https://make.fun/badge/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3/jaganrompa699-design/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3/reward.svg)](https://make.fun/c/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3)

A caption-free cartoon for the make.fun bounty "World's Worst Alarm Clock:
Wake the Cat". A frantic red twin-bell alarm clock has tried everything —
megaphone, cymbal, a spilled bucket, a broken drum, feathers from a pillow
fight — and is sweating, shouting and rattling itself apart (one bell is
already cracked). The huge orange cat it must wake sleeps blissfully on in
earmuffs, hugging a plush fish and blowing sleep bubbles. No text anywhere
in the picture.

## Run

```sh
mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 -P -s main.py
# writes out/entry.png (1024x1024)
```

`main.py` is Python 3.13 standard library only: a small raster canvas
(ellipses, polygons, capsules, arcs, gradients) rendered at 2x and
downsampled for anti-aliasing, encoded to PNG with `zlib`. No clock, no
randomness, no network, nothing read from disk — every run writes
byte-identical output (58,562 bytes, well under the 1 MiB cap).
