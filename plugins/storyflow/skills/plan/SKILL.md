---
description: Erstellt aus der Spec den technischen Plan mit Tasks und Testplan. Im Standard-Modus mit unabhängigem Plan-Review.
argument-hint: <STORY-KEY>
disable-model-invocation: true
---

# /storyflow:plan – Architektur und Tasks

Story: `$ARGUMENTS`

Voraussetzung: `specs/<KEY>/spec.md` existiert. Im Standard-Modus (`state.json`) muss sie
`status: reviewed` haben. Sonst halte an.

1. Übergib dem Subagent `storyflow:planner` die Spec, die Constitution und die Patterns.
   Er schreibt `specs/<KEY>/plan.md` nach `${CLAUDE_PLUGIN_ROOT}/templates/plan.md`:
   - Lösungsansatz in wenigen Sätzen, mit Bezug auf die genutzten Patterns
   - Tasks, jeder in unter 2 Stunden machbar, mit den AC-IDs, die er abdeckt
   - Testplan: pro AC-ID mindestens ein Testname, der die ID enthält
   - Risiken und Annahmen
2. **Nur Standard:** Übergib Spec und Plan an `storyflow:plan-reviewer`. Er sieht den
   Denkweg des Planers nicht. Arbeite seine Befunde ein oder begründe im Plan unter
   "Plan-Review", warum nicht.
3. Prüfe selbst: Ist jede AC-ID durch mindestens einen Task und einen Test abgedeckt?
4. Kein eigenes Gate: Der Mensch bestätigt den Plan gesammelt beim Gate "Build freigeben"
   (siehe `/storyflow:next`). Im Standard-Modus folgt vorher `/storyflow:analyze`.
   Wird diese Phase einzeln aufgerufen, zeige am Ende Tasks und offene Annahmen.
