---
description: Macht nach grünem Verify den Pull Request fertig für das Review, mit Nachweisen, holt die Abnahme des Intent Owners ein und aktualisiert Jira. Mergt nie selbst.
argument-hint: <STORY-KEY>
disable-model-invocation: true
---

# /storyflow:ship – PR fertig machen und übergeben

Story: `$ARGUMENTS`

Voraussetzung: `specs/<KEY>/evidence.json` hat `"passed": true` und `evidence.md`
listet keine offenen `blocker`/`major`.

Lehnt `gh` einen Befehl mit "GraphQL is not available" ab (Cloud-Sitzung), nimm die REST-Befehle aus `${CLAUDE_PLUGIN_ROOT}/templates/github-rest.md`.

0. Zustand sichern: `git status` prüfen. Alles unter `specs/<KEY>/` committen (siehe
   `/storyflow:verify`), sonst fehlen die Nachweise im PR und in CI.
1. Branch pushen (nicht auf geschützte Branches, nicht mit Force).
2. PR-Beschreibung aktualisieren (`gh pr edit --body-file …`). Gibt es noch keinen PR
   (Draft-PR in `start` abgeschaltet), mit `gh pr create` anlegen. Inhalt:
   - Link zum Jira-Issue, Ziel in einem Satz
   - Tabelle AC-ID → Test → Testart → Status
   - Gate-Ergebnis aus `evidence.json` inkl. Feature-Test
   - Analyse-Befunde aus `analysis.json`: aufgelöste mit Person und Grund, offene niedrige
   - Review-Befunde und wie sie gelöst wurden, Anzahl Fix-Versuche
   - Datenschutz/Sicherheit: was berührt wurde, was geprüft wurde
   - Offene Punkte und Annahmen
   - Freigaben: wer die Spec (Standard) und den Build freigegeben hat (`state.json`)
   - Abschnitt **"Abnahme durch Intent Owner"**: pro AC-ID eine Checkbox mit dem Kriterium
     in einem Satz und dem Test, der es belegt, und der Satz: "Ist die Abnahme beim Merge
     nicht eingetragen, gilt der Merge durch den Intent Owner als Abnahme."
   - Hinweis: "Erstellt mit Storyflow, vor Merge durch Menschen prüfen"
3. Draft-PR auf bereit setzen: `gh pr ready`.
   Gibt es ein GitHub-Issue (siehe `run.md`): AC-Checkliste im Issue abhaken, die durch
   grüne Tests belegt sind (`gh issue edit`), und prüfen, dass der PR `Closes #<issue>` enthält.
4. Jira (`[jira]` in `storyflow.toml`):
   - `write_enabled = false`: zeigen, was du schreiben würdest (Status
     `status_in_review`, Kommentar mit PR-Link und Gate-Ergebnis).
   - `true`: Übergänge des Issues lesen. Ist `status_in_review` leer oder kein möglicher
     Übergang (z. B. weil der Status im Workflow nicht existiert), keinen anderen Status
     raten: nur den Kommentar mit PR-Link und Gate-Ergebnis anlegen und dem Menschen
     sagen, dass der Status fehlt. Sonst Status setzen und Kommentar anlegen.
5. Abnahme: Bitte den Intent Owner, die Story gegen die Kriterien abzunehmen (im PR
   über die Checkboxen oder hier im Chat). Erst wenn er es ausdrücklich bestätigt:
   ```bash
   bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/state.py" approve <KEY> acceptance --by "<Name>"
   ```
   Danach `specs/<KEY>/` auf dem Feature-Branch committen und pushen, damit die Abnahme
   mit dem Merge in den Hauptbranch kommt. Ist er nicht da, bleibt die Abnahme offen. Das
   steht dann in der Schlussmeldung.
6. Doku: Wenn die Story Verhalten ändert, das Nutzer sehen, einen Entwurf für die
   Confluence-Seite in `specs/<KEY>/docs-draft.md` ablegen. Veröffentlichen nur nach Freigabe.
7. Zustand auf `ship` setzen, `specs/<KEY>/` committen und pushen. Das ist der letzte
   Commit des Laufs.
8. **Nach dem Merge** (Lauf wird mit `/storyflow:next <KEY>` fortgesetzt oder der Mensch
   meldet den Merge): Prüfe den PR (`gh pr view <n> --json state,mergedAt,mergedBy`, REST
   siehe `github-rest.md`). Ist er gemergt, ist die Story fertig:
   - Der Merge ist der Abschluss. `state.json` im Hauptbranch bleibt auf `ship`; du
     schreibst `done` **nicht** nach, denn das wäre ein Commit auf den geschützten Branch.
   - Fehlt `approvals.acceptance`, gilt der Merge durch den Intent Owner als Abnahme. Nenne
     in der Schlussmeldung, wer wann gemergt hat.
   - Prüfe, ob das verknüpfte Issue geschlossen ist. Jira (`write_enabled = true`):
     Status `status_done` setzen, wenn der Übergang existiert, sonst nur kommentieren.
   - Biete an, den Feature-Branch zu löschen. Löschen nur nach Zustimmung. Lehnt die Sitzung
     das Löschen ab (Cloud-Sitzung: API und `git push --delete` ohne Schreibrecht auf Refs),
     nicht weiter versuchen: Der Mensch löscht über den Button "Delete branch" im PR.
   Ist der PR geschlossen, aber nicht gemergt: Lauf auf `blocked` und fragen.

Mergen, Freigeben und Deployen machst du nicht.
