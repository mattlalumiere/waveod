#!/usr/bin/env python3
"""Writes clearance.build.json: Waveshare's board model, brass posts, USB plugs, cables and screws placed in the
enclosure, for interference and clearance checks. Run it on ../source/enclosure.sc with solidcraft-cli."""
import json, os, math
here = os.path.dirname(os.path.abspath(__file__))
STP = os.path.join(here, "../reference/waveshare/unpacked/ESP32-S3-touch-lcd-7/ESP32-S3-touch-lcd-7.stp")
C = []
def c(command, **p): C.append({"command": command, "params": p})
# STEP file axes to enclosure axes: x = -X, y = Z - 1.02, z = Y - 0.8
c("file.insert_step", path=os.path.normpath(STP), link=False, flatten=True, name="Board",
  matrix=[-1,0,0,0, 0,0,1,-1.02, 0,1,0,-0.8])
def cyl(n, d, h, base, axis=(0,0,1)):
    c("solid.cylinder", diameter=d, height=h, base=list(base), axis=list(axis), operation="new", body_name=n, name=n)
posts = [(61.61,31.85),(-64.59,31.85),(61.61,-33.8),(-64.59,-33.8)]
for i, (x, y) in enumerate(posts): cyl(f"Mock post {i+1}", 6, 8, (x, y, -16.5))   # 5.5 mm hex is 6.35 across corners at most
PLUG = 22   # straight USB-C plug body beyond the socket
for n, y in (("pedal", -11.55), ("power", 3.55)):
    c("solid.box", length=PLUG, width=12.4, height=7, corner=[55.2, y-6.2, -11.77-3.5], operation="new", body_name=f"Mock plug {n}", name=f"Mock plug {n}")
def seg(n, a, b):
    d = [q-p for p, q in zip(a, b)]; L = math.sqrt(sum(v*v for v in d)); cyl(n, 5, L, a, [v/L for v in d])
seg("Mock cable pedal", (89, .5, -13.4), (89, 70, -13.4))
seg("Mock cable power", (79.5, 40, -13.4), (79.5, 70, -13.4))
json.dump({"commands": C}, open(os.path.join(here, "clearance.build.json"), "w"), indent=1)
