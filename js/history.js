import { el, node } from './ui.js';
import { money } from './calculations.js';

export class HistoryDialog {
  constructor(api) {
    this.api = api;
  }

  async open(product) {
    this.product = product;
    const rows = el('history-rows');
    const message = el('history-status');
    rows.replaceChildren();
    el('history-name').textContent = [product.name, product.variant].filter(Boolean).join(' / ');
    message.textContent = 'Loading prices...';
    el('history').showModal();
    try {
      const days = await this.api.history(product);
      if (this.product !== product) return;
      message.textContent = days.length ? 'Latest saved prices for each day, newest first.' : 'No recorded prices yet.';
      for (const { day, low, market, mid } of days) {
        const row = node('tr', '');
        for (const value of [day, money(low), money(market), money(mid)]) {
          row.append(node('td', value));
        }
        rows.append(row);
      }
    } catch (error) {
      if (this.product === product) message.textContent = error.message;
    }
  }
}
