import { HistoryDialog } from './history.js';
import { InventoryApi } from './api.js';
import { InventoryStore } from './store.js';
import { InventoryTable } from './table.js';
import { MatchDialog } from './matching.js';
import { PriceRefresh } from './pricing.js';
import { el, normalize, status } from './ui.js';

const api = new InventoryApi();
const store = new InventoryStore(api);
const historyDialog = new HistoryDialog(api);
const table = new InventoryTable(store, row => dialog.openMatch(row), product => historyDialog.open(product));
const pricing = new PriceRefresh(store, api, () => table.render());
const dialog = new MatchDialog(store, api, () => {
  pricing.updateSummary();
  table.render();
});

async function loadWorkbook() {
  try {
    const data = await api.inventory();
    await store.loadMatches(data.storageKey);
    store.rows = data.rows;
    pricing.updateSummary();
    const current = el('sheet').value;
    el('sheet').replaceChildren(new Option('All inventory', ''), ...[...new Set(store.rows.map(row => row.sheet))].map(name => new Option(name)));
    el('sheet').value = [...el('sheet').options].some(option => option.value === current) ? current : '';
    table.render();
  } catch (error) { status(error.message, true); }
}
el('csv').addEventListener('change', async event => {
  const file = event.target.files[0];
  if (!file) return;
  try {
    const products = await api.prices(file);
    store.products = new Map(products.map(p => [p.id, { ...p, search: normalize([p.name, p.set, p.game, p.condition].join(' ')) }]));
    status('Loaded ' + file.name + ' · ' + products.length.toLocaleString() + ' products. Prices reflect this CSV snapshot.');
    table.render();
  } catch (error) { status(error.message + ' Previous prices, if any, are still displayed.', true); }
  finally { event.target.value = ''; }
});
el('reload').addEventListener('click', loadWorkbook);
loadWorkbook().then(() => pricing.refresh());
