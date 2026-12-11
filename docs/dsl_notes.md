# Graph DSL pitfalls (Lumen City)

- `Utilities|IsValid` is the branching **macro** (exec outputs "Is Valid" / "Is Not Valid"), not a bool. Inside
  `(if (Utilities|IsValid x) ...)` it compiles as a statement and swallows everything after it (the HUD lost its
  mission + subtitle sections, street life lost its barks, 11 Dec 2026). Use the multi-exec form at the end of a flow:
  `(Utilities|IsValid x (:"Is Valid" ...) (:"Is Not Valid" ...))`, or drop the check when the actor always exists.
- `HUD|GetTextSize` with `(bind (w h) ...)` broke the HUD draw flow; estimate text width from `Utilities|String|Len`
  (engine font ~3.7 px per character at scale 1).
- After installing a graph, read it back with `BlueprintTools.read_graph_dsl(graph)` and check the expected calls are
  there (`BS_UP_TO_DATE` alone does not prove the whole graph compiled).
- Clips run with `-benchmark -fps=30`: 504 frames are ~17 s of game time; timed test hooks must fire inside that.
- Imported backdrop meshes: set the component profile to `NoCollision` explicitly (the Horizon actor jammed the camera
  arm everywhere until its profile was NoCollision).
- `(bind x <pure node>)` is not a snapshot: every use re-runs the pure node. `(bind act (Variables|Default|GetActive))`
  read after `SetActive -1` gives -1. Read what you need before changing it, or read the new state on purpose.
- `(and a b)` takes exactly two arguments; nest for more.
- With no clip option, ue_clip.sh takes no frames and runs until its timeout; use game_stdout.log for log-only tests
  (e.g. `-misstest`).
- `select` is a pure node: BOTH branches are evaluated every time. Never guard an array read with select (index out of
  range warnings every frame); clamp the index (Math|Integer|Min(Integer) i (- len 1)) and let select zero the result.
- An Actor already has a property called Role (network role): never name a Blueprint variable Role; the getter node will not exist.
- Audio|Components|Audio|SetVolumeMultiplier exists twice (ambiguous, pin errors): use Class|AudioComponent|SetVolumeMultiplier :VolumeMultiplier.
- Never set a SkyLight's intensity (or other render-state properties) every tick or every small step: each change
  rebuilds the proxy and does a full sky recapture (~1900 RDG passes, 150-300 ms render-thread hitch). Throttle it.
- Autotest screenshots (HighResShot / Shot) each cost a 150-300 ms frame: perf runs must use -noshots, or the hitch count measures the test, not the game.
- Never change collision (or other physics state) on big HISM prop sets from editor Python: every instance's body is rebuilt; it took the editor past 23 GB. Always start the memory watchdog right after opening the editor.
- Perf (11 Dec 2026): the regular ~200 ms "hitches" in perf runs were (1) the autotest's own HighResShots and (2) in
  -windowed mode on KDE Wayland, KWin making the swapchain outdated (409 recreations per run). Measure with
  PERF_WIN=-fullscreen (how play_installed.sh runs) and -noshots: fs3 = 76 fps, 7 hitches, all but 4 small ones in the
  first 5.5 s after the level loads.
- kw_lib meshes are pre-mirrored in Y without reversing faces: wind new primitives so they face OUT after the mirror (outside-in walls get culled in Unreal; the Blender preview hides this).

- Rewriting a function graph that another graph calls: remove the function and add it again (install_dsl.put(...,
  fresh=True)), never delete its nodes one by one - each delete re-validates the Blueprint and the undo history
  keeps it: emptying BP_Mission's StepsA cost 3.4 GB and the whole set went past the 19.5 GB cap (the watchdog
  killed the editor five times, 11 Dec 2026). install_dsl.put logs the editor's memory per stage (install_dsl.LOG).
  The step handlers live in function graphs StepsA..D (smaller graphs, quicker to edit).
- IsValid (and Cast) branch: nothing may follow them in the same block - bind the object first and put the IsValid last (StepsD CHASE).
- A `bind` of a getter is a pure node: it is read where it is used, not where it is bound. `(bind og (GetGuide))`
  read after `(SetGuide kb)` gives kb - Mission 14 destroyed the new Kabir that way. Act on the old value before
  overwriting the variable.
- Check every new node name with BT.find_node_types(graph, "Name", []) before writing a graph: a name that does not
  exist makes write_graph_dsl fail - and in the editor that also took it past the memory cap twice (11 Dec 2026).
  Found: Components|StaticMesh|SetStaticMesh, Rendering|SetMaterial, Actor|GetAttachParentActor,
  Animation|Montage|IsAnyMontagePlaying, Utilities|GetDisplayName.

## Dec 11 round (trees, physics)
- SimpleGrassWind has a REQUIRED input AdditionalWPO. Leave it unconnected and the material fails to compile, so the game
  draws the default material: foliage cards show as black squares. Always feed it a Constant3Vector.
- After a material edit, check MaterialEditingLibrary.get_statistics(m).num_pixel_shader_instructions > 0 (0 = failed).
- Fleet traffic meshes had no simple collision, so the player's Chaos car drove through them. Every new vehicle/prop
  mesh needs simple collision (add_simple_collisions BOX) before it can take part in physics.
- Per-tick "hit" checks must mark the victim once (IsSimulatingPhysics guard); otherwise impulses and wanted stars
  repeat every frame.
- An editor that has been running a long session can pass the memory cap on a big graph write (BP_Traffic EventGraph,
  ~500 nodes) that works fine in a fresh editor. Restart the editor first when it is above ~9 GB.
