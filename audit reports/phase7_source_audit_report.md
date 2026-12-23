# Phase 7 — Source Audit Report: Admission, Vacancy & Regulatory Datasets

> [!NOTE]
> **Audit Objective**: Comprehensive verification of the five core Tamil Nadu nursing admission and vacancy datasets prior to unified candidate collection ingestion (`tnnmc_knowledge_base_production_v2`).

---

## 1. Executive Summary & Verification Matrix

| Dataset | Source Document / Authority | Academic Session & Round | Record Count | Key Fields Verified | Verification Status |
| :--- | :--- | :---: | :---: | :--- | :---: |
| **`BSC_NURSING_R1_VACANCY.json`** | Health & Family Welfare Dept, TN (Selection Committee, DME) | 2026–2027 (Round 1) | 6 college batches (12 colleges total) | 510 total vacancies (459 Female, 51 Male across 6 Govt Colleges) | **VERIFIED (100% Consistent)** |
| **`BSC_NURSING_R2_VACANCY.json`** | Health & Family Welfare Dept, TN (Selection Committee, DME) | 2026–2027 (Round 2) | 179 college batches (357 colleges total) | 10,216 vacancies (69 Govt, 10,147 Self-Financing across 4 sections) | **VERIFIED (100% Consistent)** |
| **`BSC_NURSING_COLLEGE_ALLOTMENT.json`** | Directorate of Medical Education & Research, Chennai | 2026–2027 (Post-Counselling) | 390 college-course entries | Community quotas (OC, BC, BCM, MBC&DNC, SC, SCA, ST), min/max marks & ranks | **VERIFIED (Clean Cutoffs)** |
| **`counselling_schedule.json`** | Selection Committee, Directorate of Medical Education & Research | 2026–2027 (Rounds 1 & 2) | 3 structured rounds + rules | Rank ranges, choice-filling start/end dates, result dates, reporting deadlines | **VERIFIED (Complete Schedule)** |
| **`BSc_Nursing_Tamil_Nadu_2026-27_RAG_Knowledge_Base.json`** | Official Government Prospectus & INC Regulations | 2026–2027 | 190 atomic regulatory records | Age (17+ as of Dec 31), +2 PCB eligibility, community mark relaxations, attendance rules | **VERIFIED (Statutory Grounding)** |

---

## 2. In-Depth Dataset Audits

### A. B.Sc Nursing Round 1 Vacancy (`BSC_NURSING_R1_VACANCY.json`)
- **Authority**: Selection Committee, Directorate of Medical Education, Chennai – 10.
- **Academic Session**: `2026-2027` | **Publication Date**: `2026-08-29` | **Round**: `Round 1`.
- **Course & Gender Sections**:
  - Section 2: `B.SC., NURSING (MALE)` — Government Colleges (6 colleges, 51 vacant seats).
  - Section 3: `B.SC., NURSING (FEMALE)` — Government Colleges (6 colleges, 459 vacant seats).
- **Total Round 1 Vacancy**: **510 seats**.
- **Community Breakdown Verified**:
  - Male (51): OC: 16, BC: 13, BCM: 2, MBC_DNC: 10, SC: 8, SCA: 2, ST: 0.
  - Female (459): OC: 143, BC: 122, BCM: 16, MBC_DNC: 92, SC: 69, SCA: 14, ST: 3.
- **Data Integrity**: Zero null college names, zero arithmetic discrepancies between community quotas and total vacancies.

### B. B.Sc Nursing Round 2 Vacancy (`BSC_NURSING_R2_VACANCY.json`)
- **Authority**: Selection Committee, Directorate of Medical Education, Chennai – 10.
- **Academic Session**: `2026-2027` | **Publication Date**: `2026-09-13` | **Round**: `Round 2`.
- **Course & Gender Sections**:
  1. Section 2: `B.SC., NURSING (MALE)` — Government Colleges (6 colleges, 12 vacant seats).
  2. Section 3: `B.SC., NURSING (FEMALE)` — Government Colleges (6 colleges, 57 vacant seats).
  3. Section 31: `B.SC., NURSING (MALE / CO-ED) - SELF-FINANCING` — Private Affiliated Colleges (110 colleges, 475 vacant seats).
  4. Section 32: `B.SC., NURSING (FEMALE) - SELF-FINANCING` — Private Affiliated Colleges (235 colleges, 9,672 vacant seats).
- **Total Round 2 Vacancy**: **10,216 seats** (69 Government + 10,147 Self-Financing).
- **Data Integrity**: Cleanly separated from other paramedical courses (Pharmacy, Physiotherapy, Optometry).

### C. B.Sc Nursing College Allotment (`BSC_NURSING_COLLEGE_ALLOTMENT.json`)
- **Structure**: 390 individual college-course records.
- **Coverage**:
  - `B.SC., NURSING (FEMALE)`: 264 colleges.
  - `B.SC., NURSING (MALE)`: 126 colleges.
- **Fields Verified per Community Quota**:
  - `seats_allocated`: Total seats allotted under quota.
  - `min_mark` / `max_mark`: Cutoff marks for OC, BC, BCM, MBC&DNC, SC, SCA, ST.
  - `min_rank` / `max_rank`: State rank ranges allotted.
  - Special Quotas: PWD, Children of Ex-Servicemen.
- **Data Quality**: Preserves `None` when no seats were allocated under a specific quota, maintaining factual fidelity without synthetic filler.

### D. Counselling Schedule (`counselling_schedule.json`)
- **Authority**: Directorate of Medical Education & Research, Chennai – 10.
- **Academic Session**: `2026–2027`.
- **Verified Timeline Events**:
  - **Round 1 Online Choice Filling**: Ranks 001 to 24,000. Registration & choice filling: 28-08-2026 to 02-09-2026.
  - **Round 1 Result**: 03-09-2026. Last date for reporting to allotted college: 08-09-2026.
  - **Round 2 Online Re-allotment / Allotment**: 14-09-2026 to 19-09-2026.
  - **Financial Provisions**: Non-refundable registration fee of ₹250; Security deposit of ₹25,000 for self-financing colleges.

### E. B.Sc Nursing Admission Prospectus (`BSc_Nursing_Tamil_Nadu_2026-27_RAG_Knowledge_Base.json`)
- **Document Title**: Official B.Sc Nursing Prospectus (Session 2026-2027).
- **Record Count**: 190 atomic regulatory records.
- **Core Statutory Rules Verified**:
  - Minimum Age: Candidate must complete 17 years on or before 31st December of the admission year.
  - Qualifying Subjects: Higher Secondary (+2) with Physics, Chemistry, Biology (or Botany & Zoology) and English individually.
  - Qualifying Marks: Minimum 45% aggregate in PCB for OC candidates; 40% aggregate in PCB for BC, BCM, MBC/DNC, SC, SCA, ST candidates.
  - Attendance Regulations: Mandatory 80% in theory and 100% in practical/clinical training to appear for university examinations.

---

## 3. Handling of Uncertainty & Missing Fields

1. **Unallocated Quotas**: Preserved as `None` rather than `0` to distinguish between "zero vacancies reported" and "quota not applicable to this institution".
2. **Date Ambiguity**: Where circulars designate dates as "Tentative", the `verification_status` and metadata preserve `"tentative_schedule"` rather than hardcoding static confirmation.
3. **Legacy Exclusion**: All raw, unseparated, and duplicate files (`BSC_COLLEGE_ALLOTMENT.json`, `BSC R1 VACANCY.json`, `SCHEDULE_FINAL.json`) are permanently excluded to protect retrieval candidate slots from pollution.

