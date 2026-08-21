# ClaimDocGen

Backend-only CLI that generates realistic-looking, entirely **synthetic**
claim PDFs — medical, auto insurance, and life insurance — for testing
document-processing pipelines (like the [POC](../POC) project in this repo)
without needing real data. Describe what you want in plain English; an
Andromeda `Agent` matches it against a catalog of **real `SKILL.md` files**
(same shape as Claude/OpenAI-style Agent Skills — YAML frontmatter +
markdown instructions, not hardcoded Python), another `Agent` fabricates
the data, and a deterministic `reportlab` renderer turns it into a PDF
with a proper letterhead, boxed sections, and gridded tables — not a bare
list of key/value pairs.

Built entirely on the [Andromeda](../andromeda) framework, same as `../POC`.
All models run locally via Ollama.

---

## 1. How it works

```
"2 medical claim PDFs with high billed amounts"
              │
              ▼
     [route]   Agent matches the request against skills/*/SKILL.md,
                or reports no match (never forces a bad fit)
              │
              ▼
   [generate]  Agent fabricates `count` validated dummy documents -
                using the matched skill's instructions, or a generic
                fallback prompt if nothing matched
              │
              ▼
     [render]  deterministic reportlab layout -> PDF file(s) on disk
              │  (no LLM involved in this step at all)
              ▼
        Output/*.pdf
```

Wired as one `WorkflowBuilder("ClaimDocGenPipeline")` in `pipeline.py`.
`route`/`generate` are async (`Agent.ainvoke`); `render` is plain sync
(`reportlab`) — WorkflowBuilder runs both in the same graph.

**Skills are real `SKILL.md` files**, not Python:
```
skills/medical_claim/SKILL.md
skills/auto_insurance_claim/SKILL.md
skills/life_insurance_claim/SKILL.md
```
Each one is YAML frontmatter (`name`, `description` — the description is
what the router matches against) plus a markdown body of domain-specific
generation rules — what fields a document needs, formatting rules,
nothing about output format or PDF layout (that's a shared system-level
contract, not domain content). **Adding a new domain is writing one new
`SKILL.md` — no Python changes anywhere.**

**Unmatched domains still work.** If the router can't find a good match
(e.g. "home insurance claim" with no `home_insurance_claim` skill defined
yet), it says so explicitly (`matched_skill: null`) instead of forcing a
bad fit, and generation falls back to a generic prompt that lets the model
invent plausible fields for that domain on its own. Nothing errors out —
"not defined yet" just means less-tailored output, not no output.

---

## 2. Prerequisites

```bash
pip install reportlab pypdf pyyaml
```
Plus Andromeda's own dependencies (`langchain`, `langgraph`, `pydantic`,
`langchain-litellm`, etc. — see `../andromeda`).

**Ollama**, running locally with:
```bash
ollama pull gpt-oss:20b
```
(same model `../POC` uses; `config.GEN_MODEL` if you want to swap it.)

---

## 3. How to run

```bash
cd ClaimDocGen
python main.py
```

```
Request> 2 medical claim PDFs with high billed amounts
Request> an auto insurance claim for a rear-end collision
Request> 3 life insurance claims, all denied
```

Type `quit` to exit. Output PDFs land in `Output/`, named
`<skill-or-domain>_<claim_number>_<random suffix>.pdf`.

### Running the tests
```bash
cd ClaimDocGen
pytest
```
22 tests, no live Ollama required — routing/generation are mocked with a
stub `Agent`, skill discovery reads the real `SKILL.md` files on disk, and
the PDF-rendering tests are real: they render an actual PDF and assert on
its extracted text (via `pypdf`), not just that a file exists.

---

## 4. Folder structure

```
ClaimDocGen/
  config.py              <- paths, get_agent()/logger (same shape as ../POC/config.py)
  models.py                <- RouterDecision + the generic GeneratedClaimDocument schema
  skills_engine.py           <- discover SKILL.md files, route a request, generate documents
  pdf_renderer.py              <- ONE generic renderer: letterhead, boxed sections, gridded tables
  pipeline.py                    <- WorkflowBuilder wiring route -> generate -> render
  main.py                          <- THE ENTRYPOINT - CLI loop
  skills/
    medical_claim/SKILL.md
    auto_insurance_claim/SKILL.md
    life_insurance_claim/SKILL.md
  Output/                            <- generated PDFs + claimdocgen.log land here
  testCases/                          <- pytest suite (asyncio, mocked Agents + real PDF rendering)
```

Six Python files total (down from nine in an earlier pass) — discovery,
routing, and generation all live together in `skills_engine.py` since
they're small and tightly coupled around the same "skills" concept;
letterhead/section/table drawing all live together in `pdf_renderer.py`
since rendering is one concern end to end.

---

## 5. Writing a new SKILL.md

Nothing outside `skills/` hardcodes a domain — write a new file at
`skills/<your_domain>/SKILL.md`:

```markdown
---
name: home_insurance_claim
description: Generate a synthetic home/property insurance claim document — a peril, damage assessment, and payout. Use for requests mentioning home insurance, property claim, fire, flood, theft, homeowner.
---

# Home Insurance Claim

You are fabricating a synthetic home insurance claim for software testing.
Every policyholder and insurer must be fictional.

## What this document needs
- Policyholder info: name, policy number, insurer, property address, claim status.
- Incident details: peril (fire/water/theft/etc.), date, description, adjuster name.
- Financial summary: damage estimate, deductible, claim amount.

## Rules
- Dates in MM/DD/YYYY.
- Vary the peril and claim status realistically across requests.
```

That's it — the router picks it up automatically (matched by its
`description`), and generation uses its instructions verbatim, with no
schema or layout code to write; both are already generic.

---

## 6. Design notes

- **Realistic layout, not a data dump.** `pdf_renderer.py` draws a
  colored letterhead band (insurer name + "CLAIM DOCUMENT" + reference
  number) directly on the canvas via `SimpleDocTemplate(onFirstPage=...,
  onLaterPages=...)`, wraps each section in a bordered box with a shaded
  title bar, and adds a footer rule with a page number and a generation
  timestamp — built to read like an actual claim form, not a bare table.
- **The disclaimer is non-negotiable.** Every rendered PDF ends with
  "SYNTHETIC / DUMMY DATA — generated for software testing purposes
  only. This is not a real claim, insurer, or individual." — enforced in
  `pdf_renderer.render_pdf`, so no skill can omit it, and every generation
  prompt instructs the model to never use a real person's or company's
  name.
- **Generic output schema, not a schema per domain.** `GeneratedClaimDocument`
  (title, organization, claim number, a list of sections that are either
  key-value or a table, an optional summary note) is domain-agnostic —
  this is what lets a `SKILL.md` be pure markdown with zero Pydantic
  classes or layout code, and what lets the no-skill-matched fallback
  render through the exact same code path as a matched skill.
- **Data generation uses temperature 0.7** (`config.get_agent`), unlike
  `../POC`'s extraction/scoring agents which use 0 — here we *want*
  variety across multiple generated instances, not determinism.
- **Bounded concurrency.** Generating `count > 1` instances fans out
  concurrently via `asyncio.gather`, capped at
  `MAX_CONCURRENT_GENERATIONS = 4` in-flight requests, same pattern
  `../POC/file_structuring.py` uses.
- **Structured output everywhere.** Both routing and generation use
  `Agent(response_format=<PydanticModel>)` — replies come back as
  validated Pydantic instances directly, no manual JSON parsing, same
  mechanism `../POC` uses for its structuring step.
