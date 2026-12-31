#!/usr/bin/env bash
# Puts ./crontab into your user crontab, between two marker lines. Your other
# cron jobs are left alone, and running it again replaces the old block
# instead of adding a second one.
set -euo pipefail
cd "$(dirname "$0")"

BEGIN="# BEGIN daily-scroll (managed by install-crontab.sh)"
END="# END daily-scroll"

# "no crontab for you" is fine. Stop on any other error, so a crontab that
# couldn't be read never gets overwritten.
if ! current="$(LC_ALL=C crontab -l 2>&1)"; then
  [[ "$current" == *"no crontab for"* ]] || { echo "$current" >&2; exit 1; }
  current=""
fi
if grep -qxF "$BEGIN" <<< "$current" && ! grep -qxF "$END" <<< "$current"; then
  echo "Your crontab has '$BEGIN' but no '$END'. Fix that with crontab -e first." >&2
  exit 1
fi

others="$(awk -v b="$BEGIN" -v e="$END" '$0==b {skip=1} !skip {print} $0==e {skip=0}' <<< "$current")"
jobs="$(< crontab)"
{
  [[ -z "$others" ]] || printf '%s\n' "$others"
  printf '%s\n' "$BEGIN" "${jobs//@DIR@/"$PWD"}" "$END"
} | crontab -

echo "Installed. Check it with: crontab -l"
