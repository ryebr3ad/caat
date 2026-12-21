import { status } from './ui.js';

export const key = row => JSON.stringify([row.sheet, row.item]);

export class InventoryStore {
  rows = [];
  products = new Map();
  links = {};
  pendingWrite = Promise.resolve();

  constructor(api) {
    this.api = api;
  }

  persist(action) {
    const body = JSON.stringify(action);
    const write = this.pendingWrite.then(async () => {
      this.links = await this.api.matches(body);
    });
    this.pendingWrite = write.catch(() => {});
    return write;
  }

  async loadMatches(storageKey) {
    let saved;
    try {
      saved = localStorage.getItem(storageKey);
    } catch {
      status('Browser storage unavailable. Open the original browser to import prior matches.', true);
    }
    const links = saved ? JSON.parse(saved) : {};
    await this.persist({ operation: 'import', links });
    if (saved) {
      try {
        localStorage.setItem(storageKey + ':backup', saved);
        localStorage.removeItem(storageKey);
      } catch {
        status('Imported matches. Could not archive the old browser data.', true);
      }
    }
  }
}
