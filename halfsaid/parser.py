"""Incremental request parser.

parse(words) reads the words heard so far and returns a Reading: the current best filters,
which fields are still "open" (the last word may extend or change them), whether a correction
is waiting for its replacement value, and every mention with its position.

Rules, in short:
  * longest phrase match over a token stream (catalogue values + synonyms + Hinglish)
  * the last mention of a field wins, which is how corrections like "black, no wait, white" resolve
  * number phrases ("forty five hundred", "1.5k", "saadhe teen hazaar") are read as one value;
    values >= 100 are budgets, small values next to size words are sizes
  * a trailing word that could still grow into something else (a number, "extra", "running",
    "make", a price word) marks the reading as open, so the agent never acts on half a phrase
"""
import re
from dataclasses import dataclass, field

from . import lexicon as L

BRANDS, SIZES, SIZED_CATEGORIES = L.load_values()
SIZE_SET = set(SIZES)
NUMERIC_SIZES = {int(s) for s in SIZES if s.isdigit()}


def _norm_phrase(p):
    return tuple(_tokens_of(p))


def _tokens_of(text):
    text = text.lower().replace("’", "'")
    return [t for t in re.split(r"[\s\-/]+", text) if t]


def _build_phrases():
    table = {}
    for value, syns in L.CATEGORY_SYNONYMS.items():
        for s in syns + [value]:
            table[_norm_phrase(s)] = ("category", value)
    for value, syns in L.COLOUR_SYNONYMS.items():
        for s in syns + [value]:
            table[_norm_phrase(s)] = ("colour", value)
    for b in BRANDS:
        table[_norm_phrase(b)] = ("brand", b)
    for value, syns in L.LETTER_SIZES.items():
        for s in syns:
            table[_norm_phrase(s)] = ("size", value)
    for m in L.CORRECTION_MARKERS:
        table.setdefault(_norm_phrase(m), ("correction", m))
    return table


PHRASES = _build_phrases()
MAX_PHRASE = max(len(p) for p in PHRASES)


def _risky_prefixes():
    """Tokens that start a longer phrase whose meaning differs from the token alone."""
    risky = set()
    for p, (fld, val) in PHRASES.items():
        for n in range(1, len(p)):
            pre = p[:n]
            alone = PHRASES.get(pre)
            if alone != (fld, val):
                risky.add(pre)
    return risky


RISKY_PREFIXES = _risky_prefixes()
# a single "s"/"m"/"l" is a size only as a standalone token; these are fine.


@dataclass
class Mention:
    field: str
    value: object
    pos: int          # word index (0-based) where the mention ends
    text: str
    start: int = -1   # word index where the mention starts


@dataclass
class Reading:
    filters: dict = field(default_factory=dict)
    mentions: list = field(default_factory=list)
    open_fields: set = field(default_factory=set)   # fields the last word may still change
    open_phrase: bool = False                        # last word could grow into a longer phrase
    pending_correction: bool = False                 # a correction marker is waiting for its value
    corrections: list = field(default_factory=list)  # word positions of correction markers
    n_words: int = 0

    def stable_filters(self):
        """Filters safe to act on right now (open fields left out, which only widens the set)."""
        return {k: v for k, v in self.filters.items() if k not in self.open_fields}


# ---------------------------------------------------------------- tokenising

_NUM_RE = re.compile(r"^(?:rs\.?|inr|₹)?(\d[\d,]*(?:\.\d+)?)(k)?(?:/-)?$")


def tokenize(words):
    """Return [(token, word_index, ends_clause)] from the raw words."""
    out = []
    for i, w in enumerate(words):
        raw = w.strip()
        ends = bool(re.search(r"[,.;!?]$", raw)) and not re.search(r"\d\.$", raw[:-1] or "")
        w2 = raw.lower().replace("’", "'")
        w2 = re.sub(r"^[\"'(]+|[\"'),.;!?]+$", "", w2)
        if not w2:
            continue
        if w2.startswith("₹") and len(w2) > 1:
            out.append(("₹", i, False))
            w2 = w2[1:]
        m = re.match(r"^(rs\.?)(\d.*)$", w2)
        if m:
            out.append(("rs", i, False))
            w2 = m.group(2)
        if _NUM_RE.match(w2):
            out.append((w2, i, ends))
            continue
        parts = [p for p in re.split(r"[\-/]+", w2) if p]
        for j, p in enumerate(parts):
            out.append((p, i, ends and j == len(parts) - 1))
    return out


# ---------------------------------------------------------------- numbers

def _num_token(tok):
    """Value of a digit token like '7,500', '1.5k', '0.8k', '2xl' is not a number."""
    m = _NUM_RE.match(tok)
    if not m:
        return None
    val = float(m.group(1).replace(",", ""))
    if m.group(2):
        val *= 1000
    return val


def _is_numberish(tok, nxt):
    if _num_token(tok) is not None or tok in L.UNITS or tok in L.MULTIPLIERS or tok in L.FRACTION_PREFIX:
        return True
    if tok == "and" and nxt is not None and (nxt in L.UNITS):
        return False
    if tok in L.HINDI_UNITS and nxt in ("sau", "hazaar", "hazar", "number"):
        return True
    return False


def read_number(toks, i):
    """Read a number phrase starting at toks[i]. Returns (value, next_index) or (None, i)."""
    total, current, frac, j, seen = 0.0, 0.0, 0.0, i, False
    while j < len(toks):
        t = toks[j][0]
        nxt = toks[j + 1][0] if j + 1 < len(toks) else None
        v = _num_token(t)
        if v is not None:
            if seen and current and v < current:      # "two 500" style junk: stop
                break
            current += v
            seen = True
        elif t in L.FRACTION_PREFIX:
            frac = L.FRACTION_PREFIX[t]
            seen = True
        elif t in L.UNITS and not (t == "one" and seen and current == 0 and total == 0 and nxt not in L.MULTIPLIERS and nxt not in L.UNITS):
            current += L.UNITS[t]
            seen = True
        elif t in L.HINDI_UNITS and (nxt in ("sau", "hazaar", "hazar", "number") or frac):
            current += L.HINDI_UNITS[t]
            seen = True
        elif t in L.MULTIPLIERS and seen:
            mult = L.MULTIPLIERS[t]
            if frac == 0.5:
                current += 0.5
            elif frac and current == 0:
                current = frac
            frac = 0.0
            if current == 0:
                current = 1
            if mult == 100:
                current *= 100
            else:
                total += current * mult
                current = 0
        else:
            break
        j += 1
        if toks[j - 1][2]:          # a comma or full stop closes the number
            break
    if not seen:
        return None, i
    if frac and current == 0 and total == 0:
        current = frac
    val = total + current
    return val, j


# ---------------------------------------------------------------- parse

def parse(words):
    toks = tokenize(words)
    r = Reading(n_words=len(words))
    last_word = len(words) - 1
    i = 0
    last_field = None
    last_correction_pos = -1
    while i < len(toks):
        tok, wi, _ = toks[i]
        prev = toks[i - 1][0] if i > 0 else None
        nxt = toks[i + 1][0] if i + 1 < len(toks) else None
        # numbers first
        if _is_numberish(tok, nxt) and not (tok in L.HINDI_UNITS and nxt == "number"):
            val, j = read_number(toks, i)
            if val is not None and j > i:
                end_wi = toks[j - 1][1]
                after = toks[j][0] if j < len(toks) else None
                before = [toks[k][0] for k in range(max(0, i - 2), i)]
                size_ctx = (prev in L.SIZE_WORDS) or (after in ("uk", "waist", "number", "size", "no"))
                if val >= 100:
                    r.mentions.append(Mention("max_price", int(round(val)), end_wi, " ".join(t[0] for t in toks[i:j]), toks[i][1]))
                    last_field = "max_price"
                elif val == int(val) and int(val) in NUMERIC_SIZES and (size_ctx or last_field == "size"
                                                                     or (last_correction_pos > -1 and last_field == "correction")):
                    r.mentions.append(Mention("size", str(int(val)), end_wi, " ".join(t[0] for t in toks[i:j]), toks[i][1]))
                    last_field = "size"
                elif val == int(val) and int(val) in NUMERIC_SIZES and prev not in L.PRICE_WORDS and not before[-1:] == ["for"]:
                    # a bare shoe or waist number, e.g. "size eight actually six"
                    if any(m.field == "size" for m in r.mentions):
                        r.mentions.append(Mention("size", str(int(val)), end_wi, " ".join(t[0] for t in toks[i:j]), toks[i][1]))
                        last_field = "size"
                if end_wi == last_word:
                    last_tok = toks[j - 1][0]
                    if toks[j - 1][2]:
                        pass                                    # "six," is closed by the comma
                    elif val < 100:
                        r.open_fields.update({"max_price", "size"})
                    elif _num_token(last_tok) is None and not toks[j - 1][2]:
                        r.open_fields.add("max_price")   # "two thousand" may still become "two thousand five hundred"
                i = j
                continue
        if tok in L.HINDI_UNITS and nxt == "number" and L.HINDI_UNITS[tok] in NUMERIC_SIZES:
            r.mentions.append(Mention("size", str(L.HINDI_UNITS[tok]), toks[i + 1][1], tok + " number", toks[i][1]))
            last_field = "size"
            i += 2
            continue
        # phrases, longest first
        hit = None
        for n in range(min(MAX_PHRASE, len(toks) - i), 0, -1):
            key = tuple(t[0] for t in toks[i:i + n])
            if key in PHRASES:
                hit = (n, PHRASES[key])
                break
        if hit:
            n, (fld, val) = hit
            end_wi = toks[i + n - 1][1]
            # single letters are sizes only when they look like sizes
            if fld == "size" and n == 1 and tok in ("s", "m", "l"):
                ok = (nxt in ("size",) or prev in ("size",) or toks[i][2] or nxt is None
                      or (nxt in PHRASES and PHRASES[(nxt,)][0] != "size" if (nxt,) in PHRASES else False)
                      or nxt in L.PRICE_WORDS or nxt in ("and", "in", "by", "from", "only", "please", "chahiye",
                                                          "milega", "hai", "dikhao", "for", "if", "thanks", "uh", "um"))
                if not ok:
                    i += 1
                    continue
            if fld == "correction":
                last_correction_pos = end_wi
                r.corrections.append([toks[i][1], end_wi])
                last_field = "correction"
            else:
                r.mentions.append(Mention(fld, val, end_wi, " ".join(t[0] for t in toks[i:i + n]), toks[i][1]))
                last_field = fld
            i += n
            continue
        i += 1

    for m in r.mentions:
        r.filters[m.field] = m.value
    # open states driven by the last word
    if toks:
        tail = toks[-1][0]
        tail_wi = toks[-1][1]
        if tail_wi == last_word:
            # could the trailing tokens still grow into a different phrase?
            for n in range(1, min(MAX_PHRASE, len(toks)) + 1):
                key = tuple(t[0] for t in toks[-n:])
                if key in RISKY_PREFIXES:
                    r.open_phrase = True
                    break
            if tail in L.PRICE_WORDS:
                r.open_fields.add("max_price")
            if tail in L.SIZE_WORDS or tail in ("extra", "double", "x"):
                r.open_fields.add("size")
            if tail in L.FRACTION_PREFIX or tail in L.HINDI_UNITS:
                r.open_fields.update({"max_price", "size"})
    last_value_pos = max((m.pos for m in r.mentions), default=-1)
    r.pending_correction = last_correction_pos > last_value_pos
    return r
