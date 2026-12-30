#!/usr/bin/env bash
# The daily job, run by .github/workflows/update.yml. Needs git, gh, python3 and GH_TOKEN.
#   1. Publish new headlines straight away, and report changes to Google's Salix website.
#   2. Put anything Ollama drafts in a pull request, one at a time, for the owner to approve.
set -euo pipefail

BRANCH=auto/drafts
TITLE="Drafted updates ready to review"
BODY="${RUNNER_TEMP:-/tmp}/draft.md"
WATCH="${RUNNER_TEMP:-/tmp}/watch.md"
rm -f "$BODY" "$WATCH"

push_main() {
    git pull --quiet --rebase origin main
    git push --quiet origin main
}

python3 tools/update.py watch --body "$WATCH"
python3 tools/update.py headlines
git add data/headlines.json news.html sitemap.xml
if ! git diff --cached --quiet; then
    git commit --quiet -m "Update headlines"
    push_main
    # GitHub does not publish commits made by a workflow, so ask for the publish.
    gh api --silent -X POST "repos/$GITHUB_REPOSITORY/pages/builds"
    echo "Headlines published."
fi

if [ -s "$WATCH" ]; then
    gh issue create --title "Google changed its Salix website" --body-file "$WATCH"
fi

# Leave drafts that are still waiting for an answer alone.
waiting=$(gh pr list --head "$BRANCH" --state open --json number --jq length)
asked=$(gh issue list --state open --json title --jq "[.[] | select(.title == \"$TITLE\")] | length")
if [ "$waiting" != 0 ] || [ "$asked" != 0 ]; then
    echo "::notice::Earlier drafts are still waiting for review, so nothing new was drafted."
    exit 0
fi

python3 tools/update.py draft --body "$BODY"
PAGES=(news.html index.html promises.html data/promises.json)
if ! git diff --quiet -- "${PAGES[@]}"; then
    git switch --quiet -C "$BRANCH"
    git add "${PAGES[@]}"
    git commit --quiet -m "Draft updates for review"
    git push --quiet --force origin "$BRANCH"
    if ! gh pr create --base main --head "$BRANCH" --title "$TITLE" --body-file "$BODY"; then
        # The repository setting that lets workflows open pull requests is off.
        link="https://github.com/$GITHUB_REPOSITORY/compare/main...$BRANCH?expand=1"
        { printf '**[Open the pull request](%s)** to publish these, then close this issue.\n\n' "$link"; cat "$BODY"; } > "$BODY.issue"
        gh issue create --title "$TITLE" --body-file "$BODY.issue"
    fi
    git switch --quiet main
fi

# Remember what has been read, so a rejected draft does not come back.
git add data/headlines.json
if ! git diff --cached --quiet; then
    git commit --quiet -m "Record reviewed articles"
    push_main
fi
