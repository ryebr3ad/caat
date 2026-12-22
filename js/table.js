import { key } from './store.js';
import { el, node, normalize } from './ui.js';
import { money, percent, columnValues } from './calculations.js';

const names = new Intl.Collator('en', { sensitivity: 'base' });

function compareRows(left, right, sort) {
  const a = left.values[sort.column];
  const b = right.values[sort.column];
  if (a == null || b == null) return Number(a == null) - Number(b == null);
  const comparison = sort.column === 0 ? names.compare(a, b) : a - b;
  return sort.direction * comparison;
}

export class InventoryTable {
  constructor(store, openMatch, openHistory) {
    this.openHistory = openHistory;
    this.store = store;
    this.openMatch = openMatch;
    this.sort = null;
    const headers = document.querySelectorAll('#rows-table th:not(:last-child)');
    headers.forEach((header, column) => {
      const button = node('button', header.textContent);
      button.type = 'button';
      button.addEventListener('click', () => {
        this.toggleSort(column);
        headers.forEach(cell => cell.removeAttribute('aria-sort'));
        if (this.sort) {
          header.setAttribute('aria-sort', this.sort.direction === 1 ? 'ascending' : 'descending');
        }
        this.render();
      });
      header.replaceChildren(button);
    });
    for (const id of ['search', 'sheet', 'stock', 'filter']) {
      el(id).addEventListener('input', () => this.render());
    }
  }

  toggleSort(column) {
    if (this.sort?.column !== column) {
      this.sort = { column, direction: 1 };
    } else if (this.sort.direction === 1) {
      this.sort.direction = -1;
    } else {
      this.sort = null;
    }
  }

  render() {
    const query = normalize(el('search').value);
    const output = document.createDocumentFragment();
    const visible = [];
    for (const row of this.store.rows) {
      const sku = this.store.links[key(row)];
      const product = typeof sku === 'object' ? sku : this.store.products.get(sku);
      const priced = product?.low != null;
      if (el('sheet').value && el('sheet').value !== row.sheet) continue;
      if (el('stock').value && !(Number(row.remaining) > 0)) continue;
      if (!normalize(row.item).includes(query)) continue;
      if (el('filter').value === 'missing' && priced || el('filter').value === 'priced' && !priced) continue;
      visible.push({ row, sku, product, priced, values: columnValues(row, product) });
    }
    if (this.sort) visible.sort((a, b) => compareRows(a, b, this.sort));
    for (const { row, sku, product, priced, values } of visible) {
      const tr = node('tr', '');
      const item = node('td', row.item);
      if (product?.path && Number.isSafeInteger(product.id) && product.id > 0) {
        const link = node('a', row.item);
        link.href = 'https://www.tcgplayer.com/product/' + product.id;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        item.replaceChildren(link);
      }
      item.append(node('small', row.sheet));
      tr.append(item);
      const [, cost, low, difference, change, market, mark_diff, mark_change, mid, purchased, remaining, total, balance] = values;
      const cells = [
        money(cost), money(low), money(difference), change == null ? '—' : percent.format(change),
        money(market), money(mark_diff), mark_change == null ? '—' : percent.format(mark_change), money(mid), purchased, remaining, money(total), money(balance)
      ];
      for (const value of cells) tr.append(node('td', value));
      if (this.sort) tr.children[this.sort.column].classList.add('sorted');
      const match = node('td', '');
      const button = node('button', sku ? 'Edit match' : 'Match product');
      button.type = 'button';
      button.addEventListener('click', () => this.openMatch(row));
      match.append(button);
      if (product?.path) {
        const history = node('button', 'Price history');
        history.type = 'button';
        history.addEventListener('click', () => this.openHistory(product));
        match.append(history);
        match.append(node('small', product.name + ' · ' + product.variant + ' · ' + (priced ? 'Checked ' + new Date(product.checked).toLocaleString() : 'No Low price')));
        if (product.failed) match.append(node('small', 'Refresh failed · previous snapshot'));
      } else if (sku) match.append(node('small', product ? product.name + (priced ? '' : ' · No Low price') : 'SKU ' + sku + ' · Awaiting CSV price'));
      tr.append(match);
      output.append(tr);
    }
    el('rows').replaceChildren(output);
    el('count').textContent = visible.length.toLocaleString() + ' of ' + this.store.rows.length.toLocaleString() + ' lots';
  }
}
