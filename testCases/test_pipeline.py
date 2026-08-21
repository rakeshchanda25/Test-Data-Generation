"""
Full end-to-end pipeline test: route -> generate -> render, through the
real WorkflowBuilder graph. route/generate are monkeypatched (no live
Ollama needed); render is the real reportlab path, writing actual PDFs
to a temp Output dir.
"""

import os

import pytest

import pipeline
from models import RouterDecision


@pytest.mark.asyncio
async def test_full_pipeline_produces_one_pdf_per_requested_count(tmp_path, monkeypatch, sample_medical_document):
    monkeypatch.setattr(pipeline, "PATH_OUTPUT", str(tmp_path))

    async def fake_route(user_request):
        return RouterDecision(matched_skill="medical_claim", domain_label="Medical Claim", count=2, notes="")

    second = sample_medical_document.model_copy(update={"claim_number": "MC-2024-00999"})

    async def fake_generate(domain_label, matched_skill, count, notes):
        return [sample_medical_document, second]

    monkeypatch.setattr(pipeline, "aroute_request", fake_route)
    monkeypatch.setattr(pipeline, "agenerate_instances", fake_generate)

    output_paths = await pipeline.agenerate_from_request("2 medical claim PDFs")

    assert len(output_paths) == 2
    for path in output_paths:
        assert path.startswith(str(tmp_path))
        assert path.endswith(".pdf")
        assert os.path.exists(path)
        assert os.path.getsize(path) > 0


@pytest.mark.asyncio
async def test_full_pipeline_falls_back_when_no_skill_matches(tmp_path, monkeypatch):
    from models import ClaimField, ClaimSection, GeneratedClaimDocument

    monkeypatch.setattr(pipeline, "PATH_OUTPUT", str(tmp_path))

    async def fake_route(user_request):
        return RouterDecision(matched_skill=None, domain_label="Home Insurance Claim", count=1, notes="")

    fallback_doc = GeneratedClaimDocument(
        document_title="Home Insurance Claim Summary",
        organization_name="SyntheticHome Mutual",
        claim_number="HC-2024-00111",
        sections=[ClaimSection(heading="Property", fields=[ClaimField(label="Peril", value="Fire")])],
    )

    async def fake_generate(domain_label, matched_skill, count, notes):
        assert matched_skill is None
        assert domain_label == "Home Insurance Claim"
        return [fallback_doc]

    monkeypatch.setattr(pipeline, "aroute_request", fake_route)
    monkeypatch.setattr(pipeline, "agenerate_instances", fake_generate)

    output_paths = await pipeline.agenerate_from_request("a home insurance claim")

    assert len(output_paths) == 1
    assert "home_insurance_claim" in output_paths[0]
    assert os.path.exists(output_paths[0])
