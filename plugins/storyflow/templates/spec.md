---
story: <KEY>
title: <Titel aus Jira>
status: draft            # draft | ready-for-review (Freigabe läuft über die gemeinsame Freigabe)
mode: express            # express | standard (vom Risk-Router)
size: S                  # S | M  (L/XL: nicht umsetzen, erst schneiden)
labels: []
# unlock:                # setzt NUR ein Mensch ("unlock: <Name> <Datum>"), um eine freigegebene Spec zu entsperren
---

# <KEY> – <Titel>

## Ziel
<Ein Satz: wer bekommt welchen Nutzen.>

## Akzeptanzkriterien
Fachliche Anforderungen, testbar formuliert.

| AC-ID | Kriterium (testbar) | Quelle |
|---|---|---|
| AC-<…>-01 | … | Jira / Testkatalog |

## Nicht-Ziele
- …

## Technische Annahmen
Aus dem Code abgeleitet, vom Menschen nur zu bestätigen.
- …

## Betroffene Dateien
- `pfad/zur/datei.py`
- `pfad/zur/neuen_datei.py` (neu)

## Risikomerkmale
Ehrlich ankreuzen, je Punkt ein Halbsatz Begründung. Daraus entscheidet `risk.py` den Modus.
- [ ] Authentifizierung oder Rechte
- [ ] Secrets oder Konfiguration
- [ ] Infrastruktur oder Deployment
- [ ] Datenmigration oder Schemaänderung
- [ ] Neue externe Schnittstelle
- [ ] Änderung an bestehendem Verhalten, auf das andere Stories bauen

## Datenschutz und Sicherheit
- [ ] Personenbezogene Daten
- [ ] Kundendokumente
- [ ] Authentifizierung oder Rechte
- [ ] Secrets oder Konfiguration
- [ ] LLM-Prompts, Modell oder Pipeline
- [ ] Infrastruktur oder Deployment

## Abhängigkeiten und offene Entscheidungen
- …

## Offene Punkte
Jede Frage mit `[blocker]` (muss vor der Freigabe geklärt sein) oder `[info]`.
Geklärte Blocker: `[geklärt]` davor und die Antwort dahinter.
- [info] …
