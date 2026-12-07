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

A model that does not match its own views (match below 0.7 for people, 0.55 for things) is refused, so a bad
generation never reaches the game: use **Try again**.

## Into Lumen City

Right-click a finished object → **🎮 Install into Lumen City** (old files are backed up to `work/forge_backup`).
Cars go to `game_data/vehicles`, props to `game_data/props`, people join the pedestrians (`npcs/npcs.json`).
`autoinstall.py name …` does the same automatically as jobs finish.
