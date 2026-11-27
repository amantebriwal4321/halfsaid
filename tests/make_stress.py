"""Build tests/stress.jsonl: 150 synthetic requests phrased with templates and synonyms that
do NOT appear in dev.jsonl (trainers, windcheater, kurti, frock, topi, ghadi, purse, grand,
'scratch that', 'nope', Hindi number words...). Every target is unique under its filters,
the same contract as the official data. Seeded, so the file is reproducible."""
import csv, json, random
from pathlib import Path
HERE = Path(__file__).resolve().parent
rng = random.Random(7)
cat = list(csv.DictReader(open(HERE.parent / "kit/catalogue.csv")))
for p in cat:
    p["price"] = int(p["price"])

CAT = {"running shoes": ["trainers", "sports shoes", "running shoes"], "sneakers": ["casual shoes", "sneakers"],
       "t-shirts": ["tees", "tee shirt", "t-shirt"], "shirts": ["formal shirt", "shirt"], "dresses": ["frock", "dress"],
       "kurtas": ["kurti", "kurta"], "hoodies": ["hoody", "hoodie"], "track pants": ["sweatpants", "track pants"],
       "jeans": ["denim jeans", "jeans"], "jackets": ["windcheater", "jacket"], "sandals": ["flip flops", "chappals"],
       "backpacks": ["college bag", "backpack"], "caps": ["baseball cap", "topi"], "headphones": ["earphones", "headset"],
       "watches": ["wristwatch", "ghadi"], "wallets": ["purse", "wallet"]}
COL = {"navy": ["dark blue", "navy"], "olive": ["khaki", "olive"], "grey": ["charcoal", "gray"], "gold": ["golden"],
       "silver": ["silver"], "black": ["black", "kaala"], "white": ["white", "safed"], "red": ["red", "laal"],
       "blue": ["blue", "light blue"], "green": ["green", "hara"], "yellow": ["yellow"], "pink": ["pink", "gulabi"],
       "brown": ["brown", "coffee"], "maroon": ["burgundy", "maroon"], "beige": ["cream", "beige"], "tan": ["camel", "tan"]}
SIZE = {"XS": ["XS", "extra small"], "S": ["small", "S"], "M": ["medium", "M"], "L": ["large", "L"],
        "XL": ["XL", "extra large"], "XXL": ["XXL", "double XL"]}
NUM = {6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven"}


def size_phrase(s):
    if s.isdigit():
        n = int(s)
        if n >= 28:
            return rng.choice([f"waist {s}", f"{s} waist"])
        return rng.choice([f"size {NUM.get(n, s)}", f"UK {s}", f"size {s}"])
    w = rng.choice(SIZE[s])
    return rng.choice([f"size {w}" if len(w) <= 3 else w, f"{w} size" if len(w) <= 3 else w])


def price_phrase(v):
    k = v / 1000
    opts = [f"under {v}", f"nothing above {v}", f"max {v} rupees", f"at most ₹{v:,}"]
    if v % 1000 == 0:
        opts.append(f"under {int(k)} grand")
    if v % 500 == 0:
        opts.append(f"budget {k:g}k")
    return rng.choice(opts)


def other(field, value, pool):
    vals = sorted({p[field] for p in pool if p[field] and p[field] != value})
    return rng.choice(vals) if vals else None


cases, seen = [], set()
tries = 0
while len(cases) < 150 and tries < 20000:
    tries += 1
    p = rng.choice(cat)
    f = {"category": p["category"], "colour": p["colour"], "brand": p["brand"], "size": p["size"] or None}
    ceil = ((p["price"] // 100) + rng.choice([1, 2, 5])) * 100
    use_price = rng.random() < 0.6
    hits = [q for q in cat if all(q[k] == v for k, v in f.items() if v) and (not use_price or q["price"] <= ceil)]
    if len(hits) != 1 or p["product_id"] in seen:
        continue
    seen.add(p["product_id"])
    kind = rng.choice(["plain", "plain", "correction", "late", "hinglish"])
    parts = {"brand": p["brand"], "colour": rng.choice(COL[p["colour"]]), "category": rng.choice(CAT[p["category"]])}
    if f["size"]:
        parts["size"] = size_phrase(f["size"])
    if use_price:
        parts["price"] = price_phrase(ceil)
    order = [k for k in ("colour", "brand", "category", "size", "price") if k in parts]
    rng.shuffle(order)
    order.remove("category")
    order.insert(rng.randint(0, 2), "category")
    tags = []
    if kind == "correction":
        fld = rng.choice([x for x in ("colour", "brand", "size") if x in parts])
        wrong = other(fld if fld != "colour" else "colour", p[fld], [q for q in cat if q["category"] == p["category"]])
        if wrong:
            wrong_txt = rng.choice(COL[wrong]) if fld == "colour" else (size_phrase(wrong) if fld == "size" else wrong)
            marker = rng.choice(["scratch that,", "nope,", "no wait,", "I mean", "rather"])
            parts[fld] = f"{wrong_txt} {marker} {parts[fld]}"
            tags.append("correction")
    if kind == "late" and len(order) > 2:
        last = order.pop(rng.choice([i for i, o in enumerate(order) if o != "category"]))
        parts[last] = rng.choice(["oh, also", "and one more thing,", "plus"]) + " " + parts[last]
        order.append(last)
        tags.append("late_constraint")
    lead = rng.choice(["", "hey, could you find", "I want", "any chance you have", "please show"])
    tail = rng.choice(["", "", "thanks", "for a trip"])
    if kind == "hinglish":
        lead = rng.choice(["bhai,", "mujhe", "zara dikhao"])
        tail = rng.choice(["chahiye", "milega kya", "dikhao na"])
        tags.append("code_mixed")
    text = " ".join(x for x in [lead] + [parts[o] for o in order if o in parts] + [tail] if x)
    gold = {"category": f["category"], "colour": f["colour"], "size": f["size"], "brand": f["brand"],
            "max_price": ceil if use_price else None}
    cases.append({"id": f"stress-{len(cases):03d}", "text": text, "words": text.split(), "filters": gold,
                  "target": p["product_id"], "earliest": len(text.split()), "tags": tags})
with open(HERE / "stress.jsonl", "w", encoding="utf-8") as fh:
    for c in cases:
        fh.write(json.dumps(c, ensure_ascii=False) + "\n")
print(len(cases), "cases")
