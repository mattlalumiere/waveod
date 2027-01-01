// The backing track: a song played on the pedal's USB playback 1 / 2, outside its effects
// (waveod_studio/api/backing.py). The page decodes the file (any format the window reads), at 44.1 kHz stereo, and
// sends 16-bit samples; Studio keeps the song and plays it. The overlay (BackingPanel.svelte) opens from the status
// bar on every screen, and the song goes on when it is closed. The window also reads the files other programs ask
// for by path (song_import), so there is one way of reading songs: that is why the state is watched all the time.

import { errorText, type Backend } from './api';
import { t } from './i18n.svelte';
import { studio } from './store.svelte';
import { reamp } from './reamp.svelte';
import type { DemoSong, PartChange, SeparatorInfo, Song, SongList, SongSettings, SongState, SongWanted } from './types';

export const RATE = 44100;
const MAX_SECONDS = 15 * 60;                // library.py MAX_MINUTES
const CHUNK = 1 << 17;                      // frames per piece sent (512 KB)
const FAST_MS = 150, SLOW_MS = 1000;        // while playing or open; watching otherwise

/** a sound file (or its bytes) at 44.1 kHz: its left and right */
async function decode(bytes: ArrayBuffer): Promise<[Float32Array, Float32Array]> {
  const buf = await new OfflineAudioContext(2, 1, RATE).decodeAudioData(bytes);
  const left = buf.getChannelData(0);
  return [left, buf.numberOfChannels > 1 ? buf.getChannelData(1) : left];
}

/** frames [from, to) as base64 of little-endian 16-bit, left and right in turn */
function pack(left: Float32Array, right: Float32Array, from: number, to: number): string {
  const out = new Int16Array((to - from) * 2);
  for (let i = from, k = 0; i < to; i++, k += 2) {
    out[k] = Math.max(-32768, Math.min(32767, Math.round(left[i] * 32768)));
    out[k + 1] = Math.max(-32768, Math.min(32767, Math.round(right[i] * 32768)));
  }
  const u8 = new Uint8Array(out.buffer);
  let s = '';
  for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode(...u8.subarray(i, i + 0x8000));
  return btoa(s);
}

const stem = (name: string) => name.replace(/\.[^.]*$/, '');

/** what the files' names share, as the name of the song they are the parts of */
export function songName(names: string[]): string {
  const stems = names.map(stem);
  let p = stems[0] ?? '';
  for (const s of stems) while (p && !s.startsWith(p)) p = p.slice(0, -1);
  p = p.replace(/[\s\-_.([]+$/, '');
  return p.length >= 3 ? p : stems[0] ?? '';
}

class Backing {
  open = $state(false);
  list = $state<SongList>({ songs: [], total: 0 });
  song = $state<Song | null>(null);
  st = $state<SongState | null>(null);
  loading = $state<number | null>(null);    // 0..1 while a song is decoded and sent
  info = $state<SeparatorInfo | null>(null);    // the separation tool, read while the overlay shows
  view = $state<'song' | 'tool' | 'demos' | 'maker'>('song');     // what the overlay's right side shows
  demos = $state<DemoSong[]>([]);           // the songs that can be downloaded, read while they show
  private started = false;
  private rev = -1;
  private pending = 0;                      // changes on their way: what is read meanwhile would be older
  private waiting = new Map<string, () => Promise<void>>();     // the latest value of each slider not yet sent
  private sending = new Set<string>();
  private reading = '';                     // the token of the file being read for another program
  private adding = false;                   // a downloaded demo song is being read

  get playing() { return !!this.st?.playing; }

  /** watch Studio's player for as long as the window is open */
  start() {
    if (this.started) return;
    this.started = true;
    const tick = async () => {
      await this.poll();
      setTimeout(tick, this.playing || this.open ? FAST_MS : SLOW_MS);
    };
    void tick();
  }

  private call<T>(fn: (b: Backend) => Promise<T>): Promise<T> {
    return studio.direct(fn);
  }

  private async poll() {
    try {
      const s = await this.call((b) => b.songState());
      this.take(s);
      if (s.wanted && this.reading !== s.wanted.token) void this.fetchWanted(s.wanted);
      if (s.demo?.state === 'ready' && !this.adding) void this.addDemo(s.demo.id);
      if (s.rev !== this.rev && !this.pending && this.loading === null) {
        await this.refresh(s.rev);
      }
      if (this.open && (!this.info || this.info.job?.state === 'running')) await this.readTool();
    } catch { /* the next tick */ }
  }

  private take(s: SongState) {
    const was = this.st;
    if (was?.playing && !s.playing && s.reason) studio.say(s.reason, 'error');
    this.st = s;
  }

  private async refresh(rev: number) {
    const list = await this.call((b) => b.songs());
    const song = await this.call((b) => b.songInfo());      // reads only: loading here could undo a pick
    if (this.pending) return;
    this.list = list;
    this.song = song;
    this.rev = rev;
    if (this.view === 'demos') await this.readDemos();
  }

  toggle() {
    if (this.open) this.close();
    else {
      reamp.open = false;                   // they share the corner
      this.open = true;
      this.info = null;                     // read again: it may have changed meanwhile
      void this.poll();
    }
  }

  /** the song goes on; a solo is only for while the overlay shows */
  close() {
    this.open = false;
    const solo = this.song?.parts.filter((p) => p.solo) ?? [];
    if (solo.length) void this.parts(solo.map((p) => ({ key: p.key, solo: false })));
  }

  private fail(e: unknown) {
    studio.say(errorText(e), 'error');
  }

  async pick(id: string) {
    this.view = 'song';
    try {
      this.song = await this.call((b) => b.songOpen(id));
      await this.poll();
    } catch (e) {
      this.fail(e);
    }
  }

  /** one file is a song; several opened together are one song with a part each */
  async load(files: File[]) {
    if (!files.length || this.loading !== null) return;
    this.loading = 0;
    let name = files[0].name;
    try {
      const sorted = [...files].sort((a, b) => a.name.localeCompare(b.name));
      const sounds: [Float32Array, Float32Array][] = [];
      for (const [n, f] of sorted.entries()) {
        name = f.name;
        const x = await decode(await f.arrayBuffer());
        if (x[0].length > MAX_SECONDS * RATE) throw new Error(t('py.backing_too_long', { minutes: MAX_SECONDS / 60 }));
        sounds.push(x);
        this.loading = ((n + 1) / sorted.length) * 0.5;
      }
      const id = await this.send(sorted.map((f) => f.name), sounds);
      if (id) this.song = await this.call((b) => b.songOpen(id));
    } catch (e) {
      studio.say(e instanceof DOMException ? t('backing.decode_error', { name }) : errorText(e), 'error');
    } finally {
      this.loading = null;
      await this.poll();
    }
  }

  /** the decoded files to Studio: the new song's id, or null when the person gave up */
  private async send(names: string[], sounds: [Float32Array, Float32Array][], demo?: DemoSong): Promise<string | null> {
    const group = names.length > 1
      ? { name: demo?.name ?? songName(names), demo: demo?.id, files: names.map((n, i) => ({ name: n, frames: sounds[i][0].length })), pad: !!demo }
      : null;
    const total = sounds.reduce((n, x) => n + x[0].length, 0);
    let sent = 0;
    let done: { id: string } | null = null;
    for (const [n, [left, right]] of sounds.entries()) {
      let begun = await this.call((b) => b.songBegin(names[n], left.length, group));
      if (begun.differ.length) {
        const yes = await studio.ask({
          title: t('backing.differ_title'), text: t('backing.differ_text', { names: begun.differ.join(', ') }),
          actions: [{ id: 'cancel', label: t('backing.cancel') }, { id: 'pad', label: t('backing.differ_pad'), kind: 'primary' }],
        });
        if (yes !== 'pad' || !group) return null;
        group.pad = true;
        begun = await this.call((b) => b.songBegin(names[n], left.length, group));
      }
      for (let i = 0; i < left.length; i += CHUNK) {
        const to = Math.min(left.length, i + CHUNK);
        await this.call((b) => b.songChunk(pack(left, right, i, to)));
        sent += to - i;
        this.loading = 0.5 + (sent / total) * 0.5;
      }
      done = await this.call((b) => b.songEnd());
    }
    return done?.id ?? null;
  }

  /** a file another program asked for: read through Studio, decoded here like any other */
  private async fetchWanted(w: SongWanted) {
    if (this.loading !== null) return;          // after the one being opened: the next tick asks again
    this.reading = w.token;
    this.loading = 0;
    let id = '', error = '';
    try {
      const bytes = new Uint8Array(w.size);
      let at = 0;
      for (;;) {
        const r = await this.call((b) => b.songImportRead(w.token, at));
        const bin = atob(r.data);
        for (let i = 0; i < bin.length && at + i < w.size; i++) bytes[at + i] = bin.charCodeAt(i);
        at += bin.length;
        this.loading = Math.min(0.5, (at / w.size) * 0.5);
        if (!r.more || !bin.length) break;
      }
      const x = await decode(bytes.buffer);
      id = (await this.send([w.name], [x])) ?? '';
    } catch (e) {
      error = e instanceof DOMException ? t('backing.decode_error', { name: w.name }) : errorText(e);
    } finally {
      this.loading = null;
      try {
        await this.call((b) => b.songImportDone(w.token, id, error));
      } catch { /* Studio gave up waiting */ }
    }
  }

  // ---------------------------------------------------------------- the demo songs (backing/demos.py)
  async showDemos() {
    this.view = 'demos';
    await this.readDemos();
  }
  private async readDemos() {
    try {
      this.demos = await this.call((b) => b.songDemos());
    } catch (e) {
      this.fail(e);
    }
  }
  async getDemo(id: string) {
    try {
      this.take(await this.call((b) => b.songDemoGet(id)));
    } catch (e) {
      this.fail(e);
    }
  }
  async cancelDemo() {
    try {
      this.take(await this.call((b) => b.songDemoCancel()));
    } catch (e) {
      this.fail(e);
    }
  }

  /** a demo song was downloaded: its parts decoded here and kept as a song, like files opened together */
  private async addDemo(id: string) {
    if (this.loading !== null) return;          // after the one being opened: the next tick asks again
    this.adding = true;
    this.loading = 0;
    let error = '', name = '', song = '';
    try {
      const demo = (await this.call((b) => b.songDemos())).find((d) => d.id === id);
      if (!demo) throw new Error(t('py.backing_demo_none'));
      name = demo.name;
      const sounds: [Float32Array, Float32Array][] = [];
      for (const n of demo.parts.keys()) {
        const bin = atob(await this.call((b) => b.songDemoRead(id, n)));
        sounds.push(await decode(Uint8Array.from(bin, (c) => c.charCodeAt(0)).buffer));
        this.loading = ((n + 1) / demo.parts.length) * 0.5;
      }
      song = (await this.send(demo.parts, sounds, demo)) ?? '';
    } catch (e) {
      error = e instanceof DOMException ? t('backing.decode_error', { name }) : errorText(e);
    } finally {
      this.loading = null;
      try {
        await this.call((b) => b.songDemoDone(id, error));
      } catch { /* cancelled meanwhile */ }
      this.adding = false;
      this.rev = -1;                            // read the songs, and which demos are among them, again
    }
    // shown at once when that is what the person is looking at, and never over a song that plays
    if (song && this.open && this.view === 'demos' && !this.playing) await this.pick(song);
  }

  async remove(ids: string[]) {
    try {
      this.list = await this.call((b) => b.songDelete(ids));
      if (this.song && ids.includes(this.song.id)) this.song = null;
      await this.poll();
    } catch (e) {
      this.fail(e);
    }
  }

  async play(on = !this.playing) {
    try {
      const s = await this.call((b) => b.songPlay(on));
      if (s.notice) studio.say(s.notice);
      this.take(s);
    } catch (e) {
      this.fail(e);
    }
  }

  async stop() {
    try {
      this.take(await this.call((b) => b.songStop()));
    } catch (e) {
      this.fail(e);
    }
  }

  async seek(pos: number) {
    try {
      this.take(await this.call((b) => b.songSeek(Math.round(pos))));
    } catch (e) {
      this.fail(e);
    }
  }

  settings(changes: SongSettings) {
    if (!this.song) return;
    Object.assign(this.song, changes);                  // shown before Studio says so
    this.queue(Object.keys(changes).join(), (b) => b.songSettings(changes));
  }

  parts(changes: PartChange[]) {
    if (!this.song) return;
    for (const c of changes) Object.assign(this.song.parts.find((p) => p.key === c.key) ?? {}, c);
    this.queue(changes.map((c) => Object.keys(c).join('.')).join(), (b) => b.songParts(changes));
  }

  /** one change of a kind at a time; of those waiting (a slider dragged), only the latest is sent */
  private queue(kind: string, fn: (b: Backend) => Promise<Song>) {
    this.pending++;
    const run = async () => {
      try {
        const song = await this.call(fn);
        if (this.pending === 1) this.song = song;
      } catch (e) {
        this.fail(e);
        this.rev = -1;                                  // show what Studio holds again
      } finally {
        this.pending--;
      }
    };
    if (this.waiting.has(kind)) this.pending--;         // replaced
    this.waiting.set(kind, run);
    if (!this.sending.has(kind)) void this.drain(kind);
  }

  private async drain(kind: string) {
    this.sending.add(kind);
    for (let next = this.waiting.get(kind); next; next = this.waiting.get(kind)) {
      this.waiting.delete(kind);
      await next();
    }
    this.sending.delete(kind);
  }

  // ---------------------------------------------------------------- splitting (the add-on, backing/setup.py)
  private async tooled(fn: (b: Backend) => Promise<SeparatorInfo>) {
    try {
      this.info = await this.call(fn);
    } catch (e) {
      this.fail(e);
    }
  }
  readTool() { return this.tooled((b) => b.separatorInfo()); }
  install(model: string, accept: string) { return this.tooled((b) => b.separatorInstall(model, accept)); }
  cancelInstall() { return this.tooled((b) => b.separatorCancel()); }
  removeTool() { return this.tooled((b) => b.separatorRemove()); }
  async terms(model = '') {
    try {
      await this.call((b) => b.separatorTerms(model));
    } catch (e) {
      this.fail(e);
    }
  }

  async split(id: string, model: string) {
    try {
      this.take(await this.call((b) => b.songSplit(id, model)));
    } catch (e) {
      this.fail(e);
    }
  }
  async cancelSplit() {
    try {
      this.take(await this.call((b) => b.songSplitCancel()));
    } catch (e) {
      this.fail(e);
    }
  }

  async access(on: boolean) {
    try {
      const is = await this.call((b) => b.songAccess(on));
      if (this.st) this.st.access = is;
    } catch (e) {
      this.fail(e);
    }
  }
}

export const backing = new Backing();
