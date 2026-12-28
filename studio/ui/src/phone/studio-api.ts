// The `window.pywebview.api` of Studio's page inside the app (Configuration): each operation goes to the paired
// computer, which refuses what a mobile device may not do. The page's preferences stay on this device.

import { ask } from './host';
import { PREFS, prefs as read } from './theme';

export function studioApi() {
  const local: Record<string, (...args: unknown[]) => Promise<unknown>> = {
    prefs: async () => read(),
    set_prefs: async (changes) => localStorage.setItem(PREFS, JSON.stringify({ ...read(), ...(changes as object) })),
    set_language: async () => null,
  };
  return new Proxy({}, {
    get(_, name) {
      // `then` must be absent: a promise that resolves to this object would otherwise call it
      if (typeof name !== 'string' || name === 'then') return undefined;
      return local[name] ?? ((...args: unknown[]) => ask('call', name, args));
    },
  });
}
