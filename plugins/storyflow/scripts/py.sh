#!/usr/bin/env bash
# Startet ein Storyflow-Skript mit dem ersten passenden Python (3.11+): python3, python, py.
#   py.sh <skript> [args]                 Exit-Code des Skripts wird unverändert durchgereicht
#   py.sh --fail-closed <skript> [args]   für Hooks: jeder Fehler (auch fehlendes Python) -> Exit 2 = blockieren
mode=pass
if [ "$1" = "--fail-closed" ]; then mode=closed; shift; fi
script="$1"; shift
for p in python3 python py; do
  if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; then
    "$p" "$script" "$@"; rc=$?
    if [ "$mode" = closed ] && [ $rc -ne 0 ] && [ $rc -ne 2 ]; then
      echo "storyflow-guard: Skript endete mit Fehler ($rc). Aus Vorsicht blockiert." >&2; exit 2
    fi
    exit $rc
  fi
done
echo "storyflow-guard: Python 3.11+ nicht gefunden (python3, python, py). Ohne Python greifen die Schutzregeln nicht, deshalb blockiert." >&2
if [ "$mode" = closed ]; then exit 2; fi
exit 127
