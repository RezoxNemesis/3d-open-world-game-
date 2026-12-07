## Lumen City — v0.5.0 "Film Body"

The owner asked for characters at the quality of his films (the bikers, Papa and Beti).

- **Vikas is the film hero.** On the desktop presets the hero is drawn as the main character of the bike film: the same sculpted face, body, sweater, jeans, boots, stubble and hair, converted for the game on the owner's PC (`tools/forge/film_character.py`: skin and clothes baked to textures, the beard and hair roots painted into the skin from the film's own strands, the hair rebuilt as 3,200 ribbons along them; 68k triangles, one 9 MB file).
- **He moves with everything the game already had.** The old avatar keeps doing the moving, unseen (mocap walk and run, every fight move, seats, weapon holds); the film body copies it bone by bone each frame (`src/filmbody.js`), keeps its feet on the ground and closes its hands around a weapon.
- **Wrist launchers stay on the wrists.** They were placed before the body moved each frame, so they trailed a running hero by 15-30 cm (in every version so far).
- **Tests:** `film_hero`, `film_face`, `film_run`.

**Not the film's picture, and why:** the films were ray-traced with light travelling under the skin and 150,000 real hair strands; the game lights the same model in real time. Phones keep the old avatar. The wardrobe (outfit colours) does not reach the film body yet. Mira, Arjun, the police and the crowd are still the old bodies.

---

## Lumen City — v0.4.3 "Trigger"

From the owner's recording of 0.4.2 (7 Dec 2026): "I aimed and no bullet came".

- **The gun that would not fire.** Weapon timers ran on a clock that restarts on every dodge roll (a tap of Shift), knock-down, glide, dive and parachute. After any of those the gun stayed silent for as long as the game had been running. They now run on a clock that never restarts. Test `gun_roll` (0 rounds after a roll before, 3 now).
- **Bullets you can see.** The tracer was a one-pixel line that lived 0.06 s. Now a bright streak flies from the muzzle to where the shot lands; the muzzle has a flash, sparks, smoke and (desktop) its own light; a case is thrown; walls throw stone dust and a spark, cars sparks, water a splash, open ground earth.
- **Hold the left button to fire.** With a gun out, the left button fires from the hip toward the sights (it used to need the right button held, or a click with a still mouse). The right button aims for a tight group.
- **Sights.** A four-tick crosshair that opens from the hip and under sustained fire, an X when a shot lands (yellow: head, red: down), a ring that fills while reloading.
- **Recoil and spread.** The view climbs and settles; the first shot goes where the sights are, holding the trigger opens the group.
- **Reload.** `R` (gun in hand, feet on the ground) or `Q`; takes 1.35 s (pistol) / 1.9 s (rifle), the gun drops to low-ready, magazine out, magazine in and bolt can be heard; an empty gun clicks.
- **Gun sound** in layers (crack, body, thump, action, tail off the buildings), different near and far; ricochets.
- **Night windows.** About a quarter of windows are lit (it was 40-65 %, all at full brightness), floors differ, each window has its own brightness, and far towers no longer sparkle.
- **Tests:** `gun_hip`, `gun_roll`.

**Seen in the recording and not done yet:** box buildings with one repeated facade, flat ground and beach, the sea invisible in the shallows at night, the boat hull and taxi glowing white, rain as thick white streaks, the room washed out to white, crowd people in single flat colours walking in files, the cockpit as flat black panels, all sound made from oscillators. These go to the asset rework (Blender-made kit) and the picture pass.

---

## Lumen City — v0.4.2 "Engine Note"

- **Car and bike engines** are rebuilt: firing note with a sub-octave and a rough fifth, exhaust noise chopped at the firing rate, a filter that opens with revs and throttle, and tyre and wind noise that rises with road speed. Together with the gearbox the note climbs and drops through each gear.
- `?audio=1` on the test page builds the audio graph in tests.

---

## Lumen City — v0.4.1 "Moving Parts"

- **Traffic wheels turn.** Every traffic car, bus, bike and cab now rolls its wheels by the distance it travels (they were frozen).
- **People walk with knees and elbows.** The crowd's legs fold at the knee as they swing forward and arms stay bent; people standing in groups talk with one hand. Limbs used to be straight sticks.
- **Test:** `crowd_close`.

---

## Lumen City — v0.4 "Solid Ground"

Fixes for what the owner reported after playing 0.3.1, each traced to its cause.

- **Walking through cars.** Nothing that walked collided with any vehicle, and a driven car only bounced off traffic as a 3.4 m circle. `src/collide.js`: walkers are pushed out of every car, bike, boat and aircraft body (oriented boxes, traffic included); a driven car or boat is stopped by other vehicles and shoves parked ones; police units ram instead of ghosting through.
- **Hero invisible after a first-person drive (only the wrist launchers showing).** The cockpit hid everything under the vehicle, the seated driver included, and un-hid only what was still attached when the view ended. It now hides the vehicle's own meshes and restores exactly those.
- **Gun suddenly stops firing.** It was empty: no message, no sound. Now "Reloading" and "Out of ammo · buy more at a gun shop", and twice the reserve.
- **Picture breaks up at speed.** Dynamic resolution could fall to 60% on desktop presets. Floor is now 85% (High) and 90% (Ultra).
- **Wheels turn wrongly.** Steered wheels were rotated in the wrong order (spin, then steer), so they wobbled; spin is also capped per frame so fast wheels do not strobe backwards.
- **Web swing.** The line now goes where the camera aims (a ring shows the spot on the wall); the automatic pick only fills in when the aim finds no wall; a miss says so.
- **Police.** Units follow the roads until they have a clear run at you (they used to cut across blocks inside 70 m and stick on walls), re-route after backing out, and are solid.
- **Driving.** Power-limited acceleration with gears and shift pauses: a taxi takes about 9.5 s to 100 km/h (was 3.7 s), the saloon 7, the supercar about 3.5; engine note follows the revs in each gear.
- **Crowd.** 22k-120k people by preset (was 40k-300k), spread over the whole map, with different paces (joggers to slow walkers) and pairs and threes standing talking.
- **Tests:** `solid`, `fpv_exit`, `web_aim`, `telemetry` (driving figures, run by hand).

**Not done yet:** traffic cars' wheels still do not turn; boats, bikes and aircraft handling is unchanged; NPC body animation, hero animation fixes, scenery and sound passes.

---

## Lumen City — v0.3.1 "Showroom"

- **Supercars:** the Vayu Rakshas and Agni GT have a lower nose and bonnet, so the cabin stands out as a wedge; on every coded car the roof panel is now body colour (it was glass), the glass is darker, and glass and trim edges are straight (they ran in saw teeth).
- **Rooms:** skirting boards, window frames with sills and curtains, a door frame, ceiling lights, pictures and a plant in every interior.

---

## Lumen City — v0.3 "Rubber and Bone"

- **Driving feel:** tyres squeal, smoke and leave black marks on the road in handbrake slides, locked braking, big slides and hard launches (powerful cars).
- **Martial arts:** a driving knee and a spinning backfist now finish the punch chain, an axe kick finishes the kick chain, and a tornado kick joins the finishers.
- **Interiors that do something:** sleep on the sofa at home or in the lab (morning, full health, the police forget you); buy a meal in a cafe when hurt.
- **Jungle:** about two thirds more trees, taller teak and banyan, so the canopy closes. The quality presets thin it for phones.
- **Tests:** `drift`, `new_moves`, `sleep`, `jungle_deep`, `peaks`.

**Still open:** new bodies for the supercars; furniture and wall detail inside buildings; the sea and the mountain rock were left as they are.

---

## Lumen City — v0.2.1 "Airfield"

- **Helicopter rebuilt:** one smooth fuselage running into the tail boom, a glass nose, engine cowl, swept fin, stabiliser and proper skids.
- **Fighter jet rebuilt:** a pointed lofted fuselage, bubble canopy, chin intake, swept fin, tailplanes and wheels.
- **Bicycle wheels:** thin tyres, alloy rims and wire spokes.
- **Fixed:** the helicopter stood 28 cm inside its helipad and aircraft 13 cm inside the runway and apron (the same fault as the feet in the road). Those slabs are now real ground (`M.addSurface`).

---

## Lumen City — v0.2 "Street Level"

**Fixed**
- **Feet and wheels in the road.** The crowd stood on the bare ground, 17 cm under the pavement; traffic drove 7 cm inside the asphalt (15 cm at junctions); the hero sank 8 cm on junctions. The road mesh, the hero, traffic and the crowd now read one shared road surface (`roadY` / `padY` in `mapdata.js`), and roads follow a cross slope instead of cutting into it.
- **Taking a car from traffic** put the car (and you) far outside the map. It now works.

**New**
- **Doors.** The driver's door of every car with a body profile is cut from the body and hung on a hinge: it swings open as Vikas reaches it and shuts behind him, and again when he gets out.
- **Carjacking.** Walk up to a car in traffic: the door opens, the driver is pulled out onto the road, gets up and runs, and Vikas gets in.
- **Yellow cabs** in traffic (roof sign lit at night) and **bicycles** (parked near the start and on the Strip, cyclists in traffic).
- **Gear upgrades at the lab bench:** Arc-Line Mk II / Mk III (longer line), Impact Gloves I / II (harder hits), Kevlar Weave I / II (more health). Paid for with what you earn; saved.
- **Recorded score:** four tracks (day, night, the Strip / driving, action) that cross-fade with what you are doing. The old generative music still plays in the jungle and indoors.
- **Zebra crossings and stop lines** on city streets.

**Not in this version (asked for, still to do):** new bodies for the planes, helicopter and supercars; rebuilt interiors; sea, jungle and mountain passes; new fighting moves; shadows under the crowd.

---

## Lumen City — v0.1 "First Light"

A new game built on the Daman Duo engine: the same island, coast, mountains and systems, with the towns replaced by a city of towers, brick streets and a neon strip.

**Downloads**
- **Linux:** `LumenCity-Linux.AppImage` (chmod +x, then run).
- **Windows PC:** `LumenCity-Windows-Setup.exe` or `LumenCity-Windows-Portable.exe`.
- **Android phone:** `LumenCity-Android.apk` (installs beside Daman Duo, not over it).
- **macOS:** `LumenCity-macOS.dmg` (unsigned: right-click, Open, the first time).
- **Browser:** `LumenCity-Web.html`.

**New in 0.1**
- **The city:**
  - **Midtown:** glass curtain-wall towers that mirror the sky, stone towers that step back as they rise, roof plant and spires with warning lights, up to about 200 m.
  - **The Old Quarter:** brick walk-ups with stone lintels, fire escapes, shopfronts and cornices.
  - **The Strip:** casino hotels with neon tubes, chasing marquee lights and lit crowns at night.
  - **Tech park** in glass, paved plazas and pocket parks; overhead wires are gone from the city streets.
- **Driver's view (V):** behind, far, close, then from the driver's seat, with a dashboard, live speed, revs and gear, a steering wheel that turns, the driver's hands, pillars and bonnet. Works in cars, on bikes, at the helm of a boat and in aircraft.
- **Marlin 28 speedboat:** a new lofted deep-V hull with teak deck, cockpit, windscreen, bow rail and twin outboards; nine boats moored round the coast.
- **Arc-Line launcher:** Vikas's swing line now comes from the cuffs on his wrists. He built them: see the bench in **Vikas's Lab** (marked on the map, near where you start).
- **Wardrobe:** six outfits in the lab locker; the choice is saved.
- **Start screen:** a living night skyline, a side menu (arrow keys or mouse), your saved game in one line.
- Dollars, new place names, English street voices, brighter shade between towers.

**Carried over from Daman Duo:** freeflow combat, parkour, swinging, skydiving, cars, bikes, horses, planes, the helicopter and jet, police chases, diving and the wreck, the bosses and powers, the rift story, villas and interiors, seasons and weather.

**Known gaps (next):** the story text still speaks of the old gang and bosses; villages inland are unchanged; no new voices or music yet; pedestrians and police keep their old look; the car bodies are the old models.
