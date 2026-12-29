#!/usr/bin/env python3
"""Writes print_parts.build.json: run on enclosure.sc, it makes the clip set and the fit-test pieces, turns every
part the way it prints and exports STEP, 3MF and STL files. Everything follows the parameters in enclosure.sc."""
import json, os
root = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
C = []
def c(command, **p): C.append({"command": command, "params": p})
def box(name, l, w, h, corner, op="new", **k): c("solid.box", length=l, width=w, height=h, corner=corner, operation=op, name=name, **k)
def copy(src, name, t=(0,0,0)): c("solid.move", bodies=[src], copy=True, translate=list(t), body_name=name, name=name+" copy")
c("file.export", path=f"{root}/step/enclosure_assembly.step", bodies=["Body","Base"])
for src, name, x0 in (("Body","Fit body corner","42 mm"), ("Base","Fit base corner","13 mm")):
    copy(src, name)
    box(name+" region", "120 mm","60 mm","120 mm", [x0,"24 mm","-80 mm"], body_name="Region")
    c("solid.combine", target=name, tools=["Region"], operation="intersect", name=name)
for src, name in (("Body","Fit hook body"), ("Base","Fit hook base")):
    copy(src, name)
    box(name+" region", "70 mm","40 mm","120 mm", ["46 mm","-68 mm","-80 mm"], body_name="Region")
    c("solid.combine", target=name, tools=["Region"], operation="intersect", name=name)
T, W, H = "Fit hole frame", "post_xl + post_xr + 10", "post_yt + post_yb + 10"
box(T, W, H, "2 mm", ["-post_xl - 5","-post_yb - 5",0], body_name=T)
box(T+" opening", W+" - 20", H+" - 20", "4 mm", ["-post_xl + 5","-post_yb + 5",-1], op="cut", targets=[T])
for x in ("-post_xl","post_xr"):
    for y in ("post_yt","-post_yb"):
        c("solid.cylinder", diameter="screw_d", height="4 mm", base=[x,y,-1], operation="cut", targets=[T], name=f"{T} {x} {y}")
box(T+" mark", "6 mm","2 mm","4 mm",["post_xr - 12","post_yt + 4",-1], op="cut", targets=[T])
for b in ("Body","Fit body corner","Fit hook body"): c("solid.move", bodies=[b], origin=[0,0,0], axis=[1,0,0], angle="180 deg - tilt", translate=[0,0,"rim_z"], name=b+" face down")
for b in ("Base","Fit base corner","Fit hook base"): c("solid.move", bodies=[b], translate=[0,0,"deck_h + base_t"], name=b+" on the bed")
c("solid.move", bodies=["Fit hook base"], translate=[0,"-55 mm",0], name="Hook pieces apart")
clips = []
for i in range(4):
    for src, y in (("Battery corner", 0),):
        n = f"{src} {i+1}"; copy(src, n, (f"{12*i} mm", f"{y} mm", "deck_h")); clips.append(n)
FILES = {"1_body":["Body"],"2_base":["Base"],"3_battery_corners":clips,"fit_1_body_corner":["Fit body corner"],"fit_2_base_corner":["Fit base corner"],"fit_3_hole_frame":[T],"fit_4_front_hook":["Fit hook body","Fit hook base"]}
for f, b in FILES.items():
    c("file.export", path=f"{root}/step/{f}.step", bodies=b)
    for ext in ("3mf","stl"): c("file.export", path=f"{root}/print/{f}.{ext}", bodies=b, quality="fine")
json.dump({"commands": C}, open(os.path.join(root,"source","print_parts.build.json"), "w"), indent=1)
