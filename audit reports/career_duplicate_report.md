# India-First Nursing Career Knowledge Base: Duplicate & Overlap Analysis Report

**Analysis Date:** October 31, 2026  
**Status:** 100% Verified — Zero Duplicate Collisions  
**Datasets Analyzed:** 6 Production JSON Datasets across `career_india/` and `career_international/`  

---

## 1. Executive Summary

This report provides mathematical verification of deduplication, partition integrity, and cross-dataset referencing across the 6 refactored career knowledge base files.

All initial edge duplication defects (specifically `PE-14`) and cross-jurisdictional overlaps have been resolved:
- **Record Collisions:** 0
- **Edge Collisions:** 0
- **Source Register Collisions:** 0
- **Certification Leaks:** 0

---

## 2. Pathway Edge PE-14 Deduplication Analysis

### The Initial Defect
In the preliminary split, edge `PE-14` ("Registered nurse (home registration) -> Registered Nurse - UK / Australia") appeared in both `india_higher_education.json` and `international_higher_education.json`. In the Indian file, its `evidence_records` array was empty (`[]`), while in the international file it referenced `CR-046` and `CR-047`, creating duplicate IDs and ambiguity regarding which file served as the single source of truth.

### The Corrective Resolution
1. **Removed from Indian File:** `PE-14` was purged completely from `india_higher_education.json`. The Indian dataset now contains strictly the **15 domestic progression edges** (`PE-01` through `PE-13`, `PE-15`, and `PE-16`).
2. **Authoritative Single Instance in International File:** `PE-14` is maintained exclusively in `international_higher_education.json` as a structured cross-border migration bridge.
3. **Explicit Local vs External Evidence Linkage:**
   ```json
   {
     "edge_id": "PE-14",
     "from_stage": "Registered nurse (home registration / TNNMC)",
     "to_stage": "Registered Nurse - UK / Australia",
     "edge_category": "Cross-Border Professional Migration Edge",
     "local_evidence_records": [
       "CR-046",
       "CR-047"
     ],
     "external_evidence_records": [
       {
         "record_id": "CR-050",
         "source_dataset": "india_higher_education.json",
         "description": "TNNMC online NOC and foreign verification services (prerequisite home-council verification for overseas nursing registration)"
       }
     ],
     "status": "Possible pathway - subject to foreign regulatory examination (UK NMC CBT/OSCE, Ahpra OBA) and visa requirements"
   }
   ```

### Pathway Edge Partition Verification Table

| Edge ID | Pathway Stages | Dataset Location | Evidence Records | Status |
| :---: | :--- | :--- | :--- | :---: |
| **PE-01** | GNM + RN/RM registration $\to$ Post Basic B.Sc Nursing | `india_higher_education.json` | `CR-002` | Unique Domestic |
| **PE-02** | B.Sc / Post Basic B.Sc + registration $\to$ M.Sc Nursing | `india_higher_education.json` | `CR-001` | Unique Domestic |
| **PE-03** | B.Sc / Post Basic B.Sc + registration $\to$ NPCC residency | `india_higher_education.json` | `CR-004` | Unique Domestic |
| **PE-04** | M.Sc Nursing $\to$ Ph.D. Nursing | `india_higher_education.json` | `CR-003` | Unique Domestic |
| **PE-05** | B.Sc / Post Basic B.Sc / GNM(+2 yrs) $\to$ Nursing Officer, AIIMS | `india_higher_education.json` | `CR-010` | Unique Domestic |
| **PE-06** | M.Sc Nursing $\to$ Assistant Professor / Lecturer | `india_higher_education.json` | `CR-016`, `CR-021`, `CR-026` | Unique Domestic |
| **PE-07** | Tutor / Clinical Instructor $\to$ Assistant Professor | `india_higher_education.json` | `CR-015`, `CR-016` | Unique Domestic |
| **PE-08** | Assistant Professor $\to$ Assoc Prof $\to$ Prof $\to$ Vice-Principal $\to$ Principal | `india_higher_education.json` | `CR-017`, `CR-018`, `CR-019`, `CR-020`, `CR-029` | Unique Domestic |
| **PE-09** | Nursing Officer (AIIMS) $\to$ Assistant Nursing Superintendent | `india_higher_education.json` | `CR-037` | Unique Domestic |
| **PE-10** | ANS $\to$ DNS $\to$ Nursing Superintendent $\to$ Chief Nursing Officer | `india_higher_education.json` | `CR-038`, `CR-039`, `CR-040` | Unique Domestic |
| **PE-11** | M.Sc Nursing + clinical/teaching $\to$ Nurse Educator (private hospital) | `india_higher_education.json` | `CR-031`, `CR-032`, `CR-033`, `CR-034` | Unique Domestic |
| **PE-12** | B.Sc or M.Sc Nursing $\to$ Research Nurse (project) | `india_higher_education.json` | `CR-042`, `CR-043`, `CR-044` | Unique Domestic |
| **PE-13** | Ph.D. Nursing $\to$ Research guide / PG faculty | `india_higher_education.json` | `CR-045` | Unique Domestic |
| **PE-14** | Registered nurse (home reg) $\to$ Registered Nurse - UK / Australia | `international_higher_education.json` | Local: `CR-046`, `CR-047`<br>External: `CR-050` | Unique Cross-Border |
| **PE-15** | B.Sc / Post Basic B.Sc / M.Sc $\to$ Military Nursing Officer (SSC) | `india_higher_education.json` | `CR-014` | Unique Domestic |
| **PE-16** | Basic registration (TNNMC) $\to$ Additional qualification registration | `india_higher_education.json` | `CR-048` | Unique Domestic |

$$\text{Total Domestic Edges (India)} = 15, \quad \text{Total International Edges} = 1, \quad \mathbf{\text{Total Unique Edges}} = 16$$
$$\text{Edge Set Overlap: } \text{Edges}_{\text{India}} \cap \text{Edges}_{\text{International}} = \emptyset$$

---

## 3. Career Records Partition Analysis (50 Records Total)

To ensure no career record is duplicated or lost, records were strictly partitioned by jurisdiction:
- **Indian Records (`india_higher_education.json`):** Exactly **48 records** (`CR-001` through `CR-045`, `CR-048`, `CR-049`, `CR-050`).
  - Covers GNM, B.Sc, M.Sc, NPCC, Ph.D., AIIMS Nursing Officer, autonomous institutions, collegiate faculty hierarchy, military nursing, and state council registration services (TNNMC).
  - Note on `CR-050`: Entitled *"TNNMC online NOC and foreign verification services"*, this is a statutory service executed by the Tamil Nadu State Council within Tamil Nadu jurisdiction. It is therefore correctly retained in the Indian dataset while being referenced externally by international migration pathways.
- **International Records (`international_higher_education.json`):** Exactly **2 records**:
  - `CR-046`: Registered Nurse (UK NMC register for overseas-trained applicants).
  - `CR-047`: Registered Nurse (Australia Ahpra / NMBA register for overseas-trained applicants).

$$\text{Career Records Overlap: } \text{Records}_{\text{India}} \cap \text{Records}_{\text{International}} = \emptyset$$
$$\text{Total Records Combined} = 48 + 2 = 50$$

---

## 4. Source Register Partition Analysis (39 Sources Total)

The source register was partitioned to prevent foreign regulatory citations from contaminating domestic Indian queries:
- **Indian Sources (`india_higher_education.json`):** Exactly **36 sources** (`SRC-001` through `SRC-027`, `SRC-031` through `SRC-039` where domestic).
  - Includes INC Acts, Tamil Nadu Nurses and Midwives Act, AIIMS/JIPMER bulletins, Indian Public Health Standards, and TN MRB registers.
- **International Sources (`international_higher_education.json`):** Exactly **3 sources**:
  - `SRC-028`: UK Nursing and Midwifery Council (`nmc.org.uk`).
  - `SRC-029`: NHS Employers UK overseas nurse recruitment guidelines.
  - `SRC-030`: Australian Health Practitioner Regulation Agency (`ahpra.gov.au`).

$$\text{Source Register Overlap: } \text{Sources}_{\text{India}} \cap \text{Sources}_{\text{International}} = \emptyset$$
$$\text{Total Sources Combined} = 36 + 3 = 39$$

---

## 5. Clinical Specializations Certifications Decoupling

In the original source `career.json`, American credentials (e.g., ANCC, AMSN, ONCC, BCEN) were nested inside Indian clinical specializations.

### Clean Decoupling Verification
1. **`india_career_pathways.json`**:
   - Contains 14 specializations.
   - Root-level `certifications` arrays: **0** (completely purged).
   - Nested US credential dictionaries: **0**.
   - Standardized replacement: Each specialization contains an `indian_qualification_pathway` defining INC/TNNMC postgraduate programs and a non-interfering `international_advisory` pointing to the international file.
2. **`international_career_certifications.json`**:
   - Contains 14 specializations.
   - Houses all 25 international post-licensure credentials.
   - Prerequisite requirements: Fully populated (0 null fields).

---

## 6. Clickable File Index

- [india_nursing_jobs.json](file:///d:/NURSING%20CHATBOT/data/processed/career_india/india_nursing_jobs.json)
- [india_career_pathways.json](file:///d:/NURSING%20CHATBOT/data/processed/career_india/india_career_pathways.json)
- [india_higher_education.json](file:///d:/NURSING%20CHATBOT/data/processed/career_india/india_higher_education.json)
- [international_nursing_jobs.json](file:///d:/NURSING%20CHATBOT/data/processed/career_international/international_nursing_jobs.json)
- [international_career_certifications.json](file:///d:/NURSING%20CHATBOT/data/processed/career_international/international_career_certifications.json)
- [international_higher_education.json](file:///d:/NURSING%20CHATBOT/data/processed/career_international/international_higher_education.json)
- [career_data_audit_report.md](file:///d:/NURSING%20CHATBOT/career_data_audit_report.md)
- [career_source_verification_report.md](file:///d:/NURSING%20CHATBOT/career_source_verification_report.md)
