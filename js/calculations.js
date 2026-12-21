const currency = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
export const money = value => isNumberMissing(value) ? '—' : currency.format(Number(value));
export const percent = new Intl.NumberFormat('en-US', {
  style: 'percent', minimumFractionDigits: 2, maximumFractionDigits: 2
});
function numeric(value) {
  return isNumberMissing(value) ? null : Number(value);
}

function isNumberMissing(value) {
  return value == null || value === '' || !Number.isFinite(Number(value));
}

export function columnValues(row, product) {
  const cost = numeric(row.cost);
  const low = numeric(product?.low);
  const difference = cost == null || low == null ? null : low - cost;
  const change = difference == null || cost === 0 ? null : difference / cost;
  return [
    row.item, cost, low, difference, change, numeric(product?.market), numeric(product?.mid),
    numeric(row.quantity), numeric(row.remaining), numeric(row.total), numeric(row.remaining_cost)
  ];
}
