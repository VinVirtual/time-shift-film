---
name: time-shift-film
description: Make one continuous 3D shot in which the same place changes era while the camera keeps moving, for example a canal street in 1900 turning into today and then into a green future. The world itself changes in 3D (old buildings crumble along a noisy edge, sink or fold while new ones rise), it is not a cross-fade of two videos. Written as a small JSON plan, checked early, drawn as a quick sketch without Blender, then rendered by Blender in the background on the CPU in batches that can stop and go on, and joined into an MP4. Includes seeded buildings, trees, people, boats, cars and drones, light and sky that blend between eras, and clean loops. Use whenever the user wants a time-travel shot, a then-and-now or past-to-future video, a street or town morphing through the years, a "same place 100 years later" clip, a city transformation or era transition in Blender, or a looping 3D background that changes.
---

# time-shift-film

Pipeline: **plan.json** -> plan and camera check -> sketch (no Blender, seconds) -> small preview (Blender) -> frames in batches -> MP4.

`$T` below is `<this folder>/time-shift-film`. `$T <command> --help` lists the options. Every field of the plan is in `references/plan.md`: read it before you write a plan.

## Workflow

1. **Check the machine.** Run `<this folder>/check_env.sh`. Fix what it lists. Blender is needed from step 6 on.
2. **Ask only what matters**, if the user has not said: which place, which eras, how long, wide or tall. Good defaults: a canal, three eras, 9 seconds, 768x432.
3. **Start from an example.** `$T new my-film` copies the canal plan. `$T new my-film --like square` copies the loop.
4. **Edit `plan.json`, then `$T check my-film`.** It lists every problem at once, with the field and a hint. It also flies the camera path and names anything the camera would touch, with the frame and the path point to move.
5. **`$T sketch my-film` and Read the picture.** It takes seconds. Settle these here, not in renders:
   - Is the camera move calm, and does it end on the best view?
   - Is each era on screen long enough to read, about a second or more without a change?
   - Is something big close to the camera while it changes?
   - Does a boat, tree or lamp block the view?
6. **`$T preview my-film` and Read the picture.** Small real renders. Judge light, haze and colour. Change `look` in each era, not the materials, first.
7. **`$T still my-film --at 7.2`** for one moment at full quality. Read it. Fix what looks poor.
8. **`$T render my-film`.** Tell the user the estimate first: time one still, times the number of frames. If it stops, run the same command again: finished frames are skipped.
9. **`$T video my-film --out film.mp4`.** For a loop, `--repeat 3`. For a README, `--webp film.webp`.
10. Look at a few frames from the finished file before you say it is done.

## Commands

| Command | Blender | What it does |
|---|---|---|
| `new <folder> [--like square]` | no | Copy an example plan |
| `check <plan>` | no | Plan, timing and camera clearance |
| `sketch <plan> [--at 2 3.5 5]` | no | Contact sheet of flat drawings |
| `preview <plan> [--count 12] [--width 320]` | yes | Contact sheet of small renders |
| `still <plan> --at 7.2 [--scale 2]` | yes | One good frame |
| `render <plan> [--batch 10] [--batches 1]` | yes | Every missing frame |
| `video <plan> [--out f.mp4] [--webp f.webp]` | no | Join the frames |

Work files go to `work/<plan name>/` beside the plan.

## What makes the shot work

- **Keep something that never changes.** The bridge and the clock tower stay. Without them it looks like a different place.
- **Hold, change, hold.** A change of 2.5 to 3.5 seconds reads well. Under 1.5 it looks like a cut.
- **`front` from behind the camera** runs ahead of the viewer down the street. **`radius`** from a spot in view opens like a ring. **`sequence`** is playful and suits a high camera.
- **Give each era its own light**: low sun and mist, then high sun and clear air, then a warm evening. The blend sells the passing of time.
- **`keep`** of 0.1 to 0.3 lets a few old houses survive between new ones. Real towns look like that.
- Camera speed of 4 to 8 m/s feels calm at street level.

## Heavy work

Rendering is Cycles on the CPU, always. There is no GPU or EEVEE switch.

- `render.threads` (default 3) keeps the machine usable. Fewer threads, less heat.
- `--batch 10` closes Blender after every ten frames. Other queued jobs can run in between.
- `--batches 1` renders one batch and stops.
- `TIME_SHIFT_WRAP` goes in front of every heavy command: `TIME_SHIFT_WRAP="nice -n 10"`, or a queue script of your own.
- `TIME_SHIFT_BLENDER` is the path to Blender if it is not on `PATH`.

## Troubleshooting

| You see | Do this |
|---|---|
| `the camera is 0.28 m from move-barge-e0-0` | Move the camera point it names, or change that traffic count, or give the boat its own path in `movers` |
| `changes[1]: ends at 9.4 s, but the shot is 9 s long` | Start earlier, or give fewer `seconds`, or a higher `speed` |
| `the plan has changed since the 40 frames ... were rendered` | `--fresh` to start again. `--keep` only if the change cannot be seen |
| Speckled or smeared shadows | Raise `render.samples` to 32 or 48 |
| Everything pale | Lower `haze` in that era's `look` |
| Too dark or too bright | `exposure` in that era's `look`, in steps of 0.3 |
| `the camera is inside move-cart-e0-0` on a street | The camera is in a traffic lane. Set that vehicle to 0 in the era's `traffic`, or move the camera to the middle line |
| A car or boat vanishes in view | Its open path ran out. Use a longer path or a lower `offset` |
| Blender stopped with an error | The last lines are printed. Finished frames are safe |

## Limits to tell the user

- Three building designs, three kinds of place. They are invented and cannot copy a real street. For a real landmark, add your own mesh with `"kind": "blend"`.
- People stand still and have no faces. Trees do not move in the wind.
- No sound.
- Motion blur covers the camera and the vehicles, not rising buildings.
