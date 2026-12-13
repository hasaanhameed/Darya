#!/usr/bin/env bash
# Checkpoint long experiment runs: every INTERVAL seconds, re-score, copy the logs into results/,
# commit results/ and push. Stops after a final checkpoint (with figures) once both runs are done.
PY=/c/Darya/apps/backend/.venv/Scripts/python.exe
INTERVAL=${INTERVAL:-2700}
cd "$(dirname "$0")"

push_with_retry() {
  for wait in 2 4 8 16; do
    git push -u origin HEAD && return 0
    sleep "$wait"
  done
  echo "push failed after retries"
}

checkpoint() {
  $PY -W ignore score_rain.py > /dev/null 2>&1
  cp results/rain_sweep.log results/rain_sweep_log.txt 2>/dev/null
  cp results/flow.log results/flow_log.txt 2>/dev/null
  git add results
  if ! git diff --cached --quiet; then
    git commit -q -m "chore: checkpoint virtual-sensor results ($1)"
    push_with_retry
  fi
}

runs_done() {
  grep -q SWEEP_DONE results/rain_sweep.log 2>/dev/null && grep -qE "== b3|Traceback" results/flow.log 2>/dev/null
}

until runs_done; do
  sleep "$INTERVAL"
  checkpoint "$(date '+%Y-%m-%d %H:%M')"
done
$PY -W ignore make_figures.py > results/make_figures_log.txt 2>&1
checkpoint "final, with figures"
echo CHECKPOINTS_DONE
