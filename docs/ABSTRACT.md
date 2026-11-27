# HalfSaid: an anticipatory shopping agent

Team Tebriwal Labs (solo) · Competition ID AX-7ED4A6155070 · Challenge 1: Anticipatory Commerce

## Problem

Shopping assistants wait for the full sentence, then search. The hard part is knowing when an early guess is safe: one wrong product on screen costs more than a few words of waiting.

## Build summary

HalfSaid runs a five-step loop on every word:

1. **Read the prefix.** An incremental parser uses catalogue vocabulary, 120+ synonyms (runners, floaters, rucksack), Hinglish (kaala, das number, chahiye) and number phrases ("forty five hundred", "0.8k", "saadhe teen hazaar"). The last mention of a field wins, so "black, oops, grey" resolves with no special case.
2. **Track what is unfinished.** "under two" may become "under two thousand five hundred"; "extra" may become "extra large". Open fields are left out of the query, which only widens the candidate set.
3. **Search once.** The first category word triggers one counted search; narrowing after that is local. It re-searches only if the category itself is corrected, under a tunable search cap.
4. **Commit when calm.** Commit only when one product survives, no phrase is half said, no correction is waiting for its value and confidence clears a threshold. If the deciding word ends a clause, wait one word, since that is where "sorry, I meant" appears. It cut wrong commits from 15 to 8.
5. **Check at the end.** `finish()` re-reads the full request and re-checks the shown product against every final filter. An optional Groq LLM fallback covers wording the rules have never seen.

## Results (official evaluate.py, unchanged)

- Dev score **46.4** vs baseline 20.0
- Final accuracy **100%** vs 52.7%
- Earliness 15.1% of the request, best possible 16.3%
- 1.00 search per request, zero wasted
- 8 wrong commits in 300, all late corrections after the request sounded finished

On 150 synthetic requests with wording absent from dev (trainers, windcheater, kurti, topi, "scratch that") it scores 44.4 at 100% accuracy.

## Innovation

- "Is this phrase finished?" is a first-class signal, separate from "which product is it?".
- Confirm-on-pause is a cheap, explainable guard against the most common failure, the late correction.
- One wide search plus local narrowing makes early search free.
- Fully explainable: a live web demo with voice input shows filters, candidates and confidence per word.

## Feasibility, cost and scale

The agent is pure Python standard library: 0.1 ms per word, no GPU, no model call on the hot path. One vCPU serves roughly 600 requests per second, so compute cost rounds to zero. The optional LLM fallback costs about ₹0.1 per 1,000 requests at a 5% fallback rate on an 8B model. Porting to a real store means swapping in the store's search API.

## Impact

Right answers a few words early make voice and chat shopping feel instant, without the wrong-product moments that stop stores trusting agents to act early.

Repo: github.com/amantebriwal4321/halfsaid · Demo: halfsaid-agentx.vercel.app
