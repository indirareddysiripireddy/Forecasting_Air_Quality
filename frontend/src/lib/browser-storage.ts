// Preferences remain usable in memory when browser privacy settings deny storage.
export const browserStorage = {
  getItem(key: string): string | null {
    try {
      return window.localStorage.getItem(key);
    } catch {
      return null;
    }
  },
  setItem(key: string, value: string): void {
    try {
      window.localStorage.setItem(key, value);
    } catch {
      // Optional browser overrides must not prevent API/auth initialization.
    }
  },
  removeItem(key: string): void {
    try {
      window.localStorage.removeItem(key);
    } catch {
      // The in-memory preference is still reset by the caller.
    }
  },
};
