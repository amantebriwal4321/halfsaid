# HalfSaid

**Finds the product before the shopper finishes the sentence, and never shows the wrong one on purpose.**

Entry for **AgentX: The Agentic Commerce Challenge**, Techfest IIT Bombay 2026, Challenge 1: Anticipatory Commerce. Team Tebriwal Labs.

- Live demo: https://halfsaid-agentx.vercel.app
- Abstract: [docs/ABSTRACT.md](docs/ABSTRACT.md)
- Architecture note: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- Dev-set outputs: [outputs/](outputs)

## Results

Official `evaluate.py` from the Rezolve starter kit, unchanged.

| | HalfSaid | Baseline |
|---|---|---|
| Dev score (300 requests) | **46.4** | 20.0 |
| Final accuracy | **1.000** | 0.527 |
| Wrong commits | 8 | 0 |
| Earliness | 15.1% of request (best possible 16.3%) | 0% |
| Searches per request | 1.00 (0 wasted) | 1.00 |
| Latency | 0.07 ms per word | |

By tag: plain 50.5, late constraint 46.2, code-mixed 47.0, correction 31.8.
Stress set (150 requests with wording not in dev): 44.4, accuracy 1.000.

## Run it

Python 3.9+, standard library only.

```bash
cd kit
python evaluate.py --agent ../agent_entry.py                       # score on dev.jsonl
python evaluate.py --agent ../agent_entry.py --log ../outputs/dev_results.jsonl
python evaluate.py --agent ../agent_entry.py --data ../tests/stress.jsonl
cd ..
python -m unittest discover tests                                   # parser tests
python scripts/make_outputs.py                                      # regenerate every output file
python dev_server.py                                                # demo UI on http://localhost:8000
```

Knobs (env vars): `HALFSAID_MAX_SEARCHES` (wasted-search cap, default 3), `HALFSAID_THRESHOLD` (commit confidence, 0.70), `HALFSAID_CONFIRM` (`clause` | `none` | `always`), `HALFSAID_LLM=1` plus `GROQ_API_KEY` for the optional fallback.

## How it works

1. **Read the prefix.** Incremental parser over catalogue vocab, synonyms, Hinglish and number phrases. Last mention wins, so corrections resolve naturally.
2. **Track what is unfinished.** A trailing number, "extra", "running", "make" or a price word marks a field open. Open fields are dropped from the query, which only widens the set.
3. **Search once.** First category word triggers one counted search; narrowing after that is local.
4. **Commit when calm.** One survivor, nothing pending, confidence over threshold. If the deciding word ends a clause, wait one word.
5. **Check at the end.** Full re-parse in `finish()`, re-check, relax if empty, optional LLM fallback.

Must-haves covered: filter prediction with a confidence that gates commit or wait; early search checked against the full request; mid-request corrections and late constraints. Stretch goals covered: Hindi-English requests, a voice demo (browser speech-to-text in the web UI), a tunable cap on wasted searches.

## Outputs

| File | What |
|---|---|
| `outputs/dev_results.jsonl` | `evaluate.py --log` on dev.jsonl, one line per request |
| `outputs/dev_summary.txt` | the harness printout, agent vs baseline |
| `outputs/dev_traces.jsonl` | per-word filters, candidates, confidence and decision |
| `outputs/stress_results.jsonl`, `stress_summary.txt` | same on the stress set |
| `outputs/ablation.txt` | commit-policy and search-cap ablation |

## Layout

```
halfsaid/      agent, parser, lexicon, runner, optional LLM fallback
agent_entry.py entry point for evaluate.py
kit/           Rezolve starter kit, unchanged (catalogue, search, dev set, evaluate)
api/run.py     Vercel Python function for the demo
public/        demo UI
tests/         parser tests and the stress-set generator
scripts/       output regeneration
```

The starter kit in `kit/` belongs to the organisers and is included unchanged so results reproduce. All brands and products are fictional.

## License

MIT, see [LICENSE](LICENSE). The `kit/` folder is the organisers' starter kit.
