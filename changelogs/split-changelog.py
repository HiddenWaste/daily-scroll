"""Splits a changelog into versions, for check-changelogs.sh.

usage: split-changelog.py PAGE OUTDIR

Reads a markdown changelog or an RSS/Atom feed. Writes each version's notes as
plain text to OUTDIR/N.txt and prints "key<TAB>title<TAB>N.txt" for each, in
the page's own order. The key is what identifies a version between checks.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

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
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)   # [text](url) -> text
    text = re.sub(r"^\[[^\]]+\]:\s*\S+.*$", "", text, flags=re.M)
    text = re.sub(r"\s*\(\s*<?https?://[^\s)]+>?\s*\)", "", text)
    text = "\n".join(line.rstrip() for line in text.splitlines())
    return re.sub(r"\n{3,}", "\n\n", text).strip()


# = }}}

# = {{{ Markdown: one heading per version

VERSION = re.compile(r"\d+(?:[.-]\d+)+[\w.+-]*")


def split_markdown(text):
    lines = text.splitlines()
    headings = []  # (line number, level, title, lines the heading takes up)
    fenced = False
    for i, line in enumerate(lines):
        if re.match(r"\s*(```|~~~)", line):
            fenced = not fenced
        if fenced:
            continue
        if m := re.match(r"(#{1,6})\s+(.+?)\s*#*\s*$", line):
            headings.append((i, len(m[1]), m[2], 1))
        elif i and re.fullmatch(r"=+|--+", line.strip()) and VERSION.search(lines[i - 1]) \
                and not re.match(r"\s*([-*#>|]|$)", lines[i - 1]):
            headings.append((i - 1, 1 if line.strip()[0] == "=" else 2, lines[i - 1].strip(), 2))

    versions = [h for h in headings if VERSION.search(h[2])]
    if not versions:
        return
    # The first versioned heading sets the level. Deeper ones ("### 2.0 API
    # changes") belong to the version they're in.
    level = versions[0][1]
    tops = [h for h in headings if h[1] <= level]
    for n, (start, lvl, title, size) in enumerate(tops):
        # "Unreleased" piles up as work gets merged. Wait for its version number.
        if lvl != level or not VERSION.search(title) or re.search("unreleased", title, re.I):
            continue
        end = tops[n + 1][0] if n + 1 < len(tops) else len(lines)
        title = clean(title).replace("[", "").replace("]", "")
        # Keyed on the version alone, so fixing a date later isn't "new".
        yield VERSION.search(title)[0], title, "\n".join(lines[start + size:end])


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
        yield key, title, html_to_text(body)


# = }}}


def main():
    page, outdir = sys.argv[1:]
    with open(page, "rb") as f:
        data = f.read()

    head = data[:1000].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if head.startswith((b"<!doctype html", b"<html")):
        sys.exit("that's a web page, not a changelog file or a feed")
    if head.startswith((b"<?xml", b"<rss", b"<feed")):
        entries = split_feed(data)
    else:
        entries = split_markdown(data.decode("utf-8", "replace"))

    used = set()
    for n, (key, title, body) in enumerate(entries):
        key, title = " ".join(key.split()), " ".join(title.split())
        if key in used:
            continue
        used.add(key)
        with open(os.path.join(outdir, f"{n}.txt"), "w", encoding="utf-8") as f:
            f.write(clean(body) + "\n")
        print(f"{key}\t{title}\t{n}.txt")


if __name__ == "__main__":
    main()
