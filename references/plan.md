# The plan file

One JSON file describes the shot. Everything has a default except `eras`, `changes` and `camera.points`. Keys that start with `_` are ignored, so you can keep notes in the file.

Units are metres, seconds and degrees. `+y` is forward, `+x` is right, `+z` is up. The quay and street level is `z = 0`. Canal water is at `z = -1.6`.

## Top level

| Key | Default | Meaning |
|---|---|---|
| `title` | `""` | For you. Not drawn |
| `seed` | 1 | The same seed gives the same town, every time |
| `fps`, `seconds` | 24, 8 | At most 3600 frames |
| `size` | `[960, 540]` | Even numbers |
| `loop` | `false` | `true`: the last frame leads into the first. See below |

## place

| `type` | What you get | Camera room |
|---|---|---|
| `canal` | Water along +y between two quays, a stone bridge, a clock tower at the far end | `x` within the water, `y` from about -10 to `length` |
| `street` | A road along +y, a clock tower at the far end | `x` within the road. Traffic drives there too: see `traffic` |
| `square` | Four rows of houses round a square, a clock tower in the middle | Round the tower |

`width` (water or road), `side` (quay or pavement depth), `length` (for a square: its side), `lots` `[narrowest, widest]`, `bridge` (its y, or `null`), `landmark` (tower height, or `null`). The bridge and the tower stay through every era. That gives the eye something to hold on to.

## eras

A list of 2 to 6. Each one:

| Key | Meaning |
|---|---|
| `name` | Must be unique. Movers use it |
| `style` | `brick`, `modern` or `garden`: buildings, street furniture, traffic, colours |
| `look` | A preset name, or an object: `{ "preset": "rainy", "haze": 0.6 }` |
| `ground` | `cobble`, `asphalt`, `garden` or `paving` |
| `keep` | 0 to 1: the share of its buildings that survive into the next era |
| `props` | Counts to change, for example `{ "tree": 20, "car": 0 }` |
| `skyline` | Counts for the second row: `block`, `smokestack`, `turbine` |
| `traffic` | Counts for `barge`, `rowboat`, `tourboat`, `ferry`, `cart`, `car`, `van`, `drone` |
| `materials` | `{ "brick": { "color": [0.3, 0.1, 0.05], "roughness": 0.8 } }`, linear RGB |
| `objects` | Things you place by hand. See below |

`props` can hold `gas_lamp`, `street_lamp`, `garden_lamp`, `tree`, `person`, `cargo`, `handcart`, `bench`, `car`, `van`, `cafe`, `bed`, `shrub`, `reeds`, `rowboat`, `tourboat`, `ferry`, `barge`. A thing that finds no free spot is left out.

### look

Presets: `misty-morning`, `clear-noon`, `overcast`, `rainy`, `snowfall`, `golden-evening`.

| Field | Range | Meaning |
|---|---|---|
| `sun_elevation`, `sun_azimuth` | 2 to 90, -360 to 720 | Azimuth 0 is straight ahead (+y), 90 is right |
| `sun_strength`, `sun_size` | 0 to 20, 0.2 to 20 | A larger sun gives softer shadows |
| `sky_strength`, `cloud`, `haze` | 0 to 5, 0 to 1, 0 to 1 | Haze is the share of light lost over 100 m |
| `wet`, `rain`, `snow`, `petals` | 0 to 1 | Wet ground shines and reflects |
| `lamps`, `windows` | 0 to 1 | How bright they glow |
| `exposure` | -4 to 4 | In stops |
| `sun_color`, `sky_zenith`, `sky_horizon`, `cloud_color`, `haze_color`, `water_color` | linear RGB | |

Between two eras every field moves along one smooth curve over the length of the change. The sun takes the shorter way round.

### objects

```json
{ "kind": "tree", "at": [9, 20], "turn": 0, "scale": 1.2, "for_eras": 2 }
{ "kind": "fountain", "at": [0, 12] }
{ "kind": "blend", "file": "statue.blend", "object": "Statue", "at": [9, 30], "size": [1.2, 1.2, 3] }
```

`for_eras` keeps the object for this many eras. `blend` takes one mesh object from a file in the plan's own folder. `size` is its width, depth and height, used by the camera check. Apply modifiers and scale in the file first.

## changes

One between each two eras. In a loop, one more from the last back to the first.

| Key | Default | Meaning |
|---|---|---|
| `start` | needed | When it begins |
| `seconds` or `speed` | 2.5 s | Length of the whole change, or metres a second. The other one follows |
| `shape` | `front` | `front`: a line that moves along `direction` from `from`. `radius`: a circle growing from `from`. `sequence`: one building after another in a seeded order |
| `object_seconds` | 1.0 | How long one object takes |
| `jitter` | 0.12 | Seconds of random early or late, so a row does not move as one |
| `enter`, `leave` | `rise`, `dissolve` | `rise`/`sink`, `dissolve`, `fold`, `grow` |
| `effects` | | Per kind: `{ "tree": { "enter": "grow" } }`. Kinds: `building`, `lamp`, `tree`, `plant`, `prop`, `person`, `vehicle`, `boat`, `own` |
| `seed` | from the plan | For the order and the jitter |

`rise` and `sink` move a storey through the ground. `dissolve` eats it away brick by brick along a noisy edge. `fold` presses the storeys together like a concertina. `grow` scales from the foot. Buildings leave from the top and arrive from the ground up.

Changes must not overlap, and the last one must end before the shot does. The checker works out the times and says which one is wrong.

## camera

| Key | Default | Meaning |
|---|---|---|
| `points` | needed | `[x, y, z]` spots the camera goes through |
| `look` | `"ahead"` | `"ahead"`, one spot, or one spot for each point |
| `lens` | 28 | Millimetres on a 36 mm wide sensor |
| `pace` | ease in and out | `[[time 0..1, speed], ...]`. Only the ratio of the speeds counts |
| `clearance` | 0.5 | Nearest it may come to anything, in metres |
| `min_height` | 0.4 | Above the ground or the water |

The path is a curve with no corners. The camera moves along it by length, so uneven points do not change its speed.

## movers

`traffic` fills the lanes by itself. For one special thing:

```json
{ "kind": "barge", "era": "1900", "path": [[-3, 27, -1.6], [-3, -34, -1.6]], "speed": 1.4, "offset": 6 }
```

`offset` is how far along it is at time 0. `closed: true` makes the path a ring. An open path that runs out makes the mover vanish, so end it out of sight.

## render

`samples` (24), `threads` (3), `bounces` (4), `motion_blur` (0.35 of a frame, 0 is off), `denoise` (true).

## Loops

With `"loop": true` the camera path is closed (do not repeat the first point), the water, clouds, rain and boats return to where they began, and frame `seconds x fps` would equal frame 0. A first-era car that comes back in the last change arrives exactly where it stood at the start.
