# time-shift-film

[![test](https://github.com/VinVirtual/time-shift-film/actions/workflows/test.yml/badge.svg)](https://github.com/VinVirtual/time-shift-film/actions/workflows/test.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

![A camera glides low over a canal in 1900. Brick houses crumble and today's flats rise in their place. The camera passes under a stone bridge, climbs, and the street turns into timber houses with planted terraces](examples/canal/canal.webp)

**One continuous shot in which the same place changes era while the camera keeps moving.** You write a small JSON plan. Blender renders it.

[Full video](examples/canal/canal.mp4)

The world itself changes. Old houses are eaten away brick by brick, new storeys rise out of the ground, paving creeps along the quay, and the light moves from a misty morning to a clear day to a warm evening. It is not a cross-fade of two videos.

It is packaged as a [Claude Code](https://claude.com/claude-code) skill (`SKILL.md` tells the assistant how to use it), and it works by hand from the command line.

![The middle of the change](examples/canal/still.jpg)

## What it does

- **Three ways to change**: a front that sweeps through at a set speed, a circle growing from a point, or one building after another in a seeded order.
- **Four ways to come and go**: rise or sink, dissolve along a ragged edge, fold like a concertina, grow. Buildings leave from the top and arrive from the ground up.
- **A camera that never jumps.** It follows a curve with no corners, at a speed you set and that eases.
- **A camera that never hits anything.** The whole flight is checked against every house, boat and drone before anything renders. If it is too close you get the frame, the object and the point to move.
- **Light, sky, haze, wet ground, rain, snow and petals** that move from one era to the next without a pop.
- **A town in code.** Seeded houses in three original designs, a stone bridge, a clock tower, trees, lamps, people, boats, cars, carts and drones. No downloads.
- **Loops**, where the last frame leads into the first.
- **Mistakes show early.** A checker that names every problem at once, then a sketch of the whole shot without Blender, then a sheet of small renders.
- **Renders that can stop.** Frames come in batches. Finished ones are skipped the next time.

## Install

```bash
git clone https://github.com/VinVirtual/time-shift-film ~/.claude/skills/time-shift-film
cd ~/.claude/skills/time-shift-film
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./check_env.sh
```

No `venv` on your system? `uv venv .venv && uv pip install --python .venv -r requirements.txt` does the same.

| Needed | Why |
|---|---|
| Python 3.10 or newer | The command line |
| [Blender](https://www.blender.org/download/) 5 | Renders. `check` and `sketch` work without it |
| `pillow`, `imageio-ffmpeg` | Contact sheets and the MP4 (no system ffmpeg needed) |

## Quick start

```bash
T=~/.claude/skills/time-shift-film/time-shift-film
$T new my-film                      # copies the canal plan
$T check my-film                    # plan, timing, camera clearance
$T sketch my-film                   # the whole shot as drawings, no Blender
$T preview my-film                  # small renders on one sheet
$T render my-film                   # all frames, ten at a time. Run again to go on after a stop
$T video my-film --out film.mp4
```

![Twelve sketches of the canal shot](examples/canal/sketch.png)

*What `sketch` draws. These twelve took 13 seconds.*

## A plan

```json
{
  "seconds": 9,
  "place": { "type": "canal", "length": 112, "bridge": 36, "landmark": 36 },
  "eras": [
    { "name": "1900",  "style": "brick",  "look": "misty-morning" },
    { "name": "today", "style": "modern", "look": "clear-noon" },
    { "name": "2100",  "style": "garden", "look": "golden-evening" }
  ],
  "changes": [
    { "start": 1.2, "seconds": 2.9, "shape": "front",  "from": [0, -4] },
    { "start": 5.0, "seconds": 3.1, "shape": "radius", "from": [0, 40] }
  ],
  "camera": { "points": [[1.4, -5, -0.3], [1.0, 10, -0.2], [0.2, 35, -0.3], [-0.6, 47, 1.6], [-1.4, 57, 7.5]] }
}
```

Every field, with its default, is in [references/plan.md](references/plan.md). You can also place objects by hand, bring your own mesh from a `.blend` file, and send a boat along its own path.

## How it works

1. **Plan** (`timeshift/plan.py`): fills in defaults, checks every value, lists all problems.
2. **World** (`place.py`, `houses.py`, `props.py`, `vehicles.py`): every building, tree and boat as plain points and faces, from the seed. Each object knows its eras.
3. **Change** (`change.py`): each object gets its own time window inside the change, set by where it stands. Before the window it is fully old, after it fully new.
4. **Shot** (`shot.py`): the state of everything as a function of time, with no memory. That is why frames can be rendered in any order and again after a stop.
5. **Clearance** (`clearance.py`): flies the path in half-frame steps and measures to the box round each part.
6. **Stage** (`stage/`): the only part that needs Blender. It builds the scene, sets each frame from the shot and renders with Cycles on the CPU.

## Render time

Measured while making the examples, on a 16-core desktop where Blender was held to three threads and slowed down when the machine got warm:

| | Size | Samples | Frames | Seconds a frame | Total |
|---|---|---|---|---|---|
| `examples/canal` | 768x432 | 16 | 216 | 39 | 2 h 21 min |
| `examples/square` | 400x400 | 12 | 128 | 11 | 24 min |
| The still above | 1536x864 | 32 | 1 | 239 | 4 min |

Building the scene adds 5 to 15 seconds to each batch.

Rendering is always Cycles on the CPU, with few samples, a denoiser and three threads. There is no GPU switch. Set `render.threads` higher if your machine stays cool. `TIME_SHIFT_WRAP="nice -n 10"` puts any command in front of the heavy work.

## Second example: a loop

![A camera circles a clock tower while a snowy square of 1900 becomes a green one and goes back](examples/square/square.webp)

[`examples/square`](examples/square/plan.json): the camera circles a clock tower. A circle grows from the tower, the old houses fold away, and then the houses come back one by one. [Video](examples/square/square.mp4)

## Limits

- The places are invented. There are three building designs and three layouts, and they cannot copy a real street. Add your own mesh for a real landmark.
- People stand still and have no faces. Trees do not move in the wind.
- Motion blur covers the camera and the vehicles, not rising buildings.
- The camera check uses boxes. It can object to a gap that is really open, such as under a tree.
- Haze is worked out from distance. There are no light shafts and no shadows in the air.
- No sound.
- Tested on Linux with Blender 5.3 only. Windows cannot run the launcher script as it is.

## Tests

```bash
./time-shift-film test
```

177 tests with pytest, about 35 seconds. They cover the easing, the curve and its speed, that every object is fully old before and fully new after, that the same seed gives the same town, that a loop closes, the clearance maths, the plan checker, resuming after a stop and the command line. They use a stand-in for Blender. The real scene script is not covered by them: it was checked by rendering the examples.

## Licence

MIT, see [LICENSE](LICENSE). Nothing from anyone else is included, see [ASSETS.md](ASSETS.md).
