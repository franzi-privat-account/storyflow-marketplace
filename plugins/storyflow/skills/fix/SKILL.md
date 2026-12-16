---
description: Behebt Befunde aus verify oder einen gemeldeten Bug in höchstens drei Versuchen. Danach entscheidet ein Mensch.
argument-hint: <STORY-KEY> [Befund oder Bugbeschreibung]
disable-model-invocation: true
---

# /storyflow:fix – begrenzte Reparatur

Story und Befund: `$ARGUMENTS`

## Versuch zählen
```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/state.py" fix-attempt <KEY>
```
Exit-Code 3 bedeutet: Limit erreicht. Dann **nicht weiter reparieren**, sondern dem
Menschen drei Optionen vorlegen:
1. Zurück zu `/storyflow:plan` mit den Befunden (Plan war falsch)
2. Story schneiden (zu groß oder unklar)
3. Abbrechen und Befunde als Jira-Kommentar festhalten

## Reparieren
Übergib dem Subagent `storyflow:fixer` die Befunde, Spec, Plan und den Diff.
1. Fehler zuerst mit einem Test reproduzieren (rot).
2. Ursache beheben, nicht das Symptom. Tests nicht abschwächen, um grün zu werden.
3. Regressionstest bleibt im Repo.
4. Commit `<KEY>: fix <Befund>`.

Danach immer zurück zu `/storyflow:verify`. Der Fixer bewertet seine Arbeit nicht selbst.
