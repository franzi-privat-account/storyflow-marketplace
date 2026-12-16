# storyflow

Spec-first Pipeline für Claude Code: führt eine User Story aus Jira über Spec, Plan,
test-first Build und unabhängige Prüfung bis zu einem Pull Request, den Menschen
reviewen und mergen.

Einstieg: `/storyflow:next <STORY-KEY> ["was du willst"]`. Neue Projekte: `/storyflow:onboard`.
Ablauf: Express ist der Normalfall (ein Gate "Build freigeben"), Standard für
große oder regulierte Stories (Spec-Freigabe durch den Intent Owner, Plan-Review, Analyse).

Das Plugin ist generisch. Jedes Projekt bringt im eigenen Repo mit:
`CLAUDE.md` (Constitution), einen Patterns-Skill unter `.claude/skills/` und
`storyflow.toml` (Testbefehle, AC-ID-Muster, Risiko-Regeln, geschützte Pfade).
Vorlagen dafür liegen in `templates/`.

Harte Regeln setzen Hooks und Skripte durch: kein Push auf geschützte Branches, kein
Force-Push, keine Secrets in Dateien, keine Spec-Freigabe durch Claude, kein Code-Commit
ohne Build-Freigabe, ein Gate aus Tests, Lint, Freigaben, AC-ID-Traceability und
Secret-Scan, höchstens drei Fix-Versuche.

Voraussetzungen: Python 3.11+, git, gh, Atlassian-MCP, lauffähige Tests im Projekt.

## Änderungen in 0.2.9 (Befunde aus Cloud-Testläufen)
- Guard: Die Force-Push-Erkennung prüft jeden `git push` nur in seinem eigenen Befehlsteil. Ein folgendes
  `gh api … -f title=…` gilt nicht mehr als Force-Push; ein zweiter Push in einer Kette wird jetzt mitgeprüft.
- verify: Ausweg für "no merge base" bei flachem Klon (`git diff origin/<base> HEAD`).
- build: Hinweis, in Cloud-Sitzungen zuerst eine virtuelle Umgebung anzulegen.
- Plan-Vorlage: "Feature-Test bleibt grün" ist nicht mehr vorab angekreuzt.
- ship: Kann die Sitzung den Branch nicht löschen, löscht ihn der Mensch über "Delete branch" im PR.
- require/next: Nur einzelne User Stories (Child Work Items). Ein Epic oder Feature hält den Lauf an
  (mit Jira: Liste der Child Work Items zur Auswahl; ohne Jira: einmalige Rückfrage).
