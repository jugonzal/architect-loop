#!/bin/sh
# merge_main.sh: merge origin/main into loop/<loop>, for a loop in long-session mode, and say whether an agent may
# resolve what conflicts or must stop for the owner (LOOP.md §2.1's loop-branch row; long-session/D6, D17).
#
#   1. fetches origin, and refuses a working tree with changes
#   2. checks out loop/<loop>: the local branch, fast-forwarded to origin/loop/<loop>, or a new local branch that
#      tracks origin/loop/<loop>. It does not create the loop branch: cutting loop/<loop> from origin/main and
#      pushing it is the coordinating session's step, so this script never writes to the origin
#   3. merges origin/main with a merge commit (--no-ff), or does nothing when the branch already has it
#   4. on a conflict, prints each conflicting path as `inside touches: <path>` or `outside touches: <path>`. The
#      touches are those of the loop's concerns, read from the front matter of docs/loops/<loop>/*.md on
#      origin/main, where loop documents live. A touch with *, ? or [ is a pattern; any other is a file or a
#      directory prefix, matched at a directory boundary, as loop-status's path_matches reads them
#
# Usage: merge_main.sh <loop>
#
# Exit 0: merged, or already up to date. Not pushed: push loop/<loop> yourself.
# Exit 1: every conflicting path is inside touches. The merge is left in progress: resolve, commit, push.
# Exit 2: usage or repository error (no such loop branch, not in long-session mode, a dirty working tree).
# Exit 3: a conflicting path is outside touches. The merge is aborted and loop/<loop> is unchanged: stop for the
#         owner, since that is an undeclared overlap with another loop.
# It never pushes.
set -eu

usage() { echo "usage: $0 <loop>" >&2; exit 2; }
fail() { echo "FAIL: $*" >&2; exit 2; }

[ $# -eq 1 ] || usage
loop=$1
case $loop in ""|-*|*/*) usage ;; esac
branch="loop/$loop"
main=origin/main
dir="docs/loops/$loop"

git rev-parse --git-dir >/dev/null 2>&1 || fail "not a git repository"
git fetch -q origin || fail "git fetch origin failed"
git rev-parse -q --verify "$main^{commit}" >/dev/null || fail "no $main after fetching"

# The value of one front matter key in a file on origin/main, unquoted; empty when absent.
front_value() {
  git show "$main:$1" 2>/dev/null | awk -v key="$2" '
    NR == 1 { if ($0 != "---") exit; next }
    $0 == "---" { exit }
    index($0, key ":") == 1 {
      v = substr($0, length(key) + 2)
      sub(/^[ \t]+/, "", v); sub(/[ \t\r]+$/, "", v)
      print v; exit
    }'
}

# One touch per line from a front matter list, `[a, "b", c]` or a single value.
split_list() {
  printf '%s\n' "$1" | sed 's/^\[//; s/\]$//' | tr ',' '\n' |
    sed "s/^[ 	]*//; s/[ 	]*\$//; s/^\"\\(.*\\)\"\$/\\1/; s/^'\\(.*\\)'\$/\\1/" | sed '/^$/d'
}

mode=$(front_value "$dir/README.md" mode | sed "s/^[\"']//; s/[\"']\$//")
[ "$mode" = long-session ] ||
  fail "$loop is not in long-session mode on $main (no 'mode: long-session' in $dir/README.md)"

touches=$(
  git ls-tree --name-only "$main" "$dir/" | while IFS= read -r f; do
    case $f in (*/README.md) continue ;; (*.md) ;; (*) continue ;; esac
    raw=$(front_value "$f" touches)
    [ -n "$raw" ] && split_list "$raw"
  done
  true
)

# Whether path $2 is inside touch $1.
matches() {
  case $1 in
    *\**|*\?*|*\[*) case $2 in $1) return 0 ;; esac; return 1 ;;
  esac
  spec=$1
  while :; do case $spec in */) spec=${spec%/} ;; *) break ;; esac; done
  [ "$2" = "$spec" ] && return 0
  case $2 in "$spec"/*) return 0 ;; esac
  return 1
}

inside() {
  printf '%s\n' "$touches" | while IFS= read -r t; do
    [ -n "$t" ] || continue
    if matches "$t" "$1"; then echo yes; break; fi
  done
}

[ -z "$(git status --porcelain)" ] || fail "the working tree has changes; commit or remove them first"

if git rev-parse -q --verify "refs/heads/$branch" >/dev/null; then
  git checkout -q "$branch" || fail "cannot check out $branch (is it checked out in another worktree?)"
  if git rev-parse -q --verify "refs/remotes/origin/$branch" >/dev/null; then
    git merge -q --ff-only "origin/$branch" >/dev/null 2>&1 ||
      fail "$branch and origin/$branch have diverged; reconcile them first"
  fi
elif git rev-parse -q --verify "refs/remotes/origin/$branch" >/dev/null; then
  git checkout -q -b "$branch" --track "origin/$branch" || fail "cannot check out $branch"
else
  fail "no branch $branch, locally or on origin; cut it from $main and push it first"
fi

if git merge -q --no-ff --no-edit -m "Merge $main into $branch" "$main" >/dev/null 2>&1; then
  echo "merged $main into $branch at $(git rev-parse --short HEAD); not pushed"
  exit 0
fi

conflicts=$(git diff --name-only --diff-filter=U)
if [ -z "$conflicts" ]; then
  git merge --abort >/dev/null 2>&1 || true
  fail "git merge $main failed without a conflict"
fi

outside=0
while IFS= read -r p; do
  if [ -n "$(inside "$p")" ]; then
    echo "inside touches: $p"
  else
    echo "outside touches: $p"
    outside=1
  fi
done <<EOF
$conflicts
EOF

if [ "$outside" -eq 1 ]; then
  git merge --abort
  echo "aborted: a conflict is outside the touches of $loop's concerns; stop for the owner"
  exit 3
fi
echo "left in progress: every conflict is inside the touches of $loop's concerns; resolve, commit and push"
exit 1
