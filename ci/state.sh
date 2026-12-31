#!/usr/bin/env bash
# Fetch and push the scan history, which lives on its own branch so main stays code only.
#   ci/state.sh restore .state    check the history out into a folder
#   ci/state.sh save .state       commit and push whatever changed
set -euo pipefail

action="${1:?usage: state.sh restore|save DIR}"
dir="${2:?usage: state.sh restore|save DIR}"
branch="${STATE_BRANCH:-scan-state}"

# A genuinely absent remote branch is the only first-run case. An existing
# branch with an absent, empty or non-regular dump must never seed empty history.
require_dump() {
  if [ ! -f "$dir/franky.sql" ] || [ ! -s "$dir/franky.sql" ] || [ -L "$dir/franky.sql" ]; then
    echo "Saved history dump is missing, empty, or not a regular file; refusing to continue." >&2
    exit 1
  fi
}
require_regular_entry() {
  case "$1" in
    "100644 "*|"100755 "*) ;;
    *)
      echo "Saved history dump is not a regular tracked Git file; refusing to continue." >&2
      exit 1
      ;;
  esac
}

case "$action" in
  restore)
    # ls-remote separates "no branch yet" (exit 2) from "couldn't reach GitHub" (anything else).
    # Starting fresh after a network error would mean losing the history.
    status=0
    git ls-remote --exit-code --heads origin "$branch" >/dev/null || status=$?
    if [ "$status" -eq 0 ]; then
      git fetch --quiet --depth=1 origin "$branch"
      git worktree add --quiet --detach "$dir" FETCH_HEAD
      require_dump
      # Check the committed mode too, including checkouts without native symlinks.
      require_regular_entry "$(git -C "$dir" ls-tree HEAD -- franky.sql)"
      echo "Restored history from $branch."
    elif [ "$status" -eq 2 ]; then
      git worktree add --quiet --detach "$dir"
      git -C "$dir" checkout --quiet --orphan "$branch"
      git -C "$dir" rm -rfq --ignore-unmatch .
      echo "No $branch branch yet. Starting a new history."
    else
      echo "Could not reach the remote (git exit $status)." >&2
      exit 1
    fi
    ;;
  save)
    require_dump
    git -C "$dir" add -A
    # An ignored or wrongly staged dump would otherwise create a history commit
    # containing reports only. Confirm regular tracked content before committing.
    require_regular_entry "$(git -C "$dir" ls-files --stage -- franky.sql)"
    staged_size="$(git -C "$dir" cat-file -s :franky.sql)"
    if [ "$staged_size" -eq 0 ]; then
      echo "Saved history dump has empty staged content; refusing to continue." >&2
      exit 1
    fi
    if git -C "$dir" diff --cached --quiet; then
      echo "History unchanged."
      exit 0
    fi
    git -C "$dir" \
      -c user.name='github-actions[bot]' \
      -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
      commit --quiet -m "Scan $(date -u +%Y-%m-%dT%H:%MZ)"
    # Never forced. If this is rejected, the job fails and the history stays as it was.
    git -C "$dir" push --quiet origin "HEAD:refs/heads/$branch"
    echo "History saved to $branch."
    ;;
  *)
    echo "Unknown action: $action" >&2
    exit 64
    ;;
esac
