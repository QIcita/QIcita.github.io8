#!/bin/sh
# Run from a machine with Scholar access and Git push rights:
# sh google_scholar_crawler/refresh.sh
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
remote=$(git -C "$here" remote get-url origin)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"

python3 -m venv venv
venv/bin/python -m pip install -q --disable-pip-version-check -r "$here/requirements.txt"
venv/bin/python "$here/main.py"

# Use a separate checkout so local changes to the website are never staged.
branch=google-scholar-stats
git clone -q --depth 1 --single-branch --branch "$branch" "$remote" stats
venv/bin/python - <<'PY'
import json
from pathlib import Path

old = json.loads(Path("stats/gs_data.json").read_text())
new = json.loads(Path("results/gs_data.json").read_text())
if old["scholar_id"] != new["scholar_id"] or old["updated"] > new["updated"]:
    raise SystemExit("Refusing to overwrite a newer or unrelated Scholar snapshot.")
PY
cp results/gs_data.json results/gs_data_shieldsio.json stats/
git -C stats add gs_data.json gs_data_shieldsio.json
if ! git -C stats diff --cached --quiet; then
    git -C stats -c user.name="$(git -C "$here" config user.name)" \
        -c user.email="$(git -C "$here" config user.email)" \
        commit -m "Refresh verified Scholar citation count"
    git -C stats push origin "HEAD:refs/heads/$branch"
fi
