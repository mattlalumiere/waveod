#!/usr/bin/env python3
"""Writes enclosure.build.json, the SolidCraft command script that builds enclosure.sc.

Axes, seen from the front of the screen: +X right, +Y up, +Z towards the viewer.
Z 0 is the front face of the touch glass; X 0, Y 0 is the middle of the glass.
"""
import json, os

PARAMS = [
 # board: Waveshare ESP32-S3-Touch-LCD-7 Rev 1.2, official drawing (D) or 3D model (M)
 ("glass_w","192.96 mm","D glass width"), ("glass_h","110.76 mm","D glass height"),
 ("glass_r","7.88 mm","D glass corner radius"),
 ("view_w","154.88 mm","D display area width"), ("view_h","86.72 mm","D display area height"),
 ("view_dy","-1.02 mm","D display middle, below the glass middle"),
 ("post_xr","61.61 mm","M right M3 posts, from the middle"), ("post_xl","64.59 mm","M left M3 posts, from the middle"),
 ("post_yt","31.85 mm","M upper M3 posts, from the middle"), ("post_yb","33.80 mm","M lower M3 posts, from the middle"),
 ("post_end","16.5 mm","D glass front to post ends: 8.50 + 8.00"),
 ("comp_depth","18.4 mm","M glass front to the tallest connector"),
 ("btn_reset_x","6.98 mm","M RESET button"), ("btn_boot_x","-4.12 mm","M BOOT button"), ("btn_z","11.92 mm","M button axis depth"),
 ("ant_x","43.7 mm","M middle of the Wi-Fi antenna"),
 # fits
 ("glass_gap","0.6 mm","gap round the glass edge"), ("lip_gap","0.5 mm","air between bezel and glass"),
 ("rear_clear","1.1 mm","air behind the tallest connector"), ("rib_gap","0.3 mm","back plate rib to shell"),
 # case
 ("side_margin","5.4 mm","case edge beyond the glass edge"), ("case_r","6 mm","outer corner radius"),
 ("lip_t","2.4 mm","bezel thickness"), ("view_margin","3 mm","window edge beyond the display area"),
 ("plate_t","3.2 mm","back plate thickness"),
 ("edge_ch","1.5 mm","front edge chamfers"), ("plate_ch","0.8 mm","back edge chamfer"),
 ("ant_wall","1.8 mm","wall left beside the antenna"), ("ant_win","24 mm","width of the thin wall at the antenna"),
 # hardware
 ("screw_d","3.4 mm","M3 clearance hole"), ("cs_d","6.6 mm","M3 countersunk head"),
 ("insert_d","4.0 mm","hole for M3 x 5.7 heat-set insert"), ("insert_depth","8 mm","hole depth in the shell corners"),
 ("insert_wall","1.6 mm","plastic between insert and glass pocket"), ("boss_d","8 mm","boss diameter"),
 # cables
 ("cable_slot","6.4 mm","cable slot width"), ("cable_slot_h","12 mm","cable slot depth"),
 ("cable_x1","79.5 mm","cable slot 1"), ("cable_x2","89 mm","cable slot 2"),
 # stand
 ("tilt","65 deg","screen angle from the table"), ("stand_w","64 mm","stand width"), ("stand_t","5 mm","stand wall"),
 ("foot_len","95 mm","stand foot length"), ("foot_clear","2 mm","case above the table"),
 ("stand_top","28 mm","top of the stand on the back"),
 ("stand_x","22 mm","stand screws, from the middle"), ("stand_y1","13 mm","upper stand screws"), ("stand_y2","-8 mm","lower stand screws"),
 # derived
 ("case_w","glass_w + 2*side_margin","derived"), ("case_h","glass_h + 2*side_margin","derived"),
 ("front_z","lip_gap + lip_t","derived"), ("floor_z","comp_depth + rear_clear","derived: inside of the back plate"),
 ("back_z","floor_z + plate_t","derived: outside of the back plate"),
 ("pocket_w","glass_w + 2*glass_gap","derived"), ("pocket_h","glass_h + 2*glass_gap","derived"),
 ("col_x","glass_w/2 - glass_r + (glass_r + glass_gap + insert_wall + insert_d/2)*0.70711","derived: corner screws"),
 ("col_y","glass_h/2 - glass_r + (glass_r + glass_gap + insert_wall + insert_d/2)*0.70711","derived: corner screws"),
 ("table_h","case_h/2*sin(tilt) + back_z*cos(tilt) + foot_clear","derived"),
 ("foot_y","(back_z*cos(tilt) - table_h)/sin(tilt)","derived"),
]
V = {}
C = []
def c(command, **params): C.append({"command": command, "params": params})
def num(e):
    import math, re
    e = re.sub(r"([\d.]+) deg", lambda m: str(math.radians(float(m[1]))), e).replace(" mm", "")
    return eval(e, {"sin": math.sin, "cos": math.cos}, V)
for n, e, note in PARAMS:
    c("parameters.add", name=n, expression=e, comment=note); V[n] = num(e)

def box(name, body, l, w, h, corner, **k):
    c("solid.box", length=l, width=w, height=h, corner=corner, name=name, **({"body_name": body} if body else {}), **k)
def cbox(name, body, l, w, h, cx, cy, z, **k):
    box(name, body, l, w, h, [f"({cx}) - ({l})/2", f"({cy}) - ({w})/2", z], **k)
def cyl(name, d, h, base, op, target, **k):
    c("solid.cylinder", diameter=d, height=h, base=base, operation=op, targets=[target], name=name, **k)
def round_z(name, body, w, h, z, r):
    x, y = num(w)/2, num(h)/2
    c("solid.fillet", body=body, edges=[[sx*x, sy*y, z] for sx in (1,-1) for sy in (1,-1)], radius=r, name=name)
def cut(name, target, tool, keep=False):
    c("solid.combine", target=target, tools=[tool], operation="cut", keep_tools=keep, name=name)
CORNERS = [(f"{a}col_x", f"{b}col_y", t) for a, b, t in (("","","TR"),("-","","TL"),("","-","BR"),("-","-","BL"))]
POSTS = [("post_xr","post_yt","TR"),("-post_xl","post_yt","TL"),("post_xr","-post_yb","BR"),("-post_xl","-post_yb","BL")]
STAND = [(f"{a}stand_x", y, f"{t}{i}") for i, y in ((1,"stand_y1"),(2,"stand_y2")) for a, t in (("","R"),("-","L"))]

# ---- front shell: walls and bezel in one piece
cbox("Shell block","Shell","case_w","case_h","front_z + floor_z","0","0","-floor_z")
round_z("Shell corners","Shell","case_w","case_h",-8,"case_r")
c("solid.chamfer", body="Shell", edges=[[0, V["case_h"]/2, V["front_z"]]], distance="edge_ch", name="Shell front chamfer")
cbox("Pocket block","PocketTool","pocket_w","pocket_h","lip_gap + floor_z + 1","0","0","-floor_z - 1")
round_z("Pocket corners","PocketTool","pocket_w","pocket_h",-8,"glass_r + glass_gap")
cut("Glass pocket","Shell","PocketTool")
cbox("Window","", "view_w + 2*view_margin","view_h + 2*view_margin","lip_t + 2","0","view_dy","lip_gap - 1", operation="cut", targets=["Shell"])
wx, wy = num("view_w/2 + view_margin"), num("view_h/2 + view_margin")
c("solid.chamfer", body="Shell", edges=[[wx,V["view_dy"],V["front_z"]],[-wx,V["view_dy"],V["front_z"]],[0,V["view_dy"]+wy,V["front_z"]],[0,V["view_dy"]-wy,V["front_z"]]], distance="edge_ch", name="Window chamfer")
box("Antenna thin wall","", "ant_win","side_margin - glass_gap - ant_wall + 1","floor_z - 4 mm + 1",["ant_x - ant_win/2","-case_h/2 + ant_wall","-floor_z - 1"], operation="cut", targets=["Shell"])
for x, y, t in CORNERS:
    cyl(f"Insert hole {t}","insert_d","insert_depth + 1",[x,y,"-floor_z - 1"],"cut","Shell")
for i in (1, 2):
    box(f"Cable slot {i}","", "cable_slot","side_margin + 4","cable_slot_h + 1",[f"cable_x{i} - cable_slot/2","case_h/2 - side_margin - 2","-floor_z - 1"], operation="cut", targets=["Shell"])
for t, x in (("RESET","btn_reset_x"),("BOOT","btn_boot_x")):
    cyl(f"{t} pin hole","2.4 mm","side_margin + 2",[x,"-case_h/2 - 1","-btn_z"],"cut","Shell",axis=[0,1,0])
box("Top vent","", "3 mm","side_margin + 2","10 mm",["-70 mm","case_h/2 - side_margin","-floor_z + 3.5"], operation="cut", targets=["Shell"])
c("solid.pattern.rectangular", features=["Top vent"], dir1=[1,0,0], count1=14, spacing1="9 mm", name="Top vents")
box("Bottom vent","", "3 mm","side_margin + 2","10 mm",["-76 mm","-case_h/2 - 1","-floor_z + 3.5"], operation="cut", targets=["Shell"])
c("solid.pattern.rectangular", features=["Bottom vent"], dir1=[1,0,0], count1=7, spacing1="9 mm", name="Bottom vents")

# ---- back plate: carries the board, the cables and the stand
cbox("Plate block","Plate","case_w","case_h","plate_t","0","0","-back_z")
round_z("Plate corners","Plate","case_w","case_h",-V["back_z"]+V["plate_t"]/2,"case_r")
c("solid.chamfer", body="Plate", edges=[[0, V["case_h"]/2, -V["back_z"]]], distance="plate_ch", name="Plate back chamfer")
cbox("Rib block","Rib","pocket_w - 2*rib_gap","pocket_h - 2*rib_gap","2.5 mm","0","0","-floor_z - 0.5")
round_z("Rib corners","Rib","pocket_w - 2*rib_gap","pocket_h - 2*rib_gap",-V["floor_z"]+.7,"glass_r + glass_gap - rib_gap")
cbox("Rib inner block","RibTool","pocket_w - 2*rib_gap - 3.2","pocket_h - 2*rib_gap - 3.2","5 mm","0","0","-floor_z - 1.5")
round_z("Rib inner corners","RibTool","pocket_w - 2*rib_gap - 3.2","pocket_h - 2*rib_gap - 3.2",-V["floor_z"]+.7,"glass_r + glass_gap - rib_gap - 1.6")
cut("Rib ring","Rib","RibTool")
c("solid.combine", target="Plate", tools=["Rib"], operation="join", name="Locating rib")
box("Rib gap at cables","", "cable_x2 - cable_x1 + cable_slot + 2","6 mm","4 mm",["cable_x1 - cable_slot/2 - 1","pocket_h/2 - 4","-floor_z"], operation="cut", targets=["Plate"])
for x, y, t in POSTS:
    cyl(f"Post boss {t}","boss_d","floor_z - post_end + 0.5",[x,y,"-floor_z - 0.5"],"join","Plate")
for x, y, t in STAND:
    cyl(f"Stand boss {t}","boss_d + 0.5","4.5 mm",[x,y,"-floor_z - 0.5"],"join","Plate")
    cyl(f"Stand insert {t}","insert_d","plate_t + 4 mm - 1.2 mm + 1",[x,y,"-back_z + 1.2"],"cut","Plate")
    cyl(f"Stand screw hole {t}","screw_d","3 mm",[x,y,"-back_z - 1"],"cut","Plate")
for i in (1, 2):
    box(f"Cable anchor {i}","", "6 mm","7 mm","4.1 mm",[f"cable_x{i} - 3","case_h/2 - 17","-floor_z - 0.5"], operation="join", targets=["Plate"])
    box(f"Tie tunnel {i}","", "8 mm","4 mm","2 mm",[f"cable_x{i} - 4","case_h/2 - 15.5","-floor_z"], operation="cut", targets=["Plate"])
for x, y, t in [(a,b,"corner "+t) for a,b,t in CORNERS] + [(a,b,"post "+t) for a,b,t in POSTS]:
    c("solid.hole", body="Plate", position=[x,y,"-back_z"], direction=[0,0,1], diameter="screw_d", type="countersink", cs_diameter="cs_d", cs_angle=90, name=f"Screw {t}")
box("Plate vent","", "3 mm","18 mm","plate_t + 2",["-46.5 mm","stand_top + 4","-back_z - 1"], operation="cut", targets=["Plate"])
c("solid.pattern.rectangular", features=["Plate vent"], dir1=[1,0,0], count1=11, spacing1="9 mm", name="Plate vents")

# ---- desk stand: one hollow triangle, printed on its side
c("sketch.create", plane="YZ", name="Stand profile", offset="-stand_w/2")
c("sketch.line", closed=True, points=[["stand_top","-back_z"],["foot_y","-back_z"],["foot_y + foot_len*cos(tilt)","-back_z - foot_len*sin(tilt)"]])
c("sketch.finish")
c("solid.extrude", distance="stand_w", operation="new", name="Stand block", body_name="Stand")
cy = (V["stand_top"]+V["foot_y"]*2+V["foot_len"]*.42)/3; cz = -V["back_z"]-V["foot_len"]*.3
c("solid.shell", body="Stand", faces=[[V["stand_w"]/2,cy,cz],[-V["stand_w"]/2,cy,cz]], thickness="stand_t", name="Stand hollow")
for x, y, t in STAND:
    cyl(f"Driver hole {t}","7.5 mm","foot_len",[x,y,"-back_z - stand_t - foot_len"],"cut","Stand")
    c("solid.hole", body="Stand", position=[x,y,"-back_z - stand_t"], direction=[0,0,1], diameter="screw_d", type="countersink", cs_diameter="cs_d", cs_angle=90, name=f"Stand screw {t}")

for b, col in (("Shell","#2f353d"),("Plate","#59636e"),("Stand","#c8742c")):
    c("appearance.assign", bodies=[b], color=col)
here = os.path.dirname(os.path.abspath(__file__))
json.dump({"commands": C}, open(os.path.join(here, "enclosure.build.json"), "w"), indent=1)
print(len(C), "steps;", {k: round(V[k],2) for k in ("case_w","case_h","floor_z","back_z","front_z","col_x","col_y","table_h","foot_y")})
