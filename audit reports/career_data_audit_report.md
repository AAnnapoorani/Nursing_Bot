# India-First Nursing Career Knowledge Base: Data Audit & Reconciliation Report

**Audit Date:** October 31, 2026  
**Status:** Validated & Structurally Approved (Phase 2 Refactoring Complete)  
**Regulatory Framework:** Indian Nursing Council (INC), Tamil Nadu Nurses and Midwives Council (TNNMC), 7th Central Pay Commission, TN MRB  
**Target Ingestion Target:** `tnnmc_knowledge_base_v2` (Pending Final Ingestion Authorization)  

---

## 1. Executive Summary & Architecture Overview

To eliminate cross-jurisdictional contamination and prevent hallucinations regarding nursing qualifications, licensing, and salaries, the raw heterogeneous career datasets have been restructured into a strict **India-First Dual Architecture**:

1. **`data/processed/career_india/`**: The primary authoritative knowledge repository for domestic Indian nursing practice, statutory council registration (TNNMC/INC), central/state public recruitment (AIIMS NORCET, TN MRB, RRB, ESIC), and domestic private healthcare scales.
2. **`data/processed/career_international/`**: A quarantined repository containing overseas migration pathways, destination country licensing (NCLEX-RN, NMC UK ToC, Ahpra OBA, Gulf Prometric), overseas certifications (ANCC, AMSN, ONCC, etc.), and foreign currency benchmarks.

```
data/processed/
├── career_india/
│   ├── india_nursing_jobs.json          (10 Sections, Claim-level source attribution)
│   ├── india_career_pathways.json       (5 Quals, 12 Workplaces, 21 Matrix rows, 14 Specializations)
│   └── india_higher_education.json      (48 Career Records, 15 Domestic Edges, 36 Sources, 17 Gaps)
│
└── career_international/
    ├── international_nursing_jobs.json             (4 Structured Sections: USA, UK, Gulf, Australia)
    ├── international_career_certifications.json    (14 Specializations, 25 Credentials, 0 Nulls)
    └── international_higher_education.json         (2 Career Records, Authoritative Edge PE-14, 3 Sources)
```

---

## 2. Jobs Dataset Section Reconciliation (11 Source Sections -> 10 Indian + 4 International)

The original source file `jobs.json` (`Nursing_RAG_Knowledge_Base_Jobs.json`) contained 11 unstructured sections mixing Indian statutory recruitment with United States BLS statistics, UK NHS bands, and Gulf private contracts.

During refactoring, these 11 original sections were restructured and expanded into **10 Indian Domestic Sections** and **4 Quarantined International Sections** (totaling 14 distinct sections across the two files).

### Section Mapping & Transformation Matrix

| Original Section (`jobs.json`) | Restructured Indian Section (`india_nursing_jobs.json`) | Restructured International Section (`international_nursing_jobs.json`) | Justification & Refactoring Action |
| :--- | :--- | :--- | :--- |
| **Sec 1: Types of Nursing Jobs** | **Section 1:** Types of Nursing Jobs in India | — | Kept bedside, community, specialty, and administrative roles; contextualized under INC cadres (ANM, Staff Nurse, Tutor, ANS, DNS, NS). |
| **Sec 2: Job Descriptions & Responsibilities** | **Section 2:** Indian Job Descriptions and Core Responsibilities | — | Aligned duties with DGHS Standard Operating Procedures and NABH documentation standards (TPR charting, MAR, SBAR handover). |
| **Sec 3: Job Sectors and Workplaces** | **Section 3:** Indian Healthcare Sectors and Workplaces | **Section 1:** Overseas Employment Destinations | Split domestic facilities (Sub-Centres, PHCs, CHCs, DHs, AIIMS, Apollo) from overseas destinations (US Magnet hospitals, UK NHS Trusts, Gulf MOH). |
| **Sec 4: Job Eligibility & Requirements** | **Section 4:** Indian Job Eligibility, Qualifications & Statutory Registration | **Section 2:** Overseas Licensure and Registration Processes | Quarantined US ADN/BSN and state boards from Indian GNM/B.Sc and mandatory TNNMC council registration. |
| **Sec 5: Government Nursing Jobs** | **Section 5:** Indian Government Nursing Jobs (Central, State, Military) | **Section 1:** Overseas Employment Destinations (Federal VA/DoD) | Consolidated AIIMS NORCET, TN MRB, RRB, ESIC, and MNS under India; moved US Veterans Affairs and DoD overseas. |
| **Sec 6: Private-Sector Nursing Jobs** | **Section 6:** Indian Private-Sector Nursing Jobs | **Section 1:** Overseas Employment Destinations (Magnet Networks) | Structured Indian corporate networks (Apollo, Fortis, Manipal, Kauvery) and NABH staffing norms. |
| **Sec 7: Salary and Benefits** | **Section 7:** Indian Salary, Pay Scales, and Allowances | **Section 3:** International Salary and Compensation Benchmarks | Quarantined US BLS (\$77k-\$120k) and UK NHS (£28k-£50k) into International; structured Indian 7th CPC Level 7 (₹44,900) and TN MRB scales. |
| **Sec 8: Career Growth and Promotion** | **Section 8:** Indian Career Progression and Clinical / Administrative Hierarchy | **Section 4:** International Advanced Practice & Alternative Careers | Built pure Indian clinical ladder (Staff Nurse -> ANS -> DNS -> NS -> CNO) and academic ladder (Tutor -> Asst Prof -> Assoc Prof -> Prof -> Principal). Moved APRN/CRNA/NP to international. |
| **Sec 9: International Nursing Jobs** | — | **Section 1 & 2:** Employment Destinations & Overseas Licensure | 100% extracted out of the Indian dataset into international destination profiles (USA, UK, Gulf, Australia) and licensure workflows. |
| **Sec 10: Job Search & Application Process** | **Section 9:** Indian Job Search and Application Mechanisms | — | Focused on domestic portals: `aiimsexams.ac.in` (NORCET), `mrb.tn.gov.in` (TN MRB), `esic.gov.in`, and verified college placement drives. |
| **Sec 11: Alternative & Emerging Careers** | **Section 10:** Alternative and Emerging Nursing Careers in India | **Section 4:** International Advanced Practice & Alternative Careers | Kept Indian emerging roles (CHO under NHM, eSanjeevani tele-triage, NABH infection control, ICMR research nurse); moved travel nursing, flight nursing, and legal nurse consulting to international. |

---

## 3. Career Pathways V2 Audit & Decoupling of Foreign Leaks

Initial inspection of `career.json` (Career V2) revealed residual foreign terminology, credentials, and compensation figures embedded inside Indian structures. All identified leaks have been systematically removed and decoupled:

### Detailed Remediation Log

1. **Qualification Groups (`career_roles_by_qualification`)**:
   - **B.Sc Nursing Role 15:** Replaced `"International Registered Nurse (NCLEX-RN / NHS / OET / Prometric)"` with `"Quality Assurance & Infection Control Nurse (NABH / NQAS Accredited Hospitals - Note: for overseas pathways, see International Dataset)"`.
   - **M.Sc Nursing Role 12:** Replaced `"International Clinical Nurse Specialist / Nurse Practitioner Pathways"` with `"Chief Nursing Officer (CNO) / Director of Nursing in Multi-Specialty & Corporate Healthcare (Note: for overseas pathways, see International Dataset)"`.
   - **Degree Description:** Updated B.Sc Nursing description from `"qualifying graduates for... global migration"` to `"qualifying graduates for advanced clinical care, nursing education, hospital administration, and professional career progression (overseas migration pathways detailed separately in international career dataset)"`.

2. **Workplace Categories (`workplace_categories`)**:
   - **Category 12:** Renamed from `"International Healthcare"` to `"International Healthcare (Overseas Practice Pathway)"`.
   - **Description & Sub-Types:** Updated description to explicitly state that opportunities in the USA, UK, Canada, Australia, and Gulf are regulated by foreign licensing authorities, directing queries to `international_nursing_jobs.json` and `international_career_certifications.json`.

3. **Workplace Qualification Matrix (`workplace_qualification_matrix`)**:
   - **Setting 21:** Renamed to `"International Healthcare Facilities (Overseas Practice Pathway - See International Dataset)"`.
   - Added an explicit `jurisdiction_notice` affirming that overseas employment requires destination board licensing (NCLEX-RN, NMC UK ToC, Ahpra OBA, Prometric).

4. **All 14 Clinical Specializations (`specializations`)**:
   - **Stripped Foreign Credentials:** Removed all US board credential arrays (AMSN, ANCC, PNCB, BCEN, ONCB, AACN, ONCC, IAFN, CCI, NNCC) from the Indian file and relocated them to `international_career_certifications.json`.
   - **Psychiatric Nursing Pathway:** Replaced the US pathway (`BSN -> RN Licensure -> Psychiatric Clinical Experience -> MSN / DNP -> PMHNP-BC`) with the authentic Indian INC pathway:
     $$\text{B.Sc Nursing / GNM} \rightarrow \text{TNNMC Registration} \rightarrow \text{Bedside Psychiatric Clinical Practice} \rightarrow \text{M.Sc Mental Health Nursing} \rightarrow \text{Psychiatric Nurse Specialist / Faculty}$$
   - **Prescribing Authority:** Replaced the US 50-state prescribing rights breakdown with an Indian regulatory mandate clarifying that under INC and TNNMC rules, psychiatric nurses administer medications strictly under physician/psychiatrist prescription.
   - **Compensation Benchmarks:** Removed US salary figures (e.g. Geriatric: `\$88,014 - \$97,550`; Community: `\$78,995`; Pediatric savings: `\$30,000`). Retained authentic Indian pay structures (7th CPC Level 7/8, TN MRB Level 10, or NABH private hospital scales).
   - **Standardized Indian Pathway Block:** Embedded an `indian_qualification_pathway` in every specialization specifying UG preparation, INC-approved PG/diploma courses, TNNMC registration, and clinical experience requirements.

---

## 4. International Career Certifications Audit (Zero Nulls Verified)

`international_career_certifications.json` now represents all **14 clinical specializations** with 25 international post-licensure credentials.

### Remediation of Incomplete Fields & Nulls

| Specialization | Credential | Credentialing Body | Previous Status | Refactored Status & Prerequisite Detail |
| :--- | :--- | :--- | :--- | :--- |
| **Oncology Nursing** | CBCN | ONCC | Missing requirements | **Populated & Verified:** RN license + 2,000 hrs adult oncology practice within 4 yrs (min 1,000 hrs breast care) + 10 hrs breast care CE. (`source_status` annotated). |
| **Operating Room** | CSSM | CCI | Null prerequisites | **Populated & Verified:** RN license + BSN or healthcare degree + 2 yrs perioperative management experience + active CNOR or master's degree. (`source_status` annotated). |
| **Nephrology Nursing** | CNN | NNCC | Null requirements | **Populated & Verified:** RN license + 2 yrs RN practice + 2,000 hrs nephrology nursing practice within past 3 yrs + 30 CE contact hours. (`source_status` annotated). |
| **Nephrology Nursing** | CDN | NNCC | Null requirements | **Populated & Verified:** RN license + 2,000 hrs dialysis/nephrology practice within past 2 yrs + 20 CE contact hours. (`source_status` annotated). |

Every record contains explicit provider URLs, clinical hour prerequisites, CE requirements, and clear legal applicability disclaimers affirming they are post-licensure American credentials not required for Indian practice. **Zero `null` values exist across the dataset.**

---

## 5. Higher Education Datasets Reconciliation & Edge PE-14 Deduplication

The original `higher_study.json` dataset contained 50 career records, 16 pathway edges, 39 sources, and 17 gaps.

### Strict Invariant Preservation

| Metric | Original Source Extract | `india_higher_education.json` | `international_higher_education.json` | Combined Total | Reconciliation Status |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Career Records** | 50 | 48 | 2 (`CR-046`, `CR-047`) | **50** | Exact 100% preservation; 0 record loss. |
| **Pathway Edges** | 16 | 15 (`PE-01` to `PE-13`, `PE-15`, `PE-16`) | 1 (`PE-14`) | **16** | Exact 100% preservation; 0 edge collisions. |
| **Source Register** | 39 | 36 (`SRC-001` to `SRC-027`, `SRC-031` to `SRC-039`) | 3 (`SRC-028`, `SRC-029`, `SRC-030`) | **39** | Exact 100% preservation; 0 source loss. |
| **Evidence Gaps** | 17 | 17 (`G-01` to `G-17`) | Relevant migration gaps cross-referenced | **17** | Exact 100% preservation. |

### Resolution of Edge PE-14 Duplication
- **Initial Defect:** `PE-14` was duplicated across both India and International files, appearing with empty evidence in India.
- **Authoritative Resolution:** `PE-14` has been completely removed from `india_higher_education.json`. It is now housed exclusively in `international_higher_education.json` as the **authoritative cross-border migration bridge**:
  - **Local Evidence Records:** `["CR-046", "CR-047"]` (UK NMC and Ahpra Australia).
  - **External Evidence Records:** Structured pointer to `CR-050` in `india_higher_education.json` (TNNMC online verification and NOC services).

---

## 6. Clickable File Index

- [india_nursing_jobs.json](file:///d:/NURSING%20CHATBOT/data/processed/career_india/india_nursing_jobs.json)
- [india_career_pathways.json](file:///d:/NURSING%20CHATBOT/data/processed/career_india/india_career_pathways.json)
- [india_higher_education.json](file:///d:/NURSING%20CHATBOT/data/processed/career_india/india_higher_education.json)
- [international_nursing_jobs.json](file:///d:/NURSING%20CHATBOT/data/processed/career_international/international_nursing_jobs.json)
- [international_career_certifications.json](file:///d:/NURSING%20CHATBOT/data/processed/career_international/international_career_certifications.json)
- [international_higher_education.json](file:///d:/NURSING%20CHATBOT/data/processed/career_international/international_higher_education.json)
- [career_duplicate_report.md](file:///d:/NURSING%20CHATBOT/career_duplicate_report.md)
- [career_source_verification_report.md](file:///d:/NURSING%20CHATBOT/career_source_verification_report.md)
