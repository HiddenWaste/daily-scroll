# Changelogs in the scroll

```
cron, every 3 hours
   │
   ▼
check-changelogs.sh: download each line of sources.txt → keep versions not seen before
   │                 (split-changelog.py cuts the page into versions)
   ▼
new/*.txt
   │
   ▼
scroll-creation.py → scrapers/changelogs.py prints them → printed/<date>/*.txt
```

## Setup

1. Add your apps and games to `sources.txt` (the file explains the format).
2. Run `./changelogs/check-changelogs.sh` once. It records where each one is now.
3. Run `./install-crontab.sh` to schedule it. Later jobs for the project go in
   the same `crontab` file, then run the installer again.

## Things worth knowing

- **What counts as new.** A version number (or feed entry) that hasn't been seen
  before. It isn't a line-by-line diff, because projects like Zellij fill an
  "Unreleased" section first. A diff would print those lines bit by bit, then
  only a bare heading on release day.
- **When it stops being new.** The day after it's printed. Rebuilding on the same
  day prints it again, and anything found while no scroll was made waits.
- **One file per version.** If a version's heading only links to a file (All the
  Mods 10), or the source is a GitHub folder (GT New Horizons), the notes are
  downloaded from that version's own file.
- **Length.** 60 lines per app, then a note on what was left out. Change
  `MAX_LINES` in `scrapers/changelogs.py`.
- **Broken sources** show up as a line at the end of the section.
- **To see it work now**, delete the first line of `state/zellij.seen` and run
  the check again.
