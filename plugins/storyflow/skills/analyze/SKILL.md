---
description: Prüft einen Plan gegen den echten Code (Wiederverwendung, Abhängigkeiten, Konventionen, Regressionsumfang, Wartbarkeit) und bewertet Lücken nach Schwere. Pflicht in beiden Modi; kritische Befunde blockieren hart.
argument-hint: <STORY-KEY>
disable-model-invocation: true
---

# /storyflow:analyze – Plan gegen echten Code

Story: `$ARGUMENTS`

## 0. Immer Pflicht
Die Code-Analyse läuft in **beiden Modi** (Express kompakt, Standard vertieft). Ohne
abgeschlossene Analyse ist keine gemeinsame Freigabe möglich (`state.py can-approve`).

## 1. Analyse
Übergib Spec und Plan an den Subagent `storyflow:analyst`. Er liest den Code und darf
Tests ausführen, ändert aber nichts. Im Express-Modus mit dem Auftrag "kompakt" (nur die
Punkte, die Risiko haben), im Standard-Modus vollständig. Er prüft:
- Stimmen die angenommenen Dateien, Schnittstellen und Datenflüsse?
- Welche bestehenden Tests sind betroffen, welche Regressionen drohen?
- Widerspricht der Plan einer Regel der Constitution oder einem Pattern?
- Gibt es bekannte Schwächen im betroffenen Code, die die Story verschärft?
- **Wiederverwendung:** Gibt es schon Code, der das kann? Doppelte Business-Logik ist ein Befund.
- **Abhängigkeiten und Konventionen:** neue Pakete, Modulgrenzen, Architekturregeln.
- **Regressionsumfang:** welche bestehenden Tests, Integrations- oder Feature-Tests betroffen
  sind; bei Refactoring die älteren AC-IDs. Unklar → volle Regression empfehlen.
- **Wartbarkeit:** Duplikation, Komplexität, Testbarkeit (keine starren Zeilenlimits).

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
`complete` auch dann, wenn es keine Befunde gibt. Die Analyse läuft vor der gemeinsamen
Freigabe, also noch ohne Branch: `/storyflow:start` committet `analysis.json`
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

Die Befundtabelle gehört zur gemeinsamen Freigabe (`/storyflow:next`, Phase 6):
```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/analysis.py" show <KEY>
```
