"""Loads web pages for Simpl Code as a list of text and link records."""
import gzip, re, urllib.parse, urllib.request
from html.parser import HTMLParser

BLOCKS = {"p", "div", "br", "li", "tr", "ul", "ol", "table", "section", "article", "h1", "h2", "h3", "h4"}
SKIP = {"script", "style", "svg", "title", "template", "nav", "footer", "select", "button"}


class Reader(HTMLParser):
    def __init__(self, base):
        super().__init__()
        self.base, self.pieces, self.link, self.skip, self.heading = base, [], "", 0, False

    def put(self, text, kind="text"):
        last = self.pieces[-1]["text"] if self.pieces else "\n"
        if last.endswith((" ", "\n")):
            text = text.lstrip(" ")
        if not text or (text == "\n" and len(self.pieces) > 1 and last == "\n" and self.pieces[-2]["text"] == "\n"):
            return
        self.pieces.append({"text": text, "link": self.link, "kind": kind})

    def handle_starttag(self, tag, attrs):
        if tag in SKIP:
            self.skip += 1
        elif tag == "a" and dict(attrs).get("href"):
            url = urllib.parse.urljoin(self.base, dict(attrs)["href"])
            self.link = url if url.startswith("http") else ""
        elif tag in BLOCKS:
            self.put("\n")
        if tag in ("h1", "h2", "h3"):
            self.heading = True

    def handle_endtag(self, tag):
        if tag in SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag == "a":
            self.link = ""
        if tag in ("h1", "h2", "h3"):
            self.heading = False
            self.put("\n")

    def handle_data(self, data):
        text = re.sub(r"\s+", " ", data)
        if not self.skip:
            self.put(text, "heading" if self.heading else "text")


def page(url):
    try:
        return load(url)
    except Exception as error:
        return [{"text": "The page cannot be displayed\n", "link": "", "kind": "heading"},
                {"text": f"Reason: {error}", "link": "", "kind": "text"}]


def load(url):
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError("only web addresses can be opened")
    request = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) WebSurfer/1.0",
        "Accept": "text/html,text/plain", "Accept-Language": "en"})
    with urllib.request.urlopen(request, timeout=15) as reply:
        kind = reply.headers.get_content_type()
        if not kind.startswith("text/"):
            raise ValueError("this kind of file can't be shown")
        data = reply.read(3_000_000)
        if reply.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
        source = data.decode(reply.headers.get_content_charset() or "utf-8", "replace")
        reader = Reader(reply.geturl())
    reader.feed(source)
    return reader.pieces[:6000] or [{"text": "This page has no readable text. It probably needs JavaScript.", "link": "", "kind": "text"}]
