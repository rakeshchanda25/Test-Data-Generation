"""
Renders real PDFs (no LLM/agent involved anywhere in this file) through
the one generic renderer and verifies the actual extracted text - a
genuine correctness check on the reportlab layout, not just "a file
exists". Also proves the renderer works for a domain with NO matching
skill (the fallback case), since it only depends on the generic
GeneratedClaimDocument shape, never on a domain-specific schema.
"""

from pypdf import PdfReader

from models import ClaimField, ClaimSection, GeneratedClaimDocument
from pdf_renderer import render_pdf


def _extract_text(path) -> str:
    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() for page in reader.pages)


def test_medical_document_pdf_contains_all_key_fields(tmp_path, sample_medical_document):
    out = tmp_path / "medical.pdf"
    render_pdf(sample_medical_document, str(out))

    assert out.exists() and out.stat().st_size > 0
    text = _extract_text(out)

    assert "MC-2024-00417" in text
    assert "Jordan Rivera" in text
    assert "SYNTHETICCARE INSURANCE" in text  # letterhead band renders it upper-case by design
    assert "99213" in text
    assert "$250.00" in text
    assert "$650.00" in text  # from summary_note
    assert "SYNTHETIC / DUMMY DATA" in text


def test_renderer_handles_a_document_with_no_matching_skill(tmp_path):
    # Simulates the fallback path: no SKILL.md exists for "Home Insurance
    # Claim", but the model still produced a valid GeneratedClaimDocument,
    # and the SAME generic renderer must handle it with zero domain-specific
    # code - this is the whole point of the generic schema.
    document = GeneratedClaimDocument(
        document_title="Home Insurance Claim Summary",
        organization_name="SyntheticHome Mutual",
        claim_number="HC-2024-00111",
        sections=[
            ClaimSection(
                heading="Property Information",
                fields=[
                    ClaimField(label="Property Address", value="123 Fictional Ln, Springfield"),
                    ClaimField(label="Peril", value="Water damage"),
                ],
            ),
        ],
        summary_note="Estimated damage: $12,000.00",
    )

    out = tmp_path / "home.pdf"
    render_pdf(document, str(out))

    assert out.exists() and out.stat().st_size > 0
    text = _extract_text(out)
    assert "HC-2024-00111" in text
    assert "Water damage" in text
    assert "SYNTHETIC / DUMMY DATA" in text


def test_every_rendered_pdf_disclaims_synthetic_data(tmp_path, sample_medical_document):
    """The disclaimer is enforced by build_document() itself - checking it
    here as a hard requirement given what these documents could otherwise
    be mistaken for."""
    out = tmp_path / "medical.pdf"
    render_pdf(sample_medical_document, str(out))
    text = _extract_text(out)
    assert "SYNTHETIC" in text.upper()
    assert "not a real claim" in text
