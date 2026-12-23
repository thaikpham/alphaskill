#!/usr/bin/env bash
# ci_passed.sh OWNER/REPO RUN: exit 0 when every job of that CI run passed on the commit that is checked out (.github/workflows/release.yml).
# GitHub sometimes has no macOS machine to give and cancels the job after 15 minutes, before its first step. Such a job counts as passed only
# when it passed on the pull request that was merged and the merge holds exactly the same files. A job that ran and failed always counts.
set -euo pipefail
REPO=$1 RUN=$2
JOBS=$(gh api "repos/$REPO/actions/runs/$RUN/jobs?per_page=100" --jq '.jobs[] | [.name, .conclusion, (.steps | length)] | @tsv')
[ -n "$JOBS" ] || { echo "no jobs in run $RUN"; exit 1; }
while IFS=$'\t' read -r NAME RESULT STEPS; do
  if [ "$RESULT" = success ]; then echo "passed: $NAME"; continue; fi
  if [ "$RESULT" != cancelled ] || [ "$STEPS" != 0 ]; then echo "not passed: $NAME ($RESULT)"; exit 1; fi
  PR=$(git rev-parse --verify --quiet 'HEAD^2') || { echo "never ran: $NAME, and this commit is not a merge"; exit 1; }
  git diff --quiet "$PR" HEAD || { echo "never ran: $NAME, and the merge differs from what the pull request tested"; exit 1; }
  THERE=$(gh api "repos/$REPO/commits/$PR/check-runs?per_page=100" --jq ".check_runs[] | select(.name == \"$NAME\") | .conclusion")
  grep -qx success <<< "$THERE" || { echo "never ran: $NAME, nor did it pass on the pull request"; exit 1; }
  echo "no machine for: $NAME; it passed on the same files in the pull request (${PR:0:7})"
done <<< "$JOBS"
