#!/usr/bin/env python3
"""Writes enclosure.build.json, the SolidCraft command script that builds enclosure.sc.

The body is drawn square to the screen (X right, Y up the screen, Z towards the viewer, Z 0 = front of the glass) and
then turned by `tilt` about X. After that Z is height and Y runs to the rear. The base is drawn in the turned axes.
A board point (y, z) lands at rear = y*cT - z*sT, height = y*sT + z*cT.
"""
import json, math, os, re

PARAMS = [
 # board: Waveshare ESP32-S3-Touch-LCD-7 Rev 1.2, official drawing (D) or 3D model (M)
 ("glass_w","192.96 mm","D glass width"), ("glass_h","110.76 mm","D glass height"), ("glass_r","7.88 mm","D glass corner radius"),
 ("post_xr","61.61 mm","M right M3 posts, from the middle"), ("post_xl","64.59 mm","M left M3 posts, from the middle"),
 ("post_yt","31.85 mm","M upper M3 posts, from the middle"), ("post_yb","33.80 mm","M lower M3 posts, from the middle"),
 ("post_end","16.5 mm","D glass front to post ends: 8.50 + 8.00"),
 ("btn_reset_x","6.98 mm","M RESET button"), ("btn_boot_x","-4.12 mm","M BOOT button"), ("btn_z","11.92 mm","M button axis depth"),
 # look
 ("tilt","15 deg","screen angle from the table"), ("sT","sin(tilt)","derived",""), ("cT","cos(tilt)","derived",""),
 ("side_margin","4.2 mm","rim edge beyond the glass edge"), ("corner_r","16 mm","outer corner radius"),
 ("rim_z","0.8 mm","rim above the glass"), ("rim_ch","2.4 mm","front bevel"),
 ("slab_d","10 mm","depth of the slim side band"), ("bevel","12 mm","rear bevel, 45 degrees"),
 ("wall","2.8 mm","wall thickness"), ("groove","0.7 mm","accent line depth"),
 # fits
 ("glass_gap","0.6 mm","gap round the glass"), ("base_inset","1.2 mm","shadow line: base inside the body edge"),
 ("deck_h","30 mm","inside floor below the middle of the glass front"), ("base_t","2.6 mm","base thickness"),
 # hardware
 ("screw_d","3.4 mm","M3 clearance hole"), ("cs_d","6.8 mm","M3 countersunk head"), ("seat","6.2 mm","plastic under the board screws"),
 ("insert_d","4.0 mm","hole for M3 x 5.7 heat-set insert"), ("insert_depth","8 mm","insert hole depth"), ("col_d","11 mm","board column diameter"),
 ("screw_x","79.5 mm","rear body screws, from the middle"),
 # battery and wiring grid
 ("cell","10 mm","grid pitch"), ("rib","2 mm","grid rib width"), ("rib_h","3 mm","grid height"),
 ("grid_x","-56 mm","left edge of the grid"), ("grid_y","-2 mm","front edge of the grid"),
 ("clip_fit","0.1 mm","clip foot smaller than its grid cell"), ("clip_h","8 mm","battery corner above the grid"),
 ("cable_slot","6.4 mm","cable slot width"), ("cable_x1","36 mm","cable slot 1"), ("cable_x2","47 mm","cable slot 2"),
 ("guide_x","-62 mm","battery lead guides, from the middle"), ("lead_slot","3.4 mm","battery lead slot width"),
 # derived
 ("case_w","glass_w + 2*side_margin","derived"), ("case_h","glass_h + 2*side_margin","derived"),
 ("rear_y","(case_h/2 - bevel + deck_h*sT)/cT","derived: rear face at the deck"),
 ("front_y","(deck_h*sT - (case_h/2 + slab_d - deck_h/cT)/(1 - sT/cT))/cT","derived: front edge at the deck"),
 ("front_in_y","(deck_h*sT - (case_h/2 + slab_d - wall*1.41421 - deck_h/cT)/(1 - sT/cT))/cT","derived: front opening at the deck"),
 ("turn_y","(((slab_d + bevel)*cT - deck_h)/sT + deck_h*sT)/cT","derived: where the side bevel ends at the deck"),
 ("front_x","case_w/2 + slab_d - (deck_h + (front_y*cT - deck_h*sT)*sT)/cT","derived: half width at the front edge"),
 ("side_x","case_w/2 - bevel","derived: half width of the lower body"),
 ("screw_y","rear_y - wall/cT - 6 mm","derived: rear body screws"),
]
V, C = {}, []
def c(command, **p): C.append({"command": command, "params": p})
def num(e):
    e = re.sub(r"([\d.]+) deg", lambda m: str(math.radians(float(m[1]))), str(e)).replace(" mm", "")
    return eval(e, {"sin": math.sin, "cos": math.cos}, V)
for n, e, note, *unit in PARAMS:
    c("parameters.add", name=n, expression=e, comment=note, **({"unit": unit[0]} if unit else {})); V[n] = num(e)

def box(name, l, w, h, corner, op="new", **k): c("solid.box", length=l, width=w, height=h, corner=corner, operation=op, name=name, **k)
def cbox(name, l, w, h, z, op="new", x="0", y="0", **k): box(name, l, w, h, [f"({x}) - ({l})/2", f"({y}) - ({w})/2", z], op, **k)
def cyl(name, d, h, base, op="new", axis=None, **k): c("solid.cylinder", diameter=d, height=h, base=base, operation=op, name=name, **({"axis": axis} if axis else {}), **k)
def comb(name, op, target, *tools): c("solid.combine", target=target, tools=list(tools), operation=op, name=name)
def round4(name, body, w, h, z, r):
    x, y = num(w)/2, num(h)/2
    c("solid.fillet", body=body, edges=[[a*x, b*y, z] for a in (1,-1) for b in (1,-1)], radius=r, name=name)
def poly(name, plane, offset, pts, dist, body=None, op="new", **k):
    c("sketch.create", plane=plane, name=name+" sketch", offset=offset); c("sketch.line", points=pts, closed=True); c("sketch.finish")
    c("solid.extrude", distance=dist, operation=op, name=name, **({"body_name": body} if body else {}), **k)

# ---- body, square to the screen
def form(body, inset, front, slab):
    """slim band, 45 degree bevel all round, then a smaller lower part"""
    W, H, R = f"case_w - 2*({inset})", f"case_h - 2*({inset})", f"corner_r - ({inset})"
    cbox(body+" band", W, H, f"{front} + {slab} + bevel", f"-({slab}) - bevel", body_name=body)
    round4(body+" band corners", body, W, H, -6, R)
    c("solid.chamfer", body=body, edges=[[0, num(H)/2, -num(slab)-V["bevel"]]], distance="bevel", name=body+" rear bevel")
    cbox(body+" lower", f"{W} - 2*bevel", f"{H} - 2*bevel", "70 mm", f"-({slab}) - bevel - 65", body_name=body+"L")
    round4(body+" lower corners", body+"L", f"{W} - 2*bevel", f"{H} - 2*bevel", -60, f"{R} - bevel")
    comb(body+" form", "join", body, body+"L")
form("Body", "0 mm", "rim_z", "slab_d")
c("solid.chamfer", body="Body", edges=[[0, V["case_h"]/2, V["rim_z"]]], distance="rim_ch", name="Front bevel")
form("Cavity", "wall", "-3 mm", "slab_d - wall*0.41421")
cbox("Glass opening", "glass_w + 2*glass_gap", "glass_h + 2*glass_gap", "rim_z + 6", "-5 mm", body_name="Glass")
round4("Glass opening corners", "Glass", "glass_w + 2*glass_gap", "glass_h + 2*glass_gap", -2, "glass_r + glass_gap")
# corner blocks for the two rear inserts, with 45 degree undersides so that they print without supports
for t, m in (("R", ""), ("L", "-")):
    poly(f"Insert block {t}", "XZ", "33 mm", [[f"{m}110 mm", "21 mm"], [f"{m}(side_x - wall)", "21 mm"], [f"{m}(screw_x - 6)", "21 mm + side_x - wall - screw_x + 6"], [f"{m}(screw_x - 6)", "80 mm"], [f"{m}110 mm", "80 mm"]], "40 mm", body=f"Block{t}")
    c("solid.move", bodies=["Body"], copy=True, translate=[0,0,0], body_name=f"Outer{t}", name=f"Outer copy {t}")
    comb(f"Trim block {t}", "intersect", f"Block{t}", f"Outer{t}")
comb("Hollow", "cut", "Body", "Cavity", "Glass")
comb("Insert blocks", "join", "Body", "BlockR", "BlockL")
cbox("Accent ring", "case_w + 4", "case_h + 4", "1 mm", "-5.5 mm", body_name="Ring")
cbox("Accent ring inside", "case_w - 2*groove", "case_h - 2*groove", "3 mm", "-6.5 mm", body_name="RingIn")
round4("Accent ring corners", "RingIn", "case_w - 2*groove", "case_h - 2*groove", -5, "corner_r - groove")
comb("Accent ring cut", "cut", "Ring", "RingIn"); comb("Accent line", "cut", "Body", "Ring")
for t, x in (("RESET","btn_reset_x"),("BOOT","btn_boot_x")):
    cyl(f"{t} pin hole", "2.4 mm", "20 mm", [x, "-case_h/2 - 5", "-btn_z"], "cut", [0,1,0], targets=["Body"])
# ---- turn to the table
c("solid.move", bodies=["Body"], origin=[0,0,0], axis=[1,0,0], angle="tilt", name="Tilt")
box("Cut at the deck", "300 mm","300 mm","100 mm", ["-150 mm","-150 mm","-deck_h - 100"], "cut", targets=["Body"])
for t, m in (("R", ""), ("L", "-")):
    cyl(f"Insert hole {t}", "insert_d", "insert_depth + 1", [f"{m}screw_x", "screw_y", "-deck_h - 1"], "cut", targets=["Body"])
for i in (1, 2):
    box(f"Cable slot {i}", "cable_slot", "16 mm", "10 mm", [f"cable_x{i} - cable_slot/2", "rear_y - 10", "-deck_h - 1"], "cut", targets=["Body"])
# rear vents: a row that swells and fades; side vents: three short dashes near the rear on each side
for i in range(17):
    h = 4 + 9*math.sin(math.pi*(i+1)/20)**1.5
    box(f"Rear vent {i+1}", "2.6 mm","16 mm",f"{h:.2f} mm", [f"{-70+6*i} mm","rear_y - 10",f"-deck_h + 14 - {h/2:.2f}"], "cut", targets=["Body"])
for m, x in (("R", "side_x - 8"), ("L", "-side_x - 8")):
    for i in range(3):
        box(f"Side vent {m}{i+1}", "16 mm","5 mm","2 mm", [x, f"{4+8*i} mm","-deck_h + 6"], "cut", targets=["Body"])
# ---- base
fx, sx = "(front_x - base_inset)", "(side_x - base_inset)"
fy, ry, ty = "front_y + base_inset", "rear_y - base_inset", "turn_y"
poly("Base plate", "XY", "-deck_h - base_t", [[fx,fy],[sx,ty],[sx,ry],["-"+sx,ry],["-"+sx,ty],["-"+fx,fy]], "base_t", body="Base")
zb = -V["deck_h"]-V["base_t"]/2
c("solid.fillet", body="Base", edges=[[a*(V["front_x"]-V["base_inset"]), V["front_y"]+V["base_inset"], zb] for a in (1,-1)], radius=6, name="Base front corners")
c("solid.fillet", body="Base", edges=[[a*(V["side_x"]-V["base_inset"]), V["rear_y"]-V["base_inset"], zb] for a in (1,-1)], radius=3, name="Base rear corners")
c("solid.chamfer", body="Base", edges=[[0, V["rear_y"]-V["base_inset"], -V["deck_h"]-V["base_t"]]], distance="0.8 mm", name="Base edge")
POSTS = [("post_xr","post_yt","TR"),("-post_xl","post_yt","TL"),("post_xr","(-post_yb)","BR"),("-post_xl","(-post_yb)","BL")]
def along(x, y, d):  # a point d behind the glass front on a board axis, in table axes
    return [x, f"{y}*cT + ({d})*sT", f"{y}*sT - ({d})*cT"]
UP, DOWN = ["0","-sT","cT"], ["0","sT","-cT"]
for x, y, t in POSTS: cyl(f"Column {t}", "col_d", "60 mm", along(x, y, "post_end"), "join", DOWN, targets=["Base"])
box("Trim columns", "300 mm","300 mm","100 mm", ["-150 mm","-150 mm","-deck_h - base_t - 100"], "cut", targets=["Base"])
for x, y, t in POSTS:
    cyl(f"Column hole {t}", "screw_d", "80 mm", along(x, y, "post_end - 1"), "cut", DOWN, targets=["Base"])
    cyl(f"Screw well {t}", "cs_d", "60 mm", along(x, y, "post_end + seat"), "cut", DOWN, targets=["Base"])
    c("solid.cone", diameter="cs_d", top_diameter="screw_d", height="(cs_d - screw_d)/2", base=along(x, y, "post_end + seat"), axis=UP, operation="cut", targets=["Base"], name=f"Screw seat {t}")
for t, m in (("R", ""), ("L", "-")):
    c("solid.hole", body="Base", position=[f"{m}screw_x","screw_y","-deck_h - base_t"], direction=[0,0,1], diameter="screw_d", type="countersink", cs_diameter="cs_d - 0.4", cs_angle=90, name=f"Body screw {t}")
# front hooks: they reach over the inside of the sloping front wall, so the front needs no screws
for i, x in enumerate(("-70 mm","56 mm")):
    a, k = "front_in_y", "(cT + sT)/(cT - sT)"   # rear travel per height along the 45 degree wall
    poly(f"Hook {i+1}", "YZ", x, [[f"{a} + 4.2","-deck_h - 0.5"],[f"{a} + 0.5","-deck_h - 0.5"],[f"{a} + 0.5","-deck_h + 0.15"],[f"{a} + 0.5 - 3*{k}","-deck_h + 3.15"],[f"{a} + 0.5 - 3*{k}","-deck_h + 4.8"],[f"{a} + 4.2","-deck_h + 4.8"]], "14 mm", op="join", targets=["Base"])
# grid
NX, NY = 8, 5
box("Grid rib along", f"{NX}*cell + rib", "rib", "rib_h + 0.5", ["grid_x - rib/2","grid_y - rib/2","-deck_h - 0.5"], "join", targets=["Base"])
c("solid.pattern.rectangular", features=["Grid rib along"], dir1=[0,1,0], count1=NY+1, spacing1="cell", name="Grid ribs along")
box("Grid rib across", "rib", f"{NY}*cell + rib", "rib_h + 0.5", ["grid_x - rib/2","grid_y - rib/2","-deck_h - 0.5"], "join", targets=["Base"])
c("solid.pattern.rectangular", features=["Grid rib across"], dir1=[1,0,0], count1=NX+1, spacing1="cell", name="Grid ribs across")
for i, n in enumerate((2, 5)):
    box(f"Strap tunnel {i+1}", "cell - rib", f"{NY}*cell + 6", "1.6 mm", [f"grid_x + {n}*cell + rib/2","grid_y - 3","-deck_h"], "cut", targets=["Base"])
for i in (1, 2):
    box(f"Cable anchor {i}", "6 mm","7 mm","4.1 mm", [f"cable_x{i} - 3","rear_y - 15","-deck_h - 0.5"], "join", targets=["Base"])
    box(f"Tie tunnel {i}", "8 mm","4 mm","2 mm", [f"cable_x{i} - 4","rear_y - 13.5","-deck_h"], "cut", targets=["Base"])
# battery lead guides beside the grid: open slots the wire presses into
for i, y in enumerate(("-8 mm", "18 mm")):
    box(f"Wire guide {i+1}", "7 mm","6 mm","8.5 mm", ["guide_x - 3.5 mm",f"{y} - 3 mm","-deck_h - 0.5"], "join", targets=["Base"])
    box(f"Wire slot {i+1}", "lead_slot","10 mm","7 mm", ["guide_x - lead_slot/2",f"{y} - 5 mm","-deck_h + 2"], "cut", targets=["Base"])
# vents in the base, honeycomb
HEX = 4.0
for k, (x0, y0, n) in enumerate((("-44 mm","-31 mm",9), ("-38.5 mm","-21.5 mm",8), ("-44 mm","-12 mm",9))):
    pts = [[f"{x0} + {HEX*math.sin(math.pi*j/3):.4f}", f"{y0} + {HEX*math.cos(math.pi*j/3):.4f}"] for j in range(6)]
    poly(f"Hex vent {k+1}", "XY", "-deck_h - base_t - 1", pts, "base_t + 2", op="cut", targets=["Base"])
    c("solid.pattern.rectangular", features=[f"Hex vent {k+1}"], dir1=[1,0,0], count1=n, spacing1="11 mm", name=f"Hex vents {k+1}")

# ---- battery corners that press into the grid (drawn beside the case)
foot = "cell - rib - clip_fit"
box("Battery corner block", foot, foot, "rib_h + clip_h", ["130 mm","0 mm","-deck_h"], body_name="Battery corner")
box("Battery corner notch", "cell", "cell", "clip_h + 1", ["132.4 mm","2.4 mm","-deck_h + rib_h"], "cut", targets=["Battery corner"])
for b, col in (("Body","#23272e"),("Base","#c8742c"),("Battery corner","#e0a060")): c("appearance.assign", bodies=[b], color=col)
here = os.path.dirname(os.path.abspath(__file__))
json.dump({"commands": C}, open(os.path.join(here, "enclosure.build.json"), "w"), indent=1)
json.dump({k: round(v, 4) for k, v in V.items()}, open(os.path.join(here, "values.json"), "w"), indent=1)
print(len(C), "steps;", {k: round(V[k],2) for k in ("case_w","case_h","rear_y","front_y","front_in_y","turn_y","front_x","side_x","screw_y")})
