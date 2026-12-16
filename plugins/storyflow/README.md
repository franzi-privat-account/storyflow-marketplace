# storyflow

Spec-first Pipeline für Claude Code: führt eine User Story aus Jira über Spec, Plan,
test-first Build und unabhängige Prüfung bis zu einem Pull Request, den Menschen
reviewen und mergen.

Einstieg: `/storyflow:next <STORY-KEY> ["was du willst"]`. Neue Projekte: `/storyflow:onboard`.
Ablauf (beide Modi): Spec mit Fragerunden → kompakter Plan → Code-Analyse → **eine gemeinsame
Freigabe** von Spec, Analyse und Plan → Build test-first → Test- und Code-Review → Gate → PR
"Ready for Review". Express ist der Normalfall; Standard (regulierte Stories) prüft tiefer
(Plan-Review, ein Builder pro Task, vertiefte Reviews). L/XL-Stories werden geschnitten.

Das Plugin ist generisch. Jedes Projekt bringt im eigenen Repo mit:
`CLAUDE.md` (Constitution), einen Patterns-Skill unter `.claude/skills/` und
`storyflow.toml` (Testbefehle, AC-ID-Muster, Risiko-Regeln, geschützte Pfade).
Vorlagen dafür liegen in `templates/`.

Harte Regeln setzen Hooks und Skripte durch: kein Push auf geschützte Branches, kein
Force-Push, kein Merge, keine Secrets in Dateien, Spec und Plan nach der Freigabe gesperrt
(Unlock nur durch Menschen), kein Code-Commit ohne gültige Freigabe, Refactoring nur mit eigener
Zustimmung, ein Gate mit PASS/FAIL/NOT_CONFIGURED (komplette Testsuite, Lint, Freigaben,
AC-ID-Traceability, Secret-Scan, Test- und Code-Review), höchstens 3 Fix-Versuche je Ursache
und 5 Ursachen pro Lauf.

Voraussetzungen: Python 3.11+, git, gh, Atlassian-MCP, lauffähige Tests im Projekt.

## Änderungen in 0.3.0 (Umsetzungsplan P0/P1)
- **Gemeinsame Freigabe** (P0-02): ein menschlicher Stopp für Spec, Code-Analyse und Plan in
  beiden Modi (`state.py approve <KEY> plan`, Vorprüfung `state.py can-approve`). Der eigene
  Spec-Review-Stopp im Standard-Modus entfällt.
- **Spec-Lock** (P0-03): Nach der Freigabe sind `spec.md` und `plan.md` gesperrt (Write/Edit und
  Shell). Entsperren nur durch einen Menschen über `unlock: <Name> <Datum>` im Frontmatter; die
  Freigabe verfällt und wird neu eingeholt. Keine Hash-Infrastruktur.
- **Code-Analyse immer Pflicht** (P0-04), Express kompakt, Standard vertieft; prüft auch
  Wiederverwendung, Abhängigkeiten, Konventionen, Regressionsumfang und Wartbarkeit (P1-03).
- **DoR und Fragerunden** (P0-01) in beiden Modi: höchstens 5 Fragen pro Runde, weitere Runden für
  Blocker; Spec trennt Akzeptanzkriterien, technische Annahmen und offene Punkte (`[blocker]`/`[info]`).
- **Gate** (P0-05/06): Status PASS/FAIL/NOT_CONFIGURED, `[gate] required/optional` im Projekt;
  komplette Unit-Suite, "keine Tests gelaufen" und unerlaubt übersprungene Tests sind FAIL; knappe
  Ausgabe, Logs nur bei FAIL (P1-04); `gate.py fresh` prüft, ob das Gate auf dem aktuellen Stand lief.
- **Reviews** (P0-07): Test- und Code-Review in beiden Modi, Register `review.py`; kritisch blockiert,
  hoch nur mit menschlicher Begründung akzeptierbar (nie Security/Compliance/Datenschutz); nach einem
  Fix werden nur betroffene Reviews wiederholt (P1-06). Eine Schwere-Skala `kritisch | hoch | niedrig`.
- **Refactoring** (P0-08): nur im Plan-Abschnitt "Refactoring" und mit eigener Zustimmung.
- **Fix-Grenzen** (P0-09): 3 Versuche je Ursache, höchstens 5 Ursachen (`fix-attempt --cause`).
- **Ship** (P0-10): Ready for Review nur bei grünem, aktuellem Gate; Hook blockiert `gh pr merge`.
- **Risk-Router** (P1-01): Risikomerkmale aus der Spec plus Regeln; L/XL → `split` (Exit 3).
- **Vorlagen** (P1-02/05): kompakter Plan, Nachweis mit Gate-Status, akzeptierten hohen Befunden,
  Refactoring-Freigabe und Restrisiken.

## Änderungen in 0.2.9 (Befunde aus Cloud-Testläufen)
- Guard: Die Force-Push-Erkennung prüft jeden `git push` nur in seinem eigenen Befehlsteil. Ein folgendes
  `gh api … -f title=…` gilt nicht mehr als Force-Push; ein zweiter Push in einer Kette wird jetzt mitgeprüft.
- verify: Ausweg für "no merge base" bei flachem Klon (`git diff origin/<base> HEAD`).
- build: Hinweis, in Cloud-Sitzungen zuerst eine virtuelle Umgebung anzulegen.
- Plan-Vorlage: "Feature-Test bleibt grün" ist nicht mehr vorab angekreuzt.
- ship: Kann die Sitzung den Branch nicht löschen, löscht ihn der Mensch über "Delete branch" im PR.
- require/next: Nur einzelne User Stories (Child Work Items). Ein Epic oder Feature hält den Lauf an
  (mit Jira: Liste der Child Work Items zur Auswahl; ohne Jira: einmalige Rückfrage).
