# GitHub ohne GraphQL (REST-Fallback)

In Claude-Code-Cloud-Sitzungen lehnt `gh` GraphQL ab ("GitHub GraphQL is not available").
Davon betroffen sind `gh pr create/list/edit/ready` und `gh issue create/list/edit`. Dann
dieselben Schritte über `gh api` (REST). `{owner}` und `{repo}` setzt `gh` aus dem Repo
im aktuellen Ordner selbst ein. Texte immer über eine Datei übergeben (`-F body=@datei`).

| Schritt | REST-Befehl |
|---|---|
| Offene PRs zur Story suchen | `gh api "repos/{owner}/{repo}/pulls?state=open&per_page=100" --jq '.[] \| select(.title \| contains("<KEY>")) \| "\(.number) \(.user.login) \(.head.ref)"'` |
| Draft-PR anlegen | `gh api repos/{owner}/{repo}/pulls -f title="<KEY>: <Titel>" -f head=<branch> -f base=<main> -F body=@<datei> -F draft=true --jq .html_url` |
| PR ohne Draft anlegen | wie oben, ohne `-F draft=true` |
| PR-Text ändern | `gh api -X PATCH repos/{owner}/{repo}/pulls/<n> -F body=@<datei>` |
| Draft auf bereit setzen | `gh api -X POST repos/{owner}/{repo}/pulls/<n>/ccr/ready_for_review` |
| Issues zur Story suchen | `gh api "repos/{owner}/{repo}/issues?state=all&per_page=100" --jq '.[] \| select(.pull_request == null and (.title \| contains("<KEY>"))) \| .number'` |
| Issue anlegen | `gh api repos/{owner}/{repo}/issues -f title="<KEY>: <Titel>" -F body=@<datei> --jq .number` |
| PR gemergt? (nach dem Merge) | `gh api repos/{owner}/{repo}/pulls/<n> --jq '{state, merged, merged_at, merged_by: .merged_by.login}'` |
| Issue geschlossen? | `gh api repos/{owner}/{repo}/issues/<n> --jq '{state, state_reason}'` |
| Issue-Text ändern (Checkliste) | `gh api -X PATCH repos/{owner}/{repo}/issues/<n> -F body=@<datei>` |

Mergen gibt es hier bewusst nicht: Das macht ein Mensch.
