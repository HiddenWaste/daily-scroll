"""Splits a changelog into versions, for check-changelogs.sh.

usage: split-changelog.py PAGE OUTDIR URL    split a page into versions
       split-changelog.py --notes PAGE       print one version's page as text

Reads a changelog file (markdown, rst or plain text), an RSS/Atom feed, or
GitHub's listing of a folder with one file per version. Writes each version's
notes as plain text to OUTDIR/N.txt and prints, newest first,

    key <TAB> title <TAB> N.txt <TAB> link

The key is what identifies a version between checks. The link is only there
when the notes are in a file of their own, which still has to be downloaded.
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import urljoin

# = {{{ Plain text for paper


class TextFromHTML(HTMLParser):
    """Feeds carry their notes as HTML. Keeps the text, line breaks and bullets."""

    BREAKS = {"p", "div", "br", "ul", "ol", "li", "tr", "pre", "blockquote",
              "h1", "h2", "h3", "h4", "h5", "h6"}

    def __init__(self):
        super().__init__()
        self.out = []
        self.hidden = 0
        self.pre = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        self.pre += tag == "pre"
        if tag in self.BREAKS:
            self.out.append("\n")
        if tag == "li":
            self.out.append("* ")
        elif re.fullmatch("h[1-6]", tag):
            self.out.append("\n### ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = max(0, self.hidden - 1)
        if tag == "pre":
            self.pre = max(0, self.pre - 1)
        if tag in self.BREAKS and tag != "li":
            self.out.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.out.append(data if self.pre else re.sub(r"\s+", " ", data))


def html_to_text(html):
    parser = TextFromHTML()
    parser.feed(html)
    parser.close()
    text = "".join(parser.out)
    return re.sub(r"\*\s*\n\s*", "* ", text)  # <li><p>text: keep on one line


def clean(text):
    """Drops what's no use on paper: links, images, control characters."""
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"</?(details|summary|blockquote|kbd|br|p|div|span|sub|sup|b|i|em"
                  r"|strong|a|img|h[1-6]|ul|ol|li)\b[^>]*>", "", text, flags=re.I)
    # rst, which kitty uses: :opt:`name <target>` -> name
    text = re.sub(r"^\.\. rubric:: *", "### ", text, flags=re.M)
    text = re.sub(r"^\.\. .*$", "", text, flags=re.M)
    text = re.sub(r":(?:iss|pull):`(\d+)`", r"#\1", text)
    text = re.sub(r":[a-z:-]+:`([^`<]*[^`<\s])\s*(?:<[^`>]*>)?`", r"\1", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)   # [text](url) -> text
    text = re.sub(r"^\[[^\]]+\]:\s*\S+.*$", "", text, flags=re.M)
    text = re.sub(r"\s*\(\s*<?https?://[^\s)]+>?\s*\)", "", text)
    # Issue numbers and commit hashes: (#12), ([#12], [#13]), (1bd5ed4)
    text = re.sub(r"\s*\((?:\[?#\d+\]?(?:,\s*)?)+\)", "", text)
    text = re.sub(r"\s*\((?=[a-f]*\d)[0-9a-f]{7,10}\)", "", text)
    # What GitHub's generated release notes and REAPER's list add to each line
    text = re.sub(r"^\W*Full Changelog\W*https?://.*$", "", text, flags=re.M)
    text = re.sub(r" in https?://\S+", "", text)
    text = re.sub(r"\s*\[[a-z]=\w+\]", "", text)
    text = re.sub(r"\\([\[\]*_#])", r"\1", text)
    text = text.replace("``", "`") if "```" not in text else text
    text = re.sub(r"^#{1,2} ", "### ", text, flags=re.M)  # "## " is for versions
    text = "\n".join(line.rstrip() for line in text.splitlines())
    text = re.sub(r"^(\s*[*-] .*)\n\n+(?=\s*[*-] )", r"\1\n", text, flags=re.M)
    return re.sub(r"\n{3,}", "\n\n", text).strip("\n")


# = }}}

# = {{{ Changelog files: one heading per version

VERSION = re.compile(r"\d+(?:[.-]\d+)+[\w.+-]*")
# The version comes first: "1.2", "v1.2", "[1.2] - date", "Version 1.2"
LEADING = re.compile(r"[\W_]*(?:version|release)?[\W_]*v?\d+[.-]\d", re.I)
NOT_OUT_YET = re.compile(r"unreleased|\[future\]", re.I)
UNDERLINES = {"=": 1, "-": 2, "~": 3}


def find_headings(lines):
    headings = []  # (line number, level, title, lines the heading takes up)
    fenced = False
    for i, line in enumerate(lines):
        # "~~~~" right under some text is an underline (rst), not a code block
        underlined = i and lines[i - 1].strip() and re.fullmatch(r"~+", line.strip())
        if re.match(r"\s*(```|~~~)", line) and not underlined:
            fenced = not fenced
        if fenced:
            continue
        if m := re.match(r"(#{1,6})\s+(.+?)\s*#*\s*$", line):
            headings.append((i, len(m[1]), m[2], 1))
        elif i and re.fullmatch(r"={3,}|-{3,}|~{3,}", line.strip()) and VERSION.search(lines[i - 1]) \
                and not re.match(r"\s*([-*#>|]|$)", lines[i - 1]):
            headings.append((i - 1, UNDERLINES[line.strip()[0]], lines[i - 1].strip(), 2))
    if any(VERSION.search(h[2]) for h in headings):
        return headings
    # Plain text like REAPER's: "v7.86 - November 13 2026" on a line of its own
    return [(i, 1, line.strip(), 1) for i, line in enumerate(lines)
            if re.match(r"v?\d+(\.\d+)+\b.{0,40}$", line)]


def split_file(text, url):
    lines = text.splitlines()
    headings = find_headings(lines)
    versions = [h for h in headings if VERSION.search(h[2])]
    if not versions:
        return
    # kitty has "Docked windows [0.50]" next to "0.50.0 [2026-11-03]". If any
    # heading starts with its version, those are the real ones.
    leading = [h for h in versions if LEADING.match(h[2])]
    versions = leading or versions
    refs = dict(re.findall(r"^\[([^\]]+)\]:\s*(\S+)", text, flags=re.M))
    # The first versioned heading sets the level. Deeper ones ("### 2.0 API
    # changes") belong to the version they're in.
    level = versions[0][1]
    tops = [h for h in headings if h[1] <= level]
    for n, (start, lvl, title, size) in enumerate(tops):
        # "Unreleased" piles up as work gets merged. Wait for its version number.
        if (start, lvl, title, size) not in versions or lvl != level or NOT_OUT_YET.search(title):
            continue
        end = tops[n + 1][0] if n + 1 < len(tops) else len(lines)
        body = "\n".join(lines[start + size:end])
        # An empty section whose title links to a file has its notes in there.
        target = re.search(r"\[([^\]]+)\](?:\(([^)\s]+)\))?", title)
        target = target and (target[2] or refs.get(target[1])) or ""
        link = urljoin(url, target) if re.search(r"\.(md|txt|rst)$", target) and not clean(body) else ""
        title = clean(title).strip().replace("[", "").replace("]", "")
        # Keyed on the version alone, so fixing a date later isn't "new".
        yield VERSION.search(title)[0], title, body, link


# = }}}

# = {{{ RSS and Atom: one entry per version


def split_feed(data):
    def name(el):
        return el.tag.rsplit("}", 1)[-1]

    for entry in ET.fromstring(data).iter():
        if name(entry) not in ("item", "entry"):
            continue
        fields = {}
        for child in entry:
            value = "".join(child.itertext()).strip()
            if name(child) == "link" and not value:
                value = child.get("href", "")
            fields.setdefault(name(child), value)
        title = html_to_text(fields.get("title", "")).strip() or "Untitled"
        key = fields.get("guid") or fields.get("id") or fields.get("link") or title
        # content/encoded is the full text; summary/description may be a teaser.
        body = (fields.get("content") or fields.get("encoded")
                or fields.get("description") or fields.get("summary") or "")
        yield key, title, html_to_text(body), ""


# = }}}

# = {{{ GitHub folder: one file per version


def split_folder(data):
    def by_version(name):
        return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", name)]

    files = [f for f in json.loads(data) if f.get("type") == "file"]
    for f in sorted(files, key=lambda f: by_version(f["name"]), reverse=True):
        yield f["name"], os.path.splitext(f["name"])[0], "", f["download_url"]


# = }}}


def main():
    if sys.argv[1] == "--notes":
        with open(sys.argv[2], encoding="utf-8", errors="replace") as f:
            print(clean(f.read()))
        return

    page, outdir, url = sys.argv[1:]
    with open(page, "rb") as f:
        data = f.read()

    head = data[:1000].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if head.startswith((b"<!doctype html", b"<html")):
        sys.exit("that's a web page, not a changelog file or a feed")
    if head.startswith((b"<?xml", b"<rss", b"<feed")):
        entries = split_feed(data)
    elif url.startswith("https://api.github.com/"):
        entries = split_folder(data)
    else:
        entries = split_file(data.decode("utf-8", "replace"), url)

    used = set()
    for n, (key, title, body, link) in enumerate(entries):
        key, title = " ".join(key.split()), " ".join(title.split())
        if key in used:
            continue
        used.add(key)
        with open(os.path.join(outdir, f"{n}.txt"), "w", encoding="utf-8") as f:
            f.write(clean(body) + "\n")
        print(f"{key}\t{title}\t{n}.txt\t{link}")


if __name__ == "__main__":
    main()
