<!--
  Turning the song maker on, and the band that plays, a separate download (lib/songmaker.svelte.ts): what it takes,
  where it comes from, who recorded its instruments, and removing it. Its page in the backing track's overlay, and
  `here`, on the Assistant screen, when Song or Loop is chosen and something is missing.
-->
<script lang="ts">
  import { untrack } from 'svelte';
  import { backing } from '../lib/backing.svelte';
  import { maker } from '../lib/songmaker.svelte';
  import { studio } from '../lib/store.svelte';
  import { t, type MsgKey } from '../lib/i18n.svelte';

  $effect(() => { untrack(() => void maker.load().then(() => maker.readBand())); });

  let { here = false }: { here?: boolean } = $props();

  const band = $derived(maker.band);
  const job = $derived(band?.job ?? null);
  const running = $derived(job?.state === 'running');
  const size = (n: number) => (n >= 1e9 ? `${(n / 1e9).toFixed(1)} GB` : `${Math.max(1, Math.round(n / 1e6))} MB`);
  const step = (s: string) => t((s === 'instruments' ? 'songs.step_instruments' : `backing.step_${s}`) as MsgKey);

  async function remove() {
    const yes = await studio.ask({
      title: t('songs.band_remove_title'), text: t('songs.band_remove_text'),
      actions: [{ id: 'cancel', label: t('backing.cancel') }, { id: 'remove', label: t('songs.band_remove'), kind: 'danger' }],
    });
    if (yes === 'remove') void maker.removeBand();
  }
  function ask() {
    maker.page = false;
    maker.kind = 'song';
    backing.close();
    studio.screen = 'assistant';
  }
</script>

<div class={['setup', { here }]}>
  {#if !here}
    <div class="head">
      <h4>{t('songs.title')}</h4>
      <button class="ghost" onclick={() => (maker.page = false)}>{t('backing.back')}</button>
    </div>
  {/if}
  <p>{t('songs.what')}</p>
  <label class="on">
    <input type="checkbox" checked={maker.on} onchange={(e) => void maker.turn(e.currentTarget.checked)} />
    {t('songs.enable')}
  </label>
  {#if maker.problem}<p class="warn" role="alert">{maker.problem}</p>{/if}
  {#if band}
    <div class="band">
      <h5>{t('songs.band')}{#if band.installed}<span>{t('songs.band_ready')}</span>{/if}</h5>
      <p>{t('songs.band_what')}</p>
      {#if band.reason}
        <p class="warn">{band.reason === 'macos' ? t('py.band_macos') : t('py.band_platform')}</p>
      {:else if running && job}
        <div class="progress">
          <span role="status">{step(job.step)}</span>
          <progress max={job.total || 1} value={job.total ? job.done : undefined}></progress>
          <button class="ghost" onclick={() => void maker.cancelInstall()}>{t('backing.cancel')}</button>
        </div>
      {:else if !band.installed}
        <p class="quiet">{t('songs.band_needs', { download: size(band.download), disk: size(band.disk), free: size(band.free) })}<br />
          {t('songs.band_source', { source: band.source.replace('https://', '') })}</p>
        {#if job?.state === 'failed'}<p class="warn" role="alert">{job.error}</p>{/if}
        <button class="install" disabled={!maker.on} onclick={() => void maker.install()}>{t('songs.band_install', { size: size(band.download) })}</button>
        {#if !maker.on}<p class="quiet">{t('songs.turn_on_first')}</p>{/if}
      {:else if maker.on && !here}
        <button class="install" onclick={ask}>{t('songs.ask_for_one')}</button>
      {/if}
      {#if maker.on && band.present && !running}<button class="link" onclick={() => void remove()}>{t('songs.band_remove')}</button>{/if}
    </div>
    <div class="credits">
      <h5>{t('songs.credits')}</h5>
      <p class="quiet">{t('songs.credits_what')}</p>
      <ul>
        {#each band.credits as c (c.url)}<li><b>{c.title}</b>, {c.author} ({c.licence})</li>{/each}
      </ul>
    </div>
  {/if}
</div>

<style>
  .setup { display: flex; flex-direction: column; align-items: flex-start; gap: 12px; }
  .here { padding: 16px 18px; border-radius: 14px; background: var(--sunk); }
  .install:disabled { opacity: .5; }
  .head { display: flex; justify-content: space-between; align-items: center; align-self: stretch; }
  h4 { margin: 0; font: 600 16px var(--f-display); color: var(--primary); }
  h5 { display: flex; gap: 10px; margin: 0; font: 600 14px var(--f-display); color: var(--primary); }
  h5 span { font-weight: 500; color: var(--quiet); }
  p { margin: 0; font: 500 14px/1.45 var(--f-display); color: var(--second); }
  .quiet { color: var(--quiet); font-size: 13px; }
  .warn { align-self: stretch; padding: 10px 14px; border-radius: 12px; background: var(--problem-bg); color: var(--problem); }
  .on { display: flex; gap: 8px; align-items: center; font: 600 14px var(--f-display); color: var(--primary); cursor: pointer; }
  .band, .credits { align-self: stretch; display: grid; gap: 8px; justify-items: start; padding: 12px 14px; border-radius: 12px; background: var(--surface); }
  ul { margin: 0; padding: 0; list-style: none; columns: 2; column-gap: 24px; font: 500 13px/1.5 var(--f-display); color: var(--second); }
  li { break-inside: avoid; }
  li b { font-weight: 600; color: var(--primary); }
  .install { height: 36px; padding: 0 18px; border-radius: 18px; background: var(--accent); color: var(--on-fill); font: 600 15px var(--f-display); }
  .ghost { height: 32px; padding: 0 14px; border-radius: 16px; background: var(--raised); font: 600 14px var(--f-display); color: var(--primary); }
  .ghost:hover { background: var(--picked); }
  .link { font: 500 13px var(--f-display); color: var(--second); text-decoration: underline; }
  .link:hover { color: var(--primary); }
  .progress { justify-self: stretch; display: flex; flex-wrap: wrap; align-items: center; gap: 10px; font: 500 14px var(--f-display); color: var(--second); }
  .progress progress { flex: 1; min-width: 160px; accent-color: var(--accent); }
</style>
