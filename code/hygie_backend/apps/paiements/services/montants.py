"""Présentation des montants dans les messages (le franc CFA n'a pas de subdivision)."""


def formater_montant(montant):
    """5000.00 -> « 5 000 FCFA » (espace insécable entre les milliers)."""
    return f"{montant:,.0f}".replace(',', '\u202f') + '\u00a0FCFA'
