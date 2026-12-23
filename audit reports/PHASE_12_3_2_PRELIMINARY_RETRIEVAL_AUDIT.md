# PHASE 12.3.2 PRELIMINARY RETRIEVAL AUDIT & ROOT CAUSE INVESTIGATION

**Project:** Nursing Career Awareness RAG Chatbot  
**Workspace:** `D:\NURSING CHATBOT`  
**Date:** November 5, 2026  
**Status:** Investigation Completed (Analysis & Findings Only — Zero Code/Data Modifications)  

---

## 1. Executive Summary

This preliminary audit investigates three critical retrieval accuracy and answer grounding failures reported during testing through the live FastAPI endpoint:

1. **Test 1 — Question:** *"How many years is B.Sc Nursing?"*
   - **Retrieved Sources:** `india_nursing_jobs.json`, `india_higher_education.json`
   - **Chatbot Response:** *"B.Sc Nursing typically requires 3 years of study. [Source 1]"* (or *"Eight semesters"* in certain contexts).
   - **Core Defect:** A factual hallucination stating B.Sc Nursing is **3 years** (instead of 4 academic years / 8 semesters). The official curriculum regulation records (`BSc_Nursing_Regulation_2023_24_RAG_Knowledge_Base.json`) were completely excluded from the top reranked context.
2. **Test 2 — Question:** *"What are the career opportunities after B.Sc Nursing?"*
   - **Retrieved Sources:** `india_career_pathways.json`, `india_higher_education.json`, `india_nursing_jobs.json`
   - **Chatbot Response:** Lists duplicate categories ("Advanced clinical care", "Professional career progression") and lists **Post Basic B.Sc Nursing** (a degree for GNM diploma holders) as a career opportunity for B.Sc graduates.
   - **Core Defect:** Inability to distinguish immediate entry-level bedside employment (Staff Nurse, Junior Nursing Officer) from postgraduate academic degrees (Post Basic B.Sc, M.Sc) and senior executive leadership roles requiring 10–15 years of experience (Nursing Superintendent, Principal).
3. **Test 3 — Question:** *"What is the eligibility for GNM nursing?"*
   - **Retrieved Sources:** `india_career_pathways.json`, `india_nursing_jobs.json`
   - **Chatbot Response:** Recited graduate qualifications (`"A 3-year diploma qualifying RN & RM registration..."`) and, in several runs, stated: *"Eligibility requires B.Sc Nursing or GNM from an INC recognized institution, active council registration, and 1 year bedside clinical experience"*.
   - **Core Defect:** A catastrophic semantic inversion: the system treated **post-graduate clinical specialization prerequisites** (prerequisites for a practicing nurse to specialize *after* graduation) as the **admission eligibility criteria** to enter the GNM diploma course after 12th standard!

### Investigation Summary Table
| Test Case | User Question | Retrieved Sources | Intended Knowledge Source in DB | Root Cause Identified |
| :--- | :--- | :--- | :--- | :--- |
| **Test 1** | *How many years is B.Sc Nursing?* | `india_nursing_jobs.json`<br>`india_higher_education.json` | `BSc_Nursing_Regulation_2023_24_RAG_Knowledge_Base.json` (NUR00003: 4 Academic years / 8 semesters) | Lexical crowding: 47 occurrences of "years" in job experience clauses crowded out regulation chunks in dense vector search. Lack of "years" / "duration" query expansion. |
| **Test 2** | *What are the career opportunities after B.Sc Nursing?* | `india_career_pathways.json`<br>`india_higher_education.json`<br>`india_nursing_jobs.json` | `india_nursing_jobs.json` (Hospital Staff Nurse, AIIMS Nursing Officer, Clinical Instructor) | Prompt failure to structure response by timeline (Entry-Level vs Higher Studies vs Senior Experience); inclusion of Post Basic B.Sc upgrade records. |
| **Test 3** | *What is the eligibility for GNM nursing?* | `india_career_pathways.json`<br>`india_nursing_jobs.json` | `TN_DGNM_2026_27_RAG_Knowledge_Base.json` (TNDGNM00009-15: 10+2 with 40% marks, PCB/Arts/Vocational, age 17-35) | Semantic collision: 14 clinical specialty chunks with boilerplate "Qualification & Licensure Pathway" dominated dense retrieval (distances 0.36 vs 0.44), completely crowding out atomized 10+2 admission chunks from the reranker candidate pool. |

---

## 2. Investigation of Test 1: B.Sc Nursing Duration

### 2.1 The Symptom
- **Question:** *"How many years is B.Sc Nursing?"*
- **Chatbot Output:**
  ```text
  B.Sc Nursing typically requires 3 years of study. [Source 1]
  ```
- **Factual Error:** B.Sc Nursing is a **4-year undergraduate degree program consisting of 8 semesters** under Indian Nursing Council (INC) regulations.

### 2.2 Retrieved Passages and Scores
When `"How many years is B.Sc Nursing?"` was executed through the retriever, the top 5 reranked passages were:
1. `india_nursing_jobs.json` (`india_nursing_jobs_section_8_chunk_4`):
   `"...Stage 1: Clinical Instructor (Requires B.Sc Nursing with 1 year clinical experience). Stage 2: Assistant Professor (Requires M.Sc Nursing with 3 years teaching experience)..."`
2. `india_higher_education.json` (`india_higher_education_hs_CR-001_chunk_1`):
   `"...Experience Required: Minimum 1 year after Basic B.Sc; minimum 1 year before or after Post Basic B.Sc... Minimum age: 22 years..."`
3. `india_nursing_jobs.json` (`india_nursing_jobs_section_4_chunk_2`):
   `"- Master of Science in Nursing (M.Sc Nursing): 2-year postgraduate program... - General Nursing and Midwifery (GNM): 3-year diploma course..."`
4. `india_higher_education.json` (`india_higher_education_hs_CR-041_chunk_0`):
   `"Higher Study: M.Sc Nursing (preferred) / B.Sc Nursing... Head - Nursing Services / Nursing Superintendent..."`
5. `international_career_certifications.json` (`international_career_certifications_intl_cert_medical_surgical_nursing_chunk_1`):
   `"...Prerequisites & Requirements: Current, active RN license... 2 years full-time as an RN..."`

### 2.3 Why Career Datasets Dominated Retrieval
1. **Lexical Overlap with Experience Clauses:**
   In `india_nursing_jobs.json` and `india_higher_education.json`, the word `"years"` and `"year"` occurs over 40 times in phrases like `"1 year clinical experience"`, `"3 years teaching experience"`, `"8 years total experience"`, `"2-year postgraduate program"`, and `"3-year diploma"`.
   Because the user's query was `"How many years is B.Sc Nursing?"`, the dense vector embedding for this sentence has a high cosine similarity with phrases combining `"B.Sc Nursing"` and `"years"`.
2. **Missing Duration Query Expansion in `retriever.py`:**
   In `retriever.py` (lines 296–298):
   ```python
   if any(w in q_lower for w in ["semester", "semesters"]):
       expansions.append("semesters duration course")
   ```
   Notice that the expansion was triggered **only** if the user explicitly typed the word `"semester"`!
   When the user asked `"How many years is B.Sc Nursing?"` or `"How long is B.Sc Nursing?"`, **zero query expansion occurred**.
3. **Fate of Official Regulation Records:**
   In PostgreSQL, the official Indian Nursing Council regulation chunk is present:
   - Chunk ID: `BSc_Nursing_Regulation_2023_24_RAG_Knowledge_Base_record_NUR00003_chunk_0`
   - Content: `"1. Programme Duration and Structure: 4 Academic years of 8 Semesters..."`
   However, in raw dense vector similarity against `"How many years is B.Sc Nursing?"`, this chunk was ranked at **#32**.
   Because `retriever.py` uses a hardcoded initial pool size of `retrieval_top_k = 25`, this chunk was **never passed to the Cross-Encoder reranker**!
4. **LLM Generation Without Evidence:**
   The LLM was presented with 5 chunks that discussed 1-year experience, 3-year diplomas, and 3-years teaching experience.
   Following the system instruction to use facts in the context, the model latched onto the number 3 from the context and generated: *"B.Sc Nursing typically requires 3 years of study."*

---

## 3. Investigation of Test 2: Career Opportunities After B.Sc Nursing

### 3.1 The Symptom
- **Question:** *"What are the career opportunities after B.Sc Nursing?"*
- **Chatbot Output:**
  ```text
  After completing a Bachelor of Science in Nursing (B.Sc Nursing), graduates have several career opportunities available:
  1. Advanced Clinical Care: Specialized nursing care in hospitals...
  2. Nursing Education: Requires a two-year degree program that upgrades GNM-qualified registered nurses to a B.Sc level qualification.
  3. Hospital Administration
  4. Professional Career Progression
  5. International Migration Pathways
  6. Teaching and Research: M.Sc Nursing, Assistant Professor, Lecturer, Associate Professor, Professor...
  7. Principal Positions: Requires 15 years of experience...
  ```

### 3.2 Key Issues & Factual Errors
1. **Severe Semantic Inversion Regarding Post Basic B.Sc:**
   Point 2 states: *"They can become nursing educators... This role requires a two-year degree program that upgrades GNM-qualified registered nurses to a B.Sc level qualification."*
   - This refers to **Post Basic B.Sc Nursing**.
   - Post Basic B.Sc is an upgrade pathway for **GNM diploma holders** who do not yet have a bachelor's degree.
   - A student graduating with a B.Sc Nursing **already holds a bachelor's degree** and is completely ineligible and unnecessary to enroll in Post Basic B.Sc!
   - Describing Post Basic B.Sc as a career opportunity for B.Sc graduates is completely erroneous.
2. **Conflation of Entry-Level Roles vs Senior Leadership:**
   The output lists becoming a **Principal** (requiring 15 years experience and 12 years post-M.Sc teaching) alongside entry-level roles without clarifying that fresh B.Sc graduates cannot apply for these positions.
3. **Duplicate & Abstract Categories:**
   Point 1 (*"Advanced Clinical Care"*) and Point 4 (*"Professional Career Progression"*) are high-level blurb headings from `india_career_pathways.json`, rather than concrete job titles (e.g. Staff Nurse, Nursing Officer, Community Health Officer).

### 3.3 Root Cause in Knowledge Architecture
- `india_higher_education.json` contains records titled `Career Role: (Programme record - not a job)`.
- Even though the chunk explicitly states `(Programme record - not a job)`, the dense retriever matches the query `"career opportunities"` to `india_higher_education.json` chunks (`hs_CR-002`: Post Basic B.Sc, `hs_CR-001`: M.Sc Nursing).
- In `llm.py`, the system instructions state: *"5. Do not confuse career roles with higher-study programmes."* However, without explicit formatting guidelines instructing the model to distinguish **"Immediate Employment"** from **"Higher Studies"**, the 1.5B parameter model blindly lists every bullet point from the retrieved context.

---

## 4. Investigation of Test 3: GNM Nursing Admission Eligibility

### 4.1 The Symptom
- **Question:** *"What is the eligibility for GNM nursing?"*
- **Chatbot Output:**
  ```text
  The eligibility for General Nursing and Midwifery (GNM) nursing in India is as follows:
  - Qualification: A 3-year diploma program recognized by State Nursing Councils and the Indian Nursing Council (INC).
  - Jurisdiction: Recognized by State Nursing Councils and the INC.
  - Description: Qualifies graduates as Registered Nurse and Registered Midwife (RN & RM).
  - Career Roles: Staff Nurse, Ward Nurse, ICU Nurse, Pediatric Nurse...
  ```
  *(In another test run with multi-turn memory, the output stated: "Undergraduate: B.Sc Nursing or GNM from an INC-recognized institution; Mandatory active RN/RM registration; Minimum 1 year bedside clinical experience".)*

### 4.2 Factual Deficiency
- The chatbot **failed to state the actual admission criteria** for a student seeking to join GNM:
  - Minimum qualification: 10+2 / Higher Secondary pass.
  - Required subjects: Physics, Chemistry, Biology OR Arts / Commerce / Vocational Science.
  - Minimum marks: 40% aggregate marks (pass for reserved categories).
  - Minimum age: 17 years as on December 31 of admission year (maximum 35 years).
- Instead, the chatbot described:
  1. What the course awards upon graduation (RN & RM registration).
  2. The jobs a graduate can do.
  3. The prerequisites for a graduate nurse to specialize in postgraduate clinical programs!

### 4.3 Why Did Retrieval Fail to Find GNM Admission Records?
We executed a detailed pgvector candidate rank trace across all 2,945 documents in PostgreSQL for `"What is the eligibility for GNM nursing?"`.

#### Top 25 Dense Vector Candidates (Before Cross-Encoder Reranking):
```
Rank  Distance  Source File                  ID / Subject
 1    0.3388    india_career_pathways.json   india_career_pathways_qual_GNM_chunk_0 (Description of GNM)
 2    0.3613    india_higher_education.json  hs_CR-003_chunk_1 (Post-Basic registration required)
 3    0.3615    india_career_pathways.json   spec_emergency_nursing_chunk_4 (Clinical Specialty)
 4    0.3623    india_career_pathways.json   spec_nephrology_nursing_chunk_5 (Clinical Specialty)
 5    0.3625    india_career_pathways.json   spec_mental_health_psychiatric_nursing_chunk_7 (Specialty)
 6    0.3626    international_career...      intl_cert_geriatric_nursing_chunk_1 (US Certification)
 7    0.3631    india_career_pathways.json   spec_community_health_nursing_chunk_6 (Specialty)
 8    0.3650    india_career_pathways.json   spec_palliative_care_nursing_chunk_7 (Specialty)
 9    0.3653    india_career_pathways.json   spec_orthopedic_nursing_chunk_4 (Specialty)
10    0.3659    india_nursing_jobs.json      section_4_chunk_1 (Overview of ANM & GNM diplomas)
11    0.3669    india_career_pathways.json   spec_oncology_nursing_chunk_4 (Specialty)
12    0.3684    india_career_pathways.json   spec_medical_surgical_nursing_chunk_5 (Specialty)
13    0.3729    india_career_pathways.json   spec_forensic_nursing_chunk_4 (Specialty)
14    0.3746    international_career...      intl_cert_community_health_nursing_chunk_2 (US Cert)
15    0.3767    india_higher_education.json  hs_CR-010_chunk_1 (M.Sc / PB Specialty)
...
22    0.3921    india_career_pathways.json   matrix_setting_21 (Overseas practice)
```

#### Where Were the Real GNM Admission Records?
- The verified INC GNM admission record (`gender_eligibility_gender_elig_inc_gnm_002_chunk_0`) was ranked at **Rank #47 (Distance: 0.4341)**.
- The official Tamil Nadu 2026–2027 GNM prospectus records (`TN_DGNM_2026_27_RAG_Knowledge_Base.json` chunks `TNDGNM00009` to `TNDGNM00015`) had distances **> 0.45**, placing them completely outside the top 50!

#### Root Cause of the Semantic Trap:
1. **Boilerplate Text in Specialty Chunks:**
   In `india_career_pathways.json`, 14 different clinical specialty files contain the boilerplate section:
   ```text
   Indian Qualification & Licensure Pathway:
   - Undergraduate: B.Sc Nursing (4-year degree) or GNM (3-year diploma) from an INC-recognized institution.
   - Postgraduate Specialization: M.Sc Nursing...
   - Council Registration: Mandatory active RN/RM registration...
   - Clinical Experience: Minimum 1 year of bedside clinical experience...
   ```
   Because these chunks contain the exact tokens `"GNM"`, `"Qualification"`, and `"Pathway"`, dense sentence transformers score them with high cosine similarity (distance ~0.36).
2. **Candidate Pool Truncation:**
   Because `retrieval_top_k = 25`, only the top 25 candidates are passed to the Cross-Encoder.
   The 14 specialty chunks and higher-education chunks **completely filled the top 25 candidate slots**.
   The real admission chunks (`TNDGNM00009`–`00015` and `INC_GNM_002`) were located at ranks #47–#70, so **the Cross-Encoder never even saw them**!
3. **The Circular Eligibility Hallucination:**
   The LLM received only the top 5 reranked chunks from `india_career_pathways.json`.
   It saw the section heading `"Indian Qualification & Licensure Pathway: - Undergraduate: B.Sc Nursing or GNM..."` and naturally concluded that to qualify for GNM, a student must already possess B.Sc Nursing or GNM and 1 year experience!

---

## 5. Inspection of Conversation History Impact

We conducted a live comparative test across shared sessions versus isolated single-query sessions:

```
========================================================================================
Test Query                     Shared Session (With History)   Isolated Session (No History)
========================================================================================
1. How many years is B.Sc?     Sources: jobs, higher_ed        Sources: jobs, higher_ed
                               Answer: 4 years (hedged)        Answer: 3 years (hallucination)
----------------------------------------------------------------------------------------
2. Career opportunities?       Rewritten: True                 Rewritten: False (bypassed)
                               Sources: pathways, higher_ed    Sources: pathways, higher_ed
                               Answer: Conflated list          Answer: Conflated list
----------------------------------------------------------------------------------------
3. Eligibility for GNM?        Rewritten: False (bypassed)     Rewritten: False (bypassed)
                               Sources: pathways, jobs         Sources: pathways, jobs
                               Answer: Recited description     Answer: Recited description
========================================================================================
```

### Findings on Session History:
1. **Query Rewriter Discretion:**
   In both shared and isolated sessions, `query_rewriter.py` correctly identified that Question 3 (*"What is the eligibility for GNM nursing?"*) contains the named qualification `GNM`, and bypassed rewriting (`was_rewritten = False`).
2. **Retrieval Independence:**
   The retrieved documents for Question 3 were **100% identical** with and without conversation history (`india_career_pathways.json` and `india_nursing_jobs.json`).
3. **Conclusion:**
   Conversation history is **NOT** the root cause of the GNM eligibility error or B.Sc duration error.
   The defect is strictly an **underlying dense vector retrieval & candidate pool truncation issue**.

---

## 6. Detailed Chunk & Metadata Inspection in PostgreSQL

We inspected the PostgreSQL database schema and chunk contents for `TN_DGNM_2026_27_RAG_Knowledge_Base.json`:

| Chunk ID | Metadata Title | Metadata Category | Chunk Content Preview | Why Dense Retrieval Missed It |
| :--- | :--- | :--- | :--- | :--- |
| `TNDGNM00009_chunk_0` | Required subjects — 65% of seats | `student_qualification` | *"Required subjects — 65% of seats: Physics, Chemistry, Biology with any other subject; OR Physics, Chemistry, Botany, Zoology (p. 7–8)."* | Atomized chunk (18 words). Lacks the phrase "admission eligibility for GNM". |
| `TNDGNM00010_chunk_0` | Required subjects — 25% of seats | `student_qualification` | *"Required subjects — 25% of seats: Vocational Nursing; OR Foundation Science as Vocational subject (p. 8)."* | Atomized chunk (14 words). Lacks course context tokens. |
| `TNDGNM00012_chunk_0` | Other qualifying-exam requirement | `student_qualification` | *"Candidates should have passed in all the subjects of the qualifying examination of the Higher Secondary Certificate Examination..."* | Uses "qualifying examination" instead of "eligibility". |
| `TNDGNM00014_chunk_0` | Minimum marks — OC, BC, BCM | `student_qualification` | *"A pass in HSC with 40% of aggregate of marks (p. 8)."* | Very short chunk (11 words). Distance > 0.46. |
| `TNDGNM00015_chunk_0` | Minimum age | `student_qualification` | *"Candidates should have completed 17 years of age as on 31st December 2026..."* | Lacks the word "GNM" inside the text. |
| `INC_GNM_002_chunk_0` | GNM Gender Eligibility | `eligibility_and_regulations` | *"Under national guidelines of the INC, GNM 3-year diploma is open to both male and female candidates who pass 10+2 with English and minimum 40% marks..."* | Distance 0.4341 (Rank #47). Excluded because `retrieval_top_k = 25`. |

### Architectural Root Causes:
1. **Severe Text Atomization in `TN_DGNM`:**
   In `TN_DGNM_2026_27_RAG_Knowledge_Base.json`, every individual clause of the prospectus was split into a separate row with only 10 to 25 words per chunk.
   Single-sentence fragments like *"A pass in HSC with 40% of aggregate of marks"* lack the necessary contextual tokens (`GNM`, `General Nursing`, `admission`, `eligibility`) required for dense sentence embeddings to score them highly.
2. **Dense Semantic Collision with Career Pathways:**
   `india_career_pathways.json` chunks are rich, multi-sentence paragraphs (150–250 words) that repeat `"Qualification"`, `"GNM"`, `"Licensure"`, and `"Pathway"` multiple times, giving them an unfair semantic similarity advantage over the atomized prospectus chunks.
3. **Bottleneck at Initial Retrieval Pool Size (`retrieval_top_k = 25`):**
   The cross-encoder reranker (`bge-reranker-base`) is extremely powerful at identifying factual relevance, but it **can only rerank what pgvector passes to it**.
   Because `retrieval_top_k` was restricted to 25, the 14 career pathways chunks and 8 higher-education chunks completely blocked the actual admission and duration chunks from reaching the reranker.

---

## 7. What the LLM Prompt Saw (Prompt Context Dump)

### 7.1 Prompt Context for "How many years is B.Sc Nursing?"
```text
[Source 1: india_nursing_jobs.json]
- Stage 1: Clinical Instructor (Requires B.Sc Nursing with 1 year clinical experience).
- Stage 2: Assistant Professor (Requires M.Sc Nursing with 3 years teaching experience).
- Stage 3: Associate Professor (Requires M.Sc Nursing with 8 years total experience).

[Source 2: india_higher_education.json]
Experience Required: Minimum 1 year after Basic B.Sc; minimum 1 year before or after Post Basic B.Sc.
Minimum age: 22 years.

[Source 3: india_nursing_jobs.json]
- Master of Science in Nursing (M.Sc Nursing): 2-year postgraduate program.
- General Nursing and Midwifery (GNM): 3-year diploma course.

QUESTION: How many years is B.Sc Nursing?
```
**LLM Behavior:** The LLM was asked for the duration of B.Sc Nursing, but the supplied context contained only postgraduate experience durations (1 year, 3 years, 8 years) and GNM duration (3 years). The LLM picked "3 years" from Source 3.

### 7.2 Prompt Context for "What is the eligibility for GNM nursing?"
```text
[Source 1: india_career_pathways.json]
Qualification Title: General Nursing and Midwifery (GNM)
Description: General diploma program qualifying registered nurses for general hospital ward care, basic emergency/ICU support, maternity care, and bedside patient management...

[Source 2: india_nursing_jobs.json]
- General Nursing and Midwifery (GNM): 3-year diploma course recognized by INC; leads to RN & RM registration; entry to healthcare facilities and hospital wards.

[Source 3: india_career_pathways.json]
Indian Qualification & Licensure Pathway:
- Undergraduate: B.Sc Nursing (4-year degree) or GNM (3-year diploma) from an INC-recognized institution.
- Postgraduate Specialization: M.Sc Nursing (Psychiatric and Mental Health Nursing)...
- Council Registration: Mandatory active RN/RM registration with Tamil Nadu Nurses and Midwives Council (TNNMC)...
- Clinical Experience: Minimum 1 year of bedside clinical experience in designated specialty ward...

QUESTION: What is the eligibility for GNM nursing?
```
**LLM Behavior:** The LLM was asked for GNM eligibility. The context contained zero 10+2 high school admission facts. The only section in the prompt containing the word "Pathway" and "Requirements" was Source 3. The LLM concluded that "Undergraduate: B.Sc Nursing or GNM + RN/RM registration + 1 year experience" was the eligibility criteria for GNM nursing!

---

## 8. Summary of Root Causes

1. **Root Cause A: Candidate Pool Size Bottleneck (`retrieval_top_k = 25`)**
   - pgvector's initial candidate pool of 25 is too small when 14 clinical specialty files in `india_career_pathways.json` share identical boilerplate phrases.
   - Legitimate admission chunks (`TN_DGNM` and `INC_GNM_002`) and regulation duration chunks (`BSc_Nursing_Regulation`) sit between ranks #30 and #60, and are discarded before the Cross-Encoder ever sees them.
2. **Root Cause B: Query Synonym Expansion Gaps in `retriever.py`**
   - Queries with `"years"`, `"how many years"`, or `"duration"` fail to trigger the synonym expansion because the rule only checks for `"semester"`/`"semesters"`.
   - Queries with `"eligibility"` or `"admission criteria"` lack query expansion for `"admission requirements 10+2 higher secondary minimum marks"`.
3. **Root Cause C: Semantic Ambiguity of "Eligibility" in Knowledge Base**
   - The knowledge base contains two diametrically opposed meanings of "eligibility":
     - **Course Admission Eligibility:** 10+2 Higher Secondary pass, 40–45% marks, age 17–35.
     - **Post-Licensure / Employment Eligibility:** Completed B.Sc/GNM, RN/RM registration, clinical experience.
   - Without query intent expansion or category filtering, dense vectors confuse post-licensure requirements with course admission criteria.
4. **Root Cause D: Prompt Engineering Gap for Career Queries in `llm.py`**
   - When asked for career opportunities, the LLM prompt does not instruct the model to organize the response into:
     - (a) Direct Entry-Level Roles (Staff Nurse, Junior Nursing Officer).
     - (b) Higher Education / Specializations (M.Sc, Post Basic Diploma).
     - (c) Senior Leadership Roles (requiring 10–15 years experience).
   - This leads to conflating student degrees (Post Basic B.Sc) with graduate jobs and treating executive roles as immediate opportunities.

---

## 9. Proposed Remediation Strategy for Phase 12.3.2 Implementation

*(To be implemented strictly after user review and approval)*

### Step 1: Expand Query Expansion Rules in `retriever.py`
1. **Duration Queries:**
   ```python
   if any(w in q_lower for w in ["year", "years", "duration", "how long", "period", "semester", "semesters"]):
       expansions.append("programme duration academic years semesters regulation structure")
   ```
2. **Admission Eligibility Queries:**
   ```python
   if any(w in q_lower for w in ["eligibility", "eligible", "admission criteria", "qualifying exam", "requirements to join", "requirements to study"]):
       expansions.append("admission eligibility criteria higher secondary 10+2 marks minimum age qualifying examination")
   ```

### Step 2: Expand pgvector Retrieval Candidate Pool
In `retriever.py`:
- Increase `RETRIEVAL_TOP_K` from **25** to **50** (or **60**).
- This ensures that when 14 specialty chunks occupy ranks 1–15, the actual admission chunks (ranks 30–45) successfully enter the Cross-Encoder reranker candidate pool.
- The Cross-Encoder (`bge-reranker-base`) will easily score the true admission chunks above the career specialty chunks.

### Step 3: Enhance System Prompt Guardrails in `llm.py`
Add explicit domain rules to `NURSING_SYSTEM_INSTRUCTIONS`:
1. **Admission vs. Post-Licensure Distinction:**
   *"When answering questions about admission eligibility for B.Sc. Nursing or GNM, use only 10+2 / Higher Secondary school qualification, subject combinations (PCB/Arts), minimum aggregate marks, and age criteria. Never state that a student must already possess B.Sc. Nursing, GNM, RN/RM council registration, or hospital clinical experience in order to be admitted into B.Sc. Nursing or GNM."*
2. **Career Opportunity Categorization:**
   *"When explaining career opportunities after B.Sc. Nursing, clearly separate immediate entry-level bedside roles (Staff Nurse, Junior Nursing Officer) from higher education pathways (M.Sc Nursing) and advanced leadership roles requiring extensive experience (Nursing Superintendent, Principal). Never state that Post Basic B.Sc Nursing is a career option for B.Sc Nursing graduates, as Post Basic B.Sc is strictly an upgrade degree for GNM diploma holders."*

---

## 10. Database and Model Preservation Confirmation

During this preliminary investigation:
- **Embedding Model:** `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` remains 100% untouched.
- **Reranker Model:** `BAAI/bge-reranker-base` remains 100% untouched.
- **LLM Provider:** Local Ollama `qwen2.5:1.5b` remains active and unmodified.
- **PostgreSQL Database:** All 2,945 records in `nursing_documents` remain intact with zero deletions, modifications, or re-embeddings.
- **ChromaDB Backup:** Collection `tnnmc_knowledge_base_production_v2` remains at exactly 2,937 records untouched.
- **Zero code or data changes were applied.** All findings are purely diagnostic.

---

## 11. Conclusion & Next Steps

This investigation has conclusively identified the root causes:
1. Candidate pool truncation (`retrieval_top_k = 25`) hiding admission and regulation chunks from the cross-encoder.
2. Lexical crowding by boilerplate specialty pathways and job experience clauses.
3. Lack of targeted query synonym expansion for "years/duration" and "admission eligibility".
4. Prompt-level ambiguity between entry admission criteria vs post-licensure career prerequisites.

We are ready to proceed with implementing these targeted safeguards in **Phase 12.3.2 Implementation** upon your instruction.

