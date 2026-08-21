"""
skills_engine.py

Everything about discovering, matching, and using skills lives here:

    discover_skills()   - reads skills/<slug>/SKILL.md (frontmatter + body)
    aroute_request()     - Agent matches a free-text request to a skill, or none
    agenerate_instances() - Agent fabricates `count` documents for the routed
                           domain, using the matched skill's instructions, or
                           a generic fallback if nothing matched

Merged from three previously separate files (skill discovery, routing,
generation) - they were small and tightly coupled around the same
"skills" concept, so one file is simpler to navigate than three.
"""

import asyncio
import os
from dataclasses import dataclass

import yaml
from andromeda import HumanMessage
from andromeda.core.agent import Agent

from config import MAX_CONCURRENT_GENERATIONS, get_agent, logger
from models import GeneratedClaimDocument, RouterDecision

SKILLS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "skills")
MAX_GENERATION_ATTEMPTS = 3  # retries when a required field is missing, before giving up


# =============================================================================
# Discovery - skills/<slug>/SKILL.md -> Skill
# =============================================================================

@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    instructions: str
    source_path: str
    required_fields: tuple[str, ...] = ()  # a HARD mandate: every generated document for this
    # skill must include a field with each of these labels (from the user's request or invented)
    # - declared in SKILL.md's frontmatter, enforced in code below, not just prompted for.


def _parse_skill_md(path: str) -> Skill:
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    if not text.startswith("---"):
        raise ValueError(f"{path} is missing YAML frontmatter (expected to start with '---')")

    _, frontmatter_raw, body = text.split("---", 2)
    frontmatter = yaml.safe_load(frontmatter_raw) or {}

    name = frontmatter.get("name")
    description = frontmatter.get("description")
    if not name or not description:
        raise ValueError(f"{path} frontmatter must include both 'name' and 'description'")

    required_fields = tuple(frontmatter.get("required_fields") or ())

    return Skill(
        name=name,
        description=description,
        instructions=body.strip(),
        source_path=path,
        required_fields=required_fields,
    )


def discover_skills(skills_dir: str = SKILLS_DIR) -> dict[str, Skill]:
    """Scans skills_dir/*/SKILL.md. Returns {} if the folder is missing or
    empty - never raises for "no skills yet", only for a malformed one
    that IS present (missing frontmatter/fields)."""
    skills: dict[str, Skill] = {}
    if not os.path.isdir(skills_dir):
        return skills

    for entry in sorted(os.listdir(skills_dir)):
        skill_md_path = os.path.join(skills_dir, entry, "SKILL.md")
        if os.path.isfile(skill_md_path):
            skill = _parse_skill_md(skill_md_path)
            skills[skill.name] = skill

    return skills


SKILLS = discover_skills()


# =============================================================================
# Routing - free text -> (matched_skill | None, domain_label, count, notes)
# =============================================================================

def _catalog_text() -> str:
    if not SKILLS:
        return "(no skills are currently defined - always set matched_skill to null)"
    return "\n".join(f'- "{s.name}": {s.description}' for s in SKILLS.values())


def _build_router_prompt() -> str:
    return f"""You route a user's request for dummy/synthetic claim-document PDFs against a \
catalog of available skills. Each skill knows how to generate one specific kind of document.

Available skills:
{_catalog_text()}

Read the user's request and decide:
- matched_skill: the exact "name" of the single best-matching skill above, or null if none of
  them genuinely fit the request - do not force a bad match just to pick something.
- domain_label: a short human label for what kind of document this is either way (e.g.
  "Home Insurance Claim"), even when matched_skill is null - infer it from the request.
- count: how many documents they want (default 1 if not stated). Never exceed 5.
- notes: anything specific they asked for that generation should honor - a name, an amount
  range, a status, a scenario detail. Leave empty if nothing specific was said."""


def build_router_agent() -> Agent:
    return get_agent(name="ROUTER_AGENT", prompt=_build_router_prompt(), response_format=RouterDecision)


async def aroute_request(user_request: str, agent: Agent | None = None) -> RouterDecision:
    agent = agent or build_router_agent()
    result = await agent.ainvoke([HumanMessage(content=user_request)])
    return result if isinstance(result, RouterDecision) else RouterDecision.model_validate(result)


# =============================================================================
# Generation - (matched_skill | None, domain_label, count, notes) -> documents
# =============================================================================

# Shared system-level contract every domain's prompt gets, regardless of
# whether a skill matched - kept out of SKILL.md files on purpose, since
# it's about the output interface, not domain expertise.
OUTPUT_CONTRACT = """You produce entirely SYNTHETIC dummy claim documents for software testing. \
When you invent details yourself, never invent a real person's name, a real company, or a real \
identifier of any kind.

EXCEPTION: if the user's message gives you a specific name, amount, status, or other detail to \
use (see "Specific request from the user" below, if present), use exactly that value rather than \
substituting your own - the user supplying a placeholder value for their own test document is not \
the same as you fabricating one, and it must be honored verbatim.

Return your answer shaped as a claim document:
- document_title: a short title for this document (e.g. "Medical Claim Summary")
- organization_name: the (fictional) insurer or organization issuing this document
- claim_number: a realistic-looking claim ID appropriate for this domain
- sections: a list of sections. Each section is EITHER:
    - a key-value section: a "heading" plus "fields" (a list of {label, value} pairs) - for
      scalar information like names, dates, or policy numbers, or
    - a table section: a "heading" plus "table_headers" and "table_rows" - for repeating line
      items like procedures, damages, or payments.
  Leave "fields" empty for a table section, and leave "table_headers"/"table_rows" empty for a
  key-value section - never populate both on the same section.
- summary_note: an optional one-line closing note (e.g. a totals recap), or leave it blank.

Follow the domain-specific instructions below for what fields and rules apply."""


def _build_prompt(domain_label: str, matched_skill_name: str | None) -> str:
    if matched_skill_name and matched_skill_name in SKILLS:
        skill = SKILLS[matched_skill_name]
        domain_instructions = skill.instructions
        if skill.required_fields:
            domain_instructions += (
                "\n\n## Required fields (mandatory)\n\nThis document MUST include a key-value "
                "field for each of the following, in addition to anything else you add: "
                + ", ".join(skill.required_fields)
                + ". Fill each from the user's request if they specified it, otherwise invent a "
                "plausible synthetic value - never omit one of these."
            )
    else:
        domain_instructions = (
            f'No specific skill is defined yet for the "{domain_label}" domain. Use your best '
            f"judgment to invent a plausible, realistic set of fields and typical line items for "
            f"this kind of claim/document, consistent with how such documents usually look."
        )
    return f"{OUTPUT_CONTRACT}\n\n---\n\n{domain_instructions}"


def _missing_required_fields(document: GeneratedClaimDocument, required_fields: tuple[str, ...]) -> list[str]:
    """The actual enforcement - prompt text alone is only a request, this
    is the hard check. Compares normalized (trimmed, lowercased) field
    labels across every key-value section against the skill's mandate."""
    if not required_fields:
        return []
    present = {
        field.label.strip().lower()
        for section in document.sections
        for field in section.fields
    }
    return [rf for rf in required_fields if rf.strip().lower() not in present]


def build_generation_agent(domain_label: str, matched_skill_name: str | None) -> Agent:
    agent_name = f"{(matched_skill_name or domain_label).upper().replace(' ', '_')}_GENERATOR"
    return get_agent(
        name=agent_name,
        prompt=_build_prompt(domain_label, matched_skill_name),
        response_format=GeneratedClaimDocument,
    )


async def _generate_one(
    domain_label: str,
    notes: str,
    agent: Agent,
    index: int,
    semaphore: asyncio.Semaphore,
    required_fields: tuple[str, ...] = (),
) -> GeneratedClaimDocument:
    async with semaphore:
        user_message = (
            f"Generate one synthetic {domain_label} document (instance #{index + 1})."
            + (f" Specific request from the user: {notes}" if notes else "")
        )
        messages = [HumanMessage(content=user_message)]

        document = None
        missing: list[str] = []
        for attempt in range(1, MAX_GENERATION_ATTEMPTS + 1):
            result = await agent.ainvoke(messages)
            document = result if isinstance(result, GeneratedClaimDocument) else GeneratedClaimDocument.model_validate(result)

            missing = _missing_required_fields(document, required_fields)
            if not missing:
                return document

            messages.append(
                HumanMessage(
                    content=(
                        f"Your previous response was missing these mandatory required fields: "
                        f"{', '.join(missing)}. Regenerate the full document, keeping everything "
                        f"you already produced, but adding a field for each missing one with a "
                        f"realistic value."
                    )
                )
            )
            logger.warning(
                f"[generate] {domain_label} instance #{index + 1} attempt {attempt}/"
                f"{MAX_GENERATION_ATTEMPTS} missing required fields: {missing}"
            )

        # Exhausted retries - hand back the last attempt rather than failing the whole
        # request (a document missing a couple of mandatory fields is still useful dummy
        # data), but never silently: the gap is logged for every instance that hits this.
        logger.warning(
            f"[generate] {domain_label} instance #{index + 1} still missing required fields "
            f"after {MAX_GENERATION_ATTEMPTS} attempts: {missing}"
        )
        return document


async def agenerate_instances(
    domain_label: str,
    matched_skill_name: str | None,
    count: int,
    notes: str = "",
    agent: Agent | None = None,
) -> list[GeneratedClaimDocument]:
    agent = agent or build_generation_agent(domain_label, matched_skill_name)
    required_fields = SKILLS[matched_skill_name].required_fields if matched_skill_name in SKILLS else ()
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_GENERATIONS)
    return await asyncio.gather(
        *(_generate_one(domain_label, notes, agent, i, semaphore, required_fields) for i in range(count))
    )
