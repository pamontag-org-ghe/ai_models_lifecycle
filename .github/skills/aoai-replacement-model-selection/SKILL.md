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

Use it whenever it exists. **This works for every publisher, not just OpenAI.** Two sources, in this
order:

| Source | How to read it |
|---|---|
| `model-catalog.json` → `.model.replacementConfig` | `microsoft_recommended` — authoritative, region-aware, publisher-agnostic |
| [Model retirement schedule](https://learn.microsoft.com/azure/foundry/openai/concepts/model-retirement-schedule) | the **"Replacement"** column |

The schedule has **two sections**, and the model may be in either — check both:
- **Foundry Models sold by Azure** — Azure OpenAI, Black Forest Labs, Cohere, DeepSeek, Meta,
  Microsoft (MAI / Phi / model-router), Mistral AI, MoonshotAI, OpenAI-OSS, xAI.
- **Foundry Models from partners and community** (Azure Marketplace / SaaS) — Anthropic, Cohere,
  Fireworks, Meta, Microsoft, Mistral AI, Nixtla, NTT Data, StabilityAI.

Declared replacements are routine outside OpenAI too, and they almost always stay **within the same
publisher**:

| Retiring | Declared replacement |
|---|---|
| `DeepSeek-R1` | `DeepSeek-V4-Pro` |
| `DeepSeek-V3-0324` | `DeepSeek-V4-Flash` |
| `grok-3` / `grok-3-mini` | `grok-4` / `grok-4-1-fast-reasoning` |
| `claude-opus-4-1` | `claude-opus-4-8` |
| `Cohere-rerank-v3.5` | `Cohere-rerank-v4.0-pro`, `Cohere-rerank-v4.0-fast` |
| `tsuzumi-7b` | `tsuzumi2` |
| `mistral-document-ai-2505` | `mistral-document-ai-2512`, `mistral-ocr-4-0` |
| `gpt-4o` | `gpt-5.1` |

> **Why the column is often empty:** Microsoft declares the official replacement only
> **~90–120 days before** the retirement date, deliberately — *"declaring a replacement too early
> risks directing customers to a model that is no longer the best available option by the time they
> need to migrate"*
> ([lifecycle policy](https://learn.microsoft.com/azure/foundry/openai/concepts/model-retirements)).
> So for a model retiring in, say, 260 days, an empty **Replacement** / null `replacementConfig` is
> **normal**, not an error — go to step 2. Re-check this source on every run: once inside the
> 120-day window it will appear and **must override** an earlier researched choice.
>
> 💡 **Useful trick when the column is empty:** look at what a **sibling model of the same
> generation** points to. `gpt-4.1` has no declared replacement, but `gpt-4o` → `gpt-5.1` — strong
> evidence that `gpt-5.1` is the intended landing zone for that generation.

### 1b. Publisher-specific rules (non-OpenAI)

The decision rule is the same, but these differences change the risk and the effort:

| Publisher | Sold by | API surface | What to watch |
|---|---|---|---|
| Azure OpenAI | Azure | Chat Completions / Responses | 18-month GA lifecycle, 60-day notice, auto-upgrade on Standard SKUs |
| DeepSeek, Meta, Mistral, Cohere, xAI, MoonshotAI, Microsoft | Azure | Chat Completions (Foundry Models API) | successor usually in the same family; check the region table |
| **Anthropic** | Marketplace (partner) | **Messages API — not Chat Completions** | most Claude models sit in **Preview**; `temperature`/`top_k` often **unsupported**, `top_p` must be ≥ 0.99 |
| **Fireworks** | Marketplace (partner) | Chat Completions | **only 15 days' notice before retirement** — treat as always-urgent |
| Nixtla, NTT Data, StabilityAI | Marketplace (partner) | model-specific | niche models; the successor may be the only option |

Extra constraints that only apply to **partner/community** models:
- Deployment goes through **Azure Marketplace**: the subscription needs the `Microsoft.SaaS` /
  `MarketplaceOrdering` permissions, and CSP / student / credit-only subscriptions **cannot buy
  them**. Verify this before promising a substitute.
- **Country/region eligibility** is set by the provider, and differs from Azure region availability.
- Provider lifecycles can be **shorter than Azure's 18 months** (some are 12).

> **Prefer the same publisher.** A successor from the same publisher normally keeps the API contract,
> the SDK, the licensing and the data-residency story. **Switching publisher (e.g. Mistral → OpenAI,
> or anything → Anthropic) changes the API surface**, so it always means `refactor required = yes`
> and a larger Phase 3. Only cross publishers when the current one has no viable successor — and say
> so explicitly in the decision record.

### 2. Researched replacement (no official one yet)

Build a comparison table of every **GA** model in `model-catalog.json` for the region that clears the
**180-day supportability window**, then apply the criteria below **in order**.

Data sources for the comparison:
- **Catalog truth (any publisher)** — `model-catalog.json` / the
  [Models API](https://learn.microsoft.com/rest/api/aiservices/accountmanagement/models):
  `lifecycleStatus`, `deprecation.inference`, per-SKU `deprecationDate`, context window, modality.
  This is the only source that is guaranteed correct for **your** region and subscription.
- **Cost** — Azure retail prices via `https://prices.azure.com/api/retail/prices` (the price you are
  actually billed, all publishers). For OpenAI models the
  [OpenAI comparison](https://developers.openai.com/api/docs/models/compare) and
  [pricing](https://developers.openai.com/api/docs/pricing) pages give input / cached input / output
  per 1M tokens; for other publishers use the model card in the
  [Foundry model catalog](https://ai.azure.com/explore/models) or the publisher's own pricing page.
- **Speed & reasoning tier** — the *Speed* / *Reasoning* indicators on the OpenAI comparison page,
  the Foundry **model leaderboard**, or the publisher's model card.
- **Capability** — context window, max output tokens, modality, structured outputs, tool calling,
  streaming: from the catalog entry and
  [models sold by Azure](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure)
  / [models from partners](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-from-partners).

**Selection criteria, hard first:**

0. **Same publisher first (scope).** Search the retiring model's own publisher before anyone else:
   it preserves the API contract, SDK, licensing and data residency. Widen to other publishers only
   if none of its models qualifies, and flag `refactor required = yes`.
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
substitute: <model> <version>   (publisher: <same|CHANGED from X to Y>)
resolved from: microsoft_recommended | retirement_schedule_replacement | sibling_model_signal | researched
supportability: retires <date> (<N> days out, clears the 180-day guard)
cost: <cur $in/$out per 1M> -> <cand $in/$out per 1M>  => <±X%> per request at the app's token mix
speed: <current tier> -> <candidate tier> (reasoning: yes/no)
capability: context <A>->:<B>, structured outputs <y/n>, tool calling <y/n>
api surface: <unchanged | Chat Completions -> Messages API | ...>
marketplace: <n/a | SaaS purchase required, subscription eligible: yes/no>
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
| Assuming only OpenAI models have declared replacements | The retirement schedule lists a Replacement column for DeepSeek, xAI, Anthropic, Cohere, Mistral, NTT Data… too. |
| Switching publisher without saying so | It changes the API surface (e.g. Anthropic uses the Messages API), forces a refactor, and may need a Marketplace purchase the subscription cannot make. |
