"""Tests for update.py. No network: a local server stands in for Ollama.

    python -m unittest discover -s tools
"""
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import update  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
ARTICLE = {"date": "2026-12-10", "source": "Test News", "title": "Judge rules on Salix moratorium",
           "url": "https://example.com/judge", "blurb": "A judge ruled Tuesday."}
TEXT = ("Judge rules on Salix moratorium. Published December 10, 2026 by Test News. A Woodbury County judge ruled Tuesday that Salix has no data center "
        "moratorium in place. The petition was dismissed on a “technical” point.")
MINUTES = ("REGULAR MEETING – December 9, 2026 Mayor Nelson opened the regular meeting of the Salix City Council. "
           "Monk motioned to table the annexation. Skidmore (aye), Clayton (naye). The motion failed.")


def entry(**changes):
    item = {"article": 1, "date": "2026-12-08", "headline": "Judge finds no moratorium",
            "summary": "A county judge ruled that Salix has no data center moratorium.",
            "evidence": ["judge ruled Tuesday that Salix has no data center moratorium in place."]}
    return {**item, **changes}


def meeting(**changes):
    item = {"date": "2026-12-09", "kind": "Regular meeting", "headline": "Annexation vote",
            "points": [{"text": "A motion to table the annexation failed.",
                        "evidence": ["Monk motioned to table the annexation."]}]}
    return {**item, **changes}


class Feeds(unittest.TestCase):
    def test_what_counts_as_relevant(self):
        yes = [("Salix council votes on data center", ""), ("Fire station news in Salix", "Google was discussed"),
               ("Supervisors approve budget", "The Woodbury County board met"),
               ("Data center zoning debate", "Sioux City leaders")]
        no = [("Fire damages rural Salix home", "No one was hurt"), ("Supervisors approve budget", "Plymouth County"),
              ("Data center opens in Texas", "Dallas"), ("The Journal's Overheard in the News", "Salix data center")]
        for title, blurb in yes:
            self.assertTrue(update.relevant(title, blurb, "https://example.com/a"), title)
        for title, blurb in no:
            self.assertFalse(update.relevant(title, blurb, "https://example.com/a"), title)
        self.assertFalse(update.relevant("Salix data center", "", "https://example.com/opinion/letters/a"))

    def test_reads_rss_and_news_sitemaps(self):
        rss = (b"<rss><channel><item><title>Salix &amp;amp; Google &lt;b&gt;talk&lt;/b&gt;</title>"
               b"<link>http://example.com/a?utm_source=rss&amp;id=2</link>"
               b"<pubDate>Wed, 09 Dec 2026 03:00:00 +0000</pubDate></item></channel></rss>")
        self.assertEqual(update.parse_feed(rss, "X"), [
            {"date": "2026-12-08", "source": "X", "title": "Salix & Google talk", "url": "https://example.com/a?id=2",
             "blurb": ""}])
        sitemap = (b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
                   b'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9"><url><loc>https://example.com/b</loc>'
                   b"<news:news><news:publication_date>2026-12-29T17:01:05.75Z</news:publication_date>"
                   b"<news:title>Salix data center</news:title></news:news></url></urlset>")
        self.assertEqual(update.parse_feed(sitemap, "X")[0]["date"], "2026-12-29")
        with self.assertRaises(update.UpdateError):
            update.parse_feed(b"<!DOCTYPE html><html></html>", "X")

    def test_repeats(self):
        a = {**ARTICLE, "title": "State board dismisses two complaints against Salix"}
        b = {**ARTICLE, "url": "https://example.com/2", "title": "State board dismisses 2 complaints against City of Salix"}
        self.assertTrue(update.is_repeat(a, b))
        self.assertFalse(update.is_repeat(a, {**b, "source": "Other"}))
        self.assertTrue(update.is_repeat(a, {**a, "url": "https://example.com/3", "source": "Other"}))
        self.assertFalse(update.is_repeat(a, {**b, "date": "2026-11-01"}))

    def test_unsafe_links_are_ignored(self):
        self.assertIsNone(update.clean_url("javascript:alert(1)"))


class Checks(unittest.TestCase):
    def parse(self, *entries, status=None):
        return update.parse_reply("```json\n" + json.dumps({"entries": list(entries), "status": status}) + "\n```",
                                  [ARTICLE], [TEXT])

    def test_supported_entry_is_kept(self):
        entries, _, dropped = self.parse(entry())
        self.assertEqual((entries[0]["date"], entries[0]["missing"], dropped), (date(2026, 12, 8), [], []))

    def test_invented_evidence_is_dropped(self):
        entries, _, dropped = self.parse(entry(evidence=["The mayor resigned over the ruling."]))
        self.assertEqual((entries, dropped), ([], ["Judge finds no moratorium (No matching passage in the source.)"]))

    def test_invisible_look_alike_characters_are_cleaned(self):
        odd = entry(summary="A judge ruled that Salix has no one\u2011year data\u202fcenter moratorium.")
        self.assertEqual(self.parse(odd)[0][0]["summary"], "A judge ruled that Salix has no one-year data center moratorium.")

    def test_curly_quotes_still_match(self):
        self.assertTrue(self.parse(entry(evidence=['dismissed on a "technical" point']))[0])

    def test_numbers_not_in_the_article_are_flagged(self):
        entries, _, _ = self.parse(entry(summary="A judge ruled 14 to 2 that there is no moratorium."))
        self.assertEqual(entries[0]["missing"], ["14", "2"])

    def test_impossible_date_falls_back_to_the_article(self):
        self.assertEqual(self.parse(entry(date="2031-01-01"))[0][0]["date"], date(2026, 12, 10))

    def test_bad_shapes_are_refused(self):
        for bad in (entry(article=2), entry(article=True), entry(summary="x"), entry(date="soon"), entry(headline=None)):
            with self.assertRaises(ValueError):
                self.parse(bad)

    def test_meeting_must_be_in_the_document(self):
        self.assertEqual(len(update.parse_meetings(json.dumps({"meetings": [meeting()]}), MINUTES)[0]), 1)
        with self.assertRaises(ValueError):
            update.parse_meetings(json.dumps({"meetings": [meeting(date="2026-12-02")]}), MINUTES)


class Pages(unittest.TestCase):
    def setUp(self):
        self.page = (REPO / "news.html").read_text("utf-8")

    def dates(self, page):
        return [update.item_date(m[1]) for m in update.ITEM.finditer(page)]

    def test_timeline_stays_in_order(self):
        for day in (date(2027, 1, 5), date(2026, 9, 1), date(2020, 1, 1)):
            item = {"date": day, "headline": "A <b> headline", "summary": "Text & more", "article": ARTICLE}
            if day.year == 2020:
                with self.assertRaises(update.UpdateError):
                    update.insert_entry(self.page, item, "m")
                continue
            page = update.insert_entry(self.page, item, "m")
            self.assertEqual(self.dates(page), sorted(self.dates(page), reverse=True))
            self.assertEqual(len(self.dates(page)), len(self.dates(self.page)) + 1)
            self.assertIn("A &lt;b&gt; headline", page)

    def test_new_meeting_goes_first_and_opens(self):
        new = {"date": date(2027, 1, 13), "kind": "Regular meeting", "headline": "New", "points": [{"text": "A point."}]}
        page = update.insert_meeting(self.page, new, "https://example.com/jan.pdf")
        found = list(update.MEETING.finditer(page))
        self.assertEqual(found[0][1], "January 13, 2027")
        self.assertEqual([" open>" in m[0].split("\n")[0] for m in found], [True] + [False] * (len(found) - 1))

    def test_minutes_are_added_to_a_listed_meeting(self):
        listed = next(update.MEETING.finditer(self.page))
        same = {"date": update.item_date(listed[1]), "kind": "Regular meeting", "headline": "x",
                "points": [{"text": "Official point."}]}
        page = update.insert_meeting(self.page, same, "https://example.com/dec.pdf")
        block = next(update.MEETING.finditer(page))[0]
        self.assertEqual(len(list(update.MEETING.finditer(page))), len(list(update.MEETING.finditer(self.page))))
        self.assertIn("From the official minutes", block)
        self.assertIn("Official point.", block)
        self.assertNotIn("has not posted official minutes", block)

    def test_pull_request_text_cannot_ping_people(self):
        self.assertNotIn("@someone", update.for_github("thanks @someone <img>"))


class Drafting(unittest.TestCase):
    """The whole draft step against a stand-in Ollama server and a copy of the site."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)
        for name in ("news.html", "index.html", "promises.html"):
            shutil.copy(REPO / name, self.folder)
        (self.folder / "data").mkdir()
        shutil.copy(REPO / "data" / "promises.json", self.folder / "data")
        self.store = self.folder / "data" / "headlines.json"
        self.store.write_text(json.dumps({"updated": "2026-12-10", "minutes": [], "articles": [dict(ARTICLE)]}), "utf-8")
        # Queued (status, reply) pairs for each kind of request. With nothing queued, the stand-in
        # drafts nothing new and passes every claim it is asked to check.
        self.replies = {"timeline": [], "meetings": [], "promises": [], "check": []}
        self.calls, self.article = [], TEXT + " More background on the case follows here." * 10
        kinds = {update.RULES: "timeline", update.MEETING_RULES: "meetings",
                 update.PROMISE_RULES: "promises", update.CHECK_RULES: "check"}
        test = self

        def answer(body):
            kind = kinds[body["messages"][0]["content"]]
            if test.replies[kind]:
                return test.replies[kind].pop(0)
            count = len(re.findall(r"<claim ", body["messages"][1]["content"]))
            return 200, {"timeline": {"entries": [], "status": None}, "meetings": {"meetings": []},
                         "promises": {"new": [], "updates": []},
                         "check": {"checks": [{"claim": i + 1, "passes": True} for i in range(count)]}}[kind]

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                test.calls.append((self.path, body, self.headers["Authorization"]))
                if self.path == "/web_fetch":
                    status, reply = 200, {"content": test.article}
                else:
                    status, content = answer(body)
                    reply = {"message": {"content": content if isinstance(content, str) else json.dumps(content)}}
                self.send_response(status)
                self.end_headers()
                self.wfile.write(json.dumps(reply).encode())

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        for patch in (
            mock.patch.object(update, "ROOT", self.folder),
            mock.patch.object(update, "OLLAMA_URL", f"http://127.0.0.1:{server.server_port}"),
            mock.patch.object(update, "OLLAMA_MODELS", ["first", "second"]),
            mock.patch.object(update, "posted_minutes", lambda: self.posted),
            mock.patch.object(update, "fetch", lambda url: b""),
            mock.patch.object(update, "pdf_text", lambda data: self.minutes),
            mock.patch.dict(os.environ, {"OLLAMA_API_KEY": "test-key", "RETRY_SECONDS": "0"}),
            mock.patch("builtins.print"),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        self.posted, self.minutes = [], MINUTES
        self.body = self.folder / "draft.md"

    def page(self, name="news.html"):
        return (self.folder / name).read_text("utf-8")

    def saved(self):
        return json.loads(self.store.read_text("utf-8"))

    def test_draft_updates_pages_and_describes_them(self):
        status = {"article": 1, "text": "A judge ruled that Salix has no moratorium in place.",
                  "evidence": ["The petition was dismissed"]}
        self.replies["timeline"] = [(200, {"entries": [entry()], "status": status})]
        update.draft(self.body)
        self.assertIn("Judge finds no moratorium (Test News)", self.page())
        self.assertIn(status["text"], self.page("index.html"))
        body = self.body.read_text("utf-8")
        self.assertIn("Written by first. Checked by second.", body)
        self.assertTrue(self.saved()["articles"][0]["reviewed"])
        self.assertEqual(self.calls[0][2], "Bearer test-key")
        self.calls.clear()
        update.draft(self.body)  # already reviewed, so Ollama is not asked again
        self.assertEqual(self.calls, [])

    def test_dry_run_changes_nothing(self):
        before = self.page(), self.store.read_text("utf-8")
        self.replies["timeline"] = [(200, {"entries": [entry()], "status": None})]
        update.draft(self.body, dry_run=True)
        self.assertEqual((self.page(), self.store.read_text("utf-8")), before)
        self.assertTrue(self.body.exists())

    def test_bad_reply_is_retried_then_next_model_is_used(self):
        good = {"entries": [], "status": None}
        self.replies["timeline"] = [(200, "Sorry, no JSON"), (200, "Still none"), (404, ""), (200, good)]
        with mock.patch.object(update, "OLLAMA_MODELS", ["first", "retired", "third"]):
            update.draft(self.body)
        self.assertEqual([c[1]["model"] for c in self.calls if c[0] == "/chat"][:4], ["first", "first", "retired", "third"])
        self.assertFalse(self.body.exists())

    def test_rejected_key_is_explained_and_nothing_is_lost(self):
        self.replies["timeline"] = [(401, "")]
        with self.assertRaisesRegex(update.UpdateError, "rejected the API key"):
            update.draft(self.body)
        self.assertNotIn("reviewed", self.saved()["articles"][0])

    def test_new_minutes_are_drafted_but_an_agenda_waits(self):
        self.store.write_text(json.dumps({"updated": "2026-12-10", "minutes": [], "articles": []}), "utf-8")
        self.posted, self.minutes = ["https://example.com/dec.pdf"], "AGENDA only"
        update.draft(self.body)
        self.assertEqual(self.saved()["minutes"], [])
        self.minutes = MINUTES
        self.replies["meetings"] = [(200, {"meetings": [meeting()]})]
        update.draft(self.body)
        self.assertEqual(self.saved()["minutes"], self.posted)
        self.assertIn("A motion to table the annexation failed.", self.page())

    def checks(self):
        return [c[1]["messages"][1]["content"] for c in self.calls if c[0] == "/chat" and "<claim " in c[1]["messages"][1]["content"]]

    def test_checker_sees_the_date_and_what_is_already_published(self):
        self.replies["timeline"] = [(200, {"entries": [entry()], "status": None})]
        self.replies["promises"] = [(200, {"updates": [], "new": [{
            "article": 1, "who": "Google", "text": "Pay all of the city's review costs.", "evidence": ["The petition was dismissed"]}]})]
        update.draft(self.body)
        timeline, promise = self.checks()
        self.assertIn("Published December 10, 2026 by Test News", timeline)
        self.assertIn("City Council Approves Google MOU", timeline.split("</already-published>")[0])
        self.assertIn("Pay for independent advisors", promise.split("</already-published>")[0])

    def test_articles_that_cannot_be_read_are_never_used(self):
        self.article = "Subscribe to read this story about Salix."
        for run in range(1, update.READ_TRIES + 1):
            update.draft(self.body)
            self.assertFalse([c for c in self.calls if c[0] == "/chat"])
            self.assertEqual(self.saved()["articles"][0]["tries"], run)
        self.assertTrue(self.saved()["articles"][0]["reviewed"])

    def test_second_model_can_reject_a_draft(self):
        self.replies["timeline"] = [(200, {"entries": [entry(), entry(headline="Another ruling today")], "status": None})]
        self.replies["check"] = [(200, {"checks": [{"claim": 1, "passes": False, "problem": "The date is wrong"},
                                                   {"claim": 2, "passes": True}]})]
        update.draft(self.body)
        self.assertNotIn("Judge finds no moratorium", self.page())
        self.assertIn("Another ruling today", self.page())
        self.assertIn("The date is wrong", self.body.read_text("utf-8"))
        checker = next(c[1]["model"] for c in self.calls if c[0] == "/chat" and "<claim " in c[1]["messages"][1]["content"])
        self.assertEqual(checker, "second")  # never the model that wrote the draft

    def test_nothing_is_published_when_the_second_check_cannot_run(self):
        before = self.page(), self.store.read_text("utf-8")
        self.replies["timeline"] = [(200, {"entries": [entry()], "status": None})]
        self.replies["check"] = [(200, "no"), (200, {"checks": []})]
        with self.assertRaisesRegex(update.UpdateError, "nothing new was published"):
            update.draft(self.body)
        self.assertEqual((self.page(), self.store.read_text("utf-8")), before)  # so it is tried again next time

    def test_numbers_missing_from_the_source_are_not_published(self):
        wrong = entry(headline="Judge rules in case", summary="A judge ruled 14 to 2 that there is no moratorium.")
        self.replies["timeline"] = [(200, {"entries": [wrong, entry()], "status": None})]
        update.draft(self.body)
        self.assertNotIn("14 to 2", self.page())
        self.assertIn("Judge finds no moratorium", self.page())
        self.assertIn("Not in the source: 14, 2", self.body.read_text("utf-8"))

    def test_promises_are_added_and_updated(self):
        quote = ["The petition was dismissed"]
        self.replies["promises"] = [(200, {
            "new": [{"article": 1, "who": "Google", "text": "Publish monthly water reports for the site.", "evidence": quote}],
            "updates": [{"promise": 4, "article": 1, "status": "Kept", "text": "Google signed a binding agreement.",
                         "evidence": quote}]})]
        before = json.loads((self.folder / "data" / "promises.json").read_text("utf-8"))
        update.draft(self.body)
        after = json.loads((self.folder / "data" / "promises.json").read_text("utf-8"))
        self.assertEqual((len(after), after[3]["status"], after[-1]["status"]), (len(before) + 1, "Kept", "Waiting"))
        self.assertIn("Google signed a binding agreement.", self.page("promises.html"))
        self.assertIn(before[3]["text"], self.body.read_text("utf-8"))

    def test_bad_promise_replies_are_refused(self):
        tracked = update.load_promises()
        good = {"promise": 1, "article": 1, "status": "Kept", "text": "Something that happened.", "evidence": []}
        for change in ({"promise": 99}, {"promise": True}, {"status": "Broken"}, {"article": 9}):
            with self.assertRaises(ValueError):
                update.parse_promises(json.dumps({"new": [], "updates": [{**good, **change}]}), [ARTICLE], [TEXT], tracked)

    def test_removed_promises_are_published_after_two_days(self):
        wording = {p["phrase"] + " is part of our plan" for p in update.load_promises() if p.get("phrase")}
        wording |= {f"Our community sentence number {i} is here" for i in range(12)}

        def look(day):
            with mock.patch.object(update, "site_sentences", lambda: set(wording)), \
                    mock.patch.object(update, "today", lambda: date(2027, 1, day)):
                self.body.unlink(missing_ok=True)
                update.watch(self.body)
                return self.body.read_text("utf-8") if self.body.exists() else ""

        self.assertEqual(look(1), "")  # the first look only records the wording
        wording = {w for w in wording if "Dakota" not in w} | {"We may use the alluvial aquifer for cooling"}
        self.assertIn("We may use the alluvial aquifer", look(2))
        self.assertNotIn("no longer appears", self.page("promises.html"))
        self.assertIn("Dakota Aquifer", look(3))
        self.assertEqual(self.page("promises.html").count("no longer appears"), 1)
        self.assertEqual(look(4), "")
        self.assertEqual(self.page("promises.html").count("no longer appears"), 1)


class Site(unittest.TestCase):
    def test_promise_page_matches_its_data(self):
        page = (REPO / "promises.html").read_text("utf-8")
        promises = json.loads((REPO / "data" / "promises.json").read_text("utf-8"))
        self.assertEqual(page.count('class="card promise"'), len(promises))
        self.assertLessEqual({p["status"] for p in promises}, set(update.STATUSES))


if __name__ == "__main__":
    unittest.main()
