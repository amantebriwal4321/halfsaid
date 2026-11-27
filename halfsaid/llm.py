"""Optional LLM fallback (Groq, OpenAI-compatible). Used only in finish() when the rule
parser cannot find a category, i.e. wording it has never seen. Off by default
(HALFSAID_LLM=1 turns it on) so the benchmark run is deterministic and free.
Standard library only."""
import json
import os
import urllib.request

from .lexicon import CATEGORY_SYNONYMS, COLOUR_SYNONYMS
from .parser import BRANDS, SIZES

PROMPT = """You turn a shopper's request into catalogue filters. Reply with JSON only:
{{"category": one of {cats} or null, "colour": one of {cols} or null,
 "size": one of {sizes} or null, "brand": one of {brands} or null, "max_price": integer rupees or null}}
If the shopper corrects themselves, keep the corrected value. Request: "{text}" """


def extract_filters(text, timeout=6):
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        return {}
    body = {
        "model": os.getenv("HALFSAID_LLM_MODEL", "llama-3.1-8b-instant"),
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": PROMPT.format(
            cats=list(CATEGORY_SYNONYMS), cols=list(COLOUR_SYNONYMS), sizes=SIZES, brands=BRANDS, text=text)}],
    }
    req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                                          "User-Agent": "halfsaid/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        out = json.loads(json.loads(r.read())["choices"][0]["message"]["content"])
    clean = {}
    if out.get("category") in CATEGORY_SYNONYMS:
        clean["category"] = out["category"]
    if out.get("colour") in COLOUR_SYNONYMS:
        clean["colour"] = out["colour"]
    if str(out.get("size")) in SIZES:
        clean["size"] = str(out["size"])
    if out.get("brand") in BRANDS:
        clean["brand"] = out["brand"]
    if isinstance(out.get("max_price"), (int, float)) and out["max_price"] > 0:
        clean["max_price"] = int(out["max_price"])
    return clean
