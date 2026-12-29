#!/usr/bin/env python3
"""Writes clearance.build.json: Waveshare's board model, posts, USB plugs, cables, battery and clips placed in the
case. Run it on ../source/enclosure.sc. It reads the sizes in ../source/values.json."""
import json, os, math
here = os.path.dirname(os.path.abspath(__file__)); V = json.load(open(os.path.join(here, "../source/values.json")))
STP = os.path.normpath(os.path.join(here, "../reference/waveshare/unpacked/ESP32-S3-touch-lcd-7/ESP32-S3-touch-lcd-7.stp"))
T = round(math.degrees(math.asin(V["sT"])), 2); s, k = math.sin(math.radians(T)), math.cos(math.radians(T))
C = []
def c(command, **p): C.append({"command": command, "params": p})
def at(p): x, y, z = p; return [x, y*k - z*s, y*s + z*k]            # screen axes to table axes
c("file.insert_step", path=STP, link=False, flatten=True, name="Board",
  matrix=[-1,0,0,0, 0,-s,k,-1.02*k+0.8*s, 0,k,s,-1.02*s-0.8*k])
def cyl(n, d, a, b):
    v = [q-p for p, q in zip(a, b)]; L = math.sqrt(sum(t*t for t in v))
    c("solid.cylinder", diameter=d, height=L, base=a, axis=[t/L for t in v], operation="new", body_name=n, name=n)
for i, (x, y) in enumerate(((61.61,31.85),(-64.59,31.85),(61.61,-33.8),(-64.59,-33.8))):
    cyl(f"Mock post {i+1}", 6, at((x,y,-16.5)), at((x,y,-8.5)))
for n, y in (("pedal", -11.55), ("power", 3.55)):     # straight USB-C plugs, 22 mm beyond the socket
    c("solid.box", length=22, width=12.4, height=7, corner=[55.2, y-6.2, -15.27], operation="new", body_name=f"Mock plug {n}", name=f"Mock plug {n}")
    c("solid.move", bodies=[f"Mock plug {n}"], origin=[0,0,0], axis=[1,0,0], angle=T, name=f"Turn plug {n}")
def path(n, pts):
    for i, (a, b) in enumerate(zip(pts, pts[1:])): cyl(f"Mock cable {n} {i+1}", 5, a, b)
out = -V["deck_h"] + 3.6 + 2.55; ry = V["rear_y"]
path("pedal", [at((78,-11.55,-11.8)), at((84,-6,-15)), at((82,6,-22)), at((66,17,-29)), [V["cable_x2"], ry-16, out], [V["cable_x2"], ry+15, out]])
path("power", [at((78,3.55,-11.8)), at((83,10,-17)), at((72,18,-23)), at((56,21,-29)), [V["cable_x1"], ry-16, out], [V["cable_x1"], ry+15, out]])
g_x = V["guide_x"]; low = -V["deck_h"] + 4.6      # 3 mm battery lead through the two guides
for i, (a, b) in enumerate(zip(pts := [[-44,27,low+1.5],[g_x,27,low],[g_x,18,low],[g_x,-8,low],[g_x,-13,low],[-52,-15,-22]], pts[1:])): cyl(f"Mock cable lead {i+1}", 3, a, b)
# battery 50 x 34 x 10 mm, a common 1800 to 2000 mAh size, in four corner clips
deck, g = -V["deck_h"], V["rib_h"]; X = lambda n: V["grid_x"] + n*V["cell"] + V["rib"]/2; Y = lambda n: V["grid_y"] + n*V["cell"] + V["rib"]/2
c("solid.box", length=50, width=34, height=10, corner=[X(1)+2.4+.6, Y(0)+2.4+.6, deck+g], operation="new", body_name="Mock battery", name="Mock battery")
f = V["cell"]-V["rib"]-V["clip_fit"]
for n, (i, j, ang) in enumerate(((1,0,0),(6,0,90),(6,4,180),(1,4,270))):
    b = f"Placed clip {n+1}"; mid = [130+f/2, f/2, 0]
    c("solid.move", bodies=["Battery corner"], copy=True, origin=mid, axis=[0,0,1], angle=ang, translate=[X(i)+4-mid[0], Y(j)+4-mid[1], 0], body_name=b, name=b)
json.dump({"commands": C}, open(os.path.join(here, "clearance.build.json"), "w"), indent=1)
