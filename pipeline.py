"""
pipeline.py

Wires the whole thing into one Andromeda WorkflowBuilder: a free-text
request in, N rendered dummy claim PDFs out.

    route     - Agent matches the request against the SKILL.md catalog
                (or reports no match), returns (matched_skill, domain_label, count, notes)
    generate  - Agent fabricates `count` validated dummy data instances,
                using the matched skill's instructions or a generic fallback
    render    - deterministic, no LLM: each instance -> one PDF on disk

route/generate are async (Agent.ainvoke under the hood); render is plain
sync (reportlab) - WorkflowBuilder runs both kinds of step in the same
graph via aexecute().
"""

import os
import re
import uuid

from andromeda.core.workflow import WorkflowBuilder

from config import PATH_OUTPUT, logger
from pdf_renderer import render_pdf
from skills_engine import agenerate_instances, aroute_request


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return slug or "document"


async def step_route(state: dict) -> dict:
    decision = await aroute_request(state["user_request"])
    logger.info(
        f"[router] '{state['user_request']}' -> skill={decision.matched_skill or 'NONE (fallback)'} "
        f"domain={decision.domain_label!r} count={decision.count} notes={decision.notes!r}"
    )
    return {
        "matched_skill": decision.matched_skill,
        "domain_label": decision.domain_label,
        "count": decision.count,
        "notes": decision.notes,
    }


async def step_generate(state: dict) -> dict:
    instances = await agenerate_instances(
        state["domain_label"], state["matched_skill"], state["count"], state["notes"]
    )
    logger.info(f"[generate] produced {len(instances)} '{state['domain_label']}' instance(s)")
    return {"instances": instances}


def step_render(state: dict) -> dict:
    slug = _slugify(state["matched_skill"] or state["domain_label"])
    output_paths = []

    for instance in state["instances"]:
        file_name = f"{slug}_{instance.claim_number}_{uuid.uuid4().hex[:6]}.pdf"
        output_path = os.path.join(PATH_OUTPUT, file_name)
        render_pdf(instance, output_path)
        output_paths.append(output_path)
        logger.info(f"[render] wrote {output_path}")

    return {"output_paths": output_paths}


def build_pipeline() -> WorkflowBuilder:
    pipeline = WorkflowBuilder(name="ClaimDocGenPipeline")
    (
        pipeline
        .start("route").run(step_route)
        .then("generate").run(step_generate)
        .finish("render").run(step_render)
    )
    return pipeline


async def agenerate_from_request(user_request: str) -> list[str]:
    pipeline = build_pipeline()
    result = await pipeline.aexecute(state={"user_request": user_request})
    return result["output_paths"]
