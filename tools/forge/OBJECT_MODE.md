# OREZ Forge — Object Mode

Object Mode turns a reference sheet (or a folder of photos) into a game-ready asset at its real size, with true
colours, separate moving parts and a rig. TRELLIS.2 makes the 3-D model from the main view; Object Mode then
measures the other views and fixes the model to them.

## How to start one

- Menu → **🧩 Object Mode: make from a reference sheet…** and type a name, or
- drop `name.sheet.jpg` (or `.png`) into the **inbox** folder, or
- drop a folder `name/` of photos called `front`, `side`, `back`, `top` and `34` (three-quarter) into the inbox.

## The sheet

Five views on a plain light background, nothing overlapping, no text:

| top row | 3/4 front · front · back |
|---|---|
| bottom row | side (front of the object facing **left**) · top-down (front facing **left**) |

People: the same layout in a relaxed A-pose (arms angled down, away from the body).

## Names decide size and kind

| name contains | kind | size |
|---|---|---|
| man, woman, vendor, officer, … | character | 1.75 m tall |
| taxi, sedan, car | car | 4.86 m long |
| police, suv | car | 5.05 m |
| van, ambulance | car | 6.0 m |
| box_truck, delivery | car | 6.5 m |
| fire_truck, pumper | car | 10 m |
| bus | car | 12 m |
| hotdog, cart, kiosk | prop | 2.35 m tall |
| hydrant · mailbox · meter · bench · bin · news_box | prop | 0.85 · 1.25 · 1.35 · 0.86 · 1.0 · 1.1 m |

A `name.sheet.json` next to the sheet can set `{"category": "car", "length": 4.5}` or `{"height": 2.0}`.

## What comes out (`assets/<job>/game/`)

- **Cars:** body with doors, bonnet and boot as separate hinged parts (long vehicles: cab doors only; buses: none),
  wheels, steering wheel, a simple cabin, light groups (head, brake, indicators) as materials, `name.json` with hinges,
  wheel positions and size. Previews closed and open.
- **Props:** one mesh, one material, front facing −Z.
- **Characters:** rigged with MakeHuman bone names (the game's skeleton), weights solved on a watertight proxy,
  walk / run / idle / look / wave clips baked on (`name_npc.glb`).

A model that does not match its own views (best three views below 0.75 for vehicles, 0.55 for everything else)
is never installed. Since 3.1 the app makes it again by itself with a new seed, up to 3 tries, and keeps the best;
if the best try is within 0.07 of the target it is finished, otherwise the job fails with the scores so you know
the sheet itself needs fixing. Each try is kept as `model_tryN.glb`; `gate.json` holds the last score.

## GPU + RAM together (3.1)

Every GPU job runs with CUDA unified memory (`GGML_CUDA_ENABLE_UNIFIED_MEMORY=1`): the graphics card does the
work and whatever does not fit in its memory lives in system RAM, so a big job slows down instead of being
cancelled or dropped to a lower resolution. Measured on the RTX 3050: a 1024 job took 495 s, the same as GPU-only.
Menu ☰ → *Use GPU + system RAM together* turns it off. The slow CPU path is only the last resort.

## Adjust without Blender (3.2)

Right-click a finished Object Mode model → **🛠 Adjust size, direction and colour…**

- Length / width / height in metres (keep proportions, or stretch one axis), turn / tilt / lean in degrees.
- Colour: brightness, contrast, saturation, hue shift or a new colour, for the whole model, one part (paint,
  glass, trim…) or one colour range (e.g. only the oranges). Shine: roughness 0 = mirror, 0.6+ = matte.
- Or type it: *6.5 m long, facing back, less orange, matte, paint taxi yellow*.
- The mesh is never re-made: size and direction are one transform around it; colour edits touch only the chosen
  pixels. Every adjustment starts from `game_original/`, so adjusting ten times is as clean as once.
  Car wheels, doors (hinges) and lights in the json move with the body.
- Tick *Install into Lumen City* to put it in the game in the same step. **Back to original** undoes everything.

Without the window: drop `name.adjust.json` into the inbox, e.g.
`{"text": "facing back, matte", "length": 4.6, "install": true}` (`"job"` picks a job by name or folder),
or run `objectmode/adjust.py <job> --length 4.6 --yaw 180`.

A sheet's `name.sheet.json` can ask for all of it before the model is made:
`{"category": "car", "length": 6.5, "width": 2.4, "describe": "paint white, matte", "install": "food_truck"}` —
length/height set the true size while fitting, the rest is applied after, then it goes straight into the game.
Menu ☰ → *Install every finished Object Mode model into Lumen City* does the install for every job.

## Into Lumen City

Right-click a finished object → **🎮 Install into Lumen City** (old files are backed up to `work/forge_backup`).
Cars go to `game_data/vehicles`, props to `game_data/props`, people join the pedestrians (`npcs/npcs.json`).
`autoinstall.py name …` does the same automatically as jobs finish.

## Parts sheets (3.3)

A second sheet with the vehicle's separate parts lets Forge *make* them instead of guessing them out of the shell.
Layout: plain light background, 3 columns × 2 rows, one part per cell, no text —

| wheel (3/4) | steering wheel with column (3/4) | driver seat (3/4) |
|---|---|---|
| dashboard (3/4 from the driver's side) | inside of the driver door | extra (kitchen unit, toolbox…) |

Drop it into the inbox as `name.parts.png` (it waits until the vehicle `name` is finished) or right-click a
finished vehicle → **🧩 Add a parts sheet**. Wheel, steering wheel, seat and dashboard are each made as their own
3-D model (4 jobs, ~10 min each with GPU + RAM), then `assemble_job.py` fits them: the wheel template is turned to
its axle, sized to the measured radius with the hub outward; the steering wheel faces the driver at 0.42 m; the
dashboard spans the cabin front and two seats stand behind it on the cabin floor. Any adjustment is re-applied
afterwards, and a vehicle that is already in Lumen City is reinstalled. The shell-only version is kept in
`game_before_parts/`.

## Inside-out builds with stage previews (4.0)

Vehicles are rebuilt in the order a real pipeline uses, and every stage is shown under the 3-D viewer
(**BUILD STAGES**) to turn and check:

1. **Skeleton** – axles and wheels, floor, the cabin frame (front, back, roof, belt line) and the door outlines,
   measured from the model and the sheet (blue wheels, yellow cabin, red doors).
2. **Cabin** – a clean cabin tub on the skeleton: floor, front wall, back wall, roof lining.
3. **Shell** – the generated body with its own inside clutter removed (a face stays only if it can be seen from
   outside), so doors open onto the cabin.
4. **Moving parts** – doors cut along the skeleton's outlines, given thickness and an inner side, shown open.
5. **Interior + parts** – the parts sheet's dashboard, seats and steering wheel inside the cabin, the generated wheels
   on the axles.

After stage 4 the build waits: **✓ Approve** carries on (parts, adjustments, install), **🛠 Fix** opens Adjust,
**↻ Redo** builds the stages again. Every finished vehicle goes through this automatically; right-click → 🏗 or an
inbox `name.build.json` (`{"review": false, "install": true}` to skip the wait) rebuilds an older one.
Files: `stages/NN_name.glb`; the clean shell is kept in `game_before_insideout/`.

## Sheets for vehicles: solid windows

A see-through window in the 3/4 view reaches the generator as a hole and comes back as an open top (a sedan made
as a convertible). Forge 4.1 fills the holes of the vehicle cut-out before generating (`views/34_solid.png`), and
reference sheets should ask for **dark tinted, opaque windows**. Re-tries change the input: tight crop of the solid
cut-out, then the plain picture.

## Clean shell (vehicles, default since 8 Dec 2026)
The outside of a Forge car is the generator's own surface, untouched (no material split, no recolouring, no
reduction up close). `insideout_job.py` places `model.glb` onto the measured build (`install_raw.place`) and
`forge_cleanshell.py` only: removes the generated wheels (the game's wheels steer and turn), clears what can't be
seen from outside inside the cabin (ray test; windscreen and windows stay), cuts the doors along straight panel lines
from the visible side skin, adds the cabin tub, and writes a 20k-face far copy (`<name>_lod.glb`, shown past 30 m).
`FORGE_SHELL=processed` brings back the old processed skin. The colour check is skipped (the colours are the
generator's). `install_raw.py <job> <name>` installs the untouched model for side-by-side tests (`--park=a,b`).

## Joints, bonnet and boot (vehicles, by rule)
Forge adds the opening parts and their hinges itself; no reference sheet has to show them.
- Doors: a fine grid laid on the car's side inside each door outline, picture baked from the skin (colour,
  roughness, metallic), 4 cm edge, door card + armrest. Two hinge knuckles on the front edge (fixed half in the
  `Hinges` object on the body), straps on the door.
- Bonnet: found along the centre line (steep nose -> level top -> cowl dip / windscreen climb); the body is cut along
  straight shut lines (two sides fitted to the top's width, front, back); two gooseneck hinges at the windscreen
  edge; opens upward (axis x, -52°). The engine bay is cleared and fitted (floor, engine, cover, battery, radiator,
  strut towers) in the `Bay` object.
- Boot lid: from the tail forward until the climb into the rear window; same cut and goosenecks; opens upward
  (+62°); carpeted boot floor and front wall. Hatchbacks/vans/trucks without a level tail top get no lid (logged).
