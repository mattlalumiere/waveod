<!--
  The backing track's demo songs (waveod_studio/backing/demos.py), inside its overlay: songs made for waveod, each
  with its parts, downloaded one at a time and then kept among the songs.
-->
<script lang="ts">
  import { backing } from '../lib/backing.svelte';
  import { t, type MsgKey } from '../lib/i18n.svelte';

  const job = $derived(backing.st?.demo ?? null);
  const busy = $derived(job?.state === 'running' || job?.state === 'ready');
  const time = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  const mb = (n: number) => `${Math.max(1, Math.round(n / 1e6))} MB`;
  const partsOf = (keys: string[]) => keys.map((k) => t(`backing.part_${k}` as MsgKey)).join(', ');
</script>

<div class="demos">
  <div class="head">
    <h4>{t('backing.demos')}</h4>
    <button class="ghost" onclick={() => (backing.view = 'song')}>{t('backing.back')}</button>
  </div>
  <p>{t('backing.demos_what')}</p>
  <ul>
    {#each backing.demos as d (d.id)}
      <li>
        <span class="about">
          <b>{d.name}</b>
          <small>{d.bpm} BPM · {time(d.seconds)} · {partsOf(d.parts)}</small>
          {#if job?.id === d.id && job.state === 'failed' && !d.song}<small class="failed">{job.error}</small>{/if}
        </span>
        {#if job?.id === d.id && busy}
          {#if job.state === 'running'}
            <progress max={job.total} value={job.done} aria-label={d.name}></progress>
            <button class="ghost" onclick={() => void backing.cancelDemo()}>{t('backing.cancel')}</button>
          {:else}
            <progress max="1" value={backing.loading ?? 0} aria-label={d.name}></progress>
            <small>{t('backing.demo_adding')}</small>
          {/if}
        {:else if d.song}
          <button class="ghost" onclick={() => void backing.pick(d.song)}
                  aria-label={t('backing.demo_open_name', { name: d.name })}>{t('backing.demo_open')}</button>
        {:else}
          <button class="ghost" disabled={busy || backing.loading !== null} onclick={() => void backing.getDemo(d.id)}
                  aria-label={t('backing.demo_get_name', { name: d.name })}
                  title={t('backing.demo_disk', { size: mb(d.disk) })}>{t('backing.demo_get', { size: mb(d.size) })}</button>
        {/if}
      </li>
    {/each}
  </ul>
  <p class="quiet">{t('backing.demos_credit')}</p>
</div>

<style>
  .demos { display: flex; flex-direction: column; gap: 10px; }
  .head { display: flex; justify-content: space-between; align-items: center; }
  h4 { margin: 0; font: 600 16px var(--f-display); color: var(--primary); }
  p { margin: 0; font: 500 14px/1.45 var(--f-display); color: var(--second); }
  .quiet { color: var(--quiet); font-size: 13px; }
  ul { display: grid; gap: 4px; margin: 0; padding: 0; list-style: none; }
  li { display: flex; align-items: center; gap: 12px; padding: 8px 12px; border-radius: 12px; background: var(--surface); }
  .about { display: grid; gap: 2px; flex: 1; min-width: 0; }
  b { font: 600 14px var(--f-display); color: var(--primary); }
  small { font: 500 12px var(--f-display); color: var(--quiet); }
  .failed { color: var(--problem); }
  progress { width: 110px; accent-color: var(--accent); }
  .ghost { flex: none; height: 32px; padding: 0 14px; border-radius: 16px; background: var(--raised); font: 600 14px var(--f-display); color: var(--primary); white-space: nowrap; }
  .ghost:hover:not(:disabled) { background: var(--picked); }
  .ghost:disabled { opacity: 0.45; cursor: default; }
</style>
