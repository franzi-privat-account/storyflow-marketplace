---
description: Unabhängige Prüfung nach dem Build in beiden Modi: Test- und Code-Review durch frische Agenten, Befunde im Register, dann das deterministische Gate.
argument-hint: <STORY-KEY>
disable-model-invocation: true
---

# /storyflow:verify – frische Prüfung

Story: `$ARGUMENTS`

## 1. Unabhängige Reviews (beide Modi Pflicht)
Diff erzeugen und als Datei übergeben: `git diff <base>...HEAD`. Meldet git "no merge base"
(flacher Klon, typisch in Cloud-Sitzungen), nimm `git diff origin/<base> HEAD` (zwei Punkte)
nach `git fetch --depth 50 origin <base>`; prüfe, dass der Diff nur die Commits der Story enthält.

Die Reviewer bekommen nur Spec, Plan, Diff, `run.md` und Constitution, nicht den Verlauf des
Builders. **In beiden Modi** laufen beide Reviews, Express mit dem Auftrag "kompakt"
(Schwerpunkt auf Risiken), Standard vollständig:
- `storyflow:test-reviewer` – belegen die Tests die AC wirklich (nicht nur grün)? Ist für
  jeden Task "rot gesehen" belegt?
- `storyflow:code-reviewer` – Korrektheit, Sicherheit, Wartbarkeit, Einhaltung des Plans,
  **nicht freigegebenes Refactoring** (Befund `kritisch`, Kategorie `refactoring`).
- **Datenschutz:** Kreuzt die Spec "Personenbezogene Daten" oder "Kundendokumente" an, prüft
  der Code-Reviewer zusätzlich die Datenschutz-Checkliste der Constitution. Das ersetzt keine
  Prüfung durch den Datenschutzbeauftragten.

Reviewer ändern keinen Code. Sie liefern Befunde mit Schwere `kritisch | hoch | niedrig` und
Kategorie. Du trägst **jeden** Befund ein und schließt jedes Review ab (auf dem aktuellen Commit):
```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/review.py" add <KEY> <test|code> <kritisch|hoch|niedrig> "<Datei:Zeile>" "<Befund>" "<Vorschlag>" --category <security|compliance|datenschutz|refactoring|sonstiges>
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/review.py" complete <KEY> <test|code>
```

Regeln:
- **kritisch** blockiert, bis behoben. Nicht akzeptierbar.
- **hoch** blockiert, bis behoben oder von einem **Menschen** mit Begründung akzeptiert:
  `review.py accept <KEY> <ID> --by "<Name>" --reason "…"` – nur nach seinem ausdrücklichen Ja.
  Security, Compliance und Datenschutz lassen sich nie akzeptieren; Pflicht-Gates bleiben Pflicht.
- **niedrig** bleibt stehen und erscheint im PR.

## 2. Deterministisches Gate
```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/gate.py" <KEY>
```
Das Gate entscheidet über grün oder rot, nicht du. Jede Prüfung meldet `PASS`, `FAIL` oder
`NOT_CONFIGURED`. Pflichtprüfungen (`[gate] required`) blockieren auch bei `NOT_CONFIGURED`.
Es läuft immer die komplette Unit-Testsuite; "keine Tests gelaufen" und unerlaubt übersprungene
Tests sind `FAIL`. Die Ausgabe ist knapp, Details stehen bei `FAIL` in `specs/<KEY>/evidence.json`.
Lies das Log nur, wenn eine Prüfung rot ist.

Läuft das Projekt in einer virtuellen Umgebung (z. B. `.venv`), Gate und Tests mit aktivierter
Umgebung starten (deren `bin/` vorn in `PATH`).

## 3. Ergebnis
- Gate grün (inkl. `reviews`) → weiter zu `/storyflow:ship`.
- Sonst → `/storyflow:fix` mit der Liste der Befunde und ihren Ursachen-IDs. Danach nur die
  betroffenen Reviews wiederholen (`review.py check` zeigt, welches veraltet ist) und das Gate
  erneut auf dem aktuellen Stand ausführen.

Committe und pushe danach alles unter `specs/<KEY>/` (`evidence.json`, `evidence.md`,
`analysis.json`, `reviews.json`, `state.json`, `run.md`). CI prüft dieselben Dateien:
```bash
git add specs/<KEY>/
git commit -m "<KEY>: Storyflow-Zustand" && git push
```

Schreibe die Zusammenfassung nach `specs/<KEY>/evidence.md` (Vorlage in
`${CLAUDE_PLUGIN_ROOT}/templates/evidence.md`).
