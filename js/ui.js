export const el = id => document.getElementById(id);
export const normalize = value => value.normalize('NFKD').toLowerCase().replace(/\p{M}/gu, '').replace(/[^a-z0-9]+/g, ' ').trim();
export function status(message, error = false) {
  el('status').textContent = message;
  el('status').classList.toggle('error', error);
}
export function node(tag, value) {
  const element = document.createElement(tag);
  element.textContent = value;
  return element;
}
