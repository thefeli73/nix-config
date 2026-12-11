import html
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
from unittest.mock import patch

import quotes


ROOT = "https://jamesclear.com"
ARCHIVE = ROOT + "/3-2-1"
ROBOTS = ROOT + "/robots.txt"
MAY = ARCHIVE + "/may-02-2024"
JUNE = ARCHIVE + "/june-6-2024"


def archive(*hrefs):
    return "".join(f'<a href="{href}">Issue</a>' for href in hrefs)


def issue(text="A synthetic quote from the web."):
    return f"""<article>
<h2>3 Ideas From Me</h2><p>Skip this idea.</p>
<h2>2 Quotes From Others</h2>
<p>I.</p><p>Sample Person on a subject:</p><p>“{html.escape(text)}”</p>
<h2>1 Question For You</h2><p>Skip this question.</p>
</article>"""


class QuoteWorkflowTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        self.vault = self.home / "Obsidian/Felix brain vault/Files/3-2-1-newsletter"
        self.cache = self.home / "custom-cache/daily-quote"
        environment = patch.dict(os.environ, HOME=str(self.home), XDG_CACHE_HOME=str(self.cache.parent))
        environment.start()
        self.addCleanup(environment.stop)

    def note(self, name, text):
        self.vault.mkdir(parents=True, exist_ok=True)
        (self.vault / f"{name}.md").write_text(
            f"## 2 Quotes From Others\nI.\n\nSample Person on a subject:\n\n“{text}”\n\n"
            "## 1 Question For You\nSkip this question.\n",
            encoding="utf-8",
        )

    def command(self, command):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = quotes.main([command])
        return status, stdout.getvalue(), stderr.getvalue()

    def show(self, day=6):
        with patch.object(quotes, "date", wraps=date) as clock:
            clock.today.return_value = date(2024, 6, day)
            status, output, errors = self.command("show")
        self.assertEqual((status, errors), (0, ""))
        return output

    def refresh(self, responses, command="refresh"):
        requested = []

        def download(url):
            requested.append(url)
            response = responses[url]
            if isinstance(response, Exception):
                raise response
            return response

        with patch.object(quotes, "download", side_effect=download), patch.object(quotes, "sleep"):
            status, _, _ = self.command(command)
        return status, requested

    def test_scheduled_refresh_retries_until_thursday_issue_arrives_then_stays_offline(self):
        responses = {ROBOTS: "", ARCHIVE: TimeoutError("offline")}
        with patch.object(quotes, "date", wraps=date) as clock:
            clock.today.return_value = date(2024, 6, 6)  # Thursday
            self.assertNotEqual(self.refresh(responses, "scheduled")[0], 0)
            clock.today.return_value = date(2024, 6, 7)
            responses.update({ARCHIVE: archive(MAY), MAY: issue("Last month.")})
            self.assertEqual(self.refresh(responses, "scheduled")[0], 0)
            clock.today.return_value = date(2024, 6, 8)
            responses.update({ARCHIVE: archive(MAY, JUNE), JUNE: issue()})
            self.assertIn(JUNE, self.refresh(responses, "scheduled")[1])
            clock.today.return_value = date(2024, 6, 9)
            self.assertEqual(self.refresh(responses, "scheduled"), (0, []))
            clock.today.return_value = date(2024, 6, 13)
            self.assertIn(ARCHIVE, self.refresh(responses, "scheduled")[1])

    def test_too_long_entries_do_not_prevent_recovery_from_the_archive(self):
        long_text = "A lengthier thought. " * 11 + "End."
        self.note("2024-06-06-synthetic", long_text)
        self.assertEqual(self.command("seed")[0], 0)
        self.assertEqual(self.show(), "")
        responses = {ROBOTS: "", ARCHIVE: archive(JUNE), JUNE: issue(long_text)}
        self.refresh(responses)
        responses[JUNE] = issue("This one fits.")
        self.assertEqual(self.refresh(responses)[0], 0)
        self.assertEqual(self.show(), "This one fits.\n— Sample Person\n")

    def test_seed_is_offline_and_show_escapes_and_wraps(self):
        text = "A small test & another one share enough words to wrap onto another line."
        self.note("2024-05-02-synthetic", text)
        with patch.object(quotes, "download", side_effect=AssertionError("network used")):
            self.assertEqual(self.command("seed"), (0, "", ""))
            self.assertTrue(self.cache.is_dir())
            self.vault.rename(self.home / "unavailable-vault")
            lines = self.show().splitlines()
        self.assertEqual(lines[-1], "— Sample Person")
        self.assertEqual(html.unescape(" ".join(lines[:-1])), text)
        self.assertIn("&amp;", "".join(lines))
        self.assertGreater(len(lines), 2)
        self.assertTrue(all(len(html.unescape(line)) <= 52 for line in lines[:-1]))

    def test_show_can_read_seeded_quotes_while_refresh_is_in_progress(self):
        self.note("2024-05-02-synthetic", "Only in the vault.")

        def download_during_refresh(url):
            self.assertEqual(url, ROBOTS)
            self.assertEqual(self.show(), "Only in the vault.\n— Sample Person\n")
            return "User-agent: *\nDisallow: /3-2-1\n"

        with patch.object(quotes, "download", side_effect=download_during_refresh):
            self.assertEqual(self.command("refresh"), (0, "", ""))

    def test_refresh_only_downloads_missing_valid_issues(self):
        self.note("2024-05-02-synthetic", "Only in the vault.")
        responses = {
            ROBOTS: "User-agent: *\nDisallow:\n",
            ARCHIVE: archive(
                MAY,
                "/3-2-1/june-6-2024?utm_source=test#section",
                JUNE,
                ARCHIVE + "/february-30-2024",
                ARCHIVE + "/subscribe",
                ARCHIVE + "/july-4-2024/page/2",
                "https://foreign.example/3-2-1/july-4-2024",
                "https://jamesclear.com@foreign.example/3-2-1/july-4-2024",
                "http://jamesclear.com/3-2-1/july-4-2024",
            ),
            JUNE: issue(),
        }
        status, requests = self.refresh(responses)
        self.assertEqual(status, 0)
        self.assertEqual([url for url in requests if url not in {ARCHIVE, ROBOTS}], [JUNE])
        status, requests = self.refresh(responses)
        self.assertEqual(status, 0)
        self.assertEqual(set(requests), {ARCHIVE, ROBOTS})

    def test_refresh_catches_up_in_bounded_batches_without_refetching_issues(self):
        issues = [f"{ARCHIVE}/january-{day}-2024" for day in range(31, 0, -1)]
        responses = {ROBOTS: "", ARCHIVE: archive(*reversed(issues))}
        responses.update({url: issue() for url in issues})
        fetched = []
        while len(fetched) < len(issues):
            status, requests = self.refresh(responses)
            batch = [url for url in requests if url not in {ARCHIVE, ROBOTS}]
            self.assertEqual(status, 0)
            self.assertTrue(0 < len(batch) < len(issues))
            self.assertFalse(set(batch).intersection(fetched))
            fetched.extend(batch)
        self.assertEqual(fetched, issues)

    def test_refresh_does_not_change_todays_quote_and_avoids_it_tomorrow(self):
        self.note("2024-05-02-synthetic", "Only in the vault.")
        self.assertEqual(self.command("seed")[0], 0)
        self.assertEqual(self.show(), "Only in the vault.\n— Sample Person\n")
        status, _ = self.refresh({ROBOTS: "", ARCHIVE: archive(JUNE), JUNE: issue()})
        self.assertEqual(status, 0)
        self.assertEqual(self.show(), "Only in the vault.\n— Sample Person\n")
        self.assertEqual(self.show(day=7), "A synthetic quote from the web.\n— Sample Person\n")

    def test_network_failure_preserves_seed_and_leaves_issue_pending(self):
        self.note("2024-05-02-synthetic", "Only in the vault.")
        responses = {ROBOTS: "", ARCHIVE: archive(JUNE), JUNE: TimeoutError("offline")}
        self.assertNotEqual(self.refresh(responses)[0], 0)
        self.assertEqual(self.show(), "Only in the vault.\n— Sample Person\n")
        responses[JUNE] = issue()
        self.assertEqual(self.refresh(responses)[0], 0)
        self.assertEqual(self.show(day=7), "A synthetic quote from the web.\n— Sample Person\n")

    def test_unparseable_issue_is_not_marked_downloaded(self):
        responses = {ROBOTS: "", ARCHIVE: archive(JUNE), JUNE: "<p>Generic error page</p>"}
        self.refresh(responses)
        self.assertEqual(self.show(), "")
        responses[JUNE] = issue()
        self.assertEqual(self.refresh(responses)[0], 0)
        self.assertEqual(self.show(), "A synthetic quote from the web.\n— Sample Person\n")

    def test_refresh_stops_at_robots_exclusion(self):
        self.note("2024-05-02-synthetic", "Only in the vault.")
        _, requests = self.refresh({ROBOTS: "User-agent: *\nDisallow: /3-2-1\n"})
        self.assertEqual(requests, [ROBOTS])
        self.assertEqual(self.show(), "Only in the vault.\n— Sample Person\n")

    def test_show_is_silent_without_a_usable_cache(self):
        self.assertEqual(self.show(), "")
        self.assertFalse(self.cache.exists())
        self.note("2024-05-02-synthetic", "Only in the vault.")
        self.assertEqual(self.command("seed")[0], 0)
        cache_file = next(self.cache.glob("*.json"))
        for invalid in ("not json", "[]", "{}"):
            with self.subTest(invalid=invalid):
                cache_file.write_text(invalid, encoding="utf-8")
                self.assertEqual(self.show(), "")

    def test_failed_cache_replacement_keeps_previous_quote(self):
        self.note("2024-05-02-synthetic", "Only in the vault.")
        self.assertEqual(self.command("seed")[0], 0)
        self.note("2024-06-06-synthetic", "A second synthetic quote.")
        with patch.object(quotes.os, "replace", side_effect=OSError("disk error")):
            self.assertNotEqual(self.command("seed")[0], 0)
        self.assertEqual(self.show(), "Only in the vault.\n— Sample Person\n")
        self.assertEqual(self.show(day=7), "Only in the vault.\n— Sample Person\n")

    def test_show_displays_same_choice_when_selection_write_fails(self):
        self.note("2024-05-02-synthetic", "A first synthetic quote.")
        self.note("2024-06-06-synthetic", "A second synthetic quote.")
        self.assertEqual(self.command("seed")[0], 0)
        with patch.object(quotes.os, "replace", side_effect=OSError("disk error")):
            fallback = self.show()
            self.assertIn(fallback, (
                "A first synthetic quote.\n— Sample Person\n",
                "A second synthetic quote.\n— Sample Person\n",
            ))
            self.assertEqual(self.show(), fallback)
        self.assertEqual(self.show(), fallback)

    def test_show_avoids_yesterdays_quote_when_selection_lock_is_busy(self):
        self.note("2024-05-02-synthetic", "A first synthetic quote.")
        self.assertEqual(self.command("seed")[0], 0)
        self.assertEqual(self.show(), "A first synthetic quote.\n— Sample Person\n")
        self.note("2024-06-06-synthetic", "A second synthetic quote.")
        self.assertEqual(self.command("seed")[0], 0)
        with patch.object(quotes.fcntl, "flock", side_effect=BlockingIOError("busy")):
            self.assertEqual(self.show(day=7), "A second synthetic quote.\n— Sample Person\n")


if __name__ == "__main__":
    unittest.main()
