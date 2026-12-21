#!/usr/bin/env bash
# Usage: scripts/release.sh
# Releases the current branch: asks for the new version, adds a CHANGELOG.md entry, commits and tags. Does not push.
#
# The proposed version increases the patch level (3.9.7 -> 3.9.8), or the number of a pre-release suffix
# (3.9.8.rc1 -> 3.9.8.rc2). Any other version can be entered, e.g. 3.9.8.rc1 or 3.9.8 to finish a pre-release.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

f=src/viur/core/version.py
old=$(sed -nE 's/^__version__ = "(.*)"/\1/p' "$f")

if ! git diff --quiet HEAD -- "$f" CHANGELOG.md; then
    echo "$f or CHANGELOG.md has uncommitted changes"
    exit 1
fi

log=$(git log --no-merges --pretty="- %s" "v$old.." | grep -v "^- Bump version" | sort || true)
[ -n "$log" ] || { echo "No changes since v$old"; exit 1; }

# propose the next version: MAJOR.MINOR.PATCH, optionally followed by .<text><number> (e.g. .rc1, .dev2, .beta1)
if [[ "$old" =~ ^([0-9]+\.[0-9]+\.[0-9]+)\.([A-Za-z]+)([0-9]*)$ ]]; then
    proposal="${BASH_REMATCH[1]}.${BASH_REMATCH[2]}$(( ${BASH_REMATCH[3]:-0} + 1 ))"
elif [[ "$old" =~ ^([0-9]+\.[0-9]+)\.([0-9]+)$ ]]; then
    proposal="${BASH_REMATCH[1]}.$(( BASH_REMATCH[2] + 1 ))"
else
    echo "Current version $old is not a semantic version"
    exit 1
fi

while true; do
    read -r -p "New version (current $old) [$proposal]: " new
    new=${new:-$proposal}

    if ! [[ "$new" =~ ^[0-9]+\.[0-9]+\.[0-9]+(\.[A-Za-z]+[0-9]+)?$ ]]; then
        echo "$new is not a semantic version (MAJOR.MINOR.PATCH, optionally followed by e.g. .rc1)"
    elif [ "$new" = "$old" ]; then
        echo "$new is the current version"
    elif git rev-parse -q --verify "refs/tags/v$new" > /dev/null; then
        echo "Tag v$new already exists"
    else
        break
    fi
done

abort() {
    git checkout -q HEAD -- "$f" CHANGELOG.md
    rm -f CHANGELOG.md.tmp
    echo
    echo "Aborted, nothing was changed."
    exit 1
}
trap abort INT

sed -i "s/^__version__ = \"$old\"/__version__ = \"$new\"/" "$f"

# insert the new section before the first "## [" heading
awk -v e="## [$new]\n\n$log\n" '!d && /^## \[/ {print e; d=1} 1' CHANGELOG.md > CHANGELOG.md.tmp \
    && mv CHANGELOG.md.tmp CHANGELOG.md

# review and edit the changelog before committing
${EDITOR:-vi} CHANGELOG.md

echo
git --no-pager diff --stat HEAD -- "$f" CHANGELOG.md
read -r -p "Commit \"Bump version $new\" and tag v$new? [y/N] " answer
[[ "$answer" =~ ^[yYjJ] ]] || abort
trap - INT

git commit -q -m "Bump version $new" -- "$f" CHANGELOG.md
git tag "v$new"
echo "Done. To publish: git push && git push origin v$new"
