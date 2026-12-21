async function request(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

export class InventoryApi {
  feeds = new Map();

  inventory() {
    return request('/inventory');
  }

  history({ path, id, variant }) {
    return request('/history?' + new URLSearchParams({ path, id, variant }));
  }

  prices(file) {
    return request('/prices', { method: 'POST', headers: { 'Content-Type': 'text/csv' }, body: file });
  }

  matches(body) {
    return request('/matches', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body
    });
  }

  feed(path) {
    if (!this.feeds.has(path)) {
      const pending = request('/feed/' + path).catch(error => {
        this.feeds.delete(path);
        throw error;
      });
      this.feeds.set(path, pending);
    }
    return this.feeds.get(path);
  }
}
