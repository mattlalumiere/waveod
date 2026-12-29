#!/usr/bin/env python3
"""Writes print_parts.build.json: run on enclosure.sc, it adds the fit-test pieces, turns every part the way it
prints and exports STEP, 3MF and STL files. Everything follows the parameters in enclosure.sc."""
import json, os
root = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
C = []
def c(command, **p): C.append({"command": command, "params": p})
def box(name, l, w, h, corner, op="new", **k): c("solid.box", length=l, width=w, height=h, corner=corner, operation=op, name=name, **k)
c("file.export", path=f"{root}/step/enclosure_assembly.step", bodies=["Shell","Plate","Stand"])
# fit test 1 and 2: the upper right corner of the shell and of the back plate, with a post hole and the cable slots
for src, name, x0 in (("Shell","Fit shell corner","60 mm"), ("Plate","Fit plate corner","post_xr - 8")):
    c("solid.move", bodies=[src], copy=True, translate=[0,0,0], body_name=name, name=name+" copy")
    box(name+" region", f"case_w/2 + 5 - ({x0})","case_h/2 + 5 - 20 mm","60 mm",[x0,"20 mm","-40 mm"], body_name="Region")
    c("solid.combine", target=name, tools=["Region"], operation="intersect", name=name)
# fit test 3: flat frame with the four post holes; the notched corner is the upper right seen from the front
T = "Fit hole frame"
W, H = "post_xl + post_xr + 10", "post_yt + post_yb + 10"
box(T, W, H, "2 mm", ["-post_xl - 5","-post_yb - 5",0], body_name=T)
box(T+" opening", W+" - 20", H+" - 20", "4 mm", ["-post_xl + 5","-post_yb + 5",-1], op="cut", targets=[T])
for x in ("-post_xl","post_xr"):
    for y in ("post_yt","-post_yb"):
        c("solid.cylinder", diameter="screw_d", height="4 mm", base=[x,y,-1], operation="cut", targets=[T], name=f"{T} {x} {y}")
box(T+" mark", "6 mm","2 mm","4 mm",["post_xr - 12","post_yt + 4",-1], op="cut", targets=[T])
# print orientation
for b in ("Shell","Fit shell corner"): c("solid.move", bodies=[b], origin=[0,0,0], axis=[1,0,0], angle=180, translate=[0,0,"front_z"], name=b+" face down")
for b in ("Plate","Fit plate corner"): c("solid.move", bodies=[b], translate=[0,0,"back_z"], name=b+" on the bed")
c("solid.move", bodies=["Stand"], origin=[0,0,0], axis=[0,1,0], angle=90, translate=[0,0,"stand_w/2"], name="Stand on its side")
FILES = {"Shell":"1_front_shell","Plate":"2_back_plate","Stand":"3_desk_stand","Fit shell corner":"fit_1_shell_corner","Fit plate corner":"fit_2_plate_corner",T:"fit_3_hole_frame"}
for b, f in FILES.items():
    c("file.export", path=f"{root}/step/{f}.step", bodies=[b])
    for ext in ("3mf","stl"): c("file.export", path=f"{root}/print/{f}.{ext}", bodies=[b], quality="fine")
json.dump({"commands": C}, open(os.path.join(root,"source","print_parts.build.json"), "w"), indent=1)
