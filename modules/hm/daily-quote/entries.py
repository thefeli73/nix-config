"""Extract short, complete entries from a 3-2-1 newsletter issue."""

import re
from collections.abc import Iterable
from html import unescape
from html.parser import HTMLParser


_JAMES = "James Clear"
_HEADING = re.compile(r"#{1,6}\s+(.+?)\s*#*$")
_MARKER = re.compile(r"(I|II|III)\.(?:\s+(.+))?")
_LINK = re.compile(r"(?<!!)\[([^\[\]]+)\]\([^\s()]*(?:\([^()]*\)[^\s()]*)*\)")
_EMPHASIS = re.compile(r"(\*\*|__|\*|_)(?=\S)(.+?)(?<=\S)\1")
_VERB = (r"(?:writes|wrote|says|said|explains|describes|observes|reminds|shares|reflects|"
         r"notes|argues|offers|discusses|points out|puts it)")
_SPEECH = rf"(?:on|about|{_VERB})"
_WORD = r"[^\W\d_]+(?:[’'\-][^\W\d_]+)*\.?"
_ROLES = (r"(?:artist|athlete|author|bookbinder|coach|comedian|designer|doctor|economist|editor|"
          r"engineer|entrepreneur|filmmaker|founder|historian|inventor|investor|journalist|"
          r"musician|naturalist|novelist|painter|philosopher|physicist|poet|potter|professor|"
          r"psychologist|researcher|scientist|teacher|writer)")
_ROLE = re.compile(rf"\b{_ROLES}\b", re.I)
_AMBIGUOUS = re.compile(r"\b(?:quot\w*|cites?|cit(?:ed|ing)|recalls?|retells?|paraphras\w*)\b", re.I)
_INVISIBLE = str.maketrans("", "", "\u200b\u2060\ufeff")


def _clean(text: str) -> str:
    return " ".join(text.translate(_INVISIBLE).split())


def _plain(text: str) -> str:
    return _clean(_EMPHASIS.sub(r"\2", text))


def _name(text: str) -> str | None:
    text = _plain(text)
    words = text.split()
    if (2 <= len(words) <= 6 and len(text) <= 65
            and words[0].casefold() not in {"a", "an", "the", "unknown", "anonymous", "some"}
            and all(word[0].isupper() and re.fullmatch(_WORD, word)
                    and not word.endswith(("'s", "’s")) for word in words)):
        return text
    return None


def _guest(lead: str) -> str | None:
    flat = _plain(lead)
    if not flat.endswith(":") or _AMBIGUOUS.search(flat):
        return None
    marked = list(re.finditer(r"(?:\*\*|__)(.+?)(?:\*\*|__)", lead))
    if marked:
        # A formatted name must be the speaker, not a work or person mentioned in the lead.
        if len(marked) == 1 and re.match(rf"\s*(?::|{_SPEECH}\b)", _plain(lead[marked[0].end():])):
            prefix = _plain(lead[:marked[0].start()])
            if not prefix or (_ROLE.search(prefix) and not re.search(r"\b(?:by|with|from|quotes?)$", prefix, re.I)):
                return _name(marked[0][1])
        return None
    # The clipper can remove the space between a role and the formerly bold name.
    flat, joined_role = re.subn(rf"\b(?i:{_ROLES})(?=[A-Z])", r"\g<0> ", flat)
    if joined_role:
        # A joined speech verb can mark the other edge, but "on" can end a surname.
        flat = re.sub(rf"\b([A-Z][a-z]+)(?={_VERB}\s)", r"\1 ", flat)
    if appositive := re.fullmatch(rf"([^,]+),\s*([^,]+),\s*{_SPEECH}\b.*:", flat):
        if _ROLE.search(appositive[2]) and (author := _name(appositive[1])):
            return author
    for verb in re.finditer(rf"\s+{_SPEECH}\b", flat):
        words = flat[:verb.start()].split()
        start = len(words)
        while (start and words[start - 1][0].isupper() and re.fullmatch(_WORD, words[start - 1])
               and not _ROLE.fullmatch(words[start - 1])):
            start -= 1
        prefix = " ".join(words[:start])
        if not prefix or (_ROLE.search(prefix) and not re.search(r"\b(?:by|with|from|quotes?)$", prefix, re.I)):
            if author := _name(" ".join(words[start:])):
                return author
    return None


def _quote(lines: list[str]) -> str | None:
    blocked = all(line.startswith("> ") for line in lines)
    if blocked:
        lines = [line[2:] for line in lines]
    if any(re.match(r"(?:[-+*]\s|\d+[.)]\s|>|!\[)", line) for line in lines):
        return None
    text = _plain(" ".join(lines))
    if text.startswith("“"):
        depth = 0
        for i, char in enumerate(text):
            depth += (char == "“") - (char == "”")
            if not depth and i != len(text) - 1:
                return None
        if depth:
            return None
        text = text[1:-1].strip()
    elif text.startswith('"') and text.endswith('"') and text.count('"') == 2:
        text = text[1:-1].strip()
    elif not blocked:
        return None

    end = text.rstrip("’”\"')]")
    if (0 < len(text) <= 260 and end.endswith((".", "!")) and not end.endswith("..")
            and not re.search(r"[?\u2026\ufffd\[\]<>`*\x00-\x1f\x7f]|https?://", text)
            and any(char.isalpha() for char in text)):
        return text
    return None


def _entry(section: str, lines: list[str]) -> dict[str, str] | None:
    if not lines:
        return None
    author = _JAMES
    if section == "guest":
        if re.match(r"source\s*:", _plain(lines[-1]), re.I):
            lines = lines[:-1]
        if len(lines) < 2:
            return None
        if signature := re.fullmatch(r"[—–]\s*(.+)", _plain(lines[-1])):
            author, lines = _name(signature[1]), lines[:-1]
        else:
            author, lines = _guest(lines[0]), lines[1:]
    if author and (text := _quote(lines)):
        return {"text": text, "author": author}
    return None


def _entries(lines: Iterable[str]) -> list[dict[str, str]]:
    results = []
    section = ""
    item = None
    for raw in lines:
        raw = _clean(raw)
        if not raw:
            continue
        heading = _HEADING.fullmatch(raw)
        marker = _MARKER.fullmatch(_plain(raw))
        separator = re.fullmatch(r"(?:-\s*){3,}|(?:\*\s*){3,}|(?:_\s*){3,}", raw)
        if heading or marker or separator:
            if item is not None and (entry := _entry(section, item)):
                results.append(entry)
            item = None
        if heading:
            title = _plain(heading[1]).casefold()
            if re.fullmatch(r"[1-3] ideas? from me", title):
                section = "idea"
            elif re.fullmatch(r"[12] quotes? from others?", title):
                section = "guest"
            else:
                section = ""
        elif marker and section and not (section == "guest" and marker[1] == "III"):
            item = [marker[2]] if marker[2] else []
        elif not separator and item is not None:
            item.append(raw)
    if item is not None and (entry := _entry(section, item)):
        results.append(entry)
    return results


def parse_markdown(markdown: str) -> list[dict[str, str]]:
    """Read the Markdown saved by Obsidian's newsletter clipper."""
    markdown = markdown.lstrip("\ufeff")
    if start := re.match(r"^---[ \t]*\r?\n", markdown):
        content = markdown[start.end():]
        end = re.search(r"(?m)^---[ \t]*\r?$", content)
        if not end:
            return []
        markdown = content[end.end():]
    markdown = re.sub(r"<!--.*?(?:-->|\Z)", "", markdown, flags=re.S)
    lines, fence = [], ""
    for line in markdown.splitlines():
        if fence:
            if re.fullmatch(re.escape(fence[0]) + r"{%d,}" % len(fence), line.strip()):
                fence = ""
        elif start := re.match(r"\s*(`{3,}|~{3,})", line):
            fence = start[1]
            lines.append("```")  # Do not let an embedded code sample become an entry.
        else:
            lines.append(_LINK.sub(r"\1", unescape(line)))
    return _entries(lines)


class _IssueHTML(HTMLParser):
    _HEADINGS = {f"h{i}" for i in range(1, 7)}
    _BLOCKS = _HEADINGS | {"br", "p", "div", "section", "article", "blockquote", "hr", "li"}
    _SKIP = {"head", "nav", "aside", "footer", "script", "style", "template", "svg"}
    _VOID = set("area base br col embed hr img input link meta param source track wbr".split())

    def __init__(self) -> None:
        super().__init__()
        self.stack = []
        self.page = []
        self.content = []
        self.parts = []
        self.has_content = False

    def _flush(self) -> None:
        text = _clean("".join(self.parts))
        self.parts.clear()
        if not text:
            return
        tags = {tag for tag, _, _ in self.stack}
        if tags & self._HEADINGS:
            text = "## " + text
        if "li" in tags:
            text = "- " + text
        if "blockquote" in tags:
            text = "> " + text
        self._lines.append(text)

    @property
    def _lines(self) -> list[str]:
        return self.content if any(content for _, content, _ in self.stack) else self.page

    @property
    def _hidden(self) -> bool:
        return any(hidden for _, _, hidden in self.stack)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        content = "page__content" in (attrs.get("class") or "").split()
        hidden = tag in self._SKIP or "hidden" in attrs or attrs.get("aria-hidden") == "true"
        if not self._hidden and (tag in self._BLOCKS or content):
            self._flush()
        if not self._hidden and not hidden:
            if tag in {"strong", "b"}:
                self.parts.append("**")
            if tag == "hr":
                self._lines.append("---")
        if tag not in self._VOID:
            self.has_content |= content and not hidden and not self._hidden
            self.stack.append((tag, content, hidden))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                if not self._hidden:
                    if tag in self._BLOCKS or self.stack[i][1]:
                        self._flush()
                    if tag in {"strong", "b"}:
                        self.parts.append("**")
                del self.stack[i:]
                break

    def handle_data(self, data):
        if not self._hidden:
            self.parts.append(data)


def parse_html(html: str) -> list[dict[str, str]]:
    """Read the public issue body (or a fragment of its HTML)."""
    parser = _IssueHTML()
    parser.feed(html)
    parser.close()
    parser._flush()
    return _entries(parser.content if parser.has_content else parser.page)
