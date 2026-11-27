"""HalfSaid agent for the AgentX Anticipatory Commerce harness.

Loop per word:
  1. re-read the whole prefix with the incremental parser (cheap, ~0.1 ms)
  2. the first time a category is heard, run ONE counted search for that category
     (k=100 covers the largest category) and keep the results as a local shelf
  3. narrow the shelf locally with the stable filters; no extra searches
  4. commit only when exactly one product survives AND the reading is calm:
     no open phrase, no correction waiting for its value, a minimum confidence
  5. finish() re-reads the full request, checks the committed product against every final
     filter and re-resolves if it fails (optionally asking an LLM when rules find nothing)

Searches are capped by `max_searches` (the tunable wasted-search limit).
"""
import os

from .parser import SIZED_CATEGORIES, parse

FILTER_KEYS = ("category", "colour", "size", "brand")


def matches(p, filters):
    for k in FILTER_KEYS:
        v = filters.get(k)
        if v is not None and str(p.get(k, "")).lower() != str(v).lower():
            return False
    mp = filters.get("max_price")
    if mp is not None and p["price"] > mp:
        return False
    return True


class Agent:
    # knobs (all tunable from env so the demo UI and ablations can move them)
    MAX_SEARCHES = int(os.getenv("HALFSAID_MAX_SEARCHES", "3"))
    COMMIT_THRESHOLD = float(os.getenv("HALFSAID_THRESHOLD", "0.70"))
    USE_LLM = os.getenv("HALFSAID_LLM", "0") == "1"
    # confirm-on-pause: if the word that made the answer unique closes a clause
    # ("size M." / "small,"), wait one more word. Late corrections usually start right there.
    CONFIRM_MODE = os.getenv("HALFSAID_CONFIRM", "clause")

    def __init__(self, tools):
        self.tools = tools
        self.trace = []

    # ------------------------------------------------------------ harness API
    def start(self, request_id):
        self.request_id = request_id
        self.words = []
        self.shelf = None          # products from the last search
        self.shelf_key = None      # the category that search was for
        self.searches = 0
        self.committed = None
        self.trace = []
        self._armed, self._armed_at = None, -1

    def observe(self, word):
        self.words.append(word)
        reading = parse(self.words)
        out = {"filters": self._report(reading.filters)}
        cands = self._candidates(reading)
        conf = self._confidence(reading, cands)
        out["confidence"] = round(conf, 3)
        decision = "wait"
        unique = cands is not None and len(cands) == 1 and conf >= self.COMMIT_THRESHOLD
        ready = unique
        if unique and self.committed is None and self._needs_confirm(word, reading):
            pid = cands[0]["product_id"]
            ready = self._armed == pid and self._armed_at == len(self.words) - 1
            self._armed, self._armed_at = pid, len(self.words)
            if not ready:
                decision = "armed"
        if not unique:
            self._armed = None
        if ready and self.committed is None:
            self.committed = cands[0]["product_id"]
            out["commit"] = self.committed
            decision = "commit"
        elif self.committed is not None:
            out["commit"] = self.committed
            decision = "hold"
        self.trace.append({"word": word, "filters": dict(reading.filters),
                           "stable": reading.stable_filters(), "open": sorted(reading.open_fields),
                           "open_phrase": reading.open_phrase, "pending_correction": reading.pending_correction,
                           "candidates": None if cands is None else len(cands),
                           "top": [c["product_id"] for c in (cands or [])[:5]],
                           "confidence": round(conf, 3), "decision": decision, "searches": self.searches,
                           "mentions": [[m.field, m.value, m.start, m.pos] for m in reading.mentions],
                           "corrections": reading.corrections})
        return out

    def finish(self):
        reading = parse(self.words)
        f = dict(reading.filters)
        if self.USE_LLM and (not f.get("category")):
            f = self._llm_filters(f)
        cands = self._resolve(f)
        final = cands[0]["product_id"] if cands else self.committed
        self.trace.append({"word": None, "final": final, "filters": f, "searches": self.searches})
        return final

    # ------------------------------------------------------------ internals
    def _needs_confirm(self, word, reading):
        mode = self.CONFIRM_MODE
        if mode == "none":
            return False
        if self._armed is not None:
            return True
        clause = word.rstrip()[-1:] in ",.;!?"
        heard = {m.field for m in reading.mentions}
        need = {"category", "colour", "brand"} | ({"size"} if reading.filters.get("category") in SIZED_CATEGORIES else set())
        complete = need <= heard
        if mode == "clause":
            return clause
        if mode == "complete":
            return complete
        if mode == "both":
            return clause and complete
        if mode == "always":
            return True
        return False

    def _search(self, filters, query="", k=100):
        if self.searches >= self.MAX_SEARCHES:
            return None
        self.searches += 1
        return self.tools.search(query=query, filters=filters, k=k)

    def _ensure_shelf(self, category):
        if category and category != self.shelf_key:
            hits = self._search({"category": category}, k=100)
            if hits is not None:
                self.shelf, self.shelf_key = hits, category
        return self.shelf if self.shelf_key == category else None

    def _candidates(self, reading):
        stable = reading.stable_filters()
        cat = stable.get("category")
        if not cat:
            return None
        shelf = self._ensure_shelf(cat)
        if shelf is None:
            return None
        return [p for p in shelf if matches(p, stable)]

    def _confidence(self, reading, cands):
        """How sure we are that the single survivor is the final answer.

        Starts from 1/len(candidates) and is discounted when the request is still
        "moving": an open phrase, a correction waiting for its value, or open fields.
        """
        if not cands:
            return 0.0
        c = 1.0 / len(cands)
        if reading.open_phrase:
            c *= 0.3
        if reading.pending_correction:
            c *= 0.1
        if reading.open_fields & {"size", "max_price"}:
            c *= 0.9
        heard = {m.field for m in reading.mentions}
        need = {"category", "colour", "brand"}
        if reading.filters.get("category") in SIZED_CATEGORIES:
            need.add("size")
        missing = len(need - heard)
        c *= (1.0, 0.85, 0.7, 0.5, 0.4)[min(missing, 4)]
        return c

    def _resolve(self, f):
        """Final answer from the full request, with graceful relaxation."""
        cat = f.get("category")
        shelf = self._ensure_shelf(cat) if cat else None
        if shelf is None:
            q = " ".join(self.words)
            flt = {k: v for k, v in f.items() if k in FILTER_KEYS + ("max_price",)}
            hits = self._search(flt, query=q, k=10) or []
            if not hits and flt:
                for drop in ("max_price", "size", "brand", "colour"):
                    flt.pop(drop, None)
                    hits = self._search(flt, query=q, k=10) or []
                    if hits:
                        break
            return hits
        for drop in (None, "max_price", "size", "brand", "colour"):
            if drop:
                f = {k: v for k, v in f.items() if k != drop}
            c = [p for p in shelf if matches(p, f)]
            if c:
                c.sort(key=lambda p: p["price"])
                return c
        return []

    def _report(self, filters):
        return {k: filters.get(k) for k in FILTER_KEYS + ("max_price",)}

    def _llm_filters(self, f):
        try:
            from .llm import extract_filters
            got = extract_filters(" ".join(self.words))
            return {**f, **{k: v for k, v in got.items() if v is not None}}
        except Exception:
            return f
