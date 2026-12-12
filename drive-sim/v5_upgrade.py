#!/usr/bin/env python3
"""Coastline Drive V5 final source corrections; runs after the V1-V4 source passes."""
from pathlib import Path
import re
p=Path("src/main.js")
s=p.read_text()
if "COASTLINE_DRIVE_V5" in s:
    print("Coastline Drive V5 already applied")
    raise SystemExit(0)
# Correct the polarity after V4 has completed its own handling patch. The left
# button must yaw the car left and the right button must yaw it right.
pattern=r"steerAngle\s*=\s*damp\(steerAngle,\s*(-?)steer\s*\*\s*([0-9.]+)"
m=re.search(pattern,s)
if not m:
    raise SystemExit("V5 could not locate the final steering response")
if not m.group(1):
    s=s[:m.start()]+m.group(0).replace("steer*","-steer*",1)+s[m.end():]
# Keep the frame-time cap and balanced exposure consistent after all prior passes.
s=s.replace("const dt=Math.min(clock.getDelta(),0.033);","const dt=Math.min(clock.getDelta(),0.028);",1)
s=s.replace("renderer.toneMappingExposure = 1.03;","renderer.toneMappingExposure = 1.08;",1)
s=s.replace("function initRenderer() {","// COASTLINE_DRIVE_V5 — steering polarity and balanced coastal grade.\nfunction initRenderer() {",1)
p.write_text(s)
print("Coastline Drive V5 source corrections applied")
