# GearRadar

Statische GitHub-Pages-Web-App zur Planung von Kamera-Upgrades, Verwaltung von Bestandsverkäufen, Online-Preisabruf und Kauf-/Finanzierungsentscheidungen.

**Live:** https://tmoe555v2.github.io/gear-radar/

## Funktionen

- **Übersicht & Simulator**: Freies Budget, Verkaufs-Pipeline, „Was-wäre-wenn“-Simulator (Sparrate, Privatpreis-Abweichung, Sofort-Ankauf), nächste Schritte, Saison-Timing und Top-Angebote.
- **Wunschliste**: Kaufzeitpunkte (*Nur Sparrate*, *Mit Verkauf*, *In Reihenfolge*), Gegenfinanzierung durch Bestands-Artikel, automatischer **Calumet Gebraucht/Neu + Rebuy**-Preisabruf sowie direkter **0%-Finanzierung vs. eBay-Direktkauf**-Vergleich.
- **Mein Bestand (Verkauf)**: Privatverkauf (inkl. optionalem eBay-Verkauft-Durchschnitt) vs. automatischer **Rebuy**-Ankaufspreis (oder Zustand-Schätzung als Fallback).
- **Markt-Monitor**: Suchprofile mit 1-Klick-Links, Quick-Import-Parser für Inseratstexte, Preisverlauf und Deal-Score (0–100) inkl. Garantie-Risikoaufschlag.
- **GitHub-Sync & automatische Preisaktualisierung**: JSON-Backups lassen sich mit einem hinterlegten GitHub-Token direkt aus der Web-App in `static/default-save.json` speichern. Die GitHub Action ([pages.yml](.github/workflows/pages.yml)) aktualisiert [tradein-prices.json](static/tradein-prices.json) und [buy-prices.json](static/buy-prices.json) täglich (`06:00 UTC`) sowie bei jedem Push.

## Tests & Preis-Update lokal

```bash
python3 -m unittest discover -s tests -v
python3 scripts/update_tradein_prices.py --best-effort
```
