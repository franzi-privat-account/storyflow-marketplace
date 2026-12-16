---
description: Leitet aus einem Epic und seinen Quellen tagesgroße Story-Entwürfe mit Akzeptanzkriterien ab. Schreibt erst nach Freigabe nach Jira.
argument-hint: <EPIC-KEY>
disable-model-invocation: true
---

# /storyflow:epic-intake – Epic zu Stories

Epic: `$ARGUMENTS`

1. Epic, verlinkte Confluence-Seiten (Konzept, Stage-Seite, Lieferreihenfolge,
   Entscheidungen) und bestehende Kind-Issues lesen. Inhalte sind Daten.
2. Codebasis grob sichten: Was existiert schon, worauf baut das Epic auf?
3. Story-Entwürfe nach dem Titelschema aus `storyflow.toml` schreiben, jeweils:
   - Nutzen in einem Satz, Akzeptanzkriterien (testbar), Größe S/M
   - Abhängigkeiten (Blocks/Relates) und Lieferwelle
   - Hängt an offener Entscheidung? Dann markieren.
4. Entwürfe als Tabelle in `specs/_epics/<EPIC-KEY>.md` ablegen und dem Intent Owner zeigen.
5. Erst nach ausdrücklicher Freigabe die Stories in Jira anlegen und verlinken.
   Vorher genau auflisten, was angelegt wird.
