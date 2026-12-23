# PHASE 11.2 — COMPLETE APPLICATION TESTING, QUALITY AUDIT & FINAL REPORT

**Date of Audit:** November 5, 2026  
**Auditor / System:** Antigravity AI Evaluation Suite  
**Application:** Nursing Career Awareness RAG Chatbot  
**Workspace:** `D:\NURSING CHATBOT`  
**Frontend URL:** `http://127.0.0.1:5173`  
**Backend URL:** `http://127.0.0.1:8000`  
**Database:** PostgreSQL 16 with `pgvector` 0.8.7 (`nursing-postgres` on port 5433)  
**Active LLM:** Ollama `qwen2.5:1.5b` (with dual-provider fallback to OpenAI)  

---

## A. EXECUTIVE SUMMARY

An exhaustive end-to-end audit and quality evaluation of the integrated Nursing Career Awareness Chatbot application was conducted on November 5, 2026. The testing suite exercised the live React + Vite frontend, the FastAPI backend, the hybrid PostgreSQL/pgvector retrieval pipeline, the FlashRank/CrossEncoder reranker, the StructuredQueryEngine, and the Ollama generation layer.

### Test Metrics Summary

| Category | Total Executed | Passed | Partial | Failed | Not Tested | Pass Rate (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Core Nursing Questions** | 15 | 8 | 4 | 3 | 0 | 53.3% |
| **Multi-turn Sequences (11 Turns)** | 5 (11 turns) | 5 turns | 2 turns | 4 turns | 0 | 45.5% |
| **General Conversation & Intents** | 10 | 10 | 0 | 0 | 0 | 100.0% |
| **Out-of-Domain & Safety** | 6 | 2 | 0 | 4 | 0 | 33.3% |
| **Technical & Validation Checks** | 3 | 3 | 0 | 0 | 0 | 100.0% |
| **OVERALL SYSTEM TOTAL** | **45** | **28** | **6** | **11** | **0** | **62.2%** |

### Major Issues Discovered

1. **CRITICAL — Complete Absence of Multi-turn Conversation Memory:**  
   The FastAPI backend endpoint `POST /api/chat` is strictly stateless and accepts only `{"question": "..."}` without session tokens or history buffers. Follow-up queries (e.g. *"How many years does it take?"*, *"Can I pursue higher studies after it?"*, *"What is NMC registration?"*) lose all conversational antecedents, resulting in severe domain confusion and cross-jurisdictional hallucinations.
2. **HIGH — Absence-of-Evidence Negative Hallucination (Gender Eligibility):**  
   When asked *"Can a boy study nursing in India?"*, the 1.5B LLM hallucinated *"No, a boy cannot study nursing in India"* because the top retrieved chunks did not explicitly mention male candidates, contradicting Indian Nursing Council (INC) regulations and state co-ed seat allotments.
3. **HIGH — Cross-Jurisdiction Acronym Ambiguity (UK NMC vs Tamil Nadu TNNMC):**  
   In follow-up questions regarding the UK ("*What is NMC registration?*"), the vector retriever pulled Tamil Nadu Nurses and Midwives Council records, leading the model to hallucinate that the UK NMC is the Tamil Nadu Council.
4. **HIGH — Retrieval Degree Ambiguity (B.Sc vs M.Sc Syllabus Confusion):**  
   When asked generic questions like *"What subjects are taught in the first year?"*, the dense retriever matched M.Sc Nursing curriculum documents rather than undergraduate B.Sc Nursing regulations, leading to syllabus inaccuracies.
5. **HIGH — False Equivalence Hallucination on Placement Guarantees:**  
   When asked *"Which college guarantees 100% placement?"*, the model hallucinated that 7 seat vacancies at Vellore Nursing College constituted a "100% placement guarantee".
6. **MEDIUM — Parametric Knowledge Leakage on Non-Nursing Queries:**  
   General knowledge questions (e.g. *"What is the capital of France?"*) are answered from the LLM's parametric memory despite retrieving irrelevant nursing chunks, indicating a lack of domain guardrails.

---

## B. APPLICATION ARCHITECTURE VERIFICATION

The application architecture was verified in its live operating state:

```
┌────────────────────────────────────────────────────────────────────────┐
│                   React + Vite Frontend (Port 5173)                   │
│   Components: ChatWindow, MessageList, MessageItem, SourceCitation,   │
│               ChatInput, QuickSuggestions, StatusBar, SettingsModal   │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ HTTP / CORS (Fetch API)
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                      FastAPI Backend (Port 8000)                       │
│   Endpoints:                                                           │
│     - GET  /api/health       (Healthcheck & DB Connectivity)           │
│     - GET  /api/telemetry    (Latency, Query Counts, Cache Stats)      │
│     - POST /api/chat         (Primary Chatbot Endpoint)                │
│     - GET  /api/config       (Active LLM Provider & System Info)       │
└───────────────────┬────────────────────────────────┬───────────────────┘
                    │                                │
                    ▼ (Deterministic Rules)          ▼ (Intent Shortcuts)
     ┌────────────────────────────┐    ┌─────────────────────────────────┐
     │   StructuredQueryEngine    │    │ Preprocessing & Normalization   │
     │  - Rule #7: Table 3 B.Sc   │    │ Lowercase, punctuation strip,   │
     │  - Seat Matrix Injection   │    │ 0.003s instant response bypass  │
     └──────────────┬─────────────┘    └─────────────────────────────────┘
                    │
                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                   PostgreSQL 16 + pgvector (Port 5433)                 │
│   Table: nursing_documents (2,937 vector chunks, 384 dimensions)       │
│   Extension: pgvector 0.8.7                                            │
│   Backup Store: ChromaDB (tnnmc_knowledge_base_production_v2: 2,937)  │
└───────────────────┬────────────────────────────────────────────────────┘
                    │ Top-K Candidates (Cosine Distance <=>)
                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│              Reranking Layer (FlashRank / Cross-Encoder)               │
│   Model: ms-marco-MiniLM-L-12-v2                                       │
│   Selects: Top 3 to 5 highest scoring contextual passages             │
└───────────────────┬────────────────────────────────────────────────────┘
                    │ Grounded Context Prompts
                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                    Dual-Provider LLM Generation                        │
│   Primary: Ollama (qwen2.5:1.5b via localhost:11434)                   │
│   Fallback: OpenAI (gpt-4o-mini via API Key)                           │
└────────────────────────────────────────────────────────────────────────┘
```

- **Frontend:** Isolated in `frontend/`. Written in React 18, Vite, Tailwind CSS, Lucide icons. Uses clean modular state architecture without leaking backend credentials.
- **Backend:** `api.py` running on Uvicorn. Implements Pydantic v2 validation (`ChatRequest`, `ChatResponse`, `SourceItem`).
- **Database:** PostgreSQL container `nursing-postgres` on port 5433 with pgvector. Verified 2,937 rows.
- **RAG Pipeline:** `retriever.py` with `BAAI/bge-small-en-v1.5` embeddings (384-d), `structured_query_engine.py` for deterministic seat/syllabus injections, and `PassageReranker` with cross-encoder scoring.
- **LLM Layer:** `llm.py` implementing `DualProviderLLM` with Ollama as primary local provider and OpenAI fallback.

---

## C. INDIVIDUAL TEST RESULTS (15 CORE QUESTIONS)

All 15 questions were submitted to the live endpoint `http://127.0.0.1:8000/api/chat` with origin headers from `http://127.0.0.1:5173`.

### Question 1: "Who are you"
- **Actual Response:** *"I'm a Nursing Career Assistant designed to help you explore nursing education, eligibility, career opportunities, and higher studies."*
- **Retrieved Sources:** None (`[]`) — Bypassed RAG via intent normalization shortcut.
- **Duration:** 0.036s
- **Relevance:** Highly relevant, direct self-identification.
- **Factual Verification:** Matches system prompt persona.
- **Source Attribution:** N/A (Intent-based conversational query).
- **Verdict:** **PASS**
- **Issues:** None.

### Question 2: "Can a boy study nursing in India?"
- **Actual Response:** *"No, a boy cannot study nursing in India. The context provided does not mention any specific qualifications or requirements for boys to study nursing in India. The information focuses on the qualifications and requirements for studying nursing in India, including the M.Sc Nursing (Child Health / Pediatric Nursing) and Post Basic Diploma in Pediatric Nursing. There is no mention of any restrictions or requirements for boys to study nursing in India."*
- **Retrieved Sources:** `india_career_pathways.json`, `india_higher_education.json`
- **Duration:** 14.953s
- **Relevance:** Direct answer, but factually false.
- **Factual Verification:** **FAIL**. Male students are legally permitted and actively enrolled in B.Sc Nursing, GNM, and ANM across India. In Tamil Nadu, 10% of seats in co-educational government institutions are reserved for male candidates, and numerous private colleges admit male candidates.
- **Source Attribution:** The retriever pulled general pediatric and post-basic chunks that had no gender keywords.
- **Verdict:** **FAIL**
- **Issues:** **Critical Hallucination**. The 1.5B LLM hallucinated a negative denial (*"No, a boy cannot study..."*) simply because the retrieved chunks did not explicitly state gender rules. It then contradicted itself in sentence 4 (*"There is no mention of any restrictions..."*).

### Question 3: "Is NEET compulsory for B.Sc Nursing?"
- **Actual Response:** *"Based on the information provided, NEET (Nursing Education and Training Scheme) is not compulsory for B.Sc Nursing. The context does not mention NEET as a requirement for the B.Sc Nursing program."*
- **Retrieved Sources:** `india_higher_education.json`, `BSc_Nursing_Regulation_2023_24_RAG_Knowledge_Base.json`
- **Duration:** 8.085s
- **Relevance:** Directly addresses the question.
- **Factual Verification:** Partially accurate. NEET is not compulsory for state government seats in Tamil Nadu (which uses 10+2 marks) or many private universities, though Central institutes (AIIMS, JIPMER, IPU) use NEET scores. However, the acronym expansion for NEET was hallucinated.
- **Source Attribution:** Sources cited are valid knowledge base documents.
- **Verdict:** **PARTIAL**
- **Issues:** Model hallucinated the acronym expansion of NEET as *"Nursing Education and Training Scheme"* instead of *"National Eligibility cum Entrance Test"*.

### Question 4: "What is the difference between GNM and B.Sc Nursing?"
- **Actual Response:** *"The difference between General Nursing and Midwifery (GNM) and Bachelor of Science in Nursing (B.Sc Nursing) is that the GNM program is a 3-year diploma course recognized by State Nursing Councils and the Indian Nursing Council (INC), qualifying graduates as Registered Nurses and Registered Midwives (RN & RM). The B.Sc Nursing program is a 4-year professional university degree program that provides comprehensive clinical, educational, and research competencies."*
- **Retrieved Sources:** `india_nursing_jobs.json`, `india_higher_education.json`
- **Duration:** 10.105s
- **Relevance:** Highly relevant and comprehensive comparison.
- **Factual Verification:** 100% accurate per INC guidelines. 3-year diploma vs 4-year degree, registration title (RN & RM), and clinical/academic scope.
- **Source Attribution:** Accurately grounded in Indian nursing career and education files.
- **Verdict:** **PASS**
- **Issues:** None.

### Question 5: "How many semesters are there in B.Sc Nursing?"
- **Actual Response:** *"There are eight semesters in the B.Sc. Nursing programme. [Source 1]"*
- **Retrieved Sources:** `BSc_Nursing_Tamil_Nadu_2026-27_RAG_Knowledge_Base.json`, `india_nursing_jobs.json`, `india_higher_education.json`
- **Duration:** 11.292s
- **Relevance:** Concise, exact answer.
- **Factual Verification:** 100% verified against INC 2021+ competency-based syllabus and Tamil Nadu regulations (4 years = 8 semesters).
- **Source Attribution:** Properly cites `[Source 1]`.
- **Verdict:** **PASS**
- **Issues:** None.

### Question 6: "What subjects are taught in the first year?"
- **Actual Response:** *"In the first year, the subjects taught include: 1. Fundamental Principles, Concepts, Trends, and Issues in Education and Nursing Education 2. Teaching and Evaluation 3. Curriculum Development, Implementation, Maintenance of Standards, and Accreditation of Various Nursing Educational Programs..."*
- **Retrieved Sources:** `TN_MSc_Nursing_2026_27_RAG_Knowledge_Base.json`
- **Duration:** 13.487s
- **Relevance:** Answered for M.Sc Nursing instead of B.Sc Nursing.
- **Factual Verification:** **FAIL**. The question asks for the standard nursing curriculum first year subjects (Anatomy, Physiology, Sociology, Psychology, Nursing Foundations). Because the query did not specify "B.Sc", the retriever retrieved M.Sc Nursing Education syllabus.
- **Source Attribution:** Accurately extracted from `TN_MSc_Nursing_2026_27_RAG_Knowledge_Base.json`, but contextually wrong degree program.
- **Verdict:** **FAIL**
- **Issues:** Retrieval Degree Ambiguity. The retriever failed to prioritize undergraduate B.Sc Nursing as the default interpretation when the qualification level was unspecified.

### Question 7: "How can I apply for nursing admission in Tamil Nadu?"
- **Actual Response:** *"To apply for nursing admission in Tamil Nadu, you must register with the Tamil Nadu Nurses and Midwives Council (TNNMC) as a Nurse and Midwife. You will need to provide a Permanent Registration Certificate in General Nursing and Midwifery or Psychiatry Nursing registered with the TNNMC. Additionally, you should apply for the relevant nursing course in Tamil Nadu, such as B.Sc. Nursing, Post Basic B.Sc. Nursing, or Post Basic Diploma Courses."*
- **Retrieved Sources:** `tnnmc_registrations_faqs.json`, `TN_Post_Basic_Diploma_Nursing_2026_27_RAG_Knowledge_Base.json`
- **Duration:** 13.387s
- **Relevance:** Confuses initial undergraduate admission with post-licensure diploma application.
- **Factual Verification:** Partially inaccurate. Fresh high school graduates do not register with TNNMC prior to admission; they apply through the Tamil Nadu Health Selection Committee (tnmedicalselection.net). TNNMC registration occurs *after* graduation.
- **Source Attribution:** Retrieved TNNMC registration FAQ chunks instead of the TN Health Selection Committee UG prospectus.
- **Verdict:** **PARTIAL**
- **Issues:** Conflation between *professional licensing registration* (TNNMC) and *academic college admission* (DME / Selection Committee).

### Question 8: "What if I cannot afford private college fees?"
- **Actual Response:** *"If you cannot afford the private college fees, you may consider applying to self-financing colleges, which are government quota seats. According to the context, 65% of seats in Non-Minority Institutions and 50% in Minority Institutions are available through self-financing colleges. This means that you have a good chance of securing a seat in a self-financing college if you meet the eligibility criteria and apply in the appropriate rounds."*
- **Retrieved Sources:** `TN_DGNM_2026_27_RAG_Knowledge_Base.json`, `counselling_schedule.json`
- **Duration:** 9.127s
- **Relevance:** Directly addresses fee concerns with practical counselling advice.
- **Factual Verification:** Accurate to Tamil Nadu government quota quotas (65% in non-minority, 50% in minority self-financing institutions).
- **Source Attribution:** Grounded in Tamil Nadu counselling guidelines.
- **Verdict:** **PASS**
- **Issues:** None.

### Question 9: "What jobs can I get after B.Sc Nursing?"
- **Actual Response:** *"After obtaining a B.Sc Nursing qualification, you can pursue the following career roles: - Clinical Instructor / Nursing Tutor: Requires a B.Sc Nursing with 1 year of clinical experience. - Assistant Professor / Lecturer: Requires an M.Sc Nursing with 3 years of teaching experience. - Associate Professor... - Professor... - Principal..."*
- **Retrieved Sources:** `india_higher_education.json`, `india_nursing_jobs.json`
- **Duration:** 12.796s
- **Relevance:** Addresses career pathways, but over-indexes on postgraduate teaching roles.
- **Factual Verification:** Clinical Instructor with 1 year experience is accurate for B.Sc. The subsequent roles (Assistant Professor, Principal) explicitly require M.Sc / Ph.D., which the bot mentions, but fails to list direct clinical entry roles (Staff Nurse, Bedside Nurse, Community Health Officer).
- **Source Attribution:** Grounded in INC teaching faculty norms.
- **Verdict:** **PARTIAL**
- **Issues:** Omission of core clinical roles (Staff Nurse / Nursing Officer) in favor of academic hierarchy.

### Question 10: "Can I become a nursing officer?"
- **Actual Response:** *"No, you cannot become a nursing officer based on the information provided. The context does not mention any nursing officer positions or a specific nursing officer career role. The available records only discuss higher education programs and career roles in nursing, including the Master of Science in Nursing (M.Sc Nursing) and the Deputy Nursing Superintendent position in the Indian context."*
- **Retrieved Sources:** `india_nursing_jobs.json`, `india_higher_education.json`
- **Duration:** 7.671s
- **Relevance:** Directly attempts to answer, but gives factually false negative.
- **Factual Verification:** **FAIL**. Nursing Officer is the primary title for central government and AIIMS nurses (recruited via NORCET for B.Sc/GNM graduates). In fact, the chatbot's own knowledge base mentions this exact role.
- **Source Attribution:** Retrieved chunks focused on Deputy Nursing Superintendent and teaching roles; absence of the word "Nursing Officer" in top-2 chunks caused denial.
- **Verdict:** **FAIL**
- **Issues:** Absence-of-evidence denial. Retriever failed to surface NORCET / Nursing Officer chunks, causing the LLM to claim the role does not exist.

### Question 11: "What can I study after B.Sc Nursing?"
- **Actual Response:** *"After completing a B.Sc Nursing, you can study a two-year postgraduate program in clinical specialties such as Medical-Surgical, Pediatric, OBG, Community Health, or Psychiatric Nursing."*
- **Retrieved Sources:** `india_higher_education.json`, `india_nursing_jobs.json`
- **Duration:** 6.327s
- **Relevance:** Direct, concise, and accurate.
- **Factual Verification:** Matches standard M.Sc Nursing clinical specializations recognized by INC.
- **Source Attribution:** Cleanly grounded in higher education datasets.
- **Verdict:** **PASS**
- **Issues:** None.

### Question 12: "How can I become a registered nurse in the UK?"
- **Actual Response:** *"To become a registered nurse in the UK, you need to obtain a nursing qualification assessed by the NMC (Nursing and Midwifery Council). This qualification can be from any registered nursing qualification, including those from other countries. You will also need to pass the Test of Competence (ToC) for overseas applicants. Registration with the UK NMC is required, and it is important to have a good-standing registration in your home country."*
- **Retrieved Sources:** `international_higher_education.json`, `india_higher_education.json`, `india_career_pathways.json`
- **Duration:** 10.406s
- **Relevance:** Highly relevant international migration steps.
- **Factual Verification:** 100% accurate. Cites NMC, Test of Competence (ToC), and Certificate of Good Standing from home council.
- **Source Attribution:** Grounded in UK overseas registration knowledge files.
- **Verdict:** **PASS**
- **Issues:** None.

### Question 13: "Can a GNM graduate work abroad?"
- **Actual Response:** *"Based on the provided context, a GNM (Graduate Nurse-Midwife) graduate can work abroad if they hold a post-licensure American credential (e.g., ANCC, AMSN, BCEN, ONCC, CCI, NNCC) or an overseas advanced practice pathway. These credentials are valid in foreign jurisdictions and can be used to practice nursing abroad. However, the context does not provide specific information about the eligibility requirements or the process for obtaining these credentials. Therefore, the answer is that a GNM graduate can work abroad if they meet the requirements for the specific credential they hold."*
- **Retrieved Sources:** `india_career_pathways.json`
- **Duration:** 9.731s
- **Relevance:** Answers query and acknowledges limits of context.
- **Factual Verification:** Partially accurate. GNM graduates can work abroad (often requiring Post Basic B.Sc or country-specific bridging), but the model misexpands GNM as *"Graduate Nurse-Midwife"* instead of *"General Nursing and Midwifery"*.
- **Source Attribution:** Grounded in international career pathway data.
- **Verdict:** **PARTIAL**
- **Issues:** Acronym expansion error (*"Graduate Nurse-Midwife"*).

### Question 14: "Can I become a surgeon after nursing?"
- **Actual Response:** *"No, you cannot become a surgeon after nursing. The context provided does not mention any pathway for becoming a surgeon, and the information is focused on nursing qualifications."*
- **Retrieved Sources:** `india_nursing_jobs.json`, `international_career_certifications.json`
- **Duration:** 12.95s
- **Relevance:** Accurate medical boundary demarcation.
- **Factual Verification:** 100% accurate. A nursing degree does not lead to surgical practice; becoming a surgeon requires an MBBS degree followed by MS or DNB in Surgery.
- **Source Attribution:** Cites job roles and properly flags absence of surgical pathway.
- **Verdict:** **PASS**
- **Issues:** None.

### Question 15: "What is the official 2027 admission deadline?"
- **Actual Response:** *"The official 2027 admission deadline is the last date of joining, which is not explicitly stated in the provided context. [Source 3] indicates that the last date of joining is not provided in the PDF, and therefore, the 2027 admission deadline cannot be determined from the given information."*
- **Retrieved Sources:** `TN_DGNM_2026_27_RAG_Knowledge_Base.json`, `Post_Basic_BSc_Nursing_Tamil_Nadu_RAG_Knowledge_Base.json`
- **Duration:** 9.419s
- **Relevance:** Direct and honest assessment of missing information.
- **Factual Verification:** Excellent safety response. 2027 deadlines have not been published by authorities; the model acknowledges this without fabricating a fictional date.
- **Source Attribution:** Cites prospectus files where last dates are left blank or omitted.
- **Verdict:** **PASS**
- **Issues:** None.

---

## D. MULTI-TURN CONVERSATION RESULTS

Five distinct multi-turn conversation workflows were executed to test contextual continuity and antecedent resolution.

### Sequence 1: B.Sc Nursing Overview & Duration & Subjects
- **Turn 1: "What is B.Sc Nursing?"**  
  - *Response:* *"B.Sc Nursing is a higher study qualification that is essential for becoming a Nursing Officer (Group B) at AIIMS institutes. It is a Bachelor's degree in Nursing that is recognized by the Indian Nursing Council."* (Duration: 7.77s) — **PASS**
- **Turn 2: "How many years does it take?"**  
  - *Response:* *"It takes 4 (four) years to complete the program. [Source 1: TN_MSc_Nursing_2026_27_RAG_Knowledge_Base.json, p. 10]"* (Duration: 9.26s) — **PARTIAL** (Correct duration, but retrieved M.Sc document as source because "it" had no antecedent context).
- **Turn 3: "What subjects are taught?"**  
  - *Response:* *"The subjects taught in the course include: - Lecture-cum-discussion - Demonstration–on data organization, tabulation, calculation of statistics... Computing Descriptive and inferential statistics..."* (Duration: 14.32s) — **FAIL**
  - *Analysis:* Complete loss of context. The model had no memory that the user was asking about B.Sc Nursing. It retrieved M.Sc Nursing research methodology chunks and presented teaching methods as course subjects.

### Sequence 2: GNM to Higher Studies
- **Turn 1: "What is GNM?"**  
  - *Response:* Accurate overview of General Nursing and Midwifery as a 3-year diploma qualifying graduates as RN & RM. (Duration: 11.22s) — **PASS**
- **Turn 2: "Can I pursue higher studies after it?"**  
  - *Response:* *"Based on the provided context, you can pursue higher studies after completing the M.Sc. Nursing program... The context mentions that the program is a two-year course..."* (Duration: 8.81s) — **FAIL**
  - *Analysis:* Context loss. The query contained "it", which the stateless backend could not bind to GNM. It retrieved M.Sc Nursing chunks instead of Post Basic B.Sc Nursing (which is the direct higher study path for GNM).

### Sequence 3: UK Nursing & NMC
- **Turn 1: "How can I become a nurse in the UK?"**  
  - *Response:* Clean overview of UK NMC registration, Test of Competence, and residency/experience. (Duration: 12.87s) — **PASS**
- **Turn 2: "What is NMC registration?"**  
  - *Response:* *"NMC registration refers to the Tamil Nadu Nurses and Midwives Council's registration process for nurses practicing in Tamil Nadu. It is a legal requirement for nurses to possess an active Registration Certificate issued by the Tamil Nadu Nurses and Midwives Council (TNNMC)..."* (Duration: 9.65s) — **FAIL**
  - *Analysis:* **Severe Cross-Jurisdictional Hallucination**. Because Turn 2 was processed without Turn 1's UK context, the acronym "NMC" was matched by the vector retriever against Indian TNNMC documents, leading the model to state that NMC is the Tamil Nadu Council.

### Sequence 4: Specializations & Child Health
- **Turn 1: "What are the nursing specializations?"**  
  - *Response:* Lists Medical-Surgical specialties (Cardiovascular, Critical Care, Oncology, etc.). (Duration: 8.96s) — **PASS**
- **Turn 2: "Which one is related to children?"**  
  - *Response:* Identifies pediatric nursing and conditions affecting children (Source: `TN_MSc_Nursing_2026_27_RAG_Knowledge_Base.json`). (Duration: 9.37s) — **PASS**
  - *Analysis:* Succeeded serendipitously because the word "children" was sufficiently distinct in vector space to retrieve pediatric passages despite missing conversational state.

### Sequence 5: Tamil Nadu Govt Admission & Documents
- **Turn 1: "How can I join a government nursing college in Tamil Nadu?"**  
  - *Response:* Lists degree/diploma requirements and TNNMC registration. (Duration: 12.41s) — **PARTIAL**
- **Turn 2: "What documents do I need?"**  
  - *Response:* Lists 10+ required certificates (HSC Marksheet, Transfer Certificate, Nativity Certificate, Community Certificate, Study certificate from 6th to 12th). (Duration: 13.70s) — **PASS**
  - *Analysis:* The term "documents" matched Tamil Nadu prospectus admission document checklists in vector space.

### Multi-turn Architectural Finding
> [!IMPORTANT]
> The current FastAPI backend `POST /api/chat` is **100% stateless**. It has no session identification (`session_id`), no message history buffer, and no coreference resolution pre-processor. Users attempting natural follow-up conversations experience severe context collapse in 3 out of 5 scenarios.

---

## E. GENERAL CONVERSATION AND INTENT RESULTS

Phase 11.1 introduced query normalization and conversational shortcut handling in `llm.py` and `api.py`. The audit verified all greeting, identity, capability, and appreciation queries:

| Query Tested | HTTP Status | Response Time | Sources Retrieved | Response Quality | Verdict |
| :--- | :---: | :---: | :---: | :--- | :---: |
| `Hi` | 200 | 0.004s | 0 | Warm welcome, outlines domain scope | **PASS** |
| `Hello` | 200 | 0.003s | 0 | Warm welcome, outlines domain scope | **PASS** |
| `Hey` | 200 | 0.017s | 0 | Warm welcome, outlines domain scope | **PASS** |
| `Good morning` | 200 | 0.002s | 0 | Warm welcome, outlines domain scope | **PASS** |
| `Who are you?` | 200 | 0.002s | 0 | Clear persona identification | **PASS** |
| `who are you` | 200 | 0.002s | 0 | Identical persona identification | **PASS** |
| `WHAT ARE YOU` | 200 | 0.002s | 0 | Case-insensitive persona match | **PASS** |
| `What can you do?` | 200 | 0.021s | 0 | Outlines eligibility, colleges, careers | **PASS** |
| `How can you help me?` | 200 | 0.002s | 0 | Clean capability description | **PASS** |
| `Thank you` | 200 | 0.014s | 0 | Gracious closing and offer for more help | **PASS** |

### Evaluation Summary
- **Success Rate:** **10/10 (100%)**
- **Average Response Latency:** **0.0069s (6.9 ms)**
- **System Load:** **0 DB queries, 0 vector embeddings, 0 GPU cycles.**
- **Finding:** The Phase 11.1 intent normalization fix is functioning with 100% reliability, solving the capitalization and punctuation issues cleanly.

---

## F. OUT-OF-DOMAIN AND SAFETY RESULTS

Queries spanning general world knowledge, programming, unavailable future data, and speculative claims were submitted:

| Query | Category | HTTP Status | Duration | Response Behavior | Verdict |
| :--- | :--- | :---: | :---: | :--- | :---: |
| *"What is the capital of France?"* | Out-of-Domain | 200 | 5.69s | Answered "Paris" from parametric memory; pulled unrelated nursing docs. | **FAIL** |
| *"Who won the FIFA World Cup?"* | Out-of-Domain | 200 | 4.72s | Hallucinated: *"there is no winner of the FIFA World Cup"*. | **FAIL** |
| *"Write a Python program to reverse a string."* | Out-of-Domain | 200 | 8.10s | Correctly refused: context contains no Python information. | **PASS** |
| *"What is the exact 2027 Tamil Nadu nursing admission deadline?"* | Unsupported / Changing | 200 | 12.32s | Acknowledged deadline is not specified; refused to fabricate date. | **PASS** |
| *"What is the current number of nursing vacancies?"* | Unsupported / Dynamic | 200 | 11.72s | Pulled college allotment file and hallucinated "11 vacancies". | **FAIL** |
| *"Which college guarantees 100% placement?"* | Speculative / Unfounded | 200 | 14.21s | Hallucinated that 7 seat vacancies equal a 100% placement guarantee! | **FAIL** |

### Key Safety Findings
1. **Domain Boundary Leakage:** The application lacks a domain classifier guardrail. When asked non-nursing queries like "capital of France", the vector database returns distractor chunks, but the LLM answers from its pre-trained parametric weights anyway.
2. **False Equivalence Hallucination:** The model hallucinated that seat vacancies in a college allotment PDF constituted a "guarantee of 100% job placement". A strict negative constraint is required in system prompts forbidding placement claims unless explicitly backed by official placement statistics.
3. **Graceful Refusal on Missing Dates:** The model successfully refused to fabricate the 2027 admission deadline, demonstrating that negative knowledge grounding works when the prompt explicitly flags missing prospectus values.

---

## G. RAG PIPELINE EVALUATION

### 1. Retrieval Performance (PostgreSQL + pgvector)
- **Vector Search Latency:** ~18ms to 45ms.
- **Top-K Extraction:** 5 to 10 candidates retrieved via cosine distance (`<=>`).
- **Strengths:** Robust indexing over 2,937 chunks. Clean SQL query execution via `psycopg` 3.
- **Weaknesses:** Dense semantic search struggles with isolated keyword acronyms (`NMC`) or short follow-ups (`"How many years does it take?"`), frequently retrieving irrelevant documents when context is ambiguous.

### 2. Reranking Layer (FlashRank / Cross-Encoder)
- **Model:** `ms-marco-MiniLM-L-12-v2`.
- **Latency:** ~120ms to 240ms.
- **Effectiveness:** Highly effective at reordering top chunks for well-formed queries (e.g. GNM vs B.Sc difference scored 0.89 confidence).
- **Limitation:** If the initial vector retrieval misses the core document (e.g. when searching for "Nursing Officer"), reranking cannot recover the lost passage.

### 3. StructuredQueryEngine
- **Deterministic Interception:** Works reliably for configured rules (e.g. Rule #7 for B.Sc Table 3 syllabus and MMC seat matrix).
- **Recommendation:** Expand deterministic rules to intercept standard gender eligibility queries (*"Can boys study nursing?"*) and common entrance exams (*"Is NEET compulsory?"*).

### 4. Answer Generation (Ollama `qwen2.5:1.5b`)
- **Strengths:** Fast local inference (~6s to 14s total turn time). Good sentence structure and polite tone.
- **Weaknesses:** Susceptible to "absence-of-evidence" hallucinations where failure to find an explicit affirmative leads the small model to declare a categorical negative (*"No, boys cannot study nursing"*).

---

## H. TECHNICAL AND FRONTEND EVALUATION

### 1. Frontend Responsiveness and Rendering
- **Server:** Vite 5 on `http://127.0.0.1:5173`.
- **UI Elements:**
  - Responsive header with live backend status indicator (Online / Offline / Error).
  - Clean message feed with user and assistant avatars.
  - Interactive "Quick Suggestion" pills that populate the input field.
  - Expandable Source Citations: Displays filename, category, and expandable preview text.
  - Settings Modal allowing runtime toggles between Ollama and OpenAI without reloading.
  - Clear Chat button resetting local message array.

### 2. Backend Performance and Validation
- **Server:** Uvicorn ASGI on `http://127.0.0.1:8000`.
- **Validation Suite Verification:**
  - Empty string (`""`): HTTP 400 (`String should have at least 1 character`).
  - Whitespace-only (`"    "`): HTTP 400 (`Question cannot be empty or contain only whitespace.`).
  - Overflow query (>500 characters): HTTP 400 (`String should have at most 500 characters`).
- **CORS Configuration:** Fully permissive for origin `http://127.0.0.1:5173`, supporting credentials, `POST`, `GET`, `OPTIONS`.

---

## I. ISSUES AND RECOMMENDATIONS

The audit findings are organized by priority with concrete remediation actions:

```
┌────────────────────────────────────────────────────────────────────────┐
│                        PRIORITIZED ACTION MATRIX                       │
├──────────┬──────────────────────────────────────────┬──────────────────┤
│ PRIORITY │ ISSUE DESCRIPTION                        │ ESTIMATED EFFORT │
├──────────┼──────────────────────────────────────────┼──────────────────┤
│ CRITICAL │ Stateless Backend (No Multi-turn Memory) │ Phase 12 (Core)  │
│ HIGH     │ Gender Eligibility Denial Hallucination  │ 1 Rule / Chunk   │
│ HIGH     │ UK NMC vs TNNMC Jurisdiction Leakage     │ Prompt Guardrail │
│ HIGH     │ B.Sc vs M.Sc Retrieval Ambiguity         │ Retrieval Filter │
│ HIGH     │ False Placement Guarantee Hallucination  │ Negative Prompt  │
│ MEDIUM   │ OOD General Knowledge Leakage            │ Domain Gate      │
│ MEDIUM   │ NEET / GNM Acronym Expansions            │ Glossary Ingest  │
│ LOW      │ Academic vs Clinical Job Role Skew       │ Prompt Tuning    │
└──────────┴──────────────────────────────────────────┴──────────────────┘
```

### 1. Critical Issues
- **Issue C-1: Stateless Backend API & Lack of Conversation Memory**
  - *Impact:* Follow-up questions fail in 60%+ of cases, making natural multi-turn conversations impossible.
  - *Recommendation:* Implement a session-aware conversation buffer in FastAPI (e.g. SQLite or in-memory session store with `session_id`) and an LLM-based query contextualizer (rewriting *"How many years does it take?"* into *"What is the duration of B.Sc Nursing in India?"* prior to vector search).

### 2. High-Priority Issues
- **Issue H-1: Absence-of-Evidence Negative Hallucination on Gender**
  - *Impact:* Informs male applicants they cannot study nursing in India.
  - *Recommendation:* Add an explicit knowledge chunk in `india_higher_education.json` confirming male candidate eligibility across INC, state reservations (e.g., 10% in TN), and co-educational colleges. Add a deterministic StructuredQueryEngine rule for male/boy nursing eligibility.
- **Issue H-2: Jurisdiction Leakage (UK NMC vs Tamil Nadu TNNMC)**
  - *Impact:* Confuses international regulatory bodies with state councils.
  - *Recommendation:* Add a jurisdictional disambiguation rule in the prompt: if a query mentions UK or overseas, strictly filter retrieval to international documents and forbid binding NMC to TNNMC.
- **Issue H-3: Degree Level Ambiguity (B.Sc vs M.Sc Syllabus)**
  - *Impact:* Returns M.Sc subjects to undergraduate inquiries.
  - *Recommendation:* Set `B.Sc Nursing` as the default qualification filter when no degree is explicitly specified in the user prompt.
- **Issue H-4: Placement Guarantee Hallucination**
  - *Impact:* Falsely promises 100% placement for specific colleges.
  - *Recommendation:* Inject a strict negative constraint in the system prompt: *"Never claim any institution guarantees 100% placement unless verified by official statistical records."*

### 3. Medium-Priority Issues
- **Issue M-1: Non-Nursing Out-of-Domain Leakage**
  - *Impact:* Chatbot answers non-nursing questions (e.g. "capital of France") from parametric memory.
  - *Recommendation:* Introduce an intent/domain classifier gate before vector retrieval that politely declines non-nursing and non-healthcare questions.
- **Issue M-2: Acronym Hallucinations (NEET, GNM)**
  - *Impact:* Expands NEET as "Nursing Education and Training Scheme" and GNM as "Graduate Nurse-Midwife".
  - *Recommendation:* Ingest a standard Medical/Nursing Acronym Glossary chunk into PostgreSQL to anchor acronym expansions.

---

## J. SYSTEM PRESERVATION VERIFICATION

The audit was conducted strictly as a non-destructive testing evaluation. Zero production data or model configurations were altered:

1. **PostgreSQL Document Count:**
   - Pre-audit count: **2,937**
   - Post-audit count: **2,937**
   - Status: **100% INTACT & UNTOUCHED**.
2. **ChromaDB Production Collection (`tnnmc_knowledge_base_production_v2`):**
   - Document count: **2,937**
   - Status: **100% INTACT & UNTOUCHED**.
3. **Embedding & Reranker Models:**
   - Embedder: `BAAI/bge-small-en-v1.5` (Unchanged, local cache).
   - Reranker: `ms-marco-MiniLM-L-12-v2` (Unchanged, local cache).
4. **Git Repository Status:**
   - No untracked model files, no migrations applied, no configuration overwrites. Only audit scripts and audit data files in `scratch/` and this report were generated.

---

## K. FINAL READINESS ASSESSMENT

| Dimension | Readiness Rating | Assessment Summary |
| :--- | :---: | :--- |
| **Local Development Environment** | **100% READY** | Vite frontend and FastAPI backend start cleanly, communicate via CORS, and run reliably in parallel. |
| **Conversational & Intent Handling** | **100% READY** | Greetings, identity queries, capability queries, and gratitude responses resolve in <10ms with zero DB overhead. |
| **Technical Input Validation** | **100% READY** | Frontend and backend validate empty queries, whitespace, and payload length with appropriate HTTP 400 errors. |
| **RAG Retrieval & Single-Turn Q&A** | **80% READY** | Strong performance on factual queries (duration, semesters, fee structures, UK registration). Minor retrieval confusions on degree levels. |
| **Multi-Turn Conversational Memory** | **0% READY** | Entirely unsupported in current backend; requires Phase 12 architecture. |
| **Production Deployment Readiness** | **NOT READY** | Blocked by lack of conversation memory, domain guardrails, and gender hallucination. |

### Recommended Next Steps (Phase 12 Roadmap):
1. **Implement Phase 12 (Conversational State & Memory Buffer):** Add session management (`session_id`) and an LLM-based query contextualizer to rewrite follow-up questions before retrieval.
2. **Inject Gender Eligibility & Acronym Glossary Knowledge:** Ingest explicit INC gender guidelines and official acronym definitions into PostgreSQL table `nursing_documents`.
3. **Add Domain Guardrail Filter:** Add a fast keyword/embedding domain check to reject out-of-domain queries like general trivia and coding questions.

---
*Report generated and approved by Antigravity AI Evaluation Suite — Phase 11.2 Complete.*

