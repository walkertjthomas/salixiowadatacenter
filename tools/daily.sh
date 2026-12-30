#!/usr/bin/env bash
# The daily job, run by .github/workflows/update.yml. Needs git, gh, python3 and GH_TOKEN.
# Everything it finds is published automatically. Headlines go first, so they do not depend on Ollama.
set -euo pipefail

BODY="${RUNNER_TEMP:-/tmp}/summary.md"
WATCH="${RUNNER_TEMP:-/tmp}/watch.md"
rm -f "$BODY" "$WATCH"

python3 tools/update.py watch --body "$WATCH"
python3 tools/update.py headlines
bash tools/publish.sh "Update headlines" data news.html promises.html sitemap.xml
if [ -s "$WATCH" ]; then
    gh issue create --title "Google changed its Salix website" --body-file "$WATCH"
fi

python3 tools/update.py draft --body "$BODY"
bash tools/publish.sh "Update timeline, meetings and promises" data news.html index.html promises.html
if [ -s "$BODY" ]; then cat "$BODY" >> "${GITHUB_STEP_SUMMARY:-/dev/stdout}"; fi
