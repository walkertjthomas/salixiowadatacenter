"""Tests for photos.py. No network: the photo libraries and the models are stand-ins."""
import json
import shutil
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import photos  # noqa: E402
import update  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
BASE = {"image": "https://example.com/a.jpg", "page": "https://example.com/a", "credit": "Someone", "date": "1936",
        "license": "Public domain", "source": "Test"}


def candidate(id, title="Farm, Woodbury County, Iowa", **changes):
    return photos.photo(**{**BASE, "id": id, "title": title, **changes})


def rating(relevance=9, quality=9, **changes):
    return {"relevance": relevance, "quality": quality, "shows": "A red barn in a field.", "tags": ["farms"],
            "private_person": False, "unsuitable": False, **changes}


class Rules(unittest.TestCase):
    def test_local_places_score_highest(self):
        for text, points in (("Main Street, Salix, Iowa", 30), ("Farm in Woodbury County", 20), ("Loess Hills", 8),
                             ("Salix alba, a willow", 0), ("Farm in Texas", 0)):
            self.assertEqual(photos.place_of(text)[1], points, text)

    def test_only_reusable_licenses_are_open(self):
        for name in ("Public domain", "CC0", "CC BY 2.0", "CC BY-SA 4.0", "by-sa", "pdm"):
            self.assertTrue(photos.OPEN_LICENSE.match(name), name)
        for name in ("CC BY-NC 2.0", "CC BY-ND 4.0", "CC BY-NC-SA 4.0", "All rights reserved", "", "Fair use"):
            self.assertFalse(photos.OPEN_LICENSE.match(name), name)

    def test_bad_ratings_are_refused(self):
        for bad in ({"relevance": 11}, {"quality": True}, {"shows": ""}, {"unsuitable": "no"}, {"tags": []}, {"tags": ["cats"]}, {"tags": "farms"}):
            with self.assertRaises(ValueError):
                photos.parse_rating(json.dumps(rating(**bad)))

    def test_gallery_is_varied_and_capped(self):
        def item(i, **changes):
            return {**candidate(str(i), title=f"Farm {i}, Woodbury County"), "score": 80, "shows": "x", "tags": ["farms"], "hash": f"{i * 0x0F0F0F0F0F0F0F0F % 2**64:016x}",
                    "credit": f"Person {i}", **changes}
        self.assertEqual(len(photos.best_of([item(i, hash="") for i in range(photos.STOCK + 9)])), photos.STOCK)
        self.assertEqual(len(photos.best_of([item(i, hash="", credit="One") for i in range(photos.SAME_CREDIT + 9)])), photos.SAME_CREDIT)
        twins = [item(1, hash="ffff0000ffff0000", score=90), item(2, hash="ffff0000ffff0001")]
        self.assertEqual([p["id"] for p in photos.best_of(twins)], ["1"])
        self.assertEqual(photos.best_of([item(1, score=74)]), [])


class Finding(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)
        shutil.copy(REPO / "photos.html", self.folder)
        self.found, self.pages, self.views, self.gone = [], [], {}, set()

        def ask(rules, prompt, parse, models, images):
            title = prompt.split("\n")[0][7:]
            view = self.views.get((title, models[0]), self.views.get(title, rating()))
            if isinstance(view, Exception):
                raise view
            return models[0], parse(json.dumps(view))

        def load_image(url):
            if url in self.gone:
                raise urllib.error.HTTPError(url, 404, "gone", {}, None)
            return b"image"

        for patch in (mock.patch.object(update, "ROOT", self.folder), mock.patch.object(update, "ask", ask),
                      mock.patch.object(photos, "VISION_MODELS", ["one", "two"]),
                      mock.patch.object(photos, "search_all", lambda: [dict(f) for f in self.found]),
                      mock.patch.object(photos, "public_pages", lambda seen: [dict(p) for p in self.pages if p["id"] not in seen]),
                      mock.patch.object(photos, "load_image", load_image), mock.patch.object(photos, "fingerprint", lambda d: ""),
                      mock.patch("builtins.print")):
            patch.start()
            self.addCleanup(patch.stop)

    def titles(self):
        return [p["title"] for p in photos.load_stock()["photos"]]

    def test_two_models_must_agree(self):
        self.found = [candidate("a", "Good farm, Woodbury County"), candidate("b", "Doubtful farm, Woodbury County"),
                      candidate("c", "Unsafe farm, Woodbury County")]
        self.views[("Doubtful farm, Woodbury County", "two")] = rating(relevance=5)
        self.views[("Unsafe farm, Woodbury County", "two")] = rating(unsuitable=True)
        photos.find()
        self.assertEqual(self.titles(), ["Good farm, Woodbury County"])
        page = (self.folder / "photos.html").read_text("utf-8")
        self.assertEqual(page.count("<img "), 1)
        self.assertIn('alt="A red barn in a field."', page)
        self.assertIn('data-tags="farms" data-year="1936"', page)

    def test_recognizable_people_in_recent_photos_are_left_out(self):
        self.found = [candidate("a", "Old family, Woodbury County"), candidate("b", "New family, Woodbury County", date="2020"),
                      candidate("c", "Undated family, Woodbury County", date="")]
        for title in ("Old", "New", "Undated"):
            self.views[f"{title} family, Woodbury County"] = rating(private_person=True)
        photos.find()
        self.assertEqual(self.titles(), ["Old family, Woodbury County"])

    def test_public_pages_are_linked_never_shown(self):
        self.pages = [candidate("n", "Salix, Iowa water tower", license=None)]
        photos.find()
        page = (self.folder / "photos.html").read_text("utf-8")
        self.assertEqual((self.titles(), page.count("<img ")), ([], 0))
        self.assertIn("More photos on other sites", page)
        self.assertIn("Salix, Iowa water tower", page)

    def test_dead_links_drop_out_and_nothing_is_rated_twice(self):
        self.found = [candidate("a", "First farm, Woodbury County", image="https://example.com/1.jpg"),
                      candidate("b", "Second farm, Woodbury County", image="https://example.com/2.jpg")]
        photos.find()
        self.assertEqual(len(self.titles()), 2)
        self.gone = {"https://example.com/1.jpg"}
        self.views = {title: AssertionError("rated twice") for title in self.titles()}
        photos.find()
        self.assertEqual(self.titles(), ["Second farm, Woodbury County"])

    def test_no_second_opinion_means_not_shown_and_tried_again(self):
        self.found = [candidate("a", "Lonely farm, Woodbury County"), candidate("b", "Fine farm, Woodbury County")]
        self.views[("Lonely farm, Woodbury County", "two")] = update.UpdateError("two is down")
        photos.find()
        self.assertEqual(self.titles(), ["Fine farm, Woodbury County"])
        self.assertNotIn("a", photos.load_stock()["seen"])


class Gallery(unittest.TestCase):
    def test_every_photo_shown_has_a_credit_license_and_description(self):
        stock = json.loads((REPO / "data" / "photos.json").read_text("utf-8"))
        self.assertLessEqual(len(stock["photos"]), photos.STOCK)
        for item in stock["photos"]:
            self.assertTrue(item["credit"] and item["license"] and len(item["shows"]) > 10, item["title"])
            self.assertTrue(item["tags"] and set(item["tags"]) <= set(photos.TAGS), item["title"])
            self.assertTrue(item["image"].startswith("https://") and item["page"].startswith("https://"), item["title"])


if __name__ == "__main__":
    unittest.main()
