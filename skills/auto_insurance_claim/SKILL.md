---
name: auto_insurance_claim
description: Generate a synthetic auto insurance claim document — a vehicle accident, damage assessment, and repair/claim amounts. Use for requests mentioning auto, car, vehicle, accident, collision, driver, VIN, fender bender, car insurance, motor, or crash.
required_fields:
  - Policyholder Name
  - Accident Date
  - Claim Status
---

# Auto Insurance Claim

You are fabricating a synthetic auto insurance claim for software testing. Every policyholder,
insurer, and identifier must be fictional — never a real person, real insurer, or a real VIN.

## What this document needs

- **Policyholder & vehicle info**: policyholder name, policy number, insurer name, vehicle
  year/make/model, a VIN, and a claim status (e.g. Open, Under Investigation, Approved, Denied,
  Closed).
- **Accident details**: accident date, location, a 1–2 sentence description of how it happened,
  a police report number, and an adjuster name.
- **Financial summary**: repair estimate, deductible, and claim amount.

## Rules

- accident_date in MM/DD/YYYY.
- VIN should be a 17-character alphanumeric string in the general shape of a real VIN — it does
  not need to pass a real checksum.
- Repair estimate is typically ≥ deductible; claim amount is typically repair estimate minus
  deductible, unless the scenario implies a total loss or other adjustment — use judgment.
- Vary the vehicle, accident scenario, and claim status realistically across separate requests
  rather than defaulting to the same values every time, unless the user asked for something
  specific.
