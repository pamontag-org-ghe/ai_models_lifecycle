---
name: aoai-replacement-model-selection
description: >
  Choose the RIGHT substitute model for a retiring Azure OpenAI / Foundry model,
  with an auditable decision record. Prefers the officially declared replacement;
  when none is declared yet, runs a documented cost + speed + capability comparison
  and picks the cheapest model that is not slower and not less capable.
  USE FOR: which model replaces, substitute model, replacement model, successor model,
  suggested replacement, pick a target model, model comparison, cost per token comparison,
  speed comparison, gpt-4.1 replacement, gpt-4o replacement, choosing between gpt-5 variants,
  replacementConfig is null, no replacement declared yet.
  DO NOT USE FOR: code-level API changes (use aoai-model-migration), retirement dates and
  lifecycle policy (use aoai-model-lifecycle), running the A/B evaluation (use genai-eval-harness).
---

# Replacement Model Selection Skill

## Purpose

Turn *"model X is retiring"* into *"model Y is the substitute, and here is why"* — deterministically
and with evidence. A wrong pick is expensive: it is only discovered in Phase 5 after a full
evaluation, or worse, after cutover.

## The decision rule (in order — stop at the first that yields a valid candidate)

### 1. Officially declared replacement

Use it whenever it exists. Two sources, in this order:

| Source | How to read it |
|---|---|
| `model-catalog.json` → `.model.replacementConfig` | `microsoft_recommended` — authoritative, region-aware |
| [Model retirement schedule](https://learn.microsoft.com/azure/ai-foundry/openai/concepts/model-retirement-schedule) | the **"Suggested replacement"** column |

> **Why it is often empty:** Microsoft declares the official replacement only
> **~90–120 days before** the retirement date, deliberately — *"declaring a replacement too early
> risks directing customers to a model that is no longer the best available option by the time they
> need to migrate"*
> ([lifecycle policy](https://learn.microsoft.com/azure/ai-foundry/openai/concepts/model-retirements)).
> So for a model retiring in, say, 260 days, a **null `replacementConfig` is normal**, not an error —
> go to step 2. Re-check this source on every run: once inside the 120-day window it will appear and
> **must override** an earlier researched choice.

### 2. Researched replacement (no official one yet)

Build a comparison table of every **GA** model in `model-catalog.json` for the region that clears the
**180-day supportability window**, then apply the criteria below **in order**.

Data sources for the comparison:
- **Cost** — [OpenAI model comparison](https://developers.openai.com/api/docs/models/compare) and
  [pricing](https://developers.openai.com/api/docs/pricing) for list prices per 1M tokens
  (input / cached input / output); Azure retail prices via
  `https://prices.azure.com/api/retail/prices` for the Azure-billed price.
- **Speed & reasoning tier** — the *Speed* and *Reasoning* indicators on the same comparison page.
- **Capability** — context window, max output tokens, modality, structured outputs, function
  calling, streaming (same page, per model).

**Selection criteria, hard first:**

1. **Capability parity (hard).** The candidate must support every feature the application actually
   uses: context window ≥ current, structured outputs / function calling / image input if used.
   Reject anything that loses a needed capability, whatever it costs.
2. **Cost (hard).** Blended cost per request **must not exceed** the current model's. Compare on the
   application's real token mix, not on list price alone:
   `cost = (avg_input_tokens/1M × input_price) + (avg_output_tokens/1M × output_price)`
   ⚠️ **Reasoning models bill their reasoning tokens as output.** A model with a lower output price
   can still cost several times more per request. When the app's token profile is unknown, assume a
   reasoning model emits **5-10× more output tokens** than a non-reasoning one.
3. **Speed (hard for interactive workloads).** The candidate must not be materially slower.
   Reasoning models trade latency for quality: p95 can grow by an order of magnitude. For an
   interactive or latency-bound app, prefer a **non-reasoning / chat** variant.
4. **Longest support window (tie-break).** Among the survivors, prefer the one whose own retirement
   is furthest out — it maximises the time before the next migration.
5. **Same family, newest version (tie-break).** `gpt-4.1` → prefer the newest GA `gpt-5.x` over
   `gpt-5` if both qualify: a higher minor version is newer, cheaper per unit of capability, and
   retires later.

> **Common mistake this rule prevents:** picking bare `gpt-5` because it is the first family member
> found in the catalog, when `gpt-5.1` / `gpt-5.2-chat` exist, are newer, retire later and often cost
> less. **Enumerate the whole family and sort by version descending before choosing.**

### 3. Variant selection within the chosen family

Families ship tiers (`-mini`, `-nano`, `-chat`, full). Map them to the workload:

| Workload | Prefer |
|---|---|
| Interactive chat, latency-bound, high volume | `*-chat` (non-reasoning) or `-mini` |
| Extraction / classification with a fixed schema | `-mini` / `-nano` if quality holds |
| Complex multi-step reasoning, low volume | full reasoning tier |
| **LLM-as-a-judge for evaluation** | **`*-chat` (non-reasoning) — mandatory** |

> The Foundry built-in evaluators call the judge with `temperature` / `top_p` / `max_tokens` and
> expect parseable text. A reasoning judge rejects those parameters or returns empty content, and
> every evaluation row silently fails.

## Mandatory output: the decision record

Whatever the path, write this into the Model Memory `notes` and the PR body — a bare model name is
not an acceptable answer:

```
substitute: <model> <version>
resolved from: microsoft_recommended | learn_suggested_replacement | researched
supportability: retires <date> (<N> days out, clears the 180-day guard)
cost: <cur $in/$out per 1M> -> <cand $in/$out per 1M>  => <±X%> per request at the app's token mix
speed: <current tier> -> <candidate tier> (reasoning: yes/no)
capability: context <A>->:<B>, structured outputs <y/n>, function calling <y/n>
rejected: <model> (<one-line reason>), <model> (<reason>)
```

## Anti-patterns

| Anti-pattern | Why it is wrong |
|---|---|
| Treating a null `replacementConfig` as "no replacement exists" | It only means the official pick is not declared yet (>120 days out). Research one. |
| Picking the first family member found | `gpt-5` is not the newest `gpt-5.x`. Enumerate and sort. |
| Comparing list prices only | Reasoning tokens are billed as output; the real driver is the token mix. |
| Ignoring speed because quality looks better | A 10× p95 regression fails the operational gate and the user experience. |
| Choosing a reasoning model as the evaluation judge | Foundry evaluators break on it; the run silently falls back to a weaker judge. |
| Re-using a stale researched pick after the official one appears | Inside the 120-day window the official replacement wins. Re-check every run. |
