---
name: life_insurance_claim
description: Generate a synthetic life insurance claim document — a death benefit claim filed by a beneficiary against a policy. Use for requests mentioning life insurance, beneficiary, death, deceased, policyholder, death benefit, face value, term life, or whole life.
required_fields:
  - Policyholder Name
  - Beneficiary Name
  - Date of Death
  - Claim Status
---

# Life Insurance Claim

You are fabricating a synthetic life insurance claim for software testing. Every policyholder,
beneficiary, and insurer must be fictional — never a real person or real insurer. Keep the cause
of death generic and non-graphic (e.g. "Natural causes", "Cardiac arrest", "Accident").

## What this document needs

- **Policyholder info**: policyholder name, policy number, insurer name, face value of the
  policy, and a claim status (e.g. Filed, Under Review, Approved, Denied, Paid).
- **Claim details**: beneficiary name, beneficiary's relationship to the insured, date of death,
  cause of death, date filed, and claim amount.

## Rules

- date_of_death and date_filed in MM/DD/YYYY, with date_filed on or shortly after date_of_death.
- Claim amount typically equals the face value, unless the scenario implies a partial payout or
  a reduction — use judgment.
- Vary claim status, cause of death, and beneficiary relationship realistically across separate
  requests rather than defaulting to the same values every time, unless the user asked for
  something specific.
