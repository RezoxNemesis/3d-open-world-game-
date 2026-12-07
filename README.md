# Lumen City — New York (remake)

A from-scratch remake of Lumen City as an open-world game set in Midtown Manhattan, built from real map data and Blender assets,
running in Godot 4.7 (Forward+, Jolt physics) on the owner's PC (RTX 3050).

## Controls

| Key | Action |
| --- | --- |
| W A S D | move (relative to the camera) |
| Shift / Ctrl | sprint / walk |
| Space | jump (handbrake in a car, hop off a web line) |
| F | get in / out of the nearest car, go down to the lab / back up |
| E (hold) | web swing |
| 1 | draw / holster the pistol |
| Right mouse | aim over the shoulder |
| Left mouse | fire (raises the gun from the hip) |
| R | reload |
| M | full map |
| K | weather: clear, overcast, rain, storm |
| T (hold) | time of day forward |
| H | horn |
| Esc | free the mouse |

## How the world is made

1. `tools/city/process.py` — OpenStreetMap buildings and streets (Overpass) plus Terrarium elevation tiles become 104 tiles of
   500 m: ground layers (asphalt, sidewalks, lots, parks, paths, riverbed), curbs and sea walls, lane paint, building walls with
   UVs in metres, roofs, cornices, props (lamps, trees, hydrants, traffic lights, water towers, HVAC, awnings, litter baskets,
   benches, Times Square screens), the traffic network and the map picture.
2. `tools/city/blender_build.py` — the tiles assembled in Blender and exported as GLB.
3. `tools/props/props.py`, `tools/vehicles/modern_car.py`, `tools/vehicles/car_forge.py`, `tools/weapons/pistol.py`,
   `tools/interiors/lab.py` — the street furniture, the fleet (cab, SUV, van, classic), the pistol and Vikas's lab, all in Blender.
4. `tools/chars/` — the hero's motion capture retargeted onto his film body (`bake_anims.py`), twelve MakeHuman New Yorkers
   (`npc_gen.py`), their far versions (`npc_lod.py`) and 1K textures (`npc_shrink.py`).
5. `tools/audio/sfx_prep.py` — CC0 field recordings from Freesound cut into game sounds (credits in `game_data/sfx/credits.json`).

The game loads everything at run time from `game_data/` (next to the executable as `data`).

## Testing

`LumenCity.x86_64 -- --test --shots=<dir> [--only=a,b] [--off=peds,traffic,props,billboards]` renders a set of pictures on the
graphics card and writes frame statistics to `<dir>/stats.txt`.

## Lessons (things that cost time once)

- **Textures and video memory**: MakeHuman people ship 2K–4K textures. Twelve people loaded twice (near and far versions)
  overflowed the RTX 3050's memory and the whole game fell to 4 fps while the profiler showed nothing in scripts.
  Keep character textures at 1K in the files (`npc_shrink.py`) and share materials between detail levels.
- **Runtime GLTF templates** (`GLTFDocument.generate_scene` kept only to `duplicate()`) are not in the tree: free them
  yourself, or the engine crashes on exit ("corrupted size vs. prev_size").
- **JPEGs with ICC profiles** inside GLBs do not load in Godot (the hero rendered white): run `tools/glb_strip_icc.py`.
- **Parked VehicleBody3D cars fall asleep**; engine force alone never wakes them (set `sleeping = false` while driven).
- **IK targets** must come from the body's facing, not from the already-bent skeleton, or each frame's correction feeds the
  next and the character twists away.
- **Big shapely unions** (roads, buildings): use prepared geometry for point tests; a plain `buffer()` or `distance()` per
  point turned a 2-minute processing run into 15+ minutes.
- **Disabling a node's process mode** removes its physics bodies too: never disable the city in a test.
- The exported release templates have no texture block-compression at run time (`Image.compress` fails).
