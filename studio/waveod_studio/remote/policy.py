# Author: Matt Lalumiere
"""What a paired device may call. An operation not listed here is refused, so a new Studio operation stays local
until someone adds it (studio/tests/test_remote_policy.py lists every one as allowed or left out).

play: nothing stored on the pedal changes (the pedal itself remembers a few settings its MIDI controls change).
edit: adds operations that store something the person names. Never here: deleting, restoring, importing, writing
IRs, captures or modules, firmware, flash dumps, anything with a file path or a dialog, the computer's settings and
the remote control's own."""
import math

from waveod_studio import protocol as P

PLAY = frozenset((
    'status', 'retry', 'hello', 'progress', 'meters', 'levels',
    'rig', 'block', 'catalog', 'presets', 'preset', 'compare', 'controls', 'global_controls', 'drums',
    'drum_pattern', 'favorites', 'settings', 'pedal_info', 'irs', 'clones', 'library', 'sound_catalog',
    'load', 'edit', 'drum_play', 'favorite_apply', 'block_copy', 'block_paste', 'eq_profiles',
    'live_state', 'layouts', 'layout_save', 'layout_delete', 'run_action'))

EDIT = PLAY | frozenset((
    'copy', 'move', 'rename', 'write_controls', 'write_global_controls', 'live_controls', 'set_settings',
    'favorite_save', 'favorite_rename', 'favorite_default', 'drum_rename', 'theme_use'))

# answered at once, never queued behind a call to the pedal
AT_ONCE = frozenset(('status', 'progress', 'meters', 'levels'))

SETTINGS_NEVER = frozenset(('usb_mode',))       # "2-In 2-Out" removes the MIDI port: nothing could undo it remotely


def _int(x):
    """x when it is a whole number as JSON writes one, else None (int() would turn 11.5 into EDIT_SAVE)"""
    if isinstance(x, bool):
        return None
    if isinstance(x, int):
        return x
    if isinstance(x, float) and math.isfinite(x) and x == int(x):
        return int(x)
    return None


def _settings_ok(changes):
    if not isinstance(changes, dict):
        return False
    for name, v in changes.items():
        if name == 'eq':
            if not isinstance(v, dict):
                return False
            for k in v:                         # the id sent is SETTING_EQ + k: k must stay inside the EQ
                if not (isinstance(k, str) and k.isascii() and k.isdigit() and int(k) <= 30):
                    return False
        elif name in SETTINGS_NEVER or name not in P.SETTING_IDS:
            return False
    return True


def allowed(level, name, args):
    ops = dict(play=PLAY, edit=EDIT).get(level, ())
    if name not in ops:
        return False
    if name == 'edit':
        op = _int(args[0]) if args else None
        return op is not None and (op != P.EDIT_SAVE or level == 'edit')
    if name == 'eq_profiles':
        op = _int(args[0]) if args else 0
        return op == 0 or (op in (1, 2) and level == 'edit')
    if name == 'set_settings':
        return len(args) == 1 and _settings_ok(args[0])
    return True
