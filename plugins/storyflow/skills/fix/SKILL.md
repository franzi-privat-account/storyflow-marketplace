---
description: Behebt Befunde aus verify oder einen gemeldeten Bug, höchstens 3 Versuche je Ursache und 5 Ursachen pro Lauf. Danach entscheidet ein Mensch.
argument-hint: <STORY-KEY> [Befund oder Bugbeschreibung]
disable-model-invocation: true
---

# /storyflow:fix – begrenzte Reparatur

Story und Befund: `$ARGUMENTS`

## Ursache bestimmen und Versuch zählen
Jeder Befund bekommt eine **stabile Ursachen-ID**: die ID des Review- oder Analyse-Befunds
(`R3`, `A2`) oder, bei rotem Gate, der Name des fehlschlagenden Tests bzw. der Prüfung
(`tests::test_ac_x_01`, `lint`). Dieselbe Ursache behält dieselbe ID, auch über mehrere Runden.
```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/state.py" fix-attempt <KEY> --cause <ID>
```
Grenzen: höchstens 3 erfolglose Versuche **je Ursache** und höchstens 5 verschiedene Ursachen
pro Lauf (`[fix]` in `storyflow.toml`). Exit-Code 3 bedeutet: Limit erreicht. Dann **nicht
weiter reparieren**, sondern dem Menschen drei Optionen vorlegen:
1. Zurück zu `/storyflow:plan` mit den Befunden (Plan war falsch)
2. Story schneiden (zu groß oder unklar)
3. Abbrechen und Befunde als Jira-Kommentar festhalten

Ist eine Ursache behoben (Review/Gate bestätigt):
```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/state.py" fix-resolved <KEY> --cause <ID>
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/review.py" resolve <KEY> <R-ID> --by "<Reviewer>" --reason "…"
```

## Reparieren
Übergib dem Subagent `storyflow:fixer` die Befunde mit Ursachen-ID, Spec, Plan und den Diff.
1. Fehler zuerst mit einem Test reproduzieren (rot).
2. Ursache beheben, nicht das Symptom. Tests nicht abschwächen, um grün zu werden.
3. Regressionstest bleibt im Repo.
4. Commit `<KEY>: fix <Ursachen-ID> <Befund>`.

## Danach: nur betroffene Reviews wiederholen
Zurück zu `/storyflow:verify`. `review.py check` zeigt, welches Review veraltet ist:
geänderter Testcode → Test-Review neu, geänderter anderer Code → Code-Review neu. Danach
läuft das Gate mit der kompletten Unit-Suite und den betroffenen Pflichtprüfungen. Der Fixer
bewertet seine Arbeit nicht selbst.
