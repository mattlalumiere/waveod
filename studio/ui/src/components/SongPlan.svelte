<!--
  The plan of a song or a loop on the Assistant screen (lib/songmaker.svelte.ts): its title, key, tempo, parts and a
  loop's bars can be changed, its sections and chords are shown, and the band makes it from here.
-->
<script lang="ts">
  import { BPM, CHORDAL, LOOP_BARS, maker, PARTS, TONICS } from '../lib/songmaker.svelte';
  import { t, type MsgKey } from '../lib/i18n.svelte';

  const view = $derived(maker.view);
  const plan = $derived(view?.plan);
  const loop = $derived(plan?.kind === 'loop');
  const pitched = $derived(!!plan?.parts.some((p) => p !== 'drums' && p !== 'percussion'));
  const job = $derived(maker.making && (maker.making.kind === plan?.kind || maker.busy) ? maker.making : null);
  const part = (p: string) => t(`backing.part_${p}` as MsgKey);
  const time = (s: number) => `${Math.floor(s / 60)}:${String(Math.round(s) % 60).padStart(2, '0')}`;
  const size = (n: number) => `${Math.max(1, Math.round(n / 1e6))} MB`;
  const KINDS = ['intro', 'verse', 'chorus', 'bridge', 'solo', 'outro'];
  /** "verse 2" in the person's language; another name as it is */
  function named(name: string) {
    const [first, ...rest] = name.split(' ');
    return KINDS.includes(first.toLowerCase()) ? [t(`songs.${first.toLowerCase()}` as MsgKey), ...rest].join(' ') : name;
  }
  /** a section played several times in a row is said once: "Verse x2" */
  const order = $derived.by(() => {
    const out: { name: string; times: number }[] = [];
    for (const name of plan?.order ?? []) {
      if (out.at(-1)?.name === name) out.at(-1)!.times++;
      else out.push({ name, times: 1 });
    }
    return out;
  });
  function toggle(p: string, on: boolean) {
    const parts = PARTS.filter((x) => (x === p ? on : plan!.parts.includes(x)));
    void maker.change({ parts });
  }
  /** a song keeps two parts, one of them with the chords; a loop keeps one */
  function needed(p: string) {
    const left = (plan?.parts ?? []).filter((x) => x !== p);
    return !!plan?.parts.includes(p) && (loop ? !left.length : left.length < 2 || !left.some((x) => CHORDAL.includes(x)));
  }
</script>

{#if view && plan}
  <section aria-label={t('songs.plan')}>
    {#if maker.note}<p class="note">{maker.note}</p>{/if}
    <div class="fields">
      <label class="wide">{t('songs.name')}
        <input type="text" maxlength="40" value={plan.title} disabled={maker.busy}
               onchange={(e) => { const v = e.currentTarget.value.trim(); if (v) void maker.change({ title: v }); else e.currentTarget.value = plan.title; }} />
      </label>
      {#if pitched}<label>{t('songs.key')}
        <select value={plan.tonic} disabled={maker.busy} onchange={(e) => void maker.change({}, e.currentTarget.value)}>
          {#each TONICS[plan.mode] as k (k)}<option value={k}>{t(`songs.key_${plan.mode}`, { note: k })}</option>{/each}
        </select>
      </label>{/if}
      <label>{t('songs.tempo')}
        <input type="number" min={BPM.min} max={BPM.max} value={plan.bpm} disabled={maker.busy}
               onchange={(e) => { const v = Math.round(e.currentTarget.valueAsNumber); if (v >= BPM.min && v <= BPM.max) void maker.change({ bpm: v }); else e.currentTarget.value = String(plan.bpm); }} />
      </label>
      {#if loop}<label>{t('songs.bars')}
        <select value={plan.sections[0].bars.length} disabled={maker.busy} onchange={(e) => maker.bars(Number(e.currentTarget.value))}>
          {#each LOOP_BARS as n (n)}<option value={n}>{n}</option>{/each}
        </select>
      </label>{/if}
      <div class="fact"><span>{t('songs.style')}</span><b>{t(`songs.style_${plan.style}` as MsgKey)}</b></div>
    </div>
    <fieldset disabled={maker.busy}>
      <legend>{t('songs.parts')}</legend>
      {#each PARTS as p (p)}
        <label class={['part', { on: plan.parts.includes(p) }]}>
          <input type="checkbox" checked={plan.parts.includes(p)} disabled={needed(p)} onchange={(e) => toggle(p, e.currentTarget.checked)} />{part(p)}
        </label>
      {/each}
    </fieldset>
    {#if pitched}<div class="sections">
      {#each plan.sections as s (s.name)}
        <div>
          <h3>{loop ? t('songs.chords') : named(s.name)} <span>{t(`songs.energy_${s.energy}`)}</span></h3>
          <ol>{#each s.bars as b, i (i)}<li>{b}</li>{/each}</ol>
        </div>
      {/each}
    </div>{/if}
    {#if !loop}<p>{t('songs.order')}: {order.map((o) => named(o.name) + (o.times > 1 ? ` ×${o.times}` : '')).join(' · ')}</p>{/if}
    <p>{loop ? t('songs.length_loop', { n: view.seconds.toFixed(1), size: size(view.bytes) })
      : t('songs.length', { time: time(view.seconds), size: size(view.bytes) })}</p>
    {#if maker.problem}<p class="warn" role="alert">{maker.problem}</p>{/if}

    {#if job?.state === 'running'}
      <div class="row making">
        <span role="status">{job.part ? t('songs.making_part', { part: part(job.part) }) : job.progress > 0 ? t('songs.mixing') : t('songs.making')}</span>
        <progress max="1" value={job.progress}></progress>
        <button class="quiet" onclick={() => void maker.cancel()}>{t('common.cancel')}</button>
      </div>
    {:else}
      {#if job?.state === 'failed'}<p class="warn" role="alert">{job.error}</p>{/if}
      {#if job?.state === 'cancelled'}<p role="status">{t('songs.cancelled')}</p>{/if}
      {#if job?.state === 'done'}
        <div class="row done" role="status">
          <span>{t(loop ? 'songs.made_loop' : 'songs.made', { title: job.title })}</span>
          {#if loop}<button class="quiet" onclick={() => void maker.save(job.id)}>{t('songs.save_wav')}</button>{/if}
          <button class="primary" onclick={() => void maker.openSong(job.id)}>{t('songs.open')}</button>
        </div>
      {/if}
      <div class="row">
        {#if maker.band && !maker.band.installed}
          <span>{t('songs.need_band')}</span>
        {:else}
          <button class={job?.state === 'done' ? 'quiet' : 'primary'} onclick={() => void maker.make()}>{t(loop ? 'songs.make_loop' : 'songs.make')}</button>
          {#if job?.state === 'done'}
            <button class="quiet" title={t('songs.again_hint')} onclick={() => void maker.again()}>{t('songs.again')}</button>
          {/if}
        {/if}
      </div>
    {/if}
    {#if plan.parts.includes('piano')}<p class="credit">{t('songs.piano_credit')}</p>{/if}
  </section>
{/if}

<style>
  section { display: flex; flex-direction: column; gap: 14px; padding: 16px 18px; border-radius: 14px; background: var(--sunk); }
  p { margin: 0; font-size: 13px; color: var(--quiet); }
  .note { font-size: 14px; color: var(--second); }
  .warn { padding: 10px 14px; border-radius: 12px; background: var(--problem-bg); color: var(--problem); }
  .credit { font-size: 12px; }
  .fields { display: flex; flex-wrap: wrap; gap: 12px 16px; align-items: flex-end; }
  .fields label, .fact { display: flex; flex-direction: column; gap: 4px; font-size: 13px; color: var(--quiet); }
  .fields .wide { flex: 1 1 220px; }
  .fact b { padding: 7px 0; font: 600 14px var(--f-display); color: var(--primary); }
  input[type='text'], input[type='number'], select {
    background: var(--surface); color: var(--primary); border: 0; border-radius: 8px; padding: 7px 10px; font: inherit; font-size: 14px; min-width: 0; min-height: 32px;
  }
  input[type='number'] { width: 84px; }
  fieldset { display: flex; flex-wrap: wrap; gap: 6px; margin: 0; padding: 0; border: 0; }
  legend { padding: 0 0 6px; font-size: 13px; color: var(--quiet); }
  .part { display: flex; align-items: center; gap: 6px; padding: 6px 12px; border-radius: 14px; background: var(--surface); font: 500 14px var(--f-display); color: var(--quiet); }
  .part.on { color: var(--primary); }
  .part input { accent-color: var(--accent); }
  .sections { display: grid; gap: 12px 20px; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); }
  h3 { margin: 0 0 6px; font: 600 14px var(--f-display); color: var(--primary); }
  h3 span { margin-left: 6px; font-weight: 500; font-size: 13px; color: var(--quiet); }
  ol { display: grid; grid-template-columns: repeat(4, 1fr); gap: 3px; margin: 0; padding: 0; list-style: none; }
  li { padding: 5px 4px; border-radius: 6px; background: var(--surface); text-align: center; font: 500 13px var(--f-display); color: var(--primary); overflow-wrap: anywhere; }
  .row { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; font-size: 14px; color: var(--second); }
  .making progress { flex: 1; min-width: 140px; accent-color: var(--accent); }
  .done { padding: 8px 14px; border-radius: 12px; background: var(--ok-bg); }
  .done span { flex: 1; }
  button.quiet, button.primary { min-height: 32px; padding: 0 14px; border-radius: 16px; font: 600 14px/1 var(--f-display); white-space: nowrap; background: var(--surface); }
  button.primary { background: var(--accent); color: var(--on-fill); }
</style>
