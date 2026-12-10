from __future__ import annotations

VERSION_MAQUETTE = "syscohada-2018-simplifie"

# Maquette simplifiée du bilan SYSCOHADA révisé (système normal).
# Les lignes de détail portent un préfixe de compte ; les lignes de total
# agrègent les lignes de détail qui les précèdent. La version est explicite
# afin de ne pas faire passer une maquette simplifiée pour le modèle officiel.
MAQUETTE_ROWS: list[dict] = [
    # ACTIF
    {"code_ligne": "AF", "libelle": "Immobilisations incorporelles", "cote": "actif", "rang": 10, "prefixe_compte": "21", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "AG", "libelle": "Immobilisations corporelles", "cote": "actif", "rang": 11, "prefixe_compte": "22", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "AG", "libelle": "Immobilisations corporelles", "cote": "actif", "rang": 12, "prefixe_compte": "23", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "AG", "libelle": "Immobilisations corporelles", "cote": "actif", "rang": 13, "prefixe_compte": "24", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "AG", "libelle": "Immobilisations corporelles", "cote": "actif", "rang": 14, "prefixe_compte": "25", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "AH", "libelle": "Immobilisations financières", "cote": "actif", "rang": 15, "prefixe_compte": "26", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "AH", "libelle": "Immobilisations financières", "cote": "actif", "rang": 16, "prefixe_compte": "27", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "AI", "libelle": "Amortissements et dépréciations des immobilisations", "cote": "actif", "rang": 17, "prefixe_compte": "28", "colonne": "amortissement", "niveau": "detail"},
    {"code_ligne": "AI", "libelle": "Amortissements et dépréciations des immobilisations", "cote": "actif", "rang": 18, "prefixe_compte": "29", "colonne": "amortissement", "niveau": "detail"},
    {"code_ligne": "AJ", "libelle": "TOTAL ACTIF IMMOBILISE", "cote": "actif", "rang": 20, "prefixe_compte": "", "colonne": "total", "niveau": "total"},

    {"code_ligne": "BA", "libelle": "Stocks", "cote": "actif", "rang": 30, "prefixe_compte": "31", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BA", "libelle": "Stocks", "cote": "actif", "rang": 31, "prefixe_compte": "32", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BA", "libelle": "Stocks", "cote": "actif", "rang": 32, "prefixe_compte": "33", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BA", "libelle": "Stocks", "cote": "actif", "rang": 33, "prefixe_compte": "34", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BA", "libelle": "Stocks", "cote": "actif", "rang": 34, "prefixe_compte": "35", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BA", "libelle": "Stocks", "cote": "actif", "rang": 35, "prefixe_compte": "36", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BA", "libelle": "Stocks", "cote": "actif", "rang": 36, "prefixe_compte": "37", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BA", "libelle": "Stocks", "cote": "actif", "rang": 37, "prefixe_compte": "38", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BA", "libelle": "Dépréciations des stocks", "cote": "actif", "rang": 38, "prefixe_compte": "39", "colonne": "amortissement", "niveau": "detail"},

    {"code_ligne": "BB", "libelle": "Créances clients", "cote": "actif", "rang": 50, "prefixe_compte": "41", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BC", "libelle": "Autres créances", "cote": "actif", "rang": 51, "prefixe_compte": "409", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BC", "libelle": "Autres créances", "cote": "actif", "rang": 52, "prefixe_compte": "445", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BC", "libelle": "Autres créances", "cote": "actif", "rang": 53, "prefixe_compte": "449", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BD", "libelle": "Dépréciations des créances", "cote": "actif", "rang": 61, "prefixe_compte": "49", "colonne": "amortissement", "niveau": "detail"},
    {"code_ligne": "BK", "libelle": "TOTAL ACTIF CIRCULANT", "cote": "actif", "rang": 70, "prefixe_compte": "", "colonne": "total", "niveau": "total"},

    {"code_ligne": "BE", "libelle": "Trésorerie actif", "cote": "actif", "rang": 80, "prefixe_compte": "50", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BE", "libelle": "Trésorerie actif", "cote": "actif", "rang": 81, "prefixe_compte": "51", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BE", "libelle": "Trésorerie actif", "cote": "actif", "rang": 82, "prefixe_compte": "52", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BE", "libelle": "Trésorerie actif", "cote": "actif", "rang": 83, "prefixe_compte": "53", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BE", "libelle": "Trésorerie actif", "cote": "actif", "rang": 84, "prefixe_compte": "54", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BE", "libelle": "Trésorerie actif", "cote": "actif", "rang": 85, "prefixe_compte": "55", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BE", "libelle": "Trésorerie actif", "cote": "actif", "rang": 86, "prefixe_compte": "56", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BE", "libelle": "Trésorerie actif", "cote": "actif", "rang": 87, "prefixe_compte": "57", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BE", "libelle": "Trésorerie actif", "cote": "actif", "rang": 88, "prefixe_compte": "58", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "BF", "libelle": "Dépréciations de trésorerie", "cote": "actif", "rang": 89, "prefixe_compte": "59", "colonne": "amortissement", "niveau": "detail"},
    {"code_ligne": "BT", "libelle": "TOTAL TRESORERIE ACTIF", "cote": "actif", "rang": 95, "prefixe_compte": "", "colonne": "total", "niveau": "total"},
    {"code_ligne": "BZ", "libelle": "TOTAL ACTIF", "cote": "actif", "rang": 99, "prefixe_compte": "", "colonne": "total", "niveau": "total"},

    # PASSIF
    {"code_ligne": "CA", "libelle": "Capital", "cote": "passif", "rang": 10, "prefixe_compte": "10", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "CB", "libelle": "Réserves", "cote": "passif", "rang": 11, "prefixe_compte": "11", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "CC", "libelle": "Report à nouveau", "cote": "passif", "rang": 12, "prefixe_compte": "12", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "CD", "libelle": "Résultat net de l'exercice", "cote": "passif", "rang": 13, "prefixe_compte": "13", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "CE", "libelle": "Subventions d'investissement et provisions réglementées", "cote": "passif", "rang": 14, "prefixe_compte": "14", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "CE", "libelle": "Subventions d'investissement et provisions réglementées", "cote": "passif", "rang": 15, "prefixe_compte": "15", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "CZ", "libelle": "TOTAL CAPITAUX PROPRES", "cote": "passif", "rang": 20, "prefixe_compte": "", "colonne": "total", "niveau": "total"},

    {"code_ligne": "DA", "libelle": "Emprunts et dettes financières", "cote": "passif", "rang": 30, "prefixe_compte": "16", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "DA", "libelle": "Emprunts et dettes financières", "cote": "passif", "rang": 31, "prefixe_compte": "17", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "DA", "libelle": "Emprunts et dettes financières", "cote": "passif", "rang": 32, "prefixe_compte": "18", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "DA", "libelle": "Emprunts et dettes financières", "cote": "passif", "rang": 33, "prefixe_compte": "19", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "DB", "libelle": "Dettes fournisseurs", "cote": "passif", "rang": 40, "prefixe_compte": "40", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "DC", "libelle": "Dettes fiscales et sociales", "cote": "passif", "rang": 41, "prefixe_compte": "42", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "DC", "libelle": "Dettes fiscales et sociales", "cote": "passif", "rang": 42, "prefixe_compte": "43", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "DC", "libelle": "Dettes fiscales et sociales", "cote": "passif", "rang": 43, "prefixe_compte": "443", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "DC", "libelle": "Dettes fiscales et sociales", "cote": "passif", "rang": 44, "prefixe_compte": "444", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "DC", "libelle": "Dettes fiscales et sociales", "cote": "passif", "rang": 45, "prefixe_compte": "44", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "DC", "libelle": "Dettes fiscales et sociales", "cote": "passif", "rang": 46, "prefixe_compte": "45", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "DD", "libelle": "Autres dettes", "cote": "passif", "rang": 48, "prefixe_compte": "419", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "DD", "libelle": "Autres dettes", "cote": "passif", "rang": 49, "prefixe_compte": "46", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "DD", "libelle": "Autres dettes", "cote": "passif", "rang": 50, "prefixe_compte": "47", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "DD", "libelle": "Autres dettes", "cote": "passif", "rang": 51, "prefixe_compte": "48", "colonne": "brut", "niveau": "detail"},
    {"code_ligne": "DZ", "libelle": "TOTAL DETTES", "cote": "passif", "rang": 60, "prefixe_compte": "", "colonne": "total", "niveau": "total"},
    {"code_ligne": "DP", "libelle": "TOTAL PASSIF", "cote": "passif", "rang": 70, "prefixe_compte": "", "colonne": "total", "niveau": "total"},
]
