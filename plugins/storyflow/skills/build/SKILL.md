---
description: Setzt einen freigegebenen Plan test-first um, auf eigenem Feature-Branch, Task für Task (rot, grün, aufräumen).
argument-hint: <STORY-KEY>
disable-model-invocation: true
---

# /storyflow:build – Test zuerst

Story: `$ARGUMENTS`

## Voraussetzungen
- Du bist auf dem Feature-Branch aus `/storyflow:start`. Wenn nicht: erst `/storyflow:start`.
- Freigaben und Analyse-Gate:
  ```bash
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/state.py" can-build <KEY>
  ```
  Exit 1: nicht bauen, Meldung an den Menschen. Ein Hook blockiert Code-Commits ohnehin,
  solange die gemeinsame Freigabe fehlt oder durch einen Unlock ungültig ist, die Analyse
  fehlt, ein kritischer Befund offen ist oder angekündigtes Refactoring nicht freigegeben ist.
- Testarten aus dem Plan lesen (Abschnitt "Pflicht-Testarten").

## Builder
- **Express:** ein Subagent `storyflow:builder` arbeitet alle Tasks nacheinander ab.
- **Standard:** ein eigener `storyflow:builder` pro Task, damit jeder Task frischen Kontext
  hat und einzeln nachweisbar ist.

Gib jedem Builder: Spec, Plan, den Task, Constitution, Patterns.

## TDD-Nachweis pro Task
1. Test schreiben, der die AC-ID im Namen trägt. Ausführen. Er muss **rot** sein.
   Ist er sofort grün, testet er nicht das Richtige.
2. Minimal implementieren, bis er **grün** ist.
3. Aufräumen bei grünen Tests.
4. Commit mit Nachricht `<KEY>: <Task> [AC-…]`.

Der Builder notiert in `specs/<KEY>/run.md` pro Task: Testname, rot gesehen (ja/nein),
grün gesehen (ja/nein), Commit.

## Feature- und Integrationstests
- Nach dem letzten Task den Standard-Feature-Test des Projekts ausführen
  (`tests.feature_test_command` aus `storyflow.toml`). Er muss grün bleiben.
- Ist im Plan "Integrationstest" oder "Feature-Test erweitert" angekreuzt, diese Tests
  ebenfalls test-first schreiben (mit AC-ID im Namen) und im Feature-Test-Ordner ablegen.
- Ist kein Feature-Test konfiguriert, aber in `[gate] required` als Pflicht eingetragen, schlage
  einen minimalen Feature-Test als eigene Story vor. Nicht still weiterbauen.

## Komplette Testsuite nach der letzten Änderung
Nach dem letzten Task läuft immer die **komplette Unit-Testsuite** (`tests.command`), dazu
betroffene Integrations-/Feature-Tests laut Plan. Zähle in `run.md`, wie viele Tests liefen.
Keine Tests gelaufen, übersprungene Tests ohne Erlaubnis oder fehlender Testbefehl
blockieren das Gate (`gate.py`).

## Grenzen
- **Refactoring** nur, wenn es im Plan steht und eigens freigegeben ist. Ältere Tests der
  betroffenen AC-IDs müssen grün bleiben. Ungeplantes Aufräumen: nicht machen, in `run.md`
  notieren.
- Nur ändern, was der Plan vorsieht. Neue Erkenntnisse, die den Plan sprengen, in
  `run.md` notieren und den Menschen fragen.
- Keine neuen Abhängigkeiten ohne Eintrag im Plan.
- Keine Testdaten aus echten Kundendokumenten. Nur synthetische oder freigegebene Fixtures.

Hinweis: Läuft das Projekt in einer virtuellen Umgebung (z. B. `.venv`), Gate und Tests mit aktivierter Umgebung starten (deren `bin/` vorn in `PATH`). Sonst scheitern die Tests an fehlenden Paketen; das Gate gibt dann einen Hinweis aus.

Cloud-Sitzung (frischer Klon, keine Umgebung vorhanden): vor dem ersten Testlauf eine anlegen,
z. B. `python -m venv .venv-local && . .venv-local/bin/activate && pip install -r requirements.txt pytest`,
und einmal die volle Suite als Ausgangswert laufen lassen (Zahl in `run.md`). Die Umgebung nie
committen: Steht sie nicht in `.gitignore`, nur gezielt mit `git add <pfad>` stagen.
