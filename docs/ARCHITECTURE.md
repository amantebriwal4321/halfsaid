# Architecture (one page)

```
 word ──► parser.parse(prefix) ──► Reading ──► Agent.observe ──► {filters, confidence, commit?}
            │  tokens + numbers      │ filters (last mention wins)     │
            │  phrase table          │ open_fields / open_phrase       ├─ first category word → tools.search(category, k=100)  [1 counted search]
            │  correction markers    │ pending_correction              ├─ local narrowing with stable filters (no search)
                                                                        ├─ confidence = 1/|candidates| × calm factors
                                                                        └─ commit if 1 left, calm, ≥ threshold, confirm-on-pause
 end ──► Agent.finish ──► full re-parse ──► re-check committed product ──► relax filters if empty ──► (optional) Groq fallback
```

## Modules

| File | Role |
|---|---|
| `halfsaid/lexicon.py` | Vocab: catalogue values plus synonyms, Hinglish colours and numbers, size words, correction markers. |
| `halfsaid/parser.py` | Incremental parser. Tokenises, reads number phrases as one value, does longest phrase match, keeps every mention with its word span. Flags what the last word may still change. |
| `halfsaid/agent.py` | The harness `Agent`: shelf cache, candidate narrowing, confidence, commit policy, final check. |
| `halfsaid/llm.py` | Optional Groq JSON extractor, called only from `finish()` when no category was found. Off by default. |
| `halfsaid/runner.py` | Runs one request outside the harness and returns a per-word trace (web demo, traces file). |
| `api/run.py` | Vercel Python function wrapping `runner`. |
| `public/` | Static demo UI: word stream, filter chips, confidence, shelf, voice input, knobs. |

## Key decisions

1. **Re-parse the whole prefix each word.** Requests are short (≈13 words) and parsing is ~0.1 ms, so a stateless re-read is simpler and immune to drift. It also makes corrections trivial: last mention wins.
2. **Open fields widen, never narrow.** When the last word could extend a number, a size ("extra"), or a phrase ("running", "make"), that field is left out of the filter set. Widening can delay a commit; it can never cause a wrong one.
3. **Pending correction blocks commits.** After "no", "sorry", "matlab", "make that", nothing commits until a new value arrives.
4. **Confirm-on-pause.** If the word that made the answer unique ends a clause, wait one more word. Ablation on dev: off 44.2 (15 wrong), on 46.4 (8 wrong), always 44.7 (3 wrong but much later).
5. **Search accounting is honest.** The catalogue is read only to build vocabularies. Products come from `tools.search` calls, all counted. One search per request on dev; a category correction costs one more.

## Failure modes we know about

- Corrections that arrive after the request already sounded complete with no pause ("…in navy sorry, matlab Loomsy"). Those are the 8 remaining wrong commits.
- Brand-new synonyms not in the lexicon. The final answer still recovers via relaxation or the LLM fallback, but earliness is lost.

## Latency and cost

0.07 ms mean, 0.3 ms p95 per word on one core. No network on the hot path. LLM fallback adds one ~300 ms call only when the rules find no category.
