"""
models.py

RouterDecision (router.py's output: which skill matched, or none) and
GeneratedClaimDocument (data_generator.py's output: one domain-agnostic
document shape every skill - and the no-skill-matched fallback - produces).
Because the schema is generic (sections of either key-value fields or a
table), pdf_renderer.py needs no per-domain code at all - a SKILL.md
never has to define a schema or a layout, only content rules.
"""

from pydantic import BaseModel, Field


class RouterDecision(BaseModel):
    matched_skill: str | None = None   # a Skill's `name`, or None if nothing in the catalog fits
    domain_label: str                   # human label for the requested domain either way
    count: int = Field(ge=1, le=5, default=1)
    notes: str = ""  # anything specific the user asked for (a name, an amount range, a status)


class ClaimField(BaseModel):
    label: str
    value: str


class ClaimSection(BaseModel):
    """Either a key-value block (fields populated) or a table (table_headers
    + table_rows populated) - never both, the renderer picks based on
    which is non-empty."""
    heading: str
    fields: list[ClaimField] = Field(default_factory=list)
    table_headers: list[str] = Field(default_factory=list)
    table_rows: list[list[str]] = Field(default_factory=list)


class GeneratedClaimDocument(BaseModel):
    document_title: str
    organization_name: str
    claim_number: str
    sections: list[ClaimSection]
    summary_note: str = ""
