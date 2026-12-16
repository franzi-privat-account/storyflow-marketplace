# Storyflow 0.3.0 – Team-Paket (Testversion)

Storyflow führt eine User Story in Claude Code vom Ticket bis zum geprüften Pull Request:
Spec → Plan → Build (Test zuerst) → unabhängige Prüfung → PR. Menschen geben den Build frei,
reviewen und mergen. Einstieg: `/storyflow:next <STORY-KEY>`.

> **Testversion.** Jira ist im Probebetrieb (Storyflow schreibt nichts nach Jira), die CI-Prüfung
> (Stufe 4) und Lint sind noch nicht eingerichtet. Die mit `[ANNAHME]` markierten Werte in
> `storyflow.toml` bitte im Team bestätigen.

## Inhalt

| Ordner | Was | Wohin |
|---|---|---|
| `storyflow-marketplace/` | Das Plugin (`plugins/storyflow`) als lokaler Marketplace `team-tools` | an einen festen Ort auf deinem Rechner, z. B. `C:\tools\storyflow-marketplace` |
| `goae-project-pack/` | Projektregeln für das GoÄ-Repo: `CLAUDE.md`, `storyflow.toml`, `.mcp.json`, `.claude/`, `docs/`, `specs/GO-PILOT/` | in das Hauptverzeichnis **eures** GoÄ-Repos (neben `pyproject.toml`) |

Der App-Code ist nicht enthalten; ihr arbeitet in eurem eigenen GoÄ-Repo.

## Voraussetzungen

- Claude Code 2.1.275 oder neuer (`claude --version`)
- Python 3.11 oder neuer, `git`, GitHub CLI `gh` (angemeldet: `gh auth login`)
- **Windows:** Git for Windows (bringt `bash` mit). Die Storyflow-Hooks laufen über `bash`.
  `bash --version` muss in der Eingabeaufforderung funktionieren.

## 1. Plugin installieren (einmal pro Rechner)

1. ZIP entpacken und den Ordner `storyflow-marketplace` an einen festen Ort legen
   (nicht im Download-Ordner lassen; der Pfad wird gespeichert).
2. Im Terminal:
   ```
   claude plugin marketplace add C:\tools\storyflow-marketplace
   claude plugin install storyflow@team-tools
   claude plugin list
   ```
   Erwartet: `storyflow@team-tools`, Version 0.3.0, Status enabled.

Ohne Installation, nur zum Ausprobieren:
`claude --plugin-dir C:\tools\storyflow-marketplace\plugins\storyflow`

**Update auf eine neue Version:** Ordner ersetzen, dann
`claude plugin marketplace update team-tools` und `claude plugin update storyflow@team-tools`.

## 2. Projekt-Pack ins GoÄ-Repo übernehmen

1. Im GoÄ-Repo einen Branch anlegen, z. B. `setup/storyflow-v029` (nie direkt auf `main`).
2. **Den Inhalt** von `goae-project-pack/` ins Hauptverzeichnis kopieren, nicht den Ordner selbst.
   Windows: im Explorer *Ansicht → Einblenden → Ausgeblendete Elemente* einschalten, sonst fehlen
   `.claude/` und `.mcp.json`.
3. Prüfen, dass `.gitignore` die `.env` und `.venv-local/` enthält.
4. Committen, PR öffnen, nach Review mergen.

Noch **nicht** hochladen: `.github/workflows/storyflow-gates.yml` (Stufe 4, siehe unten).
`.claude/settings.stage4.example.json` bleibt vorerst nur Beispiel.

## 3. Umgebung und erster Test

Im GoÄ-Repo:
```
python -m venv .venv-local
.venv-local\Scripts\activate          (macOS/Linux: source .venv-local/bin/activate)
pip install -r requirements.txt pytest
python -m pytest -q
```
Die Zahl `passed/xfailed` notieren: Das ist euer Ausgangswert. **Claude Code danach aus dieser
aktivierten Umgebung starten**, sonst scheitern Tests und Gate an fehlenden Paketen.

Plugin-Selbsttest (optional, aus dem Marketplace-Ordner):
`python -m pytest -q plugins/storyflow/selftest` → erwartet: 110 passed.

## 4. Jira verbinden

`.mcp.json` bindet den Atlassian-MCP ein. Beim ersten Start von Claude Code im Repo die Anmeldung
bestätigen. In `storyflow.toml` bleibt `[jira] write_enabled = false`, bis ein Probelauf sauber war.
Ohne Jira-Verbindung arbeitet Storyflow aus dem Ticket-Text, den ihr beim Aufruf mitgebt, und
kann Bearbeiter und Verlinkungen nicht prüfen.

## 5. Erster Lauf

```
/storyflow:next GO-PILOT
```
`specs/GO-PILOT/spec.md` ist ein Beispiel. Für echte Stories: `/storyflow:next GO-123 "was du willst"`.

**Nur einzelne User Stories, nie ein Epic.** Mitgegeben wird immer der Key einer Story, also eines
Child Work Items, z. B. `GO-26` unter dem Epic `GO-4`, nicht `GO-4` selbst. Gibst du ein Epic an,
hält Storyflow an: mit Jira-Verbindung zeigt es die Child Work Items zur Auswahl, ohne Verbindung
fragt es einmal nach.
### Ablauf (beide Modi gleich, Standard prüft tiefer)
1. **Spec** aus dem Ticket. Bei Unklarheiten Fragerunden mit höchstens 5 Fragen; solange eine
   Blocker-Frage offen ist, geht es nicht weiter. L/XL-Stories werden geschnitten, nicht gebaut.
2. **Plan** (kompakt) und **Code-Analyse**, im Standard-Modus zusätzlich ein unabhängiges Plan-Review.
3. **Gemeinsame Freigabe:** Claude zeigt Spec, Analyse und Plan zusammen und fragt einmal
   „Freigeben?“. Kündigt der Plan Refactoring an, wird das getrennt gefragt.
4. **Build** test-first, danach die komplette Testsuite.
5. **Test- und Code-Review** durch unabhängige Agenten, dann das **Gate**.
6. **PR „Ready for Review“** – mergen macht immer ein Mensch.

**Spec oder Plan nach der Freigabe ändern:** Beide sind dann gesperrt. Du trägst selbst oben in
`specs/<KEY>/spec.md` eine Zeile `unlock: <Name> <Datum>` ein (bei einem weiteren Mal den Wert
ändern). Damit verfällt die Freigabe, Claude passt an und fragt erneut. Claude darf diese Zeile
nie selbst schreiben.

**Hohe Review-Befunde** blockieren, bis sie behoben sind oder du sie im Chat mit Begründung
akzeptierst. Kritische Befunde und alles zu Security, Compliance und Datenschutz lassen sich
nicht akzeptieren.

## Wichtige Regeln (setzen Hooks durch)

- Kein Commit/Push auf `main`, kein Force-Push, kein Merge durch Claude, keine Secrets in Dateien.
- Kein Code-Commit ohne gültige gemeinsame Freigabe; Refactoring nur mit eigener Zustimmung.
- Höchstens 3 Fix-Versuche je Ursache und 5 Ursachen pro Story, dann entscheidet ein Mensch.
- **Branch wechseln und committen/pushen immer als getrennte Befehle.**
- `CLAUDE.md`, `storyflow.toml` und Workflows ändert nur ein Mensch.

## Bekannte Grenzen dieser Version

- Lint ist nicht eingerichtet: Das Gate meldet `NOT_CONFIGURED`, blockiert aber nicht, weil Lint in
  `[gate] optional` steht. Sobald ein Linter da ist: `lint_command` setzen, "lint" nach `required`.
- Kein Standard-Feature-Test (`feature_test_command = ""`), ebenfalls optional.
- Jira im Probebetrieb; den Status "In Review" gibt es im Projekt GO nicht.
- In Cloud-Sitzungen (Claude im Browser) kann Claude Branches nicht löschen; das macht ihr über
  "Delete branch" im PR.

## GitHub Branch Protection (empfohlen, macht ein Admin)
Im GoÄ-Repo unter **Settings → Branches → Add rule** für `main`:
- „Require a pull request before merging“ mit mindestens 1 Approval
- „Dismiss stale pull request approvals when new commits are pushed“
- „Require status checks to pass“ (Storyflow-Gate, sobald Stufe 4 eingerichtet ist)
- „Do not allow bypassing the above settings“
Erst damit ist „Claude mergt nie“ auch technisch verbindlich.

## Stufe 4 (später): CI und zentraler Marketplace

1. `storyflow-marketplace` als GitHub-Repo der Team-Organisation anlegen.
2. In `.claude/settings.json` den Inhalt von `settings.stage4.example.json` übernehmen,
   `<TEAM-ORG>` ersetzen. Dann lädt Claude Code das Plugin automatisch für alle.
3. `storyflow-gates.yml` einspielen, auf Tag `v0.3.0` zeigen lassen, Secret
   `STORYFLOW_READ_TOKEN` anlegen.

Änderungen dieser Version: siehe `storyflow-marketplace/plugins/storyflow/README.md`.
