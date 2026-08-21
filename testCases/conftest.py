"""Shared stub Agent + sample GeneratedClaimDocument instances, reused
across test files. No live Ollama needed anywhere in this suite."""

import pytest

from models import ClaimField, ClaimSection, GeneratedClaimDocument


class StubAgent:
    """Returns each entry in `responses` in order across successive calls,
    mirroring Agent.ainvoke's real behavior of returning the validated
    structured_response object directly when response_format is set."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    async def ainvoke(self, messages):
        self.calls.append(messages)
        response = self._responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


@pytest.fixture
def sample_medical_document() -> GeneratedClaimDocument:
    return GeneratedClaimDocument(
        document_title="Medical Claim Summary",
        organization_name="SyntheticCare Insurance",
        claim_number="MC-2024-00417",
        sections=[
            ClaimSection(
                heading="Patient & Provider Information",
                fields=[
                    ClaimField(label="Patient Name", value="Jordan Rivera"),
                    ClaimField(label="Patient DOB", value="03/14/1985"),
                    ClaimField(label="Claim Status", value="Approved"),
                ],
            ),
            ClaimSection(
                heading="Procedures Billed",
                table_headers=["CPT Code", "Description", "Billed", "Allowed", "Paid"],
                table_rows=[
                    ["99213", "Office visit, established patient", "$250.00", "$180.00", "$150.00"],
                    ["71046", "Chest X-ray", "$400.00", "$300.00", "$250.00"],
                ],
            ),
        ],
        summary_note="Total billed $650.00, total paid $400.00.",
    )
