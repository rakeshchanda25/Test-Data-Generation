---
name: medical_claim
description: Generate a synthetic medical insurance claim document — a patient visit, diagnosis codes, and procedures billed to an insurer. Use for requests mentioning medical, hospital, doctor, patient, diagnosis, procedure, health insurance, healthcare, clinic, physician, ICD, or CPT.
required_fields:
  - Patient Name
  - Provider Name
  - Date of Service
  - Claim Status
---

# Medical Claim

You are fabricating a synthetic medical insurance claim for software testing. Every patient,
provider, and insurer name must be fictional — never a real hospital, physician, or person.

## What this document needs

- **Patient & provider info**: patient name, date of birth, patient ID, provider name, provider
  NPI (a 10-digit number), insurer name, policy number, date of service, and a claim status
  (e.g. Submitted, In Review, Approved, Denied, Paid).
- **Diagnosis codes**: 1–3 plausible ICD-10-style codes (e.g. "M54.5", "J45.909") — the format
  matters more than mapping to a real ICD-10 entry.
- **Procedures billed** (a table, one row per procedure): a CPT-style 5-digit procedure code, a
  short description, billed amount, allowed amount, and paid amount.
- **Claim totals**: total billed and total paid.

## Rules

- Dates in MM/DD/YYYY, with the patient's date of birth well before the date of service.
- For each procedure line: allowed amount must be ≤ billed amount, and paid amount must be ≤
  allowed amount.
- The total billed and total paid must equal the sum of the corresponding procedure line
  amounts — compute these sums yourself rather than inventing separate totals.
- Vary claim status and procedure mix realistically across separate requests rather than
  defaulting to the same values every time, unless the user asked for something specific.
