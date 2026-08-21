"""
Covers skills_engine.py's three concerns: discovery (real, reads the
actual SKILL.md files), routing (mocked Agent), and generation (mocked
Agent). Merged into one file since the source module they test is one
file too.
"""

import pytest

from models import RouterDecision
from skills_engine import _build_prompt, _build_router_prompt, agenerate_instances, aroute_request, discover_skills
from testCases.conftest import StubAgent


# =============================================================================
# Discovery
# =============================================================================

def test_discovers_all_three_shipped_skills():
    skills = discover_skills()
    assert set(skills.keys()) == {"medical_claim", "auto_insurance_claim", "life_insurance_claim"}


def test_each_skill_has_a_description_and_nonempty_instructions():
    skills = discover_skills()
    for name, skill in skills.items():
        assert skill.name == name
        assert skill.description.strip()
        assert skill.instructions.strip()
        assert skill.source_path.endswith("SKILL.md")


def test_medical_claim_description_mentions_its_trigger_domain():
    skills = discover_skills()
    assert "medical" in skills["medical_claim"].description.lower()


def test_missing_skills_dir_returns_empty_not_an_error(tmp_path):
    skills = discover_skills(skills_dir=str(tmp_path / "does_not_exist"))
    assert skills == {}


def test_skill_with_missing_frontmatter_field_raises(tmp_path):
    skill_dir = tmp_path / "broken_skill"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text("---\nname: broken_skill\n---\n\nNo description was set above.")

    with pytest.raises(ValueError, match="must include both"):
        discover_skills(skills_dir=str(tmp_path))


# =============================================================================
# Routing
# =============================================================================

@pytest.mark.asyncio
async def test_aroute_request_returns_the_structured_decision():
    decision = RouterDecision(matched_skill="medical_claim", domain_label="Medical Claim", count=2, notes="high billed amounts")
    agent = StubAgent([decision])

    result = await aroute_request("give me 2 medical claim PDFs with high billed amounts", agent=agent)

    assert result == decision
    assert result.matched_skill == "medical_claim"
    assert result.count == 2


@pytest.mark.asyncio
async def test_aroute_request_allows_no_match():
    # The router must be able to say "nothing in the catalog fits" rather
    # than forcing a bad match - that's what lets the generic fallback in
    # generation kick in.
    decision = RouterDecision(matched_skill=None, domain_label="Home Insurance Claim", count=1, notes="")
    agent = StubAgent([decision])

    result = await aroute_request("generate a home insurance claim", agent=agent)

    assert result.matched_skill is None
    assert result.domain_label == "Home Insurance Claim"


@pytest.mark.asyncio
async def test_aroute_request_coerces_a_plain_dict_response():
    agent = StubAgent([{"matched_skill": "auto_insurance_claim", "domain_label": "Auto Insurance Claim", "count": 1, "notes": ""}])

    result = await aroute_request("an auto insurance claim", agent=agent)

    assert isinstance(result, RouterDecision)
    assert result.matched_skill == "auto_insurance_claim"


@pytest.mark.asyncio
async def test_aroute_request_sends_the_users_exact_text():
    agent = StubAgent([RouterDecision(matched_skill="life_insurance_claim", domain_label="Life Insurance Claim", count=1, notes="")])

    await aroute_request("3 life insurance claims, all denied", agent=agent)

    assert agent.calls[0][0].content == "3 life insurance claims, all denied"


def test_router_prompt_lists_every_shipped_skill_by_name():
    prompt = _build_router_prompt()
    for name in ("medical_claim", "auto_insurance_claim", "life_insurance_claim"):
        assert name in prompt


# =============================================================================
# Generation
# =============================================================================

@pytest.mark.asyncio
async def test_agenerate_instances_returns_one_instance_per_count(sample_medical_document):
    agent = StubAgent([sample_medical_document])

    instances = await agenerate_instances("Medical Claim", "medical_claim", count=1, notes="", agent=agent)

    assert len(instances) == 1
    assert instances[0] == sample_medical_document


@pytest.mark.asyncio
async def test_agenerate_instances_fans_out_concurrently_for_multiple_count(sample_medical_document):
    second = sample_medical_document.model_copy(update={"claim_number": "MC-2024-00999"})
    agent = StubAgent([sample_medical_document, second])

    instances = await agenerate_instances("Medical Claim", "medical_claim", count=2, notes="", agent=agent)

    claim_numbers = {i.claim_number for i in instances}
    assert len(instances) == 2
    assert claim_numbers == {"MC-2024-00417", "MC-2024-00999"}
    assert len(agent.calls) == 2


@pytest.mark.asyncio
async def test_agenerate_instances_includes_notes_in_the_prompt_when_given(sample_medical_document):
    agent = StubAgent([sample_medical_document])

    await agenerate_instances("Medical Claim", "medical_claim", count=1, notes="high billed amounts", agent=agent)

    sent_text = agent.calls[0][0].content
    assert "high billed amounts" in sent_text


@pytest.mark.asyncio
async def test_agenerate_instances_coerces_a_plain_dict_response(sample_medical_document):
    agent = StubAgent([sample_medical_document.model_dump()])

    instances = await agenerate_instances("Medical Claim", "medical_claim", count=1, notes="", agent=agent)

    assert instances[0].claim_number == "MC-2024-00417"


def test_output_contract_instructs_the_model_to_honor_user_supplied_values():
    # This is the fix for a real gap: the contract's "never invent a real
    # name" rule must not silently override a name/detail the USER
    # explicitly asked for in their request.
    from skills_engine import OUTPUT_CONTRACT

    assert "EXCEPTION" in OUTPUT_CONTRACT
    assert "honored verbatim" in OUTPUT_CONTRACT or "use exactly that value" in OUTPUT_CONTRACT


def test_build_prompt_uses_the_matched_skills_instructions():
    prompt = _build_prompt("Medical Claim", "medical_claim")
    assert "ICD-10" in prompt  # from skills/medical_claim/SKILL.md
    assert "No specific skill is defined" not in prompt


def test_build_prompt_falls_back_when_no_skill_matched():
    # The core "not defined yet -> still generates something" requirement:
    # an unmatched domain still produces a usable prompt, not an error.
    prompt = _build_prompt("Home Insurance Claim", None)
    assert "No specific skill is defined yet" in prompt
    assert "Home Insurance Claim" in prompt


def test_build_prompt_falls_back_for_an_unknown_skill_name():
    prompt = _build_prompt("Something Else", "not_a_real_skill")
    assert "No specific skill is defined yet" in prompt
