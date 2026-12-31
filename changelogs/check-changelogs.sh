#!/usr/bin/env bash
# Pulls every changelog in sources.txt and saves the versions it hasn't seen
# before as text files in new/. Run by cron (see ../crontab), or by hand.
# scrapers/changelogs.py prints those files in the scroll.
#
#   state/NAME.seen    versions already dealt with, one per line
#   state/NAME.error   why the last check failed (removed once it works again)
#   new/DATE-NAME.txt  new versions waiting to be printed
set -uo pipefail
cd "$(dirname "$0")" || exit 1

PYTHON=python3
[[ -x ../.venv/bin/python ]] && PYTHON=../.venv/bin/python

mkdir -p state new
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

trim() { sed 's/^[[:space:]]*//; s/[[:space:]]*$//'; }

fail() { # fail <reason>: note it for the scroll, carry on with the next source
  echo "$name: ERROR: $1"
  echo "$name: $1" > "state/$slug.error"
}

check() {
  curl -fsSL --compressed --retry 2 --max-time 60 -o "$tmp/page" "$url" ||
    { fail "couldn't download it"; return; }

  # Turn the page into one line per version: key, title, notes file, link.
  rm -rf "$tmp/entries"; mkdir "$tmp/entries"
  "$PYTHON" split-changelog.py "$tmp/page" "$tmp/entries" "$url" > "$tmp/index" ||
    { fail "couldn't read it"; return; }
  [[ -s "$tmp/index" ]] || { fail "found no versions in it"; return; }

  local seen="state/$slug.seen"
  if [[ ! -e "$seen" ]]; then
    cut -f1 "$tmp/index" > "$tmp/seen" && mv "$tmp/seen" "$seen"
    rm -f "state/$slug.error"
    echo "$name: now following, currently at $(head -n1 "$tmp/index" | cut -f2)"
    return
  fi

  : > "$tmp/new"
  : > "$tmp/newkeys"
  local count=0 missing="" key title body link
  while IFS=$'\t' read -r key title body link; do
    grep -qxF -- "$key" "$seen" && continue
    if [[ -n "$filter" ]] && ! grep -qiE -- "$filter" <<< "$title"; then
      echo "$key" >> "$tmp/newkeys"
      continue
    fi
    if [[ -n "$link" ]]; then   # the notes are in a file of their own
      curl -fsSL --compressed --retry 2 --max-time 60 -o "$tmp/notes" "$link" &&
        "$PYTHON" split-changelog.py --notes "$tmp/notes" > "$tmp/entries/$body" ||
        { missing="$title"; continue; }   # not marked as seen, so it's retried
    fi
    echo "$key" >> "$tmp/newkeys"
    { echo "## $title"; echo; cat "$tmp/entries/$body"; echo; } >> "$tmp/new"
    count=$((count + 1))
  done < "$tmp/index"

  if (( count > 0 )); then
    # First line is the name. Written under a hidden name, then renamed, so the
    # scroll never picks up half a file.
    local out; out="$(date +%Y-%m-%dT%H%M%S)-$slug.txt"
    { echo "$name"; cat "$tmp/new"; } > "new/.$out" && mv "new/.$out" "new/$out" ||
      { fail "couldn't save the new entries"; return; }
  fi
  cat "$tmp/newkeys" >> "$seen"   # only after saving, so nothing gets lost
  echo "$name: $count new"
  if [[ -n "$missing" ]]; then
    fail "couldn't download the notes for $missing"
  else
    rm -f "state/$slug.error"
  fi
}

echo "Checked $(date '+%Y-%m-%d %H:%M')"
while IFS='|' read -r name url filter || [[ -n "$name" ]]; do
  name="$(trim <<< "$name")"
  [[ -z "$name" || "$name" == \#* ]] && continue
  url="$(trim <<< "$url" | sed -E '
    s#^https://github\.com/([^/]+/[^/]+)/blob/#https://raw.githubusercontent.com/\1/#
    s#^https://github\.com/([^/]+/[^/]+)/tree/([^/]+)/(.*[^/])/?$#https://api.github.com/repos/\1/contents/\3?ref=\2#')"
  filter="$(trim <<< "$filter")"
  slug="$(tr '[:upper:]' '[:lower:]' <<< "$name" | sed -E 's/[^a-z0-9]+/-/g; s/^-|-$//g')"
  check < /dev/null
done < sources.txt
