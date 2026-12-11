# BP_WebShooter (Vikas's wrist rig, Unreal version)

Story: built in his lab from salvaged crane cable, a polymer cooked from fishing-net nylon and a compressed-air launcher;
made to pull people out of places no rope can reach (see the story doc). Game rules:

- **E held**: shoot a line where the camera looks (up to `Range`, 60 m at level 1). Hitting a building/prop anchors it:
  the hero swings on a rope of the hit distance (pendulum constraint each tick: no outward speed past the rope
  length, position pulled back onto the sphere). While the anchor is above, the rope reels in fast until the hero is
  off the street (so a swing from the ground lifts off instead of dragging - lesson from the Godot version).
- **E released**: the line drops; the hero keeps the swing's momentum plus a small forward/up boost.
- **E tapped on a person** (a Character within range): the line pulls them to Vikas (an arc launch toward him). Mission
  3 (Balcony) uses this to pull the child off the collapsing balcony; anyone can be yanked in fights.
- The line: one thin cylinder mesh actor from the right wrist (socket hand_r) to the anchor, hidden when not in use.
- Only on foot (not while driving or swimming).
