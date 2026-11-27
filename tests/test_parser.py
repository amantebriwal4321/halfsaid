"""python -m unittest discover tests"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from halfsaid.parser import parse  # noqa: E402


def f(text):
    return parse(text.split()).filters


class ParserTests(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(f("under forty five hundred")["max_price"], 4500)
        self.assertEqual(f("below one thousand five hundred")["max_price"], 1500)
        self.assertEqual(f("max 0.8k")["max_price"], 800)
        self.assertEqual(f("budget ₹1,700 for a wedding")["max_price"], 1700)
        self.assertEqual(f("saadhe teen hazaar tak")["max_price"], 3500)
        self.assertEqual(f("dhai hazaar tak")["max_price"], 2500)
        self.assertEqual(f("pandrah sau se kam")["max_price"], 1500)

    def test_sizes(self):
        self.assertEqual(f("size eight shoes")["size"], "8")
        self.assertEqual(f("jeans 32 waist")["size"], "32")
        self.assertEqual(f("das number milega")["size"], "10")
        self.assertEqual(f("double XL tee")["size"], "XXL")
        self.assertEqual(f("hoodie extra small")["size"], "XS")

    def test_corrections_last_wins(self):
        r = f("black oops, grey size M hooded sweatshirt")
        self.assertEqual((r["colour"], r["category"]), ("grey", "hoodies"))
        self.assertEqual(f("size eight actually six slides")["size"], "6")
        self.assertEqual(f("Horavo, matlab Tikkra wrist watch")["brand"], "Tikkra")

    def test_open_states(self):
        self.assertIn("max_price", parse("under two thousand".split()).open_fields)
        self.assertTrue(parse("I want running".split()).open_phrase)
        self.assertTrue(parse("navy shirt no, change that to".split()).pending_correction)
        self.assertNotIn("max_price", parse("under 1.1k".split()).open_fields)

    def test_dev_full_parse(self):
        rows = [json.loads(l) for l in open(ROOT / "kit" / "dev.jsonl")]
        bad = [r["id"] for r in rows
               if f(r["text"]) != {k: v for k, v in r["filters"].items() if v is not None}]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
