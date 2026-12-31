import datetime
import re
from pathlib import Path

#################
# CONFIGURATION #
#################

# = {{{

CHANGELOG_DIR = Path(__file__).resolve().parent.parent / "changelogs"
MAX_LINES = 60  # per app, not counting blank ones, so one huge release can't take over the scroll

# = }}}

####################
# SCRAPE FUNCTIONS #
####################

# = {{{

def collect_todays_changelogs():
    """Files not printed yet, plus the ones already printed today.

    Printing moves a file from new/ to printed/<today>/. Rebuilding the scroll
    on the same day shows it again, the next day it's gone, and anything found
    while no scroll was made waits for the next one.
    """
    today_dir = CHANGELOG_DIR / "printed" / datetime.date.today().isoformat()
    for path in sorted((CHANGELOG_DIR / "new").glob("*.txt")):
        today_dir.mkdir(parents=True, exist_ok=True)
        path.rename(today_dir / path.name)
    return sorted(today_dir.glob("*.txt"))


def group_by_app(paths):
    """First line of each file is the app's name, the rest is what changed."""
    apps = {}
    for path in paths:
        name, _, changes = path.read_text(encoding="utf-8").partition("\n")
        # Later finds go on top, like in a changelog
        apps[name] = (changes.strip() + "\n\n" + apps.get(name, "")).strip()
    return apps


def print_app(name, changes):
    print("=" * 60)
    print(name.upper())
    print("=" * 60)

    lines = changes.splitlines()
    cut = printed = 0
    while cut < len(lines) and printed < MAX_LINES:
        printed += bool(lines[cut].strip())
        cut += 1
    print("\n".join(lines[:cut]).rstrip())

    left_out = [l for l in lines[cut:] if l.strip()]
    if left_out:
        versions = [l[3:] for l in left_out if re.match(r"## \S", l)]
        note = f"[... {len(left_out)} more lines not printed"
        if versions:
            note += ", including all of " + ", ".join(versions[:5])
            if len(versions) > 5:
                note += f" and {len(versions) - 5} more"
        print(f"\n{note}]")
    print()

# = }}}

########
# MAIN #
########

# = {{{

def main():
    apps = group_by_app(collect_todays_changelogs())

    if not apps:
        print("Nothing new in the changelogs today.\n")
    for name, changes in apps.items():
        print_app(name, changes)

    # Say so when a source stops working, otherwise it just looks quiet
    for path in sorted((CHANGELOG_DIR / "state").glob("*.error")):
        print(f"Last check failed for {path.read_text(encoding='utf-8').strip()}")


if __name__ == "__main__":
    main()

# = }}}
