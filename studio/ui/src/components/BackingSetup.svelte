<!--
  The backing track's separation tool (waveod_studio/backing/setup.py), inside its overlay: what it is, where each
  model comes from and what it takes, the publisher's notice on its terms, accepted before anything is downloaded
  and readable afterwards, the progress of the install, and removing it.
-->
<script lang="ts">
  import { backing } from '../lib/backing.svelte';
  import { studio } from '../lib/store.svelte';
  import { t, type MsgKey } from '../lib/i18n.svelte';

  const info = $derived(backing.info);
  const job = $derived(info?.job ?? null);
  const running = $derived(job?.state === 'running');
  let chosen = $state('');
  let accepted = $state('');                // the model whose notice was ticked
  const model = $derived(info?.models.find((m) => m.id === chosen) ?? info?.models[0]);
  const size = (n: number) => (n >= 1e9 ? `${(n / 1e9).toFixed(1)} GB` : `${Math.max(1, Math.round(n / 1e6))} MB`);
  const partsOf = (keys: string[]) => keys.map((k) => t(`backing.part_${k}` as MsgKey)).join(', ');

  async function remove() {
    const yes = await studio.ask({
      title: t('backing.tool_remove_title'), text: t('backing.tool_remove_text'),
      actions: [{ id: 'cancel', label: t('backing.cancel') }, { id: 'remove', label: t('backing.tool_remove'), kind: 'danger' }],
    });
    if (yes === 'remove') void backing.removeTool();
  }
</script>

<div class="setup">
  <div class="head">
    <h4>{t('backing.tool')}</h4>
    <button class="ghost" onclick={() => (backing.view = 'song')}>{t('backing.back')}</button>
  </div>
  {#if !info}
    <p>{t('backing.tool_reading')}</p>
  {:else}
    <p>{t('backing.tool_what', { engine: info.engine })}</p>
    {#if info.reason}
      <p class="warn">{info.reason === 'macos' ? t('py.backing_setup_macos') : t('py.backing_setup_platform')}</p>
    {/if}
    <div role="radiogroup" aria-label={t('backing.model')}>
      {#each info.models as m (m.id)}
        <label class={['model', { on: m.id === model?.id }]}>
          <input type="radio" name="sep-model" checked={m.id === model?.id} disabled={running} onchange={() => (chosen = m.id)} />
          <span>
            <b>{t('backing.model_parts', { parts: partsOf(m.parts) })}</b>
            <small>{m.installed ? t('backing.tool_installed') : t('backing.tool_needs', { download: size(m.download), disk: size(m.disk) })}</small>
          </span>
        </label>
      {/each}
    </div>
    {#if model}
      <p class="quiet">{t('backing.tool_source')}
        <button class="link" onclick={() => void backing.terms(model.id)}>{model.publisher.replace('https://', '')}</button>
        · {t('backing.tool_free', { size: size(info.free) })}</p>
    {/if}
    <div class="notice">
      <p>{t('backing.notice')}</p>
      <button class="link" onclick={() => void backing.terms()}>{t('backing.notice_link')}</button>
    </div>
    {#if running && job}
      <div class="progress">
        <span>{t(`backing.step_${job.step}` as MsgKey)}</span>
        <progress max={job.total || 1} value={job.total ? job.done : undefined}></progress>
        <button class="ghost" onclick={() => void backing.cancelInstall()}>{t('backing.cancel')}</button>
      </div>
    {:else}
      {#if job?.state === 'failed'}<p class="warn">{job.error}</p>{/if}
      {#if model && !model.installed && !info.reason}
        <label class="accept">
          <input type="checkbox" checked={accepted === model.id} onchange={(e) => (accepted = e.currentTarget.checked ? model.id : '')} />
          {t('backing.accept')}
        </label>
        <button class="install" disabled={accepted !== model.id} onclick={() => void backing.install(model.id, model.accept)}>
          {t('backing.install', { size: size(model.download) })}
        </button>
      {/if}
      {#if info.present}<button class="link" onclick={() => void remove()}>{t('backing.tool_remove')}</button>{/if}
    {/if}
  {/if}
</div>

<style>
  .setup { display: flex; flex-direction: column; align-items: flex-start; gap: 10px; }
  .setup [role='radiogroup'] { display: grid; gap: 6px; align-self: stretch; }
  .head { display: flex; justify-content: space-between; align-items: center; align-self: stretch; }
  h4 { margin: 0; font: 600 16px var(--f-display); color: var(--primary); }
  p { margin: 0; font: 500 14px/1.45 var(--f-display); color: var(--second); }
  .quiet { color: var(--quiet); font-size: 13px; }
  .warn { align-self: stretch; padding: 10px 14px; border-radius: 12px; background: var(--problem-bg); color: var(--problem); }
  .model { display: flex; gap: 10px; align-items: baseline; padding: 8px 12px; border-radius: 12px; background: var(--surface); cursor: pointer; }
  .model.on { background: var(--picked); }
  .model span { display: grid; gap: 2px; }
  .model b { font: 600 14px var(--f-display); color: var(--primary); }
  .model small { font: 500 12px var(--f-display); color: var(--quiet); }
  .notice { align-self: stretch; display: grid; gap: 6px; justify-items: start; padding: 10px 14px; border-radius: 12px; background: var(--surface); }
  .accept { display: flex; gap: 8px; align-items: center; font: 500 14px var(--f-display); color: var(--primary); cursor: pointer; }
  .install { height: 36px; padding: 0 18px; border-radius: 18px; background: var(--accent); color: var(--on-fill); font: 600 15px var(--f-display); }
  .install:disabled { opacity: 0.4; cursor: default; }
  .ghost { height: 32px; padding: 0 14px; border-radius: 16px; background: var(--raised); font: 600 14px var(--f-display); color: var(--primary); }
  .ghost:hover { background: var(--picked); }
  .link { font: 500 13px var(--f-display); color: var(--second); text-decoration: underline; }
  .link:hover { color: var(--primary); }
  .progress { align-self: stretch; display: flex; flex-wrap: wrap; align-items: center; gap: 10px; font: 500 14px var(--f-display); color: var(--second); }
  .progress progress { flex: 1; min-width: 160px; accent-color: var(--accent); }
</style>
