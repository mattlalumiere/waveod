# Author: Matt Lalumiere
"""A custom theme's record as the pedal keeps it (src/fw/wv_theme.h, protocol 31): the built-in theme it starts
from, a name and one RGB colour per place of the palette. The pedal only stores and shows these; waveod Studio is
where they are made."""
import struct

PLACES = 8                          # themes the pedal holds
FIRST = 128                         # the pedal's theme setting holds FIRST + place
NAME_MAX = 17
BASES = 7                           # the built-in themes (enum theme_id)
ROLES, MENUS, HUES = 26, 16, 6
# the colours in the record's order: (group, how many)
GROUPS = (('roles', ROLES), ('bright', MENUS), ('dim', MENUS), ('ink', HUES), ('edge', HUES))
COLOURS = sum(n for _, n in GROUPS)
SIZE = 3 + NAME_MAX + 3 * COLOURS


def pack(name, base, colours):
    """the record of a theme; colours = {group: [0xRRGGBB, ...]} as GROUPS"""
    nb = name.encode('latin-1', 'replace')[:NAME_MAX]
    if not nb or not 0 <= base < BASES or any(len(colours[g]) != n for g, n in GROUPS):
        raise ValueError('not a theme')
    body = b''.join(struct.pack('>I', c)[1:] for g, _ in GROUPS for c in colours[g])
    return bytes((1, base, len(nb))) + nb.ljust(NAME_MAX, b'\0') + body


def unpack(record):
    """(name, base, {group: [colour, ...]}) of a record"""
    if len(record) != SIZE or record[0] != 1 or record[1] >= BASES or not 1 <= record[2] <= NAME_MAX:
        raise ValueError('not a theme')
    name = bytes(record[3:3 + record[2]]).decode('latin-1')
    at, colours = 3 + NAME_MAX, {}
    for group, n in GROUPS:
        colours[group] = [int.from_bytes(record[at + 3 * i:at + 3 * i + 3], 'big') for i in range(n)]
        at += 3 * n
    return name, record[1], colours
