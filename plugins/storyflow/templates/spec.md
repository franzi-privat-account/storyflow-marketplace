---
story: <KEY>
title: <Titel aus Jira>
status: draft            # draft | ready-for-review | reviewed (nur Intent Owner, Standard-Modus)
mode: express            # express | standard (vom Risk-Router)
size: S                  # S | M  (L/XL: zuerst schneiden, sonst Standard)
labels: []
reviewed_by:             # Intent Owner (trägt der Mensch ein)
reviewed_at:
---

# <KEY> – <Titel>

## Ziel
<Ein Satz: wer bekommt welchen Nutzen.>

## Akzeptanzkriterien
| AC-ID | Kriterium (testbar) | Quelle |
|---|---|---|
| AC-<…>-01 | … | Jira / Testkatalog |

## Nicht-Ziele
- …

## Betroffene Dateien
- `pfad/zur/datei.py`
- `pfad/zur/neuen_datei.py` (neu)

## Datenschutz und Sicherheit
- [ ] Personenbezogene Daten
- [ ] Kundendokumente
- [ ] Authentifizierung oder Rechte
- [ ] Secrets oder Konfiguration
- [ ] LLM-Prompts, Modell oder Pipeline
- [ ] Infrastruktur oder Deployment

## Abhängigkeiten und offene Entscheidungen
- …

## Offene Fragen an den Intent Owner
- …
