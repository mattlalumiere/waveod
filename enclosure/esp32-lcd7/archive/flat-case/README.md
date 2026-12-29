# Enclosure for the Waveshare ESP32-S3-Touch-LCD-7 (waveod box)

A printed case for the 7 inch touch board, Rev 1.2. It lies flat on a pedalboard with hook-and-loop, or stands on a
desk or amp with a bolt-on stand. Not printed yet: print the fit test first.

| Part | Size (mm) | Time, X1C | Filament |
|---|---|---|---|
| `1_front_shell`: bezel and walls | 203.8 x 121.6 x 22.4 | 2 h 07 | 76 g |
| `2_back_plate`: carries the board | 203.8 x 121.6 x 7.2 | 1 h 43 | 64 g |
| `3_desk_stand`: 65 degree stand | 86 x 91 x 64 | 1 h 54 | 76 g |
| `fit_1`, `fit_2`, `fit_3`: fit test | up to 136 x 76 | 58 min | 24 g |

The assembled case is 203.8 x 121.6 x 25.6 mm without the stand.

## 1. Measure first

The board sizes come from Waveshare's drawing and 3D model, not from your board. Check these with calipers. If one
differs, change the parameter (section 6) before printing.

| Check | Expected | Parameter |
|---|---|---|
| Glass width and height | 192.96 x 110.76 | `glass_w`, `glass_h` |
| Front of the glass to the end of the brass M3 posts | 16.5 | `post_end` |
| Front of the glass to the top of the tallest white connector | 18.4 | `comp_depth` |
| M3 post spacing, middle to middle | 126.20 x 65.65 | `post_xr` + `post_xl`, `post_yt` + `post_yb` |
| Usable thread in the brass posts | at least 4 | screw length |
| Thickness of your USB cables | 5 or less | `cable_slot` (cable + 1.4) |
| USB-C plug body beyond the socket | 22 or less, straight plug | use a right-angle plug if longer |

The 3D model leaves out the brass posts. Their 8 mm length comes from the drawing only, so `post_end` matters most.

## 2. Fit test

Print the three `fit_` files and try them on the board:

1. **Hole frame:** lay it on the four brass posts. All four M3 screws should start by hand. The small notch marks the
   upper right, seen from the front.
2. **Shell corner:** set it over the upper right corner of the glass. The glass should drop in without force, with a
   thin even gap, and the bezel should not touch it when the corner rests on the plate corner.
3. **Plate corner:** one M3 screw should pull it onto the upper right post. Press a heat-set insert into the shell
   corner and screw the two corners together. Lay your cables in the slots.

| Result | Change |
|---|---|
| Glass tight or loose | `glass_gap` |
| Insert loose or splits the corner | `insert_d`, to your insert maker's hole size |
| Bezel touches the glass | raise `lip_gap`, and check `post_end` |

## 3. Print settings

X1C or P1S, 0.4 mm nozzle, PETG, textured PEI plate. The `print` files already lie the right way.

| Setting | Value |
|---|---|
| Layer height | 0.20 mm |
| Walls | 4 |
| Infill | 20% gyroid |
| Supports | off |
| Brim | only if a corner of the shell lifts |

PLA also fits, but can soften in a hot car or in stage sun. Do not use carbon fibre or metal filled filament: it can
weaken the Wi-Fi.

## 4. Hardware

| Quantity | Item | Use |
|---|---|---|
| 12 | M3 x 10 countersunk screws | 4 board, 4 case, 4 stand |
| 8 | M3 x 5.7 heat-set inserts (4.0 mm hole) | 4 shell corners, 4 back plate |
| 2 | small cable ties, 2.5 to 3.6 mm wide | cable strain relief |
| 2 | hook-and-loop or Dual Lock strips, 25 x 90 mm | pedalboard |
| 4 | small stick-on rubber feet | under the stand |

## 5. Assembly

1. Press four inserts into the shell corners, and four into the inside of the back plate (the bosses nearest the
   middle). Let them cool.
2. Lay the board face down on a soft cloth. Put the back plate on the four brass posts, cable slots at the same end as
   the wide ribbon cable, and fix it with four screws. Tighten gently.
3. Check that the small slide switch at the board's lower edge is at **UART1**, so the
   power socket can also install firmware.
4. Plug in both cables. Seen from the front they are on the right:
   - **upper socket, marked UART1: power** (5 V)
   - **lower socket, marked USB: the pedal**
5. Curve both cables up to the slots and tie each to its anchor. Leave a little slack at the plugs.
6. Turn the board and plate over so the screen faces up. Lower the shell over them, cables in the slots, then fit the
   four corner screws from the back.

**Pedalboard:** stick the strips upright on the back, near the left and right edges. They fit between the board screws
and the corner screws, so every screw stays reachable.

**Desk or amp:** screw the stand to the middle of the back, with the screwdriver through the holes in its rear face.
Remove the strips or leave them: the stand does not touch them.

**RESET and BOOT:** push a 2 mm pin or straightened paper clip into the holes in the lower edge. Seen from the front,
RESET is the right one. The SD card, battery and white connectors are only reachable with the case open.

## 6. Change the design

Open `source/enclosure.sc` in SolidCraft 0.76 or later, change values in the parameter list, and save. Then export
all parts again. Run these from this folder: the first line writes the export script for your machine.

```bash
python3 source/make_print_parts.py
solidcraft-cli run source/print_parts.build.json --in source/enclosure.sc --quiet
```

| Parameter | Now | What it does |
|---|---|---|
| `glass_gap` | 0.6 | gap round the glass |
| `lip_gap`, `lip_t` | 0.5, 2.4 | air between bezel and glass; bezel thickness |
| `view_margin` | 3 | window edge beyond the picture |
| `side_margin` | 5.4 | case edge beyond the glass; keep 5 or more for the inserts |
| `rear_clear` | 1.1 | air behind the tallest connector |
| `plate_t` | 3.2 | back plate thickness |
| `screw_d`, `cs_d`, `insert_d` | 3.4, 6.6, 4.0 | screw hole, screw head, insert hole |
| `cable_slot`, `cable_x1`, `cable_x2` | 6.4, 79.5, 89 | cable slot width and positions |
| `tilt`, `foot_len` | 65 degrees, 95 | stand angle (50 to 75 tested) and foot length |
| `ant_wall` | 1.8 | wall thickness beside the antenna |

`source/build_enclosure.py` rebuilds the design from nothing. Running its output again replaces `enclosure.sc`, and any
change made in SolidCraft with it.

## 7. What was checked, and what was not

Checked on the computer:

- All parts are closed, sound solids.
- With Waveshare's 3D model inside, nothing overlaps. Closest gaps: 0.5 mm bezel to glass, 1.1 mm back plate to the
  white connectors, 0.7 mm cable to slot (5 mm cable).
- Every part opens in Bambu Studio 02.09.02.65 at the right size and slices for the X1C without supports. The shell and back
  plate were also sliced for the P1S.
- 11 key parameters rebuild without errors at other values. The clearance check was run only at the
  values above.
- On the stand, by calculation, it takes about 5 N at the top of the picture or 7 N at its side to tip the case. This
  assumes a 250 g board, which was not weighed.

Not checked:

- Nothing has been printed or fitted to a real board.
- The STEP files were not opened in Bambu Studio; use the 3MF files.
- Heat inside the closed case, strength when stepped on, and grip of the inserts.
- Wi-Fi. The case keeps metal and thick walls away from the antenna (lower right, seen from the front). The antenna
  still sits directly behind the display's metal back, which is how the board is made. Compare the Wi-Fi in and out of the
  case. On a pedalboard, a metal board or pedal next to that corner may weaken it.
- The case is not sealed against spilled drinks.

## Folders

| Folder | Contents |
|---|---|
| `source` | `enclosure.sc` and the scripts that build it |
| `print` | 3MF and STL files, lying as they print |
| `step` | STEP files of each part and of the assembly |
| `checks` | the script that places the board model in the case |
| `renders` | pictures |
| `reference/waveshare` | not included: download the Rev 1.2 drawing and 3D model from Waveshare and unpack them here to run the fit check |
