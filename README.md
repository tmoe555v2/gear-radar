# GearRadar — Kamera-Gear Kauf- & Verkaufs-Entscheider

Lokale Web-App zur Planung von Kamera-Upgrades, Verwaltung von Bestandsverkäufen, Überwachung des Gebrauchtmarkts und Analyse von Kauf-/Verkaufsentscheidungen.

## Starten

Voraussetzung: Python 3.9+ (keine externen Pakete erforderlich, reine Python-Standardbibliothek + SQLite).

```bash
cd /Users/tim/.gemini/antigravity/scratch/gear-radar
python3 server.py
```

Danach im Browser öffnen: **http://127.0.0.1:8765**

Optional kann ein anderer Port per Umgebungsvariable gewählt werden:

```bash
GEARRADAR_PORT=8080 python3 server.py
```

## Funktionen

- **Übersicht & Analyse**: Freies Budget, Verkaufs-Pipeline, 12-Monats-Cashflow-Chart mit Kauf-Meilensteinen, „Was-wäre-wenn“-Simulator (Sparrate, Preisnachlass, Sofort-Ankauf) und priorisierter Aktionsplan.
- **Wunschliste & Timeline**: Berechnet für jedes Wunsch-Gear drei Szenarien (*Ohne Verkäufe*, *Mit verknüpftem Verkauf*, *In Prioritäts-Reihenfolge*) sowie optimale Verkaufskombinationen zum sofortigen Freischalten.
- **Mein Bestand (Verkauf)**: Vergleicht den Privatverkauf mit dem Händler-Ankauf (MPB/Calumet/Rebuy), bewertet Wertverlust bei Warten und bucht Verkäufe optional direkt aufs Budget.
- **Markt-Monitor & Preis-Radar**: Suchprofile mit 1-Klick-Suchlinks (Kleinanzeigen, MPB DE, eBay.de Gebraucht & Verkauft, Calumet, DSLR-Forum), optionaler RSS/Atom/JSON-Feed-Überwachung, Quick-Import-Parser für Inseratstexte, Preisverlaufs-Chart und Deal-Score (0–100) inkl. Gewährleistungs-Risikoabgleich.

## Tests ausführen

```bash
python3 -m unittest discover -s tests -v
```
