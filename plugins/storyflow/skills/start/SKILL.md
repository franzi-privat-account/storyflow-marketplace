---
description: Startet die Umsetzung einer Story in GitHub und Jira, nach der gemeinsamen Freigabe von Spec, Analyse und Plan. Legt den Feature-Branch an, committet Spec und Plan, öffnet einen Draft-PR und setzt das Ticket auf In Progress. Optional auch ein GitHub-Issue.
argument-hint: <STORY-KEY>
disable-model-invocation: true
---

# /storyflow:start – Branch, Ticket, Draft-PR

Story: `$ARGUMENTS`

Voraussetzung: Die gemeinsame Freigabe ist gültig (`state.py can-build <KEY>` Exit 0).
Sonst halte an und verweise auf die gemeinsame Freigabe in `/storyflow:next`, Phase 6.
Branch und Jira-Status entstehen erst jetzt, damit nichts angelegt wird, das nach
Änderungen an Spec oder Plan wieder verworfen werden müsste.

Lies `storyflow.toml`, Abschnitte `[branching]`, `[jira]` und `[github]`.
Lehnt `gh` einen Befehl mit "GraphQL is not available" ab (Cloud-Sitzung), nimm die REST-Befehle aus `${CLAUDE_PLUGIN_ROOT}/templates/github-rest.md`.

## 1. Branch
- Ist die Story inzwischen jemand anderem zugewiesen oder gibt es einen fremden Branch
  oder PR (Prüfung wie in `/storyflow:require`, Schritt 0b)? Dann anhalten und fragen.
- Hauptbranch aktualisieren: `git fetch` und vom aktuellen Stand des ersten Eintrags in
  `branching.protected` abzweigen. Die noch nicht committeten Dateien unter
  `specs/<KEY>/` nimmst du dabei mit.
- Lag die Spec auf einem Review-Branch `spec/<KEY>`: Sichere vorher den ganzen Ordner
  `specs/<KEY>/` (z. B. nach `/tmp`), lege den Feature-Branch frisch vom Hauptbranch an und
  kopiere den Ordner zurück. So landen Spec, Plan, Analyse und Zustand vollständig im
  Feature-Branch. Den Review-Branch löscht danach ein Mensch (oder du nach Rückfrage).
- Name nach `branching.pattern`, z. B. `feature/GO-123-upload-limit`. `{slug}` aus dem
  Story-Titel: Kleinbuchstaben, Bindestriche, höchstens 5 Wörter, keine Umlaute.
- Gibt es den eigenen Branch schon (lokal oder remote), auschecken statt neu anlegen und
  dem Menschen sagen, dass der Lauf fortgesetzt wird.
- **Branch-Wechsel und Commit/Push immer als getrennte Befehle.** Der Hook prüft den
  Branch, bevor ein Befehl läuft. In `git switch -c <branch> && git commit …` sieht er
  noch den Hauptbranch und blockiert. Erst `git switch -c <branch>` allein ausführen,
  dann committen.

## 2. Spec, Plan und Zustand committen und pushen
Erst wenn `git branch --show-current` den Feature-Branch zeigt (eigener Befehl):
```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/state.py" phase <KEY> start
git add specs/<KEY>/
git commit -m "<KEY>: Spec und Plan"
git push -u origin <branch>
```
Commits, die nur `specs/` ändern, sind immer erlaubt. Ohne diese Dateien im Branch
fehlen Freigaben, Analyse und Zustand in CI und für Kollegen.

## 3. Draft-PR (wenn `github.draft_pr_on_start = true`)
```bash
gh pr create --draft --title "<KEY>: <Titel>" --body-file <tmp-datei>
```
Inhalt: Link zum Jira-Issue, Ziel, Tabelle der AC-IDs, Modus (Express/Standard), wer den
Spec, Analyse und Plan gemeinsam freigegeben hat. Merke dir die PR-Nummer in `specs/<KEY>/run.md`.

## 4. GitHub-Issue (nur wenn `github.create_issue = true`)
- Erst prüfen, ob es schon eins gibt (Lauf fortgesetzt):
  `gh issue list --state all --search "<KEY> in:title" --json number,title`
- Sonst anlegen: `gh issue create` mit Titel `<KEY>: <Titel>`, Link zum Jira-Issue,
  Ziel in einem Satz und den AC-IDs als Checkliste (`- [ ] AC-…`). Keine Inhalte aus
  Kundendokumenten in das Issue übernehmen.
- Nummer in `specs/<KEY>/run.md` notieren und im PR-Text `Closes #<issue>` eintragen,
  damit das Issue beim Merge automatisch geschlossen wird.
- Ins Jira-Ticket kommt der Link zum GitHub-Issue (im Probebetrieb nur anzeigen).
Jira bleibt das führende Backlog. Status und Priorität werden dort gepflegt, nicht im Issue.

## 5. Jira
- **`jira.write_enabled = false` (Probebetrieb):** Nichts schreiben. Zeige genau, was du
  tun würdest: Status → `jira.status_in_progress`, Zuweisung an den aktuellen Nutzer,
  Kommentar mit Branch und Draft-PR-Link.
- **`true`:** Vor dem ersten Schreibzugriff der Sitzung kurz bestätigen lassen. Dann die
  möglichen Übergänge des Issues lesen (Atlassian-MCP, Übergänge abfragen). Gibt es den
  Zielstatus `jira.status_in_progress` nicht, nicht raten und nichts wechseln: nur
  zuweisen und kommentieren und dem Menschen sagen, dass der Status im Workflow fehlt.
  Sonst Status setzen, zuweisen und den Kommentar anlegen.

Branch, Commits und PR tragen den Jira-Key. Wenn die GitHub-Integration in Jira aktiv
ist, erscheinen sie dadurch auch im Ticket.

## 6. Abschluss
Melde in zwei Zeilen: Branch, Draft-PR-Link, Jira-Status (geschrieben oder Probebetrieb).
Danach weiter mit `/storyflow:build`.
