<!--
  The backing track (lib/backing.svelte.ts): a song played on the pedal outside its effects, over every screen above
  the status bar. Left, the songs kept; right, the one chosen: its waveform (a drag marks a passage, a click moves in
  the song, a double click unmarks), the transport and level, and its parts, each left out, heard alone or set to a
  level. Files are opened with the button or dropped anywhere on the panel; several at once are one song's parts.
  The song goes on when the panel is closed (the status bar shows it and stops it).
-->
<script lang="ts">
  import { fromAction } from 'svelte/attachments';
  import Icon from './Icon.svelte';
  import BackingSetup from './BackingSetup.svelte';
  import BackingDemos from './BackingDemos.svelte';
  import BandSetup from './BandSetup.svelte';
  import { backing, RATE } from '../lib/backing.svelte';
  import { maker } from '../lib/songmaker.svelte';
  import { studio } from '../lib/store.svelte';
  import { t, type MsgKey } from '../lib/i18n.svelte';
  import type { SongEntry, SongPart } from '../lib/types';

  const song = $derived(backing.song);
  const st = $derived(backing.st);
  const frames = $derived(song?.frames ?? 0);
  const whole = $derived(!!song && song.region[0] === 0 && song.region[1] === frames);
  const soloed = $derived(!!song?.parts.some((p) => p.solo));
  // splitting: the models that can do it now, and the job of the song shown
  const ready = $derived(backing.info?.models.filter((m) => m.installed) ?? []);
  let chosen = $state('');
  const model = $derived(ready.find((m) => m.id === chosen)?.id ?? ready[0]?.id ?? '');
  const job = $derived(st?.split && st.split.id === song?.id ? st.split : null);
  const splitting = $derived(job?.state === 'running');
  const splittable = $derived(!!song && !song.plan && (!song.parts.length || !!song.model));
  const partsOf = (keys: string[]) => keys.map((k) => t(`backing.part_${k}` as MsgKey)).join(', ');
  const silent = $derived(!!song?.parts.length && song.parts.every((p) => p.out || (soloed && !p.solo)));
  let input = $state<HTMLInputElement>();
  let over = $state(false);

  const time = (n: number) => {
    const s = n / RATE, m = Math.floor(s / 60);
    return `${m}:${(s - m * 60).toFixed(1).padStart(4, '0')}`;
  };
  const size = (n: number) => (n >= 1 << 30 ? `${(n / (1 << 30)).toFixed(1)} GB` : `${Math.max(1, Math.round(n / (1 << 20)))} MB`);
  const dbText = (v: number) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(1)} dB`;
  const partName = (p: SongPart) => p.name || t(`backing.part_${p.key}` as MsgKey);

  // ---------------------------------------------------------------- the wave: viewBox 0..W x -1..1
  const W = 800;
  const wave = $derived.by(() => {
    const ov = song?.overview ?? [];
    if (!ov.length) return '';
    const n = ov.length, x = (i: number) => ((i + 0.5) / n) * W;
    const top = ov.map(([, hi], i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${(-Math.max(hi, 0.004)).toFixed(3)}`).join('');
    const bottom = ov.map(([lo], i) => [i, lo] as const).reverse()
      .map(([i, lo]) => `L${x(i).toFixed(1)},${(-Math.min(lo, -0.004)).toFixed(3)}`).join('');
    return top + bottom + 'Z';
  });
  const fx = (s: number) => (frames ? (s / frames) * W : 0);
  let svg = $state<SVGSVGElement>();
  let drag = $state<{ from: number; to: number; x0: number; moved: boolean } | null>(null);
  const sel = $derived(drag?.moved ? [Math.min(drag.from, drag.to), Math.max(drag.from, drag.to)] :
                       song ? song.region : [0, 0]);
  function sampleAt(e: PointerEvent) {
    const r = svg!.getBoundingClientRect();
    return Math.round(Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * frames);
  }
  function down(e: PointerEvent) {
    if (e.button !== 0 || !frames) return;
    svg!.setPointerCapture(e.pointerId);
    const s = sampleAt(e);
    drag = { from: s, to: s, x0: e.clientX, moved: false };
  }
  function move(e: PointerEvent) {
    if (!drag) return;
    drag.to = sampleAt(e);
    if (Math.abs(e.clientX - drag.x0) > 4) drag.moved = true;
  }
  function up() {
    const d = drag;
    drag = null;
    if (!d) return;
    if (d.moved) backing.settings({ region: [Math.min(d.from, d.to), Math.max(d.from, d.to)] });
    else void backing.seek(d.from);
  }

  function pick(files: FileList | null | undefined) {
    if (files?.length) void backing.load(Array.from(files));
  }
  function drop(e: DragEvent) {
    e.preventDefault();
    over = false;
    pick(e.dataTransfer?.files);
  }
  async function remove(s: SongEntry | null) {
    const yes = await studio.ask({
      title: s ? t('backing.delete_title', { name: s.name }) : t('backing.delete_all_title'),
      text: t('backing.delete_text'),
      actions: [{ id: 'cancel', label: t('backing.cancel') }, { id: 'delete', label: t('backing.delete_do'), kind: 'danger' }],
    });
    if (yes === 'delete') void backing.remove(s ? [s.id] : backing.list.songs.map((x) => x.id));
  }
  function key(e: KeyboardEvent) {
    e.stopPropagation();            // Delete and copy / paste here are not the chain's
    if (e.key === 'Escape') backing.close();
  }
  function take(node: HTMLElement) { node.focus(); }
</script>

<div class={['panel', { over }]} role="dialog" aria-labelledby="backing-title" tabindex="-1" onkeydown={key} {@attach fromAction(take)}
     ondragover={(e) => { e.preventDefault(); over = true; }} ondragleave={() => (over = false)} ondrop={drop}>
  <header>
    <h3 id="backing-title"><span class="kicker">{t('backing.kicker')}</span><span class={['name', { none: !song }]} title={song?.name}>{song?.name ?? t('backing.none')}</span></h3>
    <button class="ghost" onclick={() => input?.click()} disabled={backing.loading !== null}>
      <Icon name="file" size={15} stroke={2} /> {t('backing.open')}
    </button>
    <button class="close" onclick={() => backing.close()} aria-label={t('backing.close')}>
      <Icon name="close" size={18} stroke={2.2} />
    </button>
    <input bind:this={input} type="file" hidden multiple accept="audio/*,.wav,.mp3,.flac,.ogg,.opus,.m4a,.aac,.aif,.aiff"
           onchange={(e) => { pick(e.currentTarget.files); e.currentTarget.value = ''; }} />
  </header>

  {#if st && !st.available}
    <p class="warn">{t('backing.unavailable')}</p>
  {/if}

  <div class="body">
    <aside aria-label={t('backing.songs')}>
      <h4>{t('backing.songs')}</h4>
      {#if backing.list.songs.length}
        <ul>
          {#each backing.list.songs as s (s.id)}
            <li class={{ on: s.id === song?.id }}>
              <button class="pick" onclick={() => void backing.pick(s.id)} title={s.name} aria-current={s.id === song?.id}>
                <span>{s.name}</span><small>{time(s.frames).slice(0, -2)} · {size(s.bytes)}</small>
              </button>
              <button class="del" onclick={() => void remove(s)} aria-label={t('backing.delete', { name: s.name })}>
                <Icon name="trash" size={14} stroke={2} />
              </button>
            </li>
          {/each}
        </ul>
        <div class="total">
          <span>{t('backing.songs_total', { size: size(backing.list.total) })}</span>
          <button onclick={() => void remove(null)}>{t('backing.delete_all')}</button>
        </div>
      {:else}
        <p class="quiet none-yet">{t('backing.no_songs')}</p>
      {/if}
      <button class={['ghost', 'demos', { on: backing.view === 'demos' }]} aria-pressed={backing.view === 'demos'}
              onclick={() => backing.view === 'demos' ? (backing.view = 'song') : void backing.showDemos()}>{t('backing.demos')}</button>
    </aside>

    <section>
      {#if backing.view === 'maker'}
        <BandSetup />
      {:else if backing.view === 'tool'}
        <BackingSetup />
      {:else if backing.view === 'demos'}
        <BackingDemos />
      {:else}
      <div class="wavebox">
        {#if backing.loading !== null}
          <div class="empty">{t('backing.loading', { pct: Math.round(backing.loading * 100) })}</div>
        {:else if !song}
          <button class="empty drop" onclick={() => input?.click()}>{t('backing.drop')}<small>{t('backing.drop_hint')}</small></button>
        {:else}
          <svg bind:this={svg} viewBox="0 -1 {W} 2" preserveAspectRatio="none" role="slider" tabindex="-1"
               aria-label={t('backing.wave_aria')} aria-valuemin={0} aria-valuemax={frames} aria-valuenow={st?.pos ?? 0}
               onpointerdown={down} onpointermove={move} onpointerup={up} onpointercancel={() => (drag = null)}
               ondblclick={() => backing.settings({ region: [0, frames] })}>
            <rect x={fx(sel[0])} y="-1" width={Math.max(0, fx(sel[1]) - fx(sel[0]))} height="2" class="loop" />
            <path d={wave} class="wave" />
            {#if !whole || drag?.moved}
              <rect x="0" y="-1" width={fx(sel[0])} height="2" class="shade" />
              <rect x={fx(sel[1])} y="-1" width={Math.max(0, W - fx(sel[1]))} height="2" class="shade" />
            {/if}
            <line x1={fx(st?.pos ?? 0)} x2={fx(st?.pos ?? 0)} y1="-1" y2="1" class={['head', { on: st?.playing }]} />
          </svg>
        {/if}
      </div>
      {#if song}
        <div class="times">
          <span>{time(st?.pos ?? 0)}</span>
          <span class="loopinfo">{whole ? t('backing.passage_whole', { len: time(frames) })
                                       : t('backing.passage_part', { from: time(song.region[0]), to: time(song.region[1]), len: time(frames) })}</span>
        </div>
      {/if}

      <div class="controls">
        <button class={['play', { on: st?.playing }]} disabled={!song || !st?.available} onclick={() => void backing.play()}>
          <Icon name={st?.playing ? 'pause' : 'play'} size={16} stroke={2.2} /> {st?.playing ? t('backing.pause') : t('backing.play')}
        </button>
        <button class="ghost" disabled={!song || st?.status === 'stopped'} onclick={() => void backing.stop()}>
          <Icon name="stop" size={15} stroke={2} /> {t('backing.stop')}
        </button>
        <button class={['ghost', { on: song?.repeat }]} disabled={!song} aria-pressed={!!song?.repeat}
                onclick={() => backing.settings({ repeat: !song!.repeat })}>
          <Icon name="loop" size={15} stroke={2} /> {t('backing.repeat')}
        </button>
        <label class="gain">
          <span class="n">{t('backing.level')}</span>
          <b>{dbText(song?.gain_db ?? -12)}</b>
          <input type="range" min="-40" max="0" step="0.5" value={song?.gain_db ?? -12} disabled={!song}
                 style:--p="{(((song?.gain_db ?? -12) + 40) / 40) * 100}%"
                 oninput={(e) => backing.settings({ gain_db: Number(e.currentTarget.value) })}
                 ondblclick={() => backing.settings({ gain_db: -12 })} />
        </label>
        <div class="bar meter" aria-hidden="true"><i style:transform="scaleX({st?.playing ? st.peak : 0})"></i></div>
      </div>

      {#if song && splittable}
        <div class="split">
          {#if splitting}
            <span class="n">{t('backing.splitting', { pct: Math.round((job?.progress ?? 0) * 100) })}</span>
            <progress max="1" value={job?.progress ?? 0}></progress>
            <button class="chip" onclick={() => void backing.cancelSplit()}>{t('backing.cancel')}</button>
          {:else}
            {#if ready.length}
              <select value={model} onchange={(e) => (chosen = e.currentTarget.value)} aria-label={t('backing.model')}>
                {#each ready as m (m.id)}<option value={m.id}>{t('backing.model_parts', { parts: partsOf(m.parts) })}</option>{/each}
              </select>
              <button class="ghost" disabled={st?.split?.state === 'running'} onclick={() => void backing.split(song.id, model)}>
                <Icon name="split" size={15} stroke={2} /> {song.model ? t('backing.split_again') : t('backing.split')}
              </button>
            {:else}
              <button class="ghost" onclick={() => (backing.view = 'tool')}>
                <Icon name="split" size={15} stroke={2} /> {t('backing.split_setup')}
              </button>
            {/if}
          {/if}
        </div>
        {#if job?.state === 'failed'}<p class="warn">{job.error}</p>{/if}
        {#if song.model}<p class="quiet">{t('backing.approximation')}</p>{/if}
      {/if}

      {#if song?.parts.length}
        <div class="parts" role="group" aria-label={t('backing.parts')}>
          <h4>{t('backing.parts')}</h4>
          {#each song.parts as p (p.key)}
            <div class={['part', { out: p.out || (soloed && !p.solo) }]}>
              <span class="pn" title={partName(p)}>{partName(p)}</span>
              <button class={['chip', { on: p.out }]} aria-pressed={p.out}
                      onclick={() => backing.parts([{ key: p.key, out: !p.out }])}>{p.out ? t('backing.left_out') : t('backing.leave_out')}</button>
              <button class={['chip', { on: p.solo }]} aria-pressed={p.solo}
                      onclick={() => backing.parts([{ key: p.key, solo: !p.solo }])}>{t('backing.solo')}</button>
              <input type="range" min="-40" max="6" step="0.5" value={p.gain_db} aria-label={t('backing.part_level', { name: partName(p) })}
                     style:--p="{((p.gain_db + 40) / 46) * 100}%"
                     oninput={(e) => backing.parts([{ key: p.key, gain_db: Number(e.currentTarget.value) }])}
                     ondblclick={() => backing.parts([{ key: p.key, gain_db: 0 }])} />
              <b>{dbText(p.gain_db)}</b>
            </div>
          {/each}
          {#if silent}<p class="quiet">{t('backing.silent')}</p>{/if}
        </div>
      {/if}
      {#if song?.plan}
        <p class="quiet">{#if song.plan.parts.includes('piano')}{t('songs.piano_credit')}{/if}
          {#if maker.on}<button class="link" onclick={() => void maker.reopen(song.plan!)}>{t('songs.see_plan')}</button>{/if}
          {#if song.plan.kind === 'loop'}<button class="link" onclick={() => void maker.save(song.id)}>{t('songs.save_wav')}</button>{/if}</p>
        {#if maker.problem}<p class="warn" role="alert">{maker.problem}</p>{/if}
      {/if}
      <p class="note">{t('backing.note_sound')} {t('backing.note_amp')}</p>
      {/if}
    </section>
  </div>

  <footer>
    <label title={t('backing.access_hint')}>
      <input type="checkbox" checked={!!st?.access} onchange={(e) => void backing.access(e.currentTarget.checked)} />
      {t('backing.access')}
    </label>
    <span class="quiet">{t('backing.access_hint')}</span>
    <button class="link tool" onclick={() => (backing.view = backing.view === 'tool' ? 'song' : 'tool')}>{t('backing.tool')}</button>
    <button class="link" onclick={() => (backing.view = backing.view === 'maker' ? 'song' : 'maker')}>{t('songs.title')}</button>
  </footer>
</div>

<style>
  /* a floating sheet over the page, above the status bar */
  .panel {
    position: fixed; z-index: 55; right: 16px; bottom: 44px; width: min(940px, calc(100vw - 32px));
    max-height: calc(100vh - 68px); display: flex; flex-direction: column;
    padding: 18px 20px 14px; border-radius: 16px; background: var(--deep); box-shadow: var(--float-shadow);
  }
  .panel:focus { outline: none; }
  .panel.over { outline: 2px solid var(--accent); outline-offset: -2px; }
  header { display: flex; align-items: center; gap: 8px; margin-bottom: 14px; }
  h3 { display: flex; align-items: center; gap: 10px; min-width: 0; margin: 0 auto 0 0; font: 600 22px/28px var(--f-display); color: var(--primary); }
  h4 { margin: 0 0 8px; font: 600 14px var(--f-display); color: var(--second); }
  .kicker { flex: none; padding: 3px 10px; border-radius: 12px; background: var(--accent-bg); color: var(--accent); font: 600 13px/16px var(--f-display); }
  .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .name.none { color: var(--quiet); }
  .ghost {
    display: flex; align-items: center; gap: 8px; height: 32px; padding: 0 14px; border-radius: 16px;
    background: var(--raised); font: 600 15px var(--f-display); color: var(--primary); white-space: nowrap;
  }
  .ghost :global(svg) { color: var(--second); }
  .ghost:hover:not(:disabled) { background: var(--picked); }
  .ghost.on, .ghost.on :global(svg) { color: var(--accent); }
  .ghost:disabled { opacity: 0.45; cursor: default; }
  .close { display: grid; place-items: center; width: 32px; height: 32px; border-radius: 16px; background: var(--raised); color: var(--second); }
  .close:hover { background: var(--picked); color: var(--primary); }
  .warn { margin: 0 0 12px; padding: 10px 14px; border-radius: 12px; background: var(--problem-bg); font: 500 14px/1.4 var(--f-display); color: var(--problem); }

  .body { display: grid; grid-template-columns: 220px minmax(0, 1fr); gap: 16px; min-height: 0; flex: 1; }
  aside { display: flex; flex-direction: column; min-height: 0; padding: 12px; border-radius: 12px; background: var(--surface); }
  ul { margin: 0; padding: 0; list-style: none; overflow-y: auto; flex: 1; }
  li { display: flex; align-items: center; border-radius: 10px; }
  li.on { background: var(--picked); }
  li:hover { background: var(--raised); }
  .pick { display: grid; flex: 1; min-width: 0; padding: 7px 8px; text-align: left; font: 500 14px var(--f-display); color: var(--primary); }
  .pick span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .pick small { font: 500 12px var(--f-display); color: var(--quiet); }
  .del { display: grid; place-items: center; flex: none; width: 28px; height: 28px; border-radius: 14px; color: var(--quiet); opacity: 0; }
  li:hover .del, .del:focus-visible { opacity: 1; }
  .del:hover { color: var(--error); }
  .total { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-top: 8px; font: 500 12px var(--f-display); color: var(--quiet); }
  .total button { font: 500 12px var(--f-display); color: var(--second); }
  .total button:hover { color: var(--error); }

  .none-yet { flex: 1; }
  .demos { flex: none; justify-content: center; margin-top: 10px; }

  section { display: flex; flex-direction: column; min-width: 0; min-height: 0; overflow-y: auto; }
  .wavebox { flex: none; height: 110px; border-radius: 12px; background: var(--bg); overflow: hidden; }
  .wavebox svg { display: block; width: 100%; height: 100%; touch-action: none; cursor: crosshair; }
  .wavebox svg:focus { outline: none; }
  .wave { fill: var(--second); }
  .loop { fill: var(--surface); }
  .shade { fill: var(--bg); opacity: 0.62; }
  .head { stroke: var(--quiet); stroke-width: 2; vector-effect: non-scaling-stroke; }
  .head.on { stroke: var(--accent); }
  .empty { display: grid; place-content: center; gap: 4px; width: 100%; height: 100%; padding: 0 20px; font: 500 14px var(--f-display); color: var(--quiet); text-align: center; }
  .empty small { font: 500 12px var(--f-display); }
  .drop { border: 1.5px dashed var(--raised); border-radius: 12px; }
  .drop:hover { color: var(--primary); border-color: var(--edge); }
  .times { display: flex; justify-content: space-between; margin: 6px 2px 0; font: 500 13px var(--f-display); color: var(--second); }
  .loopinfo { color: var(--quiet); }

  .controls { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 10px; }
  .play {
    display: flex; align-items: center; gap: 8px; height: 36px; padding: 0 18px; border-radius: 18px;
    background: var(--accent); color: var(--on-fill); font: 600 15px var(--f-display); white-space: nowrap;
  }
  .play:hover:not(:disabled) { background: var(--accent-hover); }
  .play.on { background: var(--raised); color: var(--primary); }
  .play:disabled { opacity: 0.4; cursor: default; }
  .gain { display: grid; grid-template-columns: 1fr auto; gap: 2px 10px; align-items: baseline; flex: 1; min-width: 200px; padding: 8px 14px; border-radius: 12px; background: var(--surface); }
  .n { font: 500 14px var(--f-display); color: var(--second); }
  .gain b { font: 600 16px var(--f-display); color: var(--primary); }
  .gain input { grid-column: 1 / -1; }
  .bar { flex-basis: 100%; height: 4px; border-radius: 2px; background: var(--raised); overflow: hidden; }
  .bar i { display: block; width: 100%; height: 100%; background: var(--ok); transform-origin: left; transition: transform 0.12s linear; }

  .split { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 12px; }
  .split progress { flex: 1; min-width: 120px; accent-color: var(--accent); }
  .split select { min-width: 0; max-width: 100%; height: 32px; padding: 0 10px; border-radius: 10px; background: var(--surface); font: 500 14px var(--f-display); color: var(--primary); }
  .link { font: 500 13px var(--f-display); color: var(--second); text-decoration: underline; }
  .link:hover { color: var(--primary); }
  .parts { margin-top: 12px; }
  .part { display: grid; grid-template-columns: minmax(0, 1.2fr) auto auto minmax(0, 2fr) 72px; gap: 10px; align-items: center; padding: 5px 10px; border-radius: 10px; }
  .part:nth-of-type(odd) { background: var(--surface); }
  .pn { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font: 500 14px var(--f-display); color: var(--primary); }
  .part.out .pn { color: var(--quiet); text-decoration: line-through; }
  .chip { height: 26px; padding: 0 12px; border-radius: 13px; background: var(--raised); font: 600 13px var(--f-display); color: var(--second); white-space: nowrap; }
  .chip:hover { background: var(--picked); color: var(--primary); }
  .chip.on { background: var(--accent-bg); color: var(--accent); }
  .part b { font: 600 13px var(--f-display); color: var(--second); text-align: right; }

  input[type='range'] { -webkit-appearance: none; appearance: none; width: 100%; height: 18px; margin: 0; background: transparent; cursor: pointer; }
  input[type='range']::-webkit-slider-runnable-track {
    height: 4px; border-radius: 2px;
    background: linear-gradient(to right, var(--accent) var(--p, 0%), var(--raised) var(--p, 0%));
  }
  input[type='range']::-webkit-slider-thumb {
    -webkit-appearance: none; appearance: none; width: 14px; height: 14px; margin-top: -5px; border-radius: 50%;
    background: var(--thumb); box-shadow: 0 1px 3px rgba(0, 0, 0, 0.5);
  }
  input[type='range']:disabled { cursor: default; opacity: 0.45; }
  .note { margin: 12px 2px 0; font: 500 13px/1.45 var(--f-display); color: var(--quiet); }
  .quiet { margin: 6px 2px 0; font: 500 13px/1.4 var(--f-display); color: var(--quiet); }
  footer { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 14px; margin-top: 12px; }
  footer label { display: flex; align-items: center; gap: 8px; font: 500 14px var(--f-display); color: var(--primary); cursor: pointer; }
  footer .quiet { margin: 0; }
  footer .tool { margin-left: auto; }
  @media (prefers-reduced-motion: reduce) { .bar i { transition: none; } }
</style>
