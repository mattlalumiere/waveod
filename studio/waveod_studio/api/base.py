"""What a subject of the API may use of its host (webapp.Api, which implements these)."""


class Host:
    _progress = None                                # the long task under way: dict(label, done, total, unit)

    def _call(self, fn):
        """fn(pedal) with the pedal's lock held; raises with a message when the pedal is away"""
        raise NotImplementedError

    def _long(self, label, fn, unit='presets'):
        """_call of fn(pedal, progress(done, total)), shown in the page's progress box"""
        raise NotImplementedError

    def _lib_now(self, p, prog=None):
        """the pedal's effect library (api/library.py)"""
        raise NotImplementedError

    def _ask_path(self, save, types, kind, name='', many=False):
        """a file dialog; the path (many: the paths) or None"""
        raise NotImplementedError

    def _editors_dir(self):
        """the folder of the blocks' own editors kept on this computer (editors.py)"""
        raise NotImplementedError

    def _editors_run(self):
        """whether an editor that came in an effect package runs on this system"""
        raise NotImplementedError
