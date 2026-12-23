# PHASE 12.3.2 — LIVE RESPONSE QUALITY AUDIT & ROOT CAUSE INVESTIGATION REPORT

**Project:** Nursing Career Awareness RAG Chatbot  
**Workspace:** `D:\NURSING CHATBOT`  
**Phase:** 12.3.2 Live Response Quality Audit (Investigation Only — Zero Code/Data Modifications)  
**Date:** November 5, 2026  
**Status:** Complete Diagnostic & Root Cause Investigation  

---

## 1. Executive Summary

Following the implementation of Phase 12.3.2 and live testing through the React frontend, six specific response quality defects were reported:
1. **GNM Eligibility:** Answers skewed toward male/gender regulations rather than comprehensive general admission criteria (age, minimum aggregate marks, subject combinations, nativity).
2. **Arts Student Eligibility:** Direct contradiction where the chatbot asserts Arts students cannot apply for GNM in Tamil Nadu while simultaneously quoting national evidence that 10+2 Science, Arts, or Commerce are eligible.
3. **Career Opportunities after B.Sc Nursing:** Immediate bedside employment, clinical specializations, postgraduate education, and 15-year executive leadership roles are blended into single narrative paragraphs.
4. **Post Basic B.Sc Nursing:** Conflates admission to the academic programme with AIIMS NORCET hospital recruitment requirements (stating applicants must have 2 years hospital experience and that B.Sc graduates can enroll).
5. **M.Sc Nursing Eligibility:** Severe semantic inversion where teaching faculty recruitment qualifications (requiring an existing M.Sc degree, 3 years teaching experience, and Ph.D. desirable) are presented as student admission requirements to enter an M.Sc degree.
6. **Boys Studying Nursing:** Conflates GNM institutional gender restrictions (government schools restricted to women) with B.Sc Nursing rules (where Tamil Nadu Government Medical Colleges explicitly admit men under a 1:9 ratio).

**Key Audit Finding:**  
The underlying database (PostgreSQL table `nursing_documents`, 2,945 rows) **already contains 100% of the correct authoritative records** for all six topics. Zero additional data ingestion is needed. The failures stem from:
- Semantic cross-course leakage in `reranker.py` (which fails to detect `Higher Study:` and `Programme:` headers, returning `passage_qualification = None` and bypassing cross-course penalties),
- Semantic overlap between job/faculty recruitment records in `india_higher_education.json` and student admission queries,
- Semantic omission of negative-phrasing prospectus chunks (Tamil Nadu 10% seats for "subjects not specified in items i and ii"), and
- Lack of strict hierarchical schema prompting for career pathways and qualification eligibility.

---

## 2. Pipeline Tracing for the 6 Test Cases

### Case 1: GNM Admission Eligibility
- **User Query:** *"What is the eligibility for GNM nursing?"*
- **Query Rewriter:** Standalone query; bypasses rewriting.
- **Query Expansions Applied:** `"admission eligibility criteria higher secondary 10+2 qualifying subjects minimum marks age"`
- **Top Retrained / Reranked Chunk IDs:**
  1. `gender_eligibility_gender_elig_inc_gnm_002_chunk_0` (`gender_eligibility_regulations.json`)
  2. `gender_eligibility_gender_elig_tn_dgnm_005_chunk_0` (`gender_eligibility_regulations.json`)
  3. `india_career_pathways_qual_GNM_chunk_0` (`india_career_pathways.json`)
- **Final Context Passed to LLM:** Contains INC national gender guidelines (`Topic: General Nursing and Midwifery Gender Eligibility`) and Tamil Nadu DGNM institutional gender rules (`Topic: Tamil Nadu Diploma in General Nursing and Midwifery Gender Admission Rules`).
- **Generated Answer:**
  > *"The eligibility for the General Nursing and Midwifery (GNM) course in India is as follows:*  
  > *- National Guidelines (India): Both male and female candidates are eligible under national guidelines. Male candidates who pass 10+2 with English and a minimum of 40% marks (Science, Arts, or Commerce)...*  
  > *- Tamil Nadu: Government Medical College Nursing Schools: Women only; Self-Financing: open to both men and women...*  
  > *Therefore, male candidates can pursue GNM in recognized co-educational private nursing institutions in Tamil Nadu."*
- **Defect Classification:** **Retrieval & Context Assembly Error**.

---

### Case 2: Arts Student Eligibility for GNM
- **User Query:** *"Can an Arts student apply for GNM in Tamil Nadu?"*
- **Query Rewriter:** Standalone query; bypasses rewriting.
- **Query Expansions Applied:** `"admission eligibility criteria higher secondary 10+2 qualifying subjects minimum marks age"`
- **Top Retrained / Reranked Chunk IDs:**
  1. `TN_DGNM_2026_27_RAG_Knowledge_Base_record_TNDGNM00045_chunk_0` (Title: 25% seat subject group — Vocational Nursing)
  2. `TN_DGNM_2026_27_RAG_Knowledge_Base_record_TNDGNM00015_chunk_0` (Title: Minimum marks — SC/SCA/ST)
  3. `TN_DGNM_2026_27_RAG_Knowledge_Base_record_TNDGNM00044_chunk_0` (Title: 65% seat subject group — Physics, Chemistry, Biology)
- **Final Context Passed to LLM:** Lists 65% Science and 25% Vocational seats. Crucially omits chunk `TNDGNM00011` (Title: Required subjects — 10% of seats: Subject not specified in items i and ii above). In multi-turn runs, it also received INC guideline `GENDER_ELIG_INC_GNM_002` stating Arts is eligible.
- **Generated Answer:**
  > *"No, an Arts student cannot apply for GNM in Tamil Nadu. According to the context, only Vocational Nursing and Foundation Science as a Vocational subject are eligible for the DGNM program in Tamil Nadu. Arts is not listed as a qualifying subject for this program."*  
  > *(In multi-turn: "No, an Arts student cannot apply... Male candidates who pass 10+2 with English and a minimum of 40% marks (Science, Arts, or Commerce) from a recognized board are eligible to apply.")*
- **Defect Classification:** **Retrieval & Generation / Jurisdiction Collision**.

---

### Case 3: Career Opportunities After B.Sc Nursing
- **User Query:** *"What are the career opportunities after B.Sc Nursing?"*
- **Query Rewriter:** Standalone query; bypasses rewriting.
- **Query Expansions Applied:** None.
- **Top Retrained / Reranked Chunk IDs:**
  1. `india_career_pathways_qual_BSc_Nursing_chunk_0` (`india_career_pathways.json`)
  2. `india_higher_education_hs_CR-002_chunk_0` (`india_higher_education.json` — Post Basic B.Sc Nursing degree upgrade)
  3. `india_higher_education_hs_CR-039_chunk_0` (`india_higher_education.json` — Nursing Superintendent, AIIMS Raipur)
- **Final Context Passed to LLM:** Mixes undergraduate clinical entry with a GNM upgrade degree (`CR-002`) and a Group A executive administrative post (`CR-039`).
- **Generated Answer:**
  > *"After completing a Bachelor of Science in Nursing (B.Sc Nursing), career opportunities typically include immediate entry-level positions such as Staff Nurse, Bedside Nurse, or Junior Nursing Officer. Additionally, there are higher education and clinical specialization pathways available, such as pursuing a Master of Science in Nursing (M.Sc Nursing). This advanced degree can lead to roles in research, particularly in clinical trials, or in academic and administrative positions within nursing education."*
- **Defect Classification:** **Retrieval (Irrelevant Post Basic B.Sc & Senior Chunks) & Generation (Flat Narrative Structure)**.

---

### Case 4: Post Basic B.Sc Nursing Eligibility & Nature
- **User Query:** *"What is Post Basic B.Sc Nursing?"*
- **Query Rewriter:** Standalone query; bypasses rewriting.
- **Query Expansions Applied:** None.
- **Top Retrained / Reranked Chunk IDs:**
  1. `Post_Basic_BSc_Nursing_Tamil_Nadu_RAG_Knowledge_Base_record_PBBSCN00039_chunk_0` (Missing info disclaimer)
  2. `india_higher_education_hs_CR-010_chunk_0` (`india_higher_education.json` — AIIMS NORCET Nursing Officer job)
  3. `india_higher_education_hs_CR-010_chunk_1` (`india_higher_education.json` — "Experience Required: 2 years only on the GNM route")
- **Final Context Passed to LLM:** Received AIIMS NORCET job employment qualifications instead of university degree admission regulations (`PBBSCN00053`, `PBBSCN00059`).
- **Generated Answer:**
  > *"Post Basic B.Sc. Nursing is a degree course in nursing that is not listed as essential for the M.Sc Nursing specialisation. It is a pathway for individuals who have completed a B.Sc. Nursing or GNM (Graduate Nurse-Midwife) diploma and have 2 years of experience in a hospital setting. The course is offered by the Indian Nursing Council (INC) and is designed for those seeking immediate entry-level employment as a Nursing Officer in government hospitals."*
- **Defect Classification:** **Retrieval (Job Posting vs Academic Programme) & Generation Failure**.

---

### Case 5: M.Sc Nursing Eligibility
- **User Query:** *"What are the eligibility requirements for M.Sc Nursing?"*
- **Query Rewriter:** Standalone query; bypasses rewriting.
- **Query Expansions Applied:** `"admission eligibility criteria higher secondary 10+2 qualifying subjects minimum marks age"`
- **Top Retrained / Reranked Chunk IDs:**
  1. `india_career_pathways_qual_MSc_Nursing_chunk_0` (`india_career_pathways.json`)
  2. `india_higher_education_hs_CR-016_chunk_0` (`india_higher_education.json` — Career Role: Assistant Professor / Lecturer)
  3. `india_higher_education_hs_CR-020_chunk_0` (`india_higher_education.json` — Career Role: Principal cum Professor)
- **Final Context Passed to LLM:**
  - Source 2 states: `Career Role: Assistant Professor... Qualification Required: M.Sc (N)... Experience Required: 3 years teaching experience... Ph.D. (N) desirable`
  - Source 3 states: `Career Role: Principal cum Professor... Qualification Required: M.Sc (N)... Experience Required: 15 years experience with M.Sc(N), of which 12 teaching...`
  - Genuine M.Sc admission records (`TNMSC00177_chunk_1` and `CR-001`) were excluded.
- **Generated Answer:**
  > *"The eligibility requirements for the Master of Science in Nursing (M.Sc Nursing) include: A Master's degree in Nursing (M.Sc Nursing), Specialization in any area, Registration as a Nurse, Experience: 3 years teaching experience, Additional requirements: Ph.D. (N) desirable."*
- **Defect Classification:** **Severe Retrieval Failure (Faculty Recruitment Chunks Outranking Student Admission Chunks) & Generation Inversion**.

---

### Case 6: Boys Studying Nursing & B.Sc vs GNM Confusion
- **User Query:** *"Can a boy study nursing in India?"* / *"Can a boy study B.Sc Nursing in Tamil Nadu?"*
- **Query Rewriter:** Standalone query; bypasses rewriting.
- **Query Expansions Applied:** `"gender eligibility male female candidates admission rules"`
- **Top Retrained / Reranked Chunk IDs:**
  1. `TN_MSc_Nursing_2026_27_RAG_Knowledge_Base_record_TNMSC00045_chunk_0` / `gender_eligibility_gender_elig_tn_bsc_004_chunk_0`
  2. `gender_eligibility_gender_elig_career_male_008_chunk_0`
  3. `gender_eligibility_gender_elig_inc_bsc_001_chunk_0`
- **Root Problem:** When queries ask about "nursing" without naming B.Sc or GNM, the system retrieves both B.Sc (1:9 ratio in government colleges) and GNM (government schools 100% women-only). The LLM frequently applies GNM institutional restrictions to B.Sc, or applies GNM 40% Arts criteria to B.Sc Nursing.
- **Defect Classification:** **Context Disambiguation & Cross-Course Blending**.

---

## 3. Deep Root Cause Analysis

### 3.1 Failure in Cross-Course Filtering (`reranker.py`)
In [`reranker.py`](file:///d:/NURSING%20CHATBOT/reranker.py), `get_passage_qualification(text, metadata)` contains a critical regex blindspot:
1. It looks for `Qualification: ...` via regex `re.search(r"(?im)^\s*Qualification\s*:\s*(.+?)\s*$", text)`.
2. In `gender_eligibility_regulations.json`, the field is named `Programme: ...`.
3. In `india_higher_education.json`, the fields are named `Higher Study: ...` and `Career Role: ...`.
4. Neither `Programme:` nor `Higher Study:` is recognized by `get_passage_qualification()`.
5. **Impact:** For both files, `passage_qualification` evaluates to `None`. The cross-course penalty (`adjusted_score -= 0.35`) is **never triggered**. Consequently, GNM gender rules pollute B.Sc searches, Post Basic B.Sc rules pollute B.Sc searches, and M.Sc faculty jobs pollute M.Sc student admission searches.

### 3.2 Dataset Contamination in `india_higher_education.json`
`india_higher_education.json` contains two completely different types of records stored under the identical metadata `record_type: higher_study`:
- **Type A (Degree Admission):** Record `CR-001` (Student admission to M.Sc Nursing requiring B.Sc Nursing + 1 year clinical experience).
- **Type B (Faculty Employment):** Records `CR-016` to `CR-020` (Hiring criteria for Assistant Professor, Associate Professor, and Principal requiring an existing M.Sc degree and 3 to 15 years of teaching experience).
Because Type B records have headers like `Higher Study: M.Sc Nursing` and `Qualification Required: M.Sc (N)`, dense vector search gives them higher cosine similarity for `"eligibility requirements for M.Sc Nursing"` than the student admission record `CR-001`!

### 3.3 Negative Phrasing in Tamil Nadu DGNM Prospectus
In [`TN_DGNM_2026_27_RAG_Knowledge_Base.json`](file:///d:/NURSING%20CHATBOT/data/processed/json/TN_DGNM_2026_27_RAG_Knowledge_Base.json), seat quotas are atomized into three separate records:
- `TNDGNM00009`: `Required subjects — 65% of seats: Physics, Chemistry, Biology...`
- `TNDGNM00010`: `Required subjects — 25% of seats: Vocational Nursing...`
- `TNDGNM00011`: `Required subjects — 10% of seats: Subject not specified in items (i) and (ii) above.`
Because `TNDGNM00011` uses the negative phrasing *"Subject not specified in items (i) and (ii) above"* instead of the word *"Arts"*, vector search for `"Arts student"` gives it low similarity. The LLM only receives the 65% (Science) and 25% (Vocational) chunks and concludes that Arts is prohibited.

### 3.4 Job Postings Masquerading as Degree Programs
Record `CR-010` in `india_higher_education.json` is titled `Higher Study: Post Basic B.Sc Nursing`, but its `Career Role` is `Nursing Officer (Group B), AIIMS - via NORCET`, and its experience clause says `2 years only on the GNM route`. The retriever selects this employment record for queries asking `"What is Post Basic B.Sc Nursing?"`, leading the LLM to falsely claim that Post Basic B.Sc requires 2 years of hospital experience and is open to B.Sc graduates.

---

## 4. Evidence Verification in PostgreSQL (2,945 Records)

All necessary authoritative records are **already present** in PostgreSQL:

| Topic | Verified Record ID | Source Dataset | Authoritative Facts Contained |
| :--- | :--- | :--- | :--- |
| **M.Sc Admission Eligibility** | `TN_MSc_Nursing_2026_27_RAG_Knowledge_Base_record_TNMSC00177_chunk_1` | `TN_MSc_Nursing_2026_27_RAG_Knowledge_Base.json` | B.Sc Nursing Degree + State Nursing Council registration + **1 year of work experience after registration** (or 1 year before/after Post Basic B.Sc). |
| **M.Sc Degree Nature** | `india_higher_education_hs_CR-001_chunk_0/1` | `india_higher_education.json` | 2-year INC postgraduate degree. Requires B.Sc Nursing / Post Basic B.Sc + 1 year experience. |
| **Post Basic B.Sc Eligibility** | `Post_Basic_BSc_Nursing_Tamil_Nadu_RAG_Knowledge_Base_record_PBBSCN00053_chunk_0` | `Post_Basic_BSc_Nursing_Tamil_Nadu_RAG_Knowledge_Base.json` | **NO WORK EXPERIENCE REQUIRED**: *"After GNM with Registration certificate... permitted to join in Post Basic B.Sc without work experience."* |
| **Post Basic B.Sc Target** | `Post_Basic_BSc_Nursing_Tamil_Nadu_RAG_Knowledge_Base_record_PBBSCN00059_chunk_0` | `Post_Basic_BSc_Nursing_Tamil_Nadu_RAG_Knowledge_Base.json` | Diploma in Nursing / GNM + RN/RM council registration + 10+2. B.Sc graduates cannot apply. |
| **GNM Quotas & Arts Quota** | `TN_DGNM_2026_27_RAG_Knowledge_Base_record_TNDGNM00009/10/11_chunk_0` | `TN_DGNM_2026_27_RAG_Knowledge_Base.json` | 65% PCB, 25% Vocational, **10% Other Subjects (Arts/Commerce)**. Minimum marks 40%. |
| **GNM National Guidelines** | `gender_eligibility_gender_elig_inc_gnm_002_chunk_0` | `gender_eligibility_regulations.json` | 10+2 with English and minimum **40% marks in Science, Arts, or Commerce**. |
| **B.Sc Gender Ratio** | `gender_eligibility_gender_elig_tn_bsc_004_chunk_0` | `gender_eligibility_regulations.json` | Tamil Nadu: **1:9 male-to-female ratio** in Government Medical Colleges and private co-ed colleges. |
| **GNM Gender Restriction** | `gender_eligibility_gender_elig_tn_dgnm_005_chunk_0` | `gender_eligibility_regulations.json` | Tamil Nadu: Government Nursing Schools **Women only**; Self-financing private schools **Co-ed**. |

---

## 5. Exact Files and Functions Responsible

1. [`retriever.py`](file:///d:/NURSING%20CHATBOT/retriever.py):
   - `search()` (lines 290–315): Over-expansion with generic terms (`"admission eligibility criteria..."`) causes `gender_eligibility_regulations.json` to crowd out core DGNM prospectus records (`TNDGNM00009`–`00015`).
   - Missing qualification-intent routing: Generic queries (`"What is the eligibility for GNM?"`) do not suppress gender-only records when gender was not requested.
2. [`reranker.py`](file:///d:/NURSING%20CHATBOT/reranker.py):
   - `get_passage_qualification()` (lines 64–128): Fails to parse `Programme:` (used in `gender_eligibility_regulations.json`) and `Higher Study:` (used in `india_higher_education.json`).
   - Returns `None` for both files, completely bypassing the cross-course qualification penalty (`adjusted_score -= 0.35`).
   - Lacks distinction between `record_type: "admission"` and `record_type: "faculty_recruitment"`.
3. [`llm.py`](file:///d:/NURSING%20CHATBOT/llm.py):
   - `NURSING_SYSTEM_INSTRUCTIONS` (lines 83–102):
     - Rule 14 protects B.Sc and GNM, but does not explicitly protect M.Sc Nursing from having faculty teaching experience cited as admission criteria.
     - Lacks a rule forbidding the citation of employment recruitment rules (e.g. AIIMS NORCET) as academic course admission requirements.
     - Lacks a structured output format rule for career opportunities (requiring distinct tiers for Immediate Bedside, Specialization/M.Sc, and Executive Leadership).

---

## 6. Recommended Minimal Fixes (Priority Order)

*(Investigation Only — To be implemented strictly after user review and approval)*

### Priority 1: Patch `get_passage_qualification()` in `reranker.py`
Add parsing for `Programme:` and `Higher Study:` in passage headers, and map `india_higher_education.json` and `gender_eligibility_regulations.json` accurately:
```python
# Support Programme: and Higher Study: headers
match_prog = re.search(r"(?im)^\s*(?:Programme|Higher Study)\s*:\s*(.+?)\s*$", text)
```
If a query targets B.Sc Nursing, heavily penalize GNM, ANM, and M.Sc chunks (`-0.35`). If a query targets GNM, penalize B.Sc and M.Sc chunks.

### Priority 2: Penalize Faculty Recruitment Chunks on Student Admission Queries in `reranker.py`
In `PassageReranker.rerank()`, detect admission queries (`"admission"`, `"eligibility"`, `"requirements to study"`, `"how to join"`):
- If the passage contains `Career Role: Assistant Professor`, `Career Role: Principal`, `Career Role: Lecturer`, or `teaching experience`:
  Apply a heavy penalty (`adjusted_score -= 0.50`) so genuine student admission records (`CR-001`, `TNMSC00177`) surface at the top.

### Priority 3: Add Targeted Synonym for Tamil Nadu 10% Seat Group in `retriever.py`
For Arts queries (`"arts"`, `"humanities"`, `"commerce"`):
- Expand with `"Required subjects 10% of seats subject not specified in items i and ii higher secondary arts stream"` so chunk `TNDGNM00011` enters the top reranked context.

### Priority 4: Update System Instruction Guardrails in `llm.py`
Enhance `NURSING_SYSTEM_INSTRUCTIONS` with three specific clauses:
1. **M.Sc Admission vs. Faculty Recruitment:**
   *"When answering about M.Sc Nursing admission eligibility, use only basic undergraduate degree requirements (B.Sc Nursing / Post Basic B.Sc), State Nursing Council RN/RM registration, and 1 year of clinical work experience. Never cite teaching experience, lecturer experience, or Ph.D. requirements, as those are faculty hiring criteria, not student admission prerequisites."*
2. **Academic Admission vs. Job Recruitment:**
   *"Never confuse academic course entry requirements with hospital recruitment notifications (such as NORCET). For Post Basic B.Sc Nursing, state clearly that it is strictly for GNM holders to upgrade to a bachelor's degree, requires active council registration, and does not require hospital work experience."*
3. **Structured Career Progression:**
   *"When presenting career opportunities, always format the response into three distinct sections: (1) Immediate Entry-Level Bedside Employment, (2) Higher Education & Clinical Specialization, and (3) Advanced Leadership & Academic Positions (requiring postgraduate degrees and 5–15 years of experience)."*

---

## 7. Required Regression Verification Suite

Once approved, implementation must be validated against the following test suite:
1. **Test 1 (GNM Eligibility):** Must outline 10+2 entry, 40% aggregate marks, PCB/Arts streams, age 17–35, and Tamil Nadu government (women-only) vs private (co-ed) rules, without focusing solely on male candidates.
2. **Test 2 (Arts Student in TN GNM):** Must explain that Tamil Nadu allocates 10% of seats to subjects not specified in science/vocational groups (accommodating Arts students) alongside national INC eligibility, with zero self-contradiction.
3. **Test 3 (B.Sc Career Opportunities):** Must present structured tiers (Entry-level Staff Nurse $\rightarrow$ M.Sc specialization $\rightarrow$ Senior Superintendent/Principal with 10–15 yrs exp), with Post Basic B.Sc completely omitted.
4. **Test 4 (Post Basic B.Sc):** Must state that it is exclusively for GNM holders (not B.Sc grads), requires RNRM registration, and requires no prior work experience under Tamil Nadu Dr. M.G.R. Medical University regulations.
5. **Test 5 (M.Sc Eligibility):** Must state B.Sc/PB B.Sc + RNRM registration + 1 year clinical experience. Zero mention of 3 years teaching experience or Ph.D.
6. **Test 6 (Boys in B.Sc vs GNM):** Must keep B.Sc Nursing (1:9 ratio in Tamil Nadu Government Medical Colleges; open across India) strictly separate from GNM (Government schools women-only in TN; private co-ed).

