---
description: Richtet Storyflow in einem neuen Projekt-Repo ein. Entwirft Constitution, Patterns und storyflow.toml aus Code und Backlog für das Team zur Korrektur.
disable-model-invocation: true
---

# /storyflow:onboard – Projekt-Pack anlegen

Ziel: Ein neues Projekt soll Storyflow in unter einem Tag nutzen können. Du entwirfst,
das Team korrigiert und entscheidet.

## 1. Bestand aufnehmen (nur lesen)
- Sprache, Frameworks, Paketmanager, Testwerkzeug und Testbefehl, Linter
- Ordnerstruktur, wiederkehrende Lösungsmuster, Namenskonventionen
- CI-Konfiguration, Branching-Modell aus der Git-Historie
- Jira-Projekt: Titelschema, Labels, Statuswerte. Confluence: Konzept- und Entscheidungsseiten
- Bekannte Risiken: Secrets im Code, Logging sensibler Daten, fehlende Tests

## 2. Entwürfe schreiben
- `storyflow.toml` nach `${CLAUDE_PLUGIN_ROOT}/templates/storyflow.toml`
  **Achtung:** `CLAUDE.md` und `storyflow.toml` sind oft in `guard.protected_paths`
  eingetragen. Dann kannst du sie nicht ändern. Lege die Entwürfe unter
  `onboarding/CLAUDE.md` und `onboarding/storyflow.toml` ab, das Team übernimmt sie
  per PR-Review.
- `CLAUDE.md` mit Constitution nach `${CLAUDE_PLUGIN_ROOT}/templates/constitution.md`.
  Kurz halten: nur Regeln, die immer gelten. Alles andere in die Patterns.
- `.claude/skills/<projekt>-patterns/SKILL.md` mit den gefundenen Mustern, jeweils mit
  Beispiel-Datei aus dem Repo
- `specs/` anlegen

## 3. Lücken benennen
Liste, was du nicht ermitteln konntest oder was das Team entscheiden muss (z. B.
Testbefehl fehlt, keine CI, kein Golden Set für LLM-Funktionen, Datenschutzklasse der Daten).

## 4. Übergabe
Alle Entwürfe als ein PR "Storyflow einrichten". Nicht ohne Review mergen.
