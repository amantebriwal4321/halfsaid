"""Vocabulary for the parser.

Built from catalogue.csv values (allowed: the catalogue may be read to build vocabularies)
plus hand-written synonyms, Hinglish words and number words.
"""
import csv
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent / "kit"

CATEGORY_SYNONYMS = {
    "running shoes": ["running shoes", "running shoe", "runners", "runner", "jogging shoes", "jogging shoe",
                      "running sneakers", "running sneaker", "jogging sneakers", "sports shoes", "sport shoes",
                      "trainers", "running trainers"],
    "sneakers": ["sneakers", "sneaker", "casual shoes", "casual shoe", "casual sneakers", "casual sneaker",
                 "canvas shoes", "lifestyle shoes"],
    "t-shirts": ["t shirt", "t shirts", "tshirt", "tshirts", "tee", "tees", "tee shirt", "polo tee"],
    "shirts": ["shirt", "shirts", "casual shirt", "formal shirt", "button down", "button up shirt"],
    "dresses": ["dress", "dresses", "frock", "gown", "one piece"],
    "kurtas": ["kurta", "kurtas", "kurti", "kurtis"],
    "hoodies": ["hoodie", "hoodies", "hooded sweatshirt", "hooded sweatshirts", "sweatshirt", "hoody"],
    "track pants": ["track pants", "track pant", "trackpants", "trackpant", "joggers", "jogger", "sweatpants",
                    "lowers", "track bottoms"],
    "jeans": ["jeans", "jean", "denims", "denim", "pair of jeans", "denim jeans"],
    "jackets": ["jacket", "jackets", "windcheater", "bomber", "bomber jacket", "puffer jacket"],
    "sandals": ["sandals", "sandal", "slides", "slide", "floaters", "floater", "flip flops", "flip flop",
                "chappal", "chappals", "slippers", "slipper"],
    "backpacks": ["backpack", "backpacks", "rucksack", "rucksacks", "bag pack", "bagpack", "school bag",
                  "laptop bag", "bag", "college bag"],
    "caps": ["cap", "caps", "baseball cap", "hat", "topi"],
    "headphones": ["headphones", "headphone", "headset", "headsets", "earphones", "head phones", "cans"],
    "watches": ["watch", "watches", "wrist watch", "wristwatch", "ghadi", "ghari"],
    "wallets": ["wallet", "wallets", "purse", "billfold"],
}

COLOUR_SYNONYMS = {
    "navy": ["navy", "navy blue", "dark blue"],
    "olive": ["olive", "olive green", "khaki"],
    "grey": ["grey", "gray", "charcoal", "ash", "slate"],
    "gold": ["gold", "golden", "sunehra", "sunehri", "sunehre"],
    "silver": ["silver", "chandi", "chaandi"],
    "black": ["black", "kaala", "kala", "kaali", "kali", "kaale", "kale"],
    "white": ["white", "safed", "safaid", "off white"],
    "red": ["red", "laal", "lal"],
    "blue": ["blue", "neela", "neeli", "nila", "neele", "sky blue", "light blue", "aasmani"],
    "green": ["green", "hara", "hari", "hare"],
    "yellow": ["yellow", "peela", "peeli", "pila", "peele"],
    "pink": ["pink", "gulabi"],
    "brown": ["brown", "bhura", "bhure", "bhuri", "coffee"],
    "maroon": ["maroon", "burgundy", "wine"],
    "beige": ["beige", "cream"],
    "tan": ["tan", "camel"],
}

LETTER_SIZES = {
    "XS": ["xs", "extra small", "x small", "xsmall"],
    "S": ["s", "small"],
    "M": ["m", "medium"],
    "L": ["l", "large"],
    "XL": ["xl", "extra large", "x large", "xlarge"],
    "XXL": ["xxl", "2xl", "double xl", "extra extra large", "double extra large", "xx large"],
}

CORRECTION_MARKERS = [
    "no", "nahi", "nahin", "matlab", "sorry", "i mean", "i meant", "actually", "make that", "make it",
    "change that to", "change it to", "change to", "or rather", "rather", "wait", "oops", "instead",
    "scratch that", "correction", "na na", "nope",
]

UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30,
    "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
# Hindi number words. Several double as English or Hindi function words ("do", "ek", "teen"),
# so the parser only reads them as numbers next to a multiplier or a size marker.
HINDI_UNITS = {
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "chhah": 6,
    "saat": 7, "aath": 8, "nau": 9, "das": 10, "gyarah": 11, "barah": 12, "baarah": 12, "terah": 13,
    "chaudah": 14, "pandrah": 15, "pandrah": 15, "solah": 16, "satrah": 17, "atharah": 18, "unnis": 19,
    "bees": 20, "pachees": 25, "pachchees": 25, "tees": 30, "chalis": 40, "pachaas": 50, "pachas": 50,
}
FRACTION_PREFIX = {"saadhe": 0.5, "sadhe": 0.5, "dhai": 2.5, "dhaai": 2.5, "dedh": 1.5, "derh": 1.5}
MULTIPLIERS = {"hundred": 100, "sau": 100, "thousand": 1000, "hazaar": 1000, "hazar": 1000, "k": 1000,
               "grand": 1000}

PRICE_WORDS = {"under", "below", "within", "max", "maximum", "budget", "less", "than", "more", "upto", "up",
               "to", "rs", "inr", "rupees", "rupee", "rs.", "₹", "tak", "kam", "andar", "se", "ke", "not",
               "around", "about", "price", "cheaper"}
SIZE_WORDS = {"size", "uk", "waist", "number", "no.", "us", "eu"}


def load_values():
    with open(KIT / "catalogue.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    brands = sorted({r["brand"] for r in rows})
    sizes = sorted({r["size"] for r in rows if r["size"]})
    sized_categories = sorted({r["category"] for r in rows if r["size"]})
    return brands, sizes, sized_categories
