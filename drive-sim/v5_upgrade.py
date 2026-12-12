#!/usr/bin/env python3
"""Coastline Drive V5 final source corrections; runs after the V1-V4 source passes."""
from pathlib import Path
import re
p=Path("src/main.js")
s=p.read_text()
if "COASTLINE_DRIVE_V5" in s:
    print("Coastline Drive V5 already applied")
    raise SystemExit(0)
# V4 may rename or reformat its steering expression. Prefer changing the final
# yaw application, which is the sign that determines left-versus-right rotation.
steer_lines=[line.strip() for line in s.splitlines() if "steer" in line.lower() or "yaw" in line.lower()]
print("V5 steering inspection:", " | ".join(steer_lines[:24]))
yaw_pattern=r"yaw\s*\+=\s*(steerAngle|steer|steering)"
m=re.search(yaw_pattern,s)
if m:
    s=s[:m.start()]+s[m.start():m.end()].replace("+=","-=",1)+s[m.end():]
else:
    # If the V4 implementation already expresses the turn as a negative yaw
    # for positive steering, leave it intact rather than double-inverting it.
    if not re.search(r"yaw\s*-=?\s*(?:steerAngle|steer|steering)",s):
        raise SystemExit("V5 could not identify the final yaw/steering relationship")
# Keep a stable frame-time ceiling for mobile physics and avoid a dark exposure shift.
s=s.replace("const dt=Math.min(clock.getDelta(),0.033);","const dt=Math.min(clock.getDelta(),0.028);",1)
s=s.replace("renderer.toneMappingExposure = 1.03;","renderer.toneMappingExposure = 1.08;",1)
s=s.replace("function initRenderer() {","// COASTLINE_DRIVE_V5 — steering polarity and balanced coastal grade.\nfunction initRenderer() {",1)
p.write_text(s)
print("Coastline Drive V5 source corrections applied")
