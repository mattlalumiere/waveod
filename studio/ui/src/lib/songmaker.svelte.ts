// The song maker (specs/013-song-maker, waveod_studio/api/songmaker.py): the option, the band add-on, the plans the
// assistant gave (a song's and a loop's, each kept) and what the band is making. While the option is off, the
// Assistant screen shows what it does and its switch in place of the request.

import { errorText, type Backend } from './api';
import { assistant } from './assistant.svelte';
import { backing } from './backing.svelte';
import { t } from './i18n.svelte';
import { studio } from './store.svelte';
import type { AiSong, BandInfo, MakeJob, PlanView, SongPlan } from './types';

/** the keys as the band writes them (band/plan.py TONICS) */
export const TONICS = {
  major: ['C', 'Db', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B'],
  minor: ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'G#', 'A', 'Bb', 'B'],
};
export const PARTS = ['drums', 'percussion', 'bass', 'guitar', 'organ', 'piano', 'strings'];
export const CHORDAL = ['guitar', 'organ', 'piano', 'strings'];     // at least one plays the chords
export const BPM = { min: 40, max: 220 };
export const LOOP_BARS = [1, 2, 4, 8];
export const KINDS = ['patches', 'song', 'loop'] as const;
type Planned = 'song' | 'loop';
const POLL_MS = 400;

class SongMaker {
  on = $state(false);
  kind = $state<(typeof KINDS)[number]>('patches');       // what the Assistant screen makes
  page = $state(false);                               // the overlay shows the add-on's page
  band = $state<BandInfo | null>(null);
  private views = $state<Record<Planned, PlanView | null>>({ song: null, loop: null });
  private notes = $state<Record<Planned, string>>({ song: '', loop: '' });
  problem = $state('');
  private asked = false;
  private watching = false;
  private changes = 0;

  get making(): MakeJob | null { return backing.st?.make ?? null; }
  get busy() { return this.making?.state === 'running'; }
  /** what is planned on the Assistant screen; null while it makes patches */
  get planning(): Planned | null { return this.kind === 'patches' ? null : this.kind; }
  get view() { return this.planning && this.views[this.planning]; }
  get note() { return this.planning ? this.notes[this.planning] : ''; }
  /** everything is there to make one */
  get ready() { return this.on && !!this.band?.installed; }

  private call<T>(fn: (b: Backend) => Promise<T>): Promise<T> { return studio.direct(fn); }
  private async guard(fn: () => Promise<void>) {
    this.problem = '';
    try { await fn(); } catch (e) { this.problem = errorText(e); }
  }

  /** whether it is on, and what the band is and takes (which downloads nothing) */
  async load() {
    if (!this.asked) {
      this.asked = true;
      await this.guard(async () => { this.on = await this.call((b) => b.songMaker()); });
    }
    await this.readBand();
  }

  async turn(on: boolean) {
    await this.guard(async () => { this.on = await this.call((b) => b.songMaker(on)); });
    await this.readBand();
  }

  async readBand() {
    await this.guard(async () => { this.band = await this.call((b) => b.bandInfo()); });
    if (this.band?.job?.state === 'running') void this.watch();
  }

  private async watch() {
    if (this.watching) return;
    this.watching = true;
    while (this.band?.job?.state === 'running') {
      await new Promise((r) => setTimeout(r, POLL_MS));
      try { this.band = await this.call((b) => b.bandInfo()); } catch { break; }
    }
    this.watching = false;
  }

  async install() {
    const accept = this.band?.accept;
    if (!accept) return;
    await this.guard(async () => { this.band = await this.call((b) => b.bandInstall(accept)); });
    void this.watch();
  }
  cancelInstall() { return this.guard(async () => { this.band = await this.call((b) => b.bandCancel()); }); }
  removeBand() { return this.guard(async () => { this.band = await this.call((b) => b.bandRemove()); }); }

  /** the add-on's page, over any screen */
  openPage() {
    if (!backing.open) backing.toggle();
    backing.tool = false;
    this.page = true;
    void this.load();
    void this.readBand();
  }

  // ---------------------------------------------------------------- the plan
  async plan() {
    if (!this.planning) return;
    const got = await assistant.run(this.planning, assistant.request);
    if (got && 'plan' in got) this.take(got);
  }

  take(song: AiSong) {
    const kind = song.plan.kind;
    this.views[kind] = { plan: song.plan, seconds: song.seconds, bytes: song.bytes };
    this.notes[kind] = song.note;
    this.problem = '';
    this.kind = kind;
  }

  /** the plan of a song made before, to change it */
  async reopen(plan: SongPlan) {
    const kind = plan.kind ?? 'song';                   // one made before there were loops has none
    this.notes[kind] = '';
    this.kind = kind;
    studio.screen = 'assistant';
    backing.close();
    await this.guard(async () => { this.views[kind] = await this.call((b) => b.songPlanCheck($state.snapshot(plan) as SongPlan)); });
  }

  /** a change to the plan, checked by Studio; what it refuses is said and not kept */
  async change(changes: Partial<SongPlan>, tonic?: string) {
    if (!this.view) return;
    const plan = { ...($state.snapshot(this.view.plan) as SongPlan), ...changes };
    const mine = ++this.changes, kind = plan.kind;
    await this.guard(async () => {
      const view = await this.call((b) => b.songPlanCheck(plan, tonic));
      if (mine === this.changes) this.views[kind] = view;
    });
    if (this.problem && mine === this.changes && this.views[kind]) this.views[kind] = { ...this.views[kind]! };     // the fields show it again
  }

  // ---------------------------------------------------------------- the song
  async make() {
    if (!this.view || this.busy) return;
    const plan = $state.snapshot(this.view.plan) as SongPlan;
    await this.guard(async () => { backing.st = await this.call((b) => b.songMake(plan)); });
  }
  /** a loop of another length: its chords cut short, or gone through again */
  bars(n: number) {
    const s = this.view?.plan.sections[0];
    if (s) void this.change({ sections: [{ ...($state.snapshot(s) as typeof s), bars: Array.from({ length: n }, (_, i) => s.bars[i % s.bars.length]) }] });
  }
  /** a loop as a WAV file of the person's own */
  save(id: string) {
    return this.guard(async () => {
      const path = await this.call((b) => b.songExport(id));
      if (path) studio.say(t('songs.saved', { file: path.split(/[\\/]/).pop() ?? path }));
    });
  }
  /** the same song played again: only the performance differs */
  async again() {
    if (!this.view) return;
    await this.change({ seed: (this.view.plan.seed + 1) % 65536 });
    if (!this.problem) await this.make();
  }
  cancel() { return this.guard(async () => { backing.st = await this.call((b) => b.songMakeCancel()); }); }

  async openSong(id: string) {
    this.page = false;
    if (!backing.open) backing.toggle();
    await backing.pick(id);
  }
}

export const maker = new SongMaker();
assistant.offered = (song) => maker.take(song);
