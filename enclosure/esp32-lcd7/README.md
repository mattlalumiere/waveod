# Wedge enclosure for the Waveshare ESP32-S3-Touch-LCD-7 (waveod box)

A slim, bevelled case for the 7 inch touch board, Rev 1.2. The glass sits recessed in a thin rim, and the 15 degree tilt
is part of the case. The base holds a battery and the wiring in a grid. Nothing has been printed yet: print the fit test
first.

| Part | Size as printed (mm) | Time | Filament |
|---|---|---|---|
| `1_body`: bevelled wedge | 201.4 x 119.2 x 44.6 | 1 h 55 | 67 g |
| `2_base`: board columns, grid, wire guides, cable anchors | 181.3 x 101.6 x 26.3 | 1 h 46 | 51 g |
| `3_battery_corners`: 4 corners for the grid | 8 x 8 x 11 each | about 13 min | 2 g |
| `fit_1` to `fit_4`: fit test | up to 136 x 76 | 2 h 04 | 38 g |

Assembled: 201.4 mm wide, 117.3 mm deep, about 18 mm high at the front and 48 mm at the rear.

## 1. Battery: read this first

These facts come from Waveshare's instructions and schematic:

- Use **one** 3.7 V lithium cell of **2000 mAh or less** (Waveshare's limit), with a PH2.0 plug.
- Buy a cell with a **built-in protection circuit**. The schematic shows no protection against deep discharge or a
  reversed plug.
- **Check the plug's polarity against the board before you connect it.** The schematic has pin 1 as ground and pin 2 as
  battery plus. Battery sellers do not all wire the plug the same way.
- The board charges the cell from the socket marked **UART1**, at about 580 mA by the schematic. Check that your cell
  allows that charge current.
- On battery, the board makes its own 5 V. The pedal's USB socket is on that same 5 V line. How much current it can give
  a pedal is not stated, so test it with your pedal.
- The schematic shows no battery switch. Add a small switch in the battery lead, or unplug the cell, to turn the box off.
- Expect roughly 2.5 to 3 hours from 2000 mAh. This assumes the board's stated 5 V 450 mA, with nothing for the pedal.

The battery space is made for a flat cell up to **50 x 34 x 10 mm**. Larger cells need the corners in other grid squares.
Keep the thickness at 10 mm or less, because the board's connectors are about 3.4 mm above that. Never squeeze a pouch
cell, and never put a screw or cable tie across it. Replace a cell that is swollen or dented.

## 2. Measure first

The sizes come from Waveshare's drawing and 3D model, not from your board. If one differs, change the parameter
(section 7) before printing.

| Check | Expected (mm) | Parameter |
|---|---|---|
| Glass width and height | 192.96 x 110.76 | `glass_w`, `glass_h` |
| Front of the glass to the end of the brass M3 posts | 16.5 | `post_end` |
| M3 post spacing, middle to middle | 126.20 x 65.65 | `post_xr` + `post_xl`, `post_yt` + `post_yb` |
| Usable thread in the brass posts | at least 4 | screw length |
| Thickness of your USB cables | 5 or less | `cable_slot` (cable + 1.4) |
| USB-C plug body beyond the socket | 22 or less, straight plug | use a right-angle plug if longer |

The 3D model leaves out the brass posts. Their 8 mm length comes from the drawing only, so `post_end` matters most: it
sets how deep the glass sits.

## 3. Fit test

| Piece | Test |
|---|---|
| `fit_3_hole_frame` | Lay it on the four posts. All four M3 screws should start by hand. The notch marks the upper right, seen from the front. |
| `fit_1_body_corner` | Set it round the upper right corner of the glass. There should be a thin, even gap. |
| `fit_2_base_corner` | Screw it to the upper right post, then to the body corner through an insert. The glass should sit about 0.8 mm below the rim. |
| `fit_4_front_hook` | Slide the hook over the sloping wall. It should go in by hand without rattling much. |

The hook has the steepest unsupported slope (60 degrees), so its underside may print rough. File it if it binds.
Also press one battery corner into the grid of the finished base. If it is loose or too tight, change `clip_fit` and print the corners
again.

## 4. Print settings

X1C or P1S, 0.4 mm nozzle, PETG, textured PEI plate. The `print` files already lie the right way: the body face down, the
base flat.

| Setting | Value |
|---|---|
| Layer height | 0.20 mm |
| Walls | 4 |
| Infill | 20% gyroid |
| Supports | off |
| Brim | only if a corner of the body lifts |

Do not use carbon fibre or metal filled filament: it can weaken the Wi-Fi. PLA can soften in a hot car or stage sun.
A second colour for the base gives the thin line of colour shown in the pictures.

## 5. Hardware

| Quantity | Item | Use |
|---|---|---|
| 6 | M3 x 10 countersunk screws | 4 board, 2 body |
| 2 | M3 x 5.7 heat-set inserts (4.0 mm hole) | rear corners of the body |
| 2 | small cable ties, up to 3.6 mm wide | USB cable strain relief |
| 1 or 2 | thin hook-and-loop straps, up to 7 mm wide | over the battery, through the tunnels under the grid |
| 2 | hook-and-loop or Dual Lock strips | under the base, clear of the vents and screws |

## 6. Assembly

1. Press the two inserts into the rear corners of the body, from below. Let them cool.
2. Press four battery corners into the grid so that they just touch the cell, without squeezing it. Pass the strap through
   the tunnels, lay the cell in and close the strap loosely. Run the battery lead along the two slotted guides left of the grid.
3. Lay the board face down on a soft folded cloth. Check that the small slide switch at its lower edge is at **UART1**.
4. Lower the body over the board, face down. The wide ribbon cable of the display goes to the high, rear side.
5. Plug in the USB cables. Seen from the front they are on the right: the **upper socket, UART1, is power**; the
   **lower socket, USB, is the pedal**. Lay both cables in the rear slots.
6. Hold the base beside the body. Tie each USB cable to its anchor, leaving a loose curve between the tie and the plug, and
   plug in the battery.
7. Hook the front of the base over the sloping front wall and slide it forward about 5 mm until it sits flat. Check that no wire is
   trapped.
8. Fit the four board screws through the columns, gently, then the two rear screws.

**RESET and BOOT:** push a 2 mm pin into the holes in the front edge. Seen from the front, RESET is the right one.

## 7. Change the design

Open `source/enclosure.sc` in SolidCraft 0.76 or later, change values in the parameter list, and save. Then export again.
Run these from this folder: the first line writes the export script for your machine.

```bash
python3 source/make_print_parts.py
solidcraft-cli run source/print_parts.build.json --in source/enclosure.sc --quiet
```

| Parameter | Now | What it does |
|---|---|---|
| `tilt` | 15 degrees | screen angle; 12 to 20 rebuilds, but check the inside space again |
| `deck_h` | 30 | inside depth: raise it for a thicker battery |
| `side_margin`, `corner_r` | 4.2, 16 | rim width beyond the glass, outer corner radius |
| `rim_z`, `rim_ch` | 0.8, 2.4 | how far the glass is recessed, front bevel |
| `slab_d`, `bevel`, `groove` | 10, 12, 0.7 | slim side band, rear bevel, accent line |
| `glass_gap`, `wall` | 0.6, 2.8 | gap round the glass, wall thickness |
| `cell`, `rib`, `rib_h` | 10, 2, 3 | grid pitch, rib width, grid height |
| `clip_fit`, `clip_h` | 0.1, 8 | clip tightness, battery corner height |
| `guide_x`, `lead_slot` | -62, 3.4 | wire guide position, slot width for the battery lead |
| `cable_slot`, `cable_x1`, `cable_x2` | 6.4, 36, 47 | cable slot width and positions |
| `insert_d` | 4.0 | insert hole: follow your insert maker |

`source/build_enclosure.py` rebuilds the design from nothing. Running its output again replaces `enclosure.sc`, and any
change made in SolidCraft with it.

## 8. What was checked, and what was not

Checked on the computer:

- Every part is a closed, sound solid. The thinnest spot found is 1.5 mm, the roof of the cable-tie anchors.
- With Waveshare's 3D model, a 50 x 34 x 10 mm battery, two USB plugs and 5 mm cables inside, nothing overlaps. Closest
  gaps: 0.6 mm body to glass, 0.5 mm battery corner to a board connector, 3.4 mm battery to the board.
- The base, with the battery on it, goes in without hitting the body or the board: straight up, then about 5 mm forward.
- All seven print files open in Bambu Studio 02.09.02.65 at the right size and slice for the X1C and P1S without supports.
- 8 key parameters rebuild without errors at other values. The space inside was checked only at the values above.

Not checked:

- Nothing has been printed, or fitted to a real board. The grip of the corners, wire guides and hooks needs a real print.
- Heat with the case closed, above all while the battery charges. Watch the first charge, and feel the case.
- Strength when stepped on. The case is for hands, not feet.
- Real battery life, and whether the battery can run your pedal's USB.
- Wi-Fi. The battery and screws are away from the antenna (lower right, seen from the front), but the antenna sits
  directly behind the display's metal back. A metal pedalboard under that corner may weaken it.
- The STEP files were not opened in Bambu Studio; use the 3MF files.
- The case is not sealed against spilled drinks.

## Folders

| Folder | Contents |
|---|---|
| `source` | `enclosure.sc` and the scripts that build it |
| `print` | 3MF and STL files, lying as they print |
| `step` | STEP files of each part and of the assembly |
| `checks` | the script that places the board, battery and cables in the case |
| `renders` | pictures |
| `reference/waveshare` | not included: download the Rev 1.2 drawing and 3D model from Waveshare and unpack them here to run the fit check |
| `archive/flat-case` | the first design: flat case with a bolt-on stand |
