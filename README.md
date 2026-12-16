# storyflow-marketplace (Testversion 0.3.0)

Interner Claude-Code-Marketplace `team-tools` mit dem Plugin **storyflow**: führt eine einzelne
User Story vom Ticket über Spec, Plan, Build (Test zuerst) und unabhängige Prüfung bis zum
Pull Request, den Menschen reviewen und mergen.

| Ordner | Inhalt |
|---|---|
| `.claude-plugin/marketplace.json` | Marketplace-Definition (`team-tools`) |
| `plugins/storyflow/` | Das Plugin (Skills, Agents, Hooks, Skripte, Selbsttests) |
| `goae-project-pack/` | Projektregeln für das GoÄ-Repo (CLAUDE.md, storyflow.toml, Patterns-Skill, Testkatalog) |
| `ANLEITUNG.md` | Einrichtung Schritt für Schritt |

## Schnellstart

```
claude plugin marketplace add <org>/storyflow-marketplace
claude plugin install storyflow@team-tools
```

Lokal ohne GitHub: `claude plugin marketplace add <Pfad>/storyflow-marketplace`.
Details, Voraussetzungen und bekannte Grenzen: siehe `ANLEITUNG.md`.
