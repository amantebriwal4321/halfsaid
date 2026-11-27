"""Run the agent over one request outside the harness (used by the web demo and CLI)."""
import os
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent / "kit"
sys.path.insert(0, str(KIT))
from search import search  # noqa: E402  (the kit's own search, unchanged)

from .agent import Agent  # noqa: E402


class CountingTools:
    def __init__(self):
        self.searches = 0
        self.log = []

    def search(self, query="", filters=None, k=10):
        self.searches += 1
        hits = search(query, filters, k)
        self.log.append({"filters": filters, "k": k, "hits": len(hits)})
        return hits

    def record_search(self, n=1):
        self.searches += n


def run_request(text, max_searches=3, threshold=0.7, confirm="clause"):
    words = text.split()
    tools = CountingTools()
    Agent.MAX_SEARCHES, Agent.COMMIT_THRESHOLD, Agent.CONFIRM_MODE = int(max_searches), float(threshold), confirm
    agent = Agent(tools)
    agent.start("demo")
    steps, t0 = [], time.perf_counter()
    first_commit = None
    for i, w in enumerate(words):
        out = agent.observe(w) or {}
        st = dict(agent.trace[-1])
        if out.get("commit") and first_commit is None:
            first_commit = i + 1
        steps.append(st)
    final = agent.finish()
    ms = (time.perf_counter() - t0) * 1000
    shelf = {p["product_id"]: p for p in (agent.shelf or [])}
    prods = {}
    for st in steps:
        for pid in st.get("top", []):
            if pid in shelf:
                prods[pid] = {k: shelf[pid][k] for k in ("product_id", "title", "brand", "category", "colour", "size", "price", "description")}
    if final and final in shelf:
        prods[final] = {k: shelf[final][k] for k in ("product_id", "title", "brand", "category", "colour", "size", "price", "description")}
    return {"words": words, "steps": steps, "final": final, "committed": agent.committed,
            "commit_word": first_commit, "searches": tools.searches, "search_log": tools.log,
            "products": prods, "ms": round(ms, 2), "final_filters": agent.trace[-1].get("filters")}
