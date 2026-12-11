// Accès au stockage local tolérant aux navigateurs intégrés (WhatsApp,
// Instagram, mode privé strict...) où localStorage/sessionStorage peuvent
// lever une exception et laisser l'application sur un écran blanc.

function sur<T>(action: () => T, secours: T): T {
  try {
    return action();
  } catch {
    return secours;
  }
}

export const stockageLocal = {
  lire(cle: string): string | null {
    return sur(() => window.localStorage.getItem(cle), null);
  },
  ecrire(cle: string, valeur: string) {
    sur(() => window.localStorage.setItem(cle, valeur), undefined);
  },
};

export const stockageSession = {
  lire(cle: string): string | null {
    return sur(() => window.sessionStorage.getItem(cle), null);
  },
  ecrire(cle: string, valeur: string) {
    sur(() => window.sessionStorage.setItem(cle, valeur), undefined);
  },
};
