#!/usr/bin/env python3
"""Coastline Drive V5 final source corrections; runs after the V1-V4 source passes."""
from pathlib import Path
p=Path("src/main.js")
s=p.read_text()
if "COASTLINE_DRIVE_V5" in s:
    print("Coastline Drive V5 already applied")
    raise SystemExit(0)
anchor="function initRenderer() {"
if anchor not in s: raise SystemExit("V5 renderer anchor missing")
s=s.replace(anchor, "// COASTLINE_DRIVE_V5 — balanced coastal grade and mobile-safe rendering.\n"+anchor, 1)
if "steerAngle=damp(steerAngle,-steer*.56,7.2,dt)" not in s:
    raise SystemExit("V5 steering polarity correction was not present")
s=s.replace("const dt=Math.min(clock.getDelta(),0.033);","const dt=Math.min(clock.getDelta(),0.028);",1)
s=s.replace("renderer.toneMappingExposure = 1.03;","renderer.toneMappingExposure = 1.08;",1)
p.write_text(s)
print("Coastline Drive V5 source corrections applied")
