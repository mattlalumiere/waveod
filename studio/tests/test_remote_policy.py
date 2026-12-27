"""Which operations a phone may call (specs/010-remote-service/contracts/remote-api.md). Every operation of the API is
in one of the lists here, so a new one is not open to phones, or closed to them, by accident. No pedal.
python tests/test_remote_policy.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from waveod_studio.api.registry import SUBJECTS                             # noqa: E402
from waveod_studio.remote import policy                                     # noqa: E402

REFUSED = """
assistant_app assistant_apply assistant_cancel assistant_cancel_sign_in assistant_connect assistant_disconnect
assistant_local assistant_local_cancel assistant_local_progress assistant_local_remove assistant_local_server
assistant_local_setup assistant_models assistant_offered assistant_open assistant_patches assistant_progress
assistant_save assistant_service assistant_set_key assistant_sign_in assistant_start assistant_status
assistant_themes backup bench_module bench_stamp cancel_task cancel_update capture_delete capture_preview drum_empty
drum_import dump_flash erase export_preset favorite_delete favorite_export favorite_import firmware_info import_pack
import_preset install_modules ir_delete ir_preview latency level_apply level_measure level_plan level_undo
level_undo_info measure_latency memory memory_usage midi_preview nam_preview open_url pack_plan perf_bench
perf_profile pick_backup pick_bench_module pick_dump pick_firmware pick_ir pick_midi pick_modules pick_nam
pick_preset prefs reamp_begin reamp_chunk reamp_end reamp_gain reamp_info reamp_play reamp_region reamp_seek
reamp_state remote_device_remove remote_device_set remote_pair_answer remote_pair_cancel remote_pair_start
remote_pair_state remote_set remote_status remove_modules rename_ir restore set_language set_prefs t3k_begin
t3k_cancel t3k_fetch t3k_open t3k_show t3k_state theme_derive theme_install theme_open theme_palettes theme_pedal
theme_picture theme_preview theme_preview_end theme_problems theme_read theme_remove theme_save undo_erase
update_check update_download_firmware update_firmware vault_list vault_restore write_capture write_clone_fit
write_ir write_nam wvlib_install wvlib_list wvlib_preview
""".split()

failed = 0


def check(cond, what):
    global failed
    print('%s  %s' % ('ok  ' if cond else 'FAIL', what))
    failed += not cond


def main():
    ops = {n for s in SUBJECTS.values() for n in s}
    open_, shut = set(policy.EDIT), set(REFUSED)
    check(policy.PLAY <= policy.EDIT, 'edit includes play')
    check(not open_ & shut, 'nothing is both: %s' % sorted(open_ & shut))
    check(ops == open_ | shut, 'every operation is decided: %s' % sorted(ops ^ (open_ | shut)))
    for name in sorted(shut) + ['_call', '_close', '__class__', 'nothing']:
        if policy.allowed('play', name, []) or policy.allowed('edit', name, []):
            check(False, '%s can be called' % name)
    check(not policy.allowed('other', 'status', []), 'an unknown level may do nothing')
    check(not policy.allowed('play', 'edit', [11, 0]) and policy.allowed('edit', 'edit', [11, 0])
          and policy.allowed('play', 'edit', [1, 0]), 'saving through edit() needs the edit level')
    check(not policy.allowed('play', 'set_settings', [{'standby': 1}])
          and not policy.allowed('edit', 'set_settings', [{'usb_mode': 0}]), 'settings, never the USB mode')
    for op in (1, 2):
        check(not policy.allowed('play', 'eq_profiles', [op, 0]), 'play: eq_profiles %d' % op)
    print('%d failed' % failed)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
