---
description: Unabhängige, schreibgeschützte Prüfung nach dem Build. Deterministisches Gate plus Review durch frische Agenten.
argument-hint: <STORY-KEY>
disable-model-invocation: true
---

# /storyflow:verify – frische Prüfung

Story: `$ARGUMENTS`

## 1. Deterministisches Gate
```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/gate.py" <KEY>
```
Das Gate entscheidet über grün oder rot, nicht du.

Hinweis: Läuft das Projekt in einer virtuellen Umgebung (z. B. `.venv`), Gate und Tests mit aktivierter Umgebung starten (deren `bin/` vorn in `PATH`). Sonst scheitern die Tests an fehlenden Paketen; das Gate gibt dann einen Hinweis aus.
 Es schreibt `specs/<KEY>/evidence.json`.

## 2. Unabhängige Reviews
Diff erzeugen und als Datei übergeben: `git diff <base>...HEAD`. Meldet git "no merge base"
(flacher Klon, typisch in Cloud-Sitzungen), nimm `git diff origin/<base> HEAD` (zwei Punkte)
nach `git fetch --depth 50 origin <base>`; prüfe, dass der Diff nur die Commits der Story enthält.

Die Reviewer bekommen nur Spec, Diff, `run.md` und
Constitution, nicht den Verlauf des Builders.
- **Beide Modi:** `storyflow:test-reviewer` – prüft, ob die Tests die AC wirklich belegen
  und nicht nur grün sind, und ob für jeden Task "rot gesehen" belegt ist.
- **Standard:** zusätzlich `storyflow:code-reviewer`.
- **Datenschutz (beide Modi):** Kreuzt die Spec "Personenbezogene Daten" oder
  "Kundendokumente" an, prüft `storyflow:code-reviewer` die Datenschutz-Checkliste der
  Constitution, im Express-Modus mit genau diesem Auftrag. Das ersetzt keine Prüfung durch
  den Datenschutzbeauftragten.

Reviewer ändern keinen Code. Sie liefern Befunde mit Schwere `blocker | major | minor`.

## 3. Ergebnis
- Gate grün und keine `blocker`/`major` → weiter zu `/storyflow:ship`.
- Sonst → `/storyflow:fix` mit der Liste der Befunde.

Committe und pushe danach alles unter `specs/<KEY>/` (`evidence.json`, `evidence.md`,
`analysis.json`, `state.json`, `run.md`). CI prüft dieselben Dateien, und eine Übergabe
an Kollegen gelingt nur, wenn sie im Branch liegen:
```bash
git add specs/<KEY>/
git commit -m "<KEY>: Storyflow-Zustand" && git push
```

Schreibe die Zusammenfassung nach `specs/<KEY>/evidence.md` (Vorlage in
`${CLAUDE_PLUGIN_ROOT}/templates/evidence.md`).
