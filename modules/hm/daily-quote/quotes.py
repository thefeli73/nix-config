"""Maintain a local newsletter quote cache and display one quote per day."""

import argparse
import fcntl
import json
import os
import re
import stat
import sys
from datetime import date, timedelta
from html import escape
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from random import Random
from tempfile import NamedTemporaryFile
from textwrap import wrap
from time import sleep
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser


HOST = "jamesclear.com"
ARCHIVE = f"https://{HOST}/3-2-1"
ROBOTS = f"https://{HOST}/robots.txt"
USER_AGENT = "daily-quote/1.0 (personal 3-2-1 reader)"
ISSUES_PER_RUN = 8
MAX_BYTES = 2 * 1024 * 1024
MONTHS = "january february march april may june july august september october november december".split()
ISSUE_PATH = re.compile(r"/3-2-1/([a-z]+)-([0-9]{1,2})-([0-9]{4})/?")
PANGO_INVALID = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def cache_dir():
    xdg = Path(os.environ.get("XDG_CACHE_HOME", ""))
    return (xdg if xdg.is_absolute() else Path.home() / ".cache") / "daily-quote"


def read_json(path):
    try:
        with open(path, "rb", opener=lambda name, flags: os.open(name, flags | os.O_NONBLOCK)) as file:
            if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
                return {}
            content = file.read(MAX_BYTES + 1)
        if len(content) <= MAX_BYTES:
            value = json.loads(content)
            if isinstance(value, dict):
                return value
    except (OSError, ValueError, RecursionError):
        pass
    return {}


def write_json(path, value):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            json.dump(value, file, ensure_ascii=False)
            file.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def quote(entry):
    if not isinstance(entry, dict):
        return None
    fields = (entry.get("text"), entry.get("author"))
    if not all(isinstance(field, str) for field in fields):
        return None
    text, author = (" ".join(PANGO_INVALID.sub("", field).split()) for field in fields)
    if text and author:
        return {"text": text, "author": author}
    return None


def quote_pool(entries):
    pool = {}
    for entry in entries if isinstance(entries, list) else ():
        if displayable(item := quote(entry)):
            pool.setdefault(item["text"].casefold(), item)
    return pool


def saved_dates(value):
    return {day for day in value if isinstance(day, str)} if isinstance(value, list) else set()


def seed(pool, covered, parse_markdown):
    vault = Path.home() / "Obsidian/Felix brain vault/Files/3-2-1-newsletter"
    for note in sorted(vault.rglob("*.md")):
        try:
            entries = quote_pool(parse_markdown(note.read_text(encoding="utf-8")))
        except (OSError, UnicodeError):
            continue
        if not entries:
            continue
        for key, entry in entries.items():
            pool.setdefault(key, entry)
        if match := re.match(r"([0-9]{4}-[0-9]{2}-[0-9]{2})(?:-|$)", note.stem):
            covered.add(match[1])


class ArchiveLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.issues = {}

    def handle_starttag(self, tag, attrs):
        if tag != "a" or not (href := dict(attrs).get("href")):
            return
        try:
            url = urlsplit(urljoin(ARCHIVE + "/", href))
            if url.scheme != "https" or url.netloc != HOST or not (match := ISSUE_PATH.fullmatch(url.path)):
                return
            month, day, year = match.groups()
            published = date(int(year), MONTHS.index(month) + 1, int(day))
        except ValueError:
            return
        self.issues.setdefault(published.isoformat(), f"https://{HOST}{url.path.rstrip('/')}")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Follow only the vetted archive links, never a redirect destination.
        return None


def download(url):
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with build_opener(NoRedirect()).open(request, timeout=8) as response:
        content = response.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise ValueError(f"response too large: {url}")
    return content.decode("utf-8")


def fetch_issues(covered, retry_later):
    robots = RobotFileParser(ROBOTS)
    try:
        robots.parse(download(ROBOTS).splitlines())
    except HTTPError as exc:
        if exc.code != 404:
            raise
        robots.parse([])
    if not robots.can_fetch(USER_AGENT, ARCHIVE):
        return
    delay = max(1, robots.crawl_delay(USER_AGENT) or 0)
    if rate := robots.request_rate(USER_AGENT):
        delay = max(delay, rate.seconds / max(1, rate.requests))

    sleep(delay)
    links = ArchiveLinks()
    links.feed(download(ARCHIVE))
    # Try unvisited issues first so a broken older issue cannot stop catch-up.
    pending = sorted(links.issues.keys() - covered, reverse=True)
    pending.sort(key=lambda day: day in retry_later)
    allowed = [day for day in pending if robots.can_fetch(USER_AGENT, links.issues[day])]
    for day in allowed[:ISSUES_PER_RUN]:
        url = links.issues[day]
        sleep(delay)
        try:
            yield day, download(url)
        except HTTPError as exc:
            if exc.code not in (404, 410):
                raise
            yield day, ""


def update(cache, command):
    from entries import parse_html, parse_markdown

    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (cache / "update.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        path = cache / "quotes.json"
        previous = read_json(path)
        pool = quote_pool(previous.get("entries"))
        # Older caches counted even issues with no quote short enough to show.
        covered = saved_dates(previous.get("displayable_dates"))
        today = date.today()
        thursday = (today - timedelta(days=(today.weekday() - 3) % 7)).isoformat()
        if command == "scheduled" and thursday in covered:
            return
        retry_later = saved_dates(previous.get("retry_later"))

        def save():
            nonlocal previous
            value = {
                "entries": list(pool.values()),
                "displayable_dates": sorted(covered),
                "retry_later": sorted(retry_later - covered),
            }
            if value != previous and (pool or retry_later):
                write_json(path, value)
                previous = value

        seed(pool, covered, parse_markdown)
        save()
        if command != "seed":
            try:
                for day, body in fetch_issues(covered, retry_later - {thursday}):
                    if items := quote_pool(parse_html(body)):
                        for key, entry in items.items():
                            pool.setdefault(key, entry)
                        covered.add(day)
                    else:
                        retry_later.add(day)
            finally:
                save()


def displayable(entry):
    return bool(entry and len(entry["text"]) <= 208 and len(wrap(entry["text"], 52)) <= 4)


def select_quote(candidates, state, today):
    previous = quote(state.get("quote"))
    if state.get("date") == today.isoformat() and displayable(previous):
        return previous
    keys = sorted(candidates)
    if len(keys) > 1 and previous and state.get("date") == (today - timedelta(days=1)).isoformat():
        yesterday_key = previous["text"].casefold()
        if yesterday_key in candidates:
            keys.remove(yesterday_key)
    return candidates[Random(today.isoformat()).choice(keys)]


def show(cache):
    candidates = quote_pool(read_json(cache / "quotes.json").get("entries"))
    if not candidates:
        return
    today = date.today()
    day = today.isoformat()
    path = cache / "selection.json"
    state = read_json(path)
    selected = quote(state.get("quote"))
    if state.get("date") != day or not displayable(selected):
        try:
            with (cache / "selection.lock").open("a") as lock:
                # Display must never wait for an updater or another invocation.
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                state = read_json(path)
                selected = select_quote(candidates, state, today)
                selection = {"date": day, "quote": selected}
                if selection != state:
                    write_json(path, selection)
        except OSError:
            # Persistence is optional; use another invocation's choice if it won.
            selected = select_quote(candidates, read_json(path), today)
    print("\n".join(escape(line) for line in wrap(selected["text"], 52)))
    print(f"— {escape(selected['author'])}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("seed", "refresh", "scheduled", "show"))
    command = parser.parse_args(argv).command
    try:
        cache = cache_dir()
        if command == "show":
            show(cache)
        else:
            update(cache, command)
    except (OSError, HTTPException, ValueError, RuntimeError) as exc:
        if command != "show":
            print(f"Daily quote: {exc}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
