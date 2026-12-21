import { key } from './store.js';
import { el, node, normalize } from './ui.js';
import { money } from './calculations.js';

const alphabetical = new Intl.Collator('en', { sensitivity: 'base', numeric: true });
function fillSelect(id, placeholder, entries) {
  const sorted = [...entries].sort((a, b) => alphabetical.compare(a[1], b[1]));
  el(id).replaceChildren(new Option(placeholder, ''), ...sorted.map(([value, name]) => new Option(name, value)));
}

export class MatchDialog {
  generation = 0;
  options = [];

  constructor(store, api, onChange) {
    this.store = store;
    this.api = api;
    this.onChange = onChange;
    el('game').onchange = () => this.loadSets();
    el('group').onchange = () => this.loadProducts();
    el('lookup').addEventListener('input', () => this.choices());
    el('unlink').addEventListener('click', () => this.saveMatch(null));
  }

  async loadSets(selected = '') {
    const token = ++this.generation;
    const game = el('game').value;
    fillSelect('group', 'Choose a set', []);
    this.options = [];
    this.choices();
    el('message').textContent = game ? 'Loading sets…' : '';
    if (!game) return;
    try {
      const groups = await this.api.feed(game + '/groups');
      if (token !== this.generation) return;
      fillSelect('group', 'Choose a set', groups);
      el('message').textContent = '';
      if (selected) {
        el('group').value = selected;
        await this.loadProducts();
      }
    } catch (error) {
      if (token === this.generation) el('message').textContent = error.message;
    }
  }
  async loadProducts() {
    const token = ++this.generation;
    const path = el('game').value + '/' + el('group').value;
    this.options = [];
    this.choices();
    el('message').textContent = '';
    if (!el('group').value) return;
    el('message').textContent = 'Loading products…';
    try {
      const [products, prices] = await Promise.all([this.api.feed(path + '/products'), this.api.feed(path + '/prices')]);
      if (token !== this.generation) return;
      const names = new Map(products);
      this.options = prices.filter(([id]) => names.has(id)).map(([id, variant, low, market, mid]) => ({
        path, id, variant, low, market, mid, name: names.get(id), search: normalize(names.get(id)), checked: Date.now()
      }));
      el('message').textContent = 'TCGCSV · ' + this.options.length + ' product variants';
      this.choices();
    } catch (error) {
      if (token === this.generation) el('message').textContent = error.message;
    }
  }
  choices() {
    const input = el('lookup').value.trim();
    const words = normalize(input).split(' ').filter(Boolean);
    const candidates = [];
    if (words.length || this.options.length) {
      for (const product of (el('group').value ? this.options : this.store.products.values())) {
        if (String(product.id) === input || words.every(word => product.search.includes(word))) candidates.push(product);
      }
    }
    candidates.sort((a, b) => alphabetical.compare(a.name, b.name) ||
      alphabetical.compare(a.variant || a.condition || '', b.variant || b.condition || ''));
    const list = el('choices');
    list.replaceChildren();
    if (!candidates.length) list.append(node('p', this.options.length || this.store.products.size ? 'Try fewer words or clear the search.' : 'Choose a game and set above.'));
    for (const product of candidates.slice(0, 30)) {
      const button = node('button', product.name + ' · ' + money(product.low));
      button.type = 'button';
      if (product.path) button.append(node('small', 'TCGCSV · ' + product.variant + ' · Product ' + product.id));
      else button.append(node('small', [product.game, product.set, product.condition, 'SKU ' + product.id].filter(Boolean).join(' · ')));
      button.addEventListener('click', () => this.saveMatch(product.path ? product : product.id));
      list.append(button);
    }
    if (candidates.length > 30) list.append(node('small', 'Showing 30 results. Refine your search for more specific matches.'));
  }
  async openMatch(row) {
    this.row = row;
    const sku = this.store.links[key(row)];
    el('matchName').textContent = row.item + ' · Select the same package size, edition and condition.';
    el('lookup').value = '';
    el('unlink').disabled = !sku;
    this.options = [];
    const token = ++this.generation;
    fillSelect('game', 'Choose a game', []);
    fillSelect('group', 'Choose a set', []);
    this.choices();
    el('message').textContent = 'Loading TCGCSV…';
    el('match').showModal();
    try {
      const games = await this.api.feed('categories');
      if (token !== this.generation) return;
      fillSelect('game', 'Choose a game', games);
      const [game, group] = sku?.path?.split('/') || [];
      const suggested = games.find(([, name]) => normalize(name).includes(normalize(row.sheet)));
      el('game').value = game || suggested?.[0] || '';
      await this.loadSets(group);
    } catch (error) {
      if (token === this.generation) el('message').textContent = error.message;
    }
  }
  async saveMatch(sku) {
    try {
      await this.store.persist({ operation: 'save', item: key(this.row), link: sku });
      el('match').close();
      this.onChange();
    } catch (error) {
      el('message').textContent = error.message;
    }
  }
}
