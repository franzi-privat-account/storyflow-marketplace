---
description: Prüft einen Plan gegen den echten Code und bewertet Lücken nach Schwere. Kritische Befunde blockieren den Build hart. Pflicht im Standard-Modus, im Express-Modus übersprungen (außer laut Konfiguration).
argument-hint: <STORY-KEY>
disable-model-invocation: true
---

# /storyflow:analyze – Plan gegen echten Code

Story: `$ARGUMENTS`

## 0. Pflicht oder nicht
```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/analysis.py" required <KEY>
```
Das Skript entscheidet: Pflicht im Standard-Modus. Im Express-Modus wird die Analyse
übersprungen, außer `[analysis] required_in_express = true` und die Spec
nennt eine Datei, die es schon gibt. Exit 1 (nicht Pflicht): diese Phase überspringen.
Du darfst eine Pflichtanalyse nicht überspringen. Ohne sie blockiert ein Hook jeden
Code-Commit.

## 1. Analyse
Übergib Spec und Plan an den Subagent `storyflow:analyst`. Er liest den Code und darf
Tests ausführen, ändert aber nichts. Er prüft:
- Stimmen die angenommenen Dateien, Schnittstellen und Datenflüsse?
- Welche bestehenden Tests sind betroffen, welche Regressionen drohen?
- Widerspricht der Plan einer Regel der Constitution oder einem Pattern?
- Gibt es bekannte Schwächen im betroffenen Code, die die Story verschärft?

Schwere:
- **kritisch:** Mit diesem Plan wird die Story falsch, unsicher oder bricht Bestehendes
  (z. B. falsche Schnittstelle, Datenschutzverstoß, fehlende Voraussetzung, fachliche Lücke)
- **hoch:** Plan funktioniert, aber mit erkennbarem Risiko oder Mehraufwand
- **niedrig:** Hinweis, Verbesserung

## 2. Befunde festhalten
Jeden Befund über das Skript eintragen, nicht von Hand:
```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/analysis.py" add <KEY> kritisch "src/x.py:42" "Befund" "Vorschlag"
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/analysis.py" complete <KEY>
```
`complete` auch dann, wenn es keine Befunde gibt. Die Analyse läuft vor dem Gate
"Build freigeben", also noch ohne Branch: `/storyflow:start` committet `analysis.json`
zusammen mit Spec und Plan. Läuft sie ausnahmsweise auf einem bestehenden Feature-Branch
(fortgesetzter Lauf), committe `specs/<KEY>/` direkt und pushe.

## 3. Umgang mit Befunden
- **kritisch:** Nicht bauen. Technische Lücke: zurück zu `/storyflow:plan`, Plan anpassen,
  dann `/storyflow:analyze` erneut. Der Analyst bestätigt die Lösung, danach:
  `analysis.py resolve <KEY> <ID> --by "analyst (Re-Analyse)" --reason "…"`.
  Fachliche Lücke: an den Intent Owner. Aufgelöst wird dann mit seinem Namen und seiner
  Entscheidung als Grund. Ändert die Entscheidung die Spec, muss ein Mensch den Status auf
  `ready-for-review` zurücksetzen, und der Intent Owner gibt neu frei. Du löst kritische
  Befunde nie ohne Re-Analyse oder Entscheidung auf.
- **hoch:** in den Plan aufnehmen, dann auflösen.
- **niedrig:** stehen lassen, sie erscheinen im PR.

Die Befundtabelle gehört zum Gate "Build freigeben" (`/storyflow:next`):
```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/analysis.py" show <KEY>
```
