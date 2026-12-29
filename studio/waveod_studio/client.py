"""waveod Studio's backing track from your own programs, on the same computer and as the same user, while Studio is
open with "Let other programs control it" switched on in the backing track overlay.

    from waveod_studio import client

    studio = client.connect()
    song = studio.song_import('my song.mp3')          # its id
    studio.song_open(song)
    studio.song_play(True)

The methods are Studio's operations of the same names (docs/studio_api.md), with their arguments and results. None
of them can delete a song or install anything.
"""
import os

from waveod_studio.assistant import bridge
from waveod_studio.i18n import tr

DOOR = 'backing.json'
TIMEOUT = 60
IMPORT_TIMEOUT = 330            # a little more than Studio waits for its window


class Studio:
    def _call(self, method, params=None, timeout=TIMEOUT):
        return bridge.call(method, params, timeout, name=DOOR, closed=tr('py.backing_no_studio'))

    def songs(self):
        return self._call('songs')

    def song_open(self, id):
        return self._call('song_open', dict(id=id))

    def song_info(self):
        return self._call('song_info')

    def song_import(self, path):
        return self._call('song_import', dict(path=os.path.abspath(os.fspath(path))), IMPORT_TIMEOUT)

    def song_split(self, id, model=None):
        """starts splitting (the separation tool must be installed); follow song_state()['split']"""
        return self._call('song_split', dict(id=id, model=model))

    def song_split_cancel(self):
        return self._call('song_split_cancel')

    def song_parts(self, changes):
        return self._call('song_parts', dict(changes=changes))

    def song_settings(self, gain_db=None, region=None, repeat=None):
        return self._call('song_settings', dict(gain_db=gain_db, region=region, repeat=repeat))

    def song_state(self):
        return self._call('song_state')

    def song_play(self, on=True):
        return self._call('song_play', dict(on=on))

    def song_stop(self):
        return self._call('song_stop')

    def song_seek(self, pos):
        return self._call('song_seek', dict(pos=pos))


def connect():
    """the running Studio; ConnectionError when it is not open or other programs are not let in"""
    studio = Studio()
    studio._call('hello', timeout=5)
    return studio
