"""Effect modules: the pedal's library (protocol 5) and the community's (wvlib)."""
import os
from waveod_studio import vault
from waveod_studio import wvlib as WL
from waveod_studio import wvstore
from waveod_studio.api.base import Host
from waveod_studio.api.files import file_types
from waveod_studio.api.views import module_view
from waveod_studio.i18n import tr


class LibraryOps(Host):
    def library(self):
        """the effect modules on the pedal: dict(capacity, used (bytes of the packed library), modules=[...])"""
        self._lib_cache = None                      # the screen asks for it: read it from the pedal
        return self._long(tr('py.task_lib_read'), lambda p, prog: self._library(p, prog), unit='KB')

    def wvlib_list(self, q='', menu=''):
        """the community library's effects (wvstore.list_effects, normalised): dict(total, menus, items). Network
        only: it never touches the pedal, so it does not wait for the port's lock."""
        try:
            return wvstore.list_effects(q=str(q or ''), menu=str(menu or ''))
        except wvstore.StoreError as e:
            raise RuntimeError(str(e)) from None

    def wvlib_preview(self, slug, file=''):
        """an effect of the library, checked the way the pedal checks it (wvlib.describe), nothing written: the
        module's view plus slug, file (its name in the library), source (the library's mark) and error (why the
        ELF is unusable, and then the rest is absent)"""
        slug = str(slug)
        name = str(file or '') or '%s.elf' % slug
        try:
            elf = wvstore.download(slug)
        except wvstore.StoreError as e:
            return dict(slug=slug, file=name, error=str(e))
        try:
            m = WL.describe(elf)
        except WL.LibraryError as e:
            return dict(slug=slug, file=name, error=str(e))
        self._remember(slug, elf)
        return dict(module_view(m), slug=slug, file=name, source='wvlib', error='')

    def wvlib_install(self, slug):
        """the library's effect in the pedal's library (one with the same id is replaced), from the last preview
        or downloaded again: dict(library, module)"""
        slug = str(slug)
        try:
            elf = self._wvlib.get(slug)
            if elf is None:
                elf = wvstore.download(slug)
            m = WL.describe(elf)
        except wvstore.StoreError as e:
            raise RuntimeError(str(e)) from None
        except WL.LibraryError as e:
            raise RuntimeError(str(e)) from None
        self._remember(slug, elf)
        return dict(library=self._install_elfs([elf]), module=module_view(m))

    def _remember(self, slug, elf):
        """keep the last four ELFs previewed: the one already there is refreshed, the oldest is dropped"""
        self._wvlib.pop(slug, None)
        self._wvlib[slug] = elf
        while len(self._wvlib) > 4:
            self._wvlib.pop(next(iter(self._wvlib)))

    def pick_modules(self):
        """module files (.elf) the user picks, read: [dict(path, file, ...module, error)] or None when cancelled"""
        paths = self._ask_path(False, file_types('module'), 'modules', many=True)
        if not paths:
            return None
        out = []
        for path in paths:
            try:
                with open(path, 'rb') as f:
                    m = WL.describe(f.read())
                out.append(dict(module_view(m), path=path, file=os.path.basename(path), error=''))
            except (OSError, WL.LibraryError) as e:
                out.append(dict(path=path, file=os.path.basename(path), error=str(e)))
        return out

    def install_modules(self, paths):
        """module files added to the pedal's library (one with the same id is replaced); the library afterwards"""
        elfs = []
        for path in paths:
            with open(path, 'rb') as f:
                elfs.append(f.read())
        return self._install_elfs(elfs)

    def _install_elfs(self, elfs):
        """module ELFs added to the pedal's library (one with the same id is replaced); the library afterwards"""

        def go(p, prog):
            lib = self._lib_now(p, prog)
            for elf in elfs:
                try:                                # refused before anything is written
                    WL.check_protocol(lib.add(elf), (self._info or {}).get('protocol'))
                except WL.LibraryError as e:
                    raise RuntimeError(str(e)) from None
            p.write_library(lib.pack(), lambda d, t: prog(d // 1024, t // 1024))
            return self._written(p, lib)
        return self._long(tr('py.task_lib_write'), go, unit='KB')

    def remove_modules(self, ids):
        """modules taken out of the pedal's library; the library afterwards"""
        ids = [int(i) for i in ids]

        def go(p, prog):
            lib = self._lib_now(p, prog)
            gone = [m for m in (lib.find(i) for i in ids) if m]
            for m in gone:                                  # every copy before any removal
                vault.save('module', m.id, m.name, WL.Library([m]).pack())
            lib = WL.Library(list(lib))                  # the cached one stays as the pedal has it
            for i in ids:
                lib.remove(i)
            p.write_library(lib.pack(), lambda d, t: prog(d // 1024, t // 1024))
            return self._written(p, lib)
        return self._long(tr('py.task_lib_write'), go, unit='KB')

    def _lib_now(self, p, prog=None):
        """the pedal's library: the one last read while the pedal still has it (same size and crc), else read"""
        info = p.library_info()
        c = self._lib_cache
        if c and c[0] == (info['total'], info['crc']):
            return c[1]
        lib = p.library((lambda d, t: prog(d // 1024, t // 1024)) if prog else None)
        self._lib_cache = ((info['total'], info['crc']), lib)
        return lib

    def _written(self, p, lib):
        # what was just written is the library now: no need to read it back
        info = p.library_info()
        self._lib_cache = ((info['total'], info['crc']), lib)
        return self._library(p)

    def _library(self, p, prog=None):
        lib = self._lib_now(p, prog)
        info = p.library_info()
        return dict(capacity=info['capacity'], used=len(lib.pack()) if len(lib) else 0,
                    modules=[module_view(m) for m in lib])
