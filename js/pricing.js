import { key } from './store.js';
import { el, status } from './ui.js';

export class PriceRefresh {
  constructor(store, api, render) {
    this.store = store;
    this.api = api;
    this.render = render;
    el('refresh').onclick = () => this.refresh();
    setInterval(() => {
      this.api.feeds.clear();
      this.refresh();
    }, 86400000);
  }

  updateSummary() {
    const matches = new Set(this.store.rows.map(row => this.store.links[key(row)]).filter(link => link?.path));
    const failed = [...matches].filter(link => link.failed).length;
    el('sync').textContent = matches.size
      ? matches.size + ' products linked to TCGCSV. ' + (failed ? failed + ' refreshes failed. Check previous prices below.' : 'Prices refresh on opening and daily while open.')
      : 'Choose Match product, then select a game, set and product. Matches are saved in inventory.db.';
  }
  async refresh() {
    if (el('refresh').disabled) return;
    el('refresh').disabled = true;
    const groups = new Map();
    for (const row of this.store.rows) {
      const link = this.store.links[key(row)];
      if (!link?.path) continue;
      if (!groups.has(link.path)) groups.set(link.path, new Set());
      groups.get(link.path).add(link);
    }
    try {
      const updates = new Map();
      let index = 0;
      for (const [path, links] of groups) {
        el('sync').textContent = 'Refreshing set ' + (++index) + ' of ' + groups.size;
        const url = path + '/prices';
        this.api.feeds.delete(url);
        try {
          const prices = await this.api.feed(url);
          for (const link of links) {
            const price = prices.find(([id, variant]) => id === link.id && variant === link.variant);
            updates.set(link, {
              ...link, low: price?.[2] ?? null, market: price?.[3] ?? null,
              mid: price?.[4] ?? null, checked: Date.now(), failed: false
            });
          }
        } catch {
          for (const link of links) updates.set(link, { ...link, failed: true });
        }
      }
      if (groups.size) {
        const links = {};
        for (const [item, link] of Object.entries(this.store.links)) {
          if (updates.has(link)) links[item] = updates.get(link);
        }
        await this.store.persist({ operation: 'refresh', links });
      }
      this.render();
    } catch (error) {
      status(error.message, true);
    } finally {
      el('refresh').disabled = false;
      this.updateSummary();
    }
  }
}
