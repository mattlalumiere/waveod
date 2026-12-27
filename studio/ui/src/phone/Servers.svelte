<script lang="ts">
  // The computer: find a waveod server (a scan of the local network, or a typed address), pair with it, forget it.
  // The app does the work (ios/Waveod/ServerScan.swift, Computer.swift); a browser cannot.
  import { t } from '../lib/i18n.svelte';
  import { errorText } from '../lib/api';
  import { ask, host as shell, type Status } from './host';

  type Scan = { postMessage(body: { host?: string; port: number; tls: boolean }): Promise<string[]> };
  const scan = (window as unknown as { webkit?: { messageHandlers?: { scan?: Scan } } }).webkit?.messageHandlers?.scan;

  let address = $state('');
  let found = $state<string[] | null>(null);
  let busy = $state(false);
  let status = $state<Status | null>(null);
  let code = $state('');
  let pairing = $state('');                           // the address being paired with
  let failed = $state('');

  const read = async () => { if (shell) status = await ask<Status>('status'); };
  $effect(() => {
    read();
    const event = (e: Event) => {
      const { event: name, data } = (e as CustomEvent<{ event: string; data: unknown }>).detail;
      if (name === 'code') code = String(data);
      if (name === 'link') read();
    };
    window.addEventListener('waveod', event);
    return () => window.removeEventListener('waveod', event);
  });

  async function pair(address: string) {
    pairing = address;
    code = failed = '';
    try {
      await ask('pair', address, shown, tls);
      location.reload();                              // the screens start again, on the computer
    } catch (e) {
      failed = errorText(e);
      pairing = code = '';
    }
  }
  async function forget() {
    await ask('forget');
    location.reload();
  }
  async function usePort() {
    if (valid) await ask('set_port', port);
    await read();
  }
  let port = $state(Number(localStorage.getItem('phone.port')) || 47815);
  let tls = $state(localStorage.getItem('phone.tls') !== 'off');
  let shown = $state(47815);                          // the port the results came from
  const valid = $derived(Number.isInteger(port) && port > 0 && port < 65536);

  $effect(() => {
    if (valid) localStorage.setItem('phone.port', String(port));
    localStorage.setItem('phone.tls', tls ? 'on' : 'off');
  });

  async function look(host?: string) {
    if (!scan || busy || !valid) return;
    busy = true;
    found = null;
    shown = port;
    try {
      found = await scan.postMessage({ host, port, tls });
    } catch {
      found = [];
    }
    busy = false;
  }
</script>

{#if status?.saved}
  <p class="saved">
    <strong>{status.saved.name}</strong> {status.saved.host}:{status.saved.port}<br />
    {t(status.link.state === 'connected' ? 'phone.connected' : 'phone.not_connected')} {status.link.message}
  </p>
  <label class="row">
    <span>{t('phone.port')}</span>
    <input class="port" type="number" min="1" max="65535" inputmode="numeric" bind:value={port} onchange={usePort} />
  </label>
  <button class="wide" onclick={forget}>{t('phone.forget')}</button>
{:else}
<label class="row">
  <span>{t('phone.port')}</span>
  <input class="port" type="number" min="1" max="65535" inputmode="numeric" bind:value={port} />
</label>
<label class="row">
  <span>{t('phone.tls')}</span>
  <input class="check" type="checkbox" bind:checked={tls} />
</label>
{#if !tls}<p class="warn">{t('phone.tls_off')}</p>{/if}

{#if scan}
  <button class="wide" disabled={busy || !valid} onclick={() => look()}>{busy ? t('phone.searching') : t('phone.find_servers')}</button>
  <form onsubmit={(e) => { e.preventDefault(); if (address.trim()) look(address.trim()); }}>
    <input bind:value={address} placeholder={t('phone.address')} inputmode="url" autocapitalize="off" autocorrect="off" />
    <button disabled={busy || !valid}>{t('phone.check')}</button>
  </form>
  {#if found?.length}
    <ul>
      {#each found as address (address)}
        <li class="row">
          <span>{address}:{shown}</span>
          <button disabled={!!pairing} onclick={() => pair(address)}>{t('phone.pair')}</button>
        </li>
      {/each}
    </ul>
  {:else if found}
    <p>{t('phone.none_found')}</p>
  {/if}
{:else}
  <p>{t('phone.scan_app_only')}</p>
{/if}
{#if pairing}
  <p>{t('phone.compare')}</p>
  <p class="code">{code || '······'}</p>
{/if}
{#if failed}<p class="warn" role="alert">{failed}</p>{/if}
{/if}

<style>
  button, input {
    font: inherit; color: inherit; background: var(--surface); border: 1px solid var(--deep);
    border-radius: var(--r-md); min-height: 48px; padding: 0 14px;
  }
  .wide { width: 100%; }
  .row { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 48px; }
  .row .port { flex: none; width: 7em; }
  .row .check { flex: none; padding: 0; }
  .check { width: 28px; height: 28px; min-height: 0; accent-color: var(--accent); }
  .warn { color: var(--problem); background: var(--problem-bg); border-radius: var(--r-sm); padding: 8px 10px; }
  form { display: flex; gap: 8px; margin: 8px 0; }
  input { flex: 1; min-width: 0; -webkit-user-select: text; user-select: text; }
  ul { margin: 8px 0; padding: 0; list-style: none; }
  .code { font-size: 40px; font-weight: 700; letter-spacing: 6px; text-align: center; color: var(--primary); }
  p { margin: 8px 0; color: var(--second); }
</style>
