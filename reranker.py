
import re
import torch
from sentence_transformers import CrossEncoder

MODEL_NAME = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"


class PassageReranker:
    def __init__(self):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"

        print(f"Loading cross-encoder on {self.device.upper()}...")

        self.model = CrossEncoder(
            MODEL_NAME,
            max_length=512,
            device=self.device
        )

        print("Cross-encoder loaded successfully.")

    @staticmethod
    def get_target_qualification(question):
        """Identify an explicitly mentioned qualification."""

        q = question.lower()

        patterns = [
            (
                "Post Basic B.Sc Nursing",
                r"\bpost[\s-]*basic\b.*\b(b\.?\s*sc|bachelor)\b"
                r"|\bpost[\s-]*basic\s+b\.?\s*sc\b"
            ),
            (
                "M.Sc Nursing",
                r"\bm\.?\s*sc\b|\bmsc\b"
            ),
            (
                "B.Sc Nursing",
                r"\bb\.?\s*sc\b|\bbsc\b"
            ),
            (
                "GNM",
                r"\bgnm\b|general nursing and midwifery"
            ),
            (
                "ANM",
                r"\banm\b|auxiliary nurse"
            ),
            (
                "PhD Nursing",
                r"\bph\.?\s*d\b|\bphd\b|doctoral nursing"
            ),
        ]

        for qualification, pattern in patterns:
            if re.search(pattern, q):
                return qualification

        return None

    @staticmethod
    def get_passage_qualification(text, metadata=None):
        """Read the qualification field, metadata, and document scope."""
        # 1. Check structured metadata
        if metadata:
            src = str(metadata.get("source_file", "")).lower()
            if "msc" in src or "m.sc" in src:
                return "M.Sc Nursing"
            if "post_basic" in src or "post-basic" in src or "pb_bsc" in src:
                return "Post Basic B.Sc Nursing"
            if "bsc" in src or "b.sc" in src:
                return "B.Sc Nursing"
            if "dgnm" in src or "gnm" in src:
                return "GNM"
            if "anm" in src:
                return "ANM"

        # 2. Check Document header in text
        doc_match = re.search(r"(?im)^\s*Document\s*:\s*(.+?)\s*$", text)
        if doc_match:
            doc_str = doc_match.group(1).lower()
            if "post basic" in doc_str:
                return "Post Basic B.Sc Nursing"
            if "m.sc" in doc_str or "msc" in doc_str or "master of science" in doc_str:
                return "M.Sc Nursing"
            if "b.sc" in doc_str or "bsc" in doc_str or "bachelor of science" in doc_str:
                return "B.Sc Nursing"
            if "dgnm" in doc_str or "general nursing and midwifery" in doc_str:
                return "GNM"

        match = re.search(
            r"(?im)^\s*(?:Qualification|Programme|Higher Study|Course)\s*:\s*(.+?)\s*$",
            text
        )

        if not match:
            return None

        value = match.group(1).strip().lower()

        if "post basic" in value and (
            "b.sc" in value or "bsc" in value or "bachelor" in value or "nursing" in value
        ):
            return "Post Basic B.Sc Nursing"

        if "general nursing and midwifery" in value or re.search(
            r"\bgnm\b|\bdgnm\b", value
        ):
            return "GNM"

        if re.search(r"\bm\.?\s*sc\b|\bmsc\b|master of science", value):
            return "M.Sc Nursing"

        if re.search(r"\bb\.?\s*sc\b|\bbsc\b|bachelor of science", value):
            return "B.Sc Nursing"

        if "auxiliary nurse midwife" in value or re.search(
            r"\banm\b", value
        ):
            return "ANM"

        if re.search(r"\bph\.?\s*d\b|\bphd\b|doctoral", value):
            return "PhD Nursing"

        return None

    def rerank(self, question, passages, top_k=5):
        if not passages:
            return []

        pairs = [
            (question, passage["text"])
            for passage in passages
        ]

        with torch.inference_mode():
            scores = self.model.predict(
                pairs,
                batch_size=4,
                show_progress_bar=False
            )

        target = self.get_target_qualification(question)
        question_lower = question.lower()

        is_faculty_query = any(w in question_lower for w in [
            "assistant professor", "associate professor", "professor", "principal", "vice principal", "lecturer", "tutor"
        ])
        is_norcet_query = any(w in question_lower for w in [
            "norcet", "aiims"
        ])
        career_question = any(
            word in question_lower
            for word in [
                "career", "job", "jobs", "employment",
                "work", "salary", "stipend", "opportunity", "opportunities",
                "scope", "roles", "role", "recruit", "hiring", "vacancy", "vacancies", "வேலை"
            ]
        ) or is_faculty_query or is_norcet_query

        admission_or_course_question = any(
            word in question_lower
            for word in [
                "eligibility", "eligible", "admission", "requirements to join",
                "requirements to study", "apply for", "qualifying examination",
                "qualifying exam", "how to join", "how to apply", "entrance exam",
                "admission criteria", "cutoff", "cut-off", "seat quota",
                "can an arts", "can a boy", "can a male", "can an", "can a",
                "what is", "explain"
            ]
        )

        is_arts_query = any(w in question_lower for w in [
            "art", "arts", "commerce", "humanities", "stream", "vocational"
        ])

        ranked_results = []

        for passage, score in zip(passages, scores):
            result = passage.copy()
            raw_score = float(score)
            adjusted_score = raw_score

            metadata = passage.get("metadata") or {}
            passage_text = passage.get("text", "")
            passage_text_lower = passage_text.lower()
            passage_qualification = self.get_passage_qualification(
                passage_text, metadata=metadata
            )

            course_meta = str(metadata.get("course") or metadata.get("qualification_title") or metadata.get("qualification_code") or "").lower()
            
            if target:
                target_lower = target.lower()
                if target_lower in course_meta or (passage_qualification and passage_qualification == target):
                    adjusted_score += 0.25
                elif passage_qualification is not None and passage_qualification != target:
                    # Strengthened cross-course contamination penalty
                    if target == "ANM":
                        adjusted_score -= 3.00
                    elif target == "Post Basic B.Sc Nursing" and passage_qualification == "M.Sc Nursing":
                        adjusted_score -= 2.50
                    elif target == "M.Sc Nursing" and passage_qualification in ["B.Sc Nursing", "GNM"]:
                        adjusted_score -= 2.50
                    else:
                        adjusted_score -= 0.75

            # ANM Duration & Course Isolation:
            # If asking about ANM, penalize chunks describing 3-year or 4-year programmes (GNM/B.Sc)
            if target == "ANM" or "anm" in question_lower or "auxiliary nurse" in question_lower:
                if "three years" in passage_text_lower or "3 years" in passage_text_lower or "four-year" in passage_text_lower or "eight semesters" in passage_text_lower:
                    adjusted_score -= 3.50
                if "tn_dgnm" in str(passage.get("id", "")).lower() or "dgnm" in passage_text_lower:
                    adjusted_score -= 3.00
                if "obstetric and gynaecological nursing" in passage_text_lower and "auxiliary nurse" not in passage_text_lower:
                    adjusted_score -= 3.00

            # Military Nursing Service (MNS) Isolation:
            # Prevent Armed Forces / MNS female-only restriction from leaking into general civilian boy queries
            is_boy_query = any(w in question_lower for w in ["boy", "boys", "male", "men", "gender", "man"])
            is_military_query = any(w in question_lower for w in ["military", "army", "armed forces", "defence", "defense", "mns", "afmc"])
            if is_boy_query and not is_military_query:
                if (
                    "military nursing service" in passage_text_lower or
                    "afmc" in passage_text_lower or
                    "armed forces" in passage_text_lower or
                    "strict defence restriction" in passage_text_lower or
                    "mns" in passage_text_lower
                ):
                    adjusted_score -= 3.50

            # Post Basic B.Sc Admission Isolation:
            # Prevent M.Sc admission marks (55%) and 1-yr experience from leaking into Post Basic B.Sc entry queries
            is_pbbsc_query = any(w in question_lower for w in ["post basic", "pb b.sc", "pbbsc", "p.b. b.sc"])
            if is_pbbsc_query and admission_or_course_question and not ("m.sc" in question_lower or "msc" in question_lower):
                if "minimum 55% aggregate marks" in passage_text_lower or "cr-001_chunk_1" in str(passage.get("id", "")).lower():
                    adjusted_score -= 3.00

            # M.Sc Seat Matrix Query Isolation:
            # Prevent B.Sc 1:9 gender ratio and B.Sc college allotment tables from leaking into M.Sc seat queries
            is_msc_seat_query = any(w in question_lower for w in ["m.sc", "msc", "master"]) and any(w in question_lower for w in ["seat", "seats", "seat matrix", "vacancies", "vacancy"])
            if is_msc_seat_query:
                if (
                    "1:9" in passage_text_lower or
                    "1:9 men to women" in passage_text_lower or
                    "bsc_nursing_college_allotment" in str(passage.get("id", "")).lower() or
                    "bsc_nursing_r1_vacancy" in str(passage.get("id", "")).lower() or
                    "bsc_nursing_r2_vacancy" in str(passage.get("id", "")).lower() or
                    ("b.sc. nursing" in passage_text_lower and "m.sc" not in passage_text_lower)
                ):
                    adjusted_score -= 3.50

            # Admission Intent Filtering:
            # Penalize faculty recruitment records and hospital recruitment notices when asking about course admission or course overview
            is_faculty_record = (
                "career area: teaching" in passage_text_lower or
                "career role: principal" in passage_text_lower or
                "career role: vice-principal" in passage_text_lower or
                "career role: professor" in passage_text_lower or
                "career role: assistant professor" in passage_text_lower or
                "career role: associate professor" in passage_text_lower or
                "career role: tutor" in passage_text_lower or
                "career role: lecturer" in passage_text_lower or
                "principal cum professor" in passage_text_lower or
                "professor / principal" in passage_text_lower or
                "principal (college of nursing)" in passage_text_lower or
                "assistant professor" in passage_text_lower or
                "associate professor" in passage_text_lower or
                "vice-principal" in passage_text_lower or
                "teaching experience" in passage_text_lower
            )

            is_phd_record = (
                "phd" in passage_text_lower or
                "doctoral" in passage_text_lower or
                "cr-003" in str(passage.get("id", "")).lower()
            )

            is_hospital_job_record = (
                "norcet" in passage_text_lower or
                "career role: nursing officer" in passage_text_lower
            )

            if admission_or_course_question and not is_faculty_query:
                if is_faculty_record:
                    adjusted_score -= 2.50
                if is_phd_record and target != "PhD Nursing":
                    adjusted_score -= 2.50

            if admission_or_course_question and not is_norcet_query and not career_question:
                if is_hospital_job_record:
                    adjusted_score -= 0.40

            # Subtle domain alignment for career queries
            record_type = str(
                metadata.get("record_type", "")
            ).lower()

            if career_question and record_type in ["career", "jobs", "qualification_pathway", "clinical_specialization"]:
                adjusted_score += 0.10

            # Arts/Commerce quota boost for GNM stream queries
            if is_arts_query and ("10% of seats" in passage_text_lower or "10% seat subject group" in passage_text_lower):
                adjusted_score += 3.5

            result["reranker_score"] = raw_score
            result["adjusted_score"] = adjusted_score
            result["passage_qualification"] = passage_qualification

            ranked_results.append(result)

        ranked_results.sort(
            key=lambda item: item["adjusted_score"],
            reverse=True
        )

        # Deduplicate identical or near-identical chunks to maximize information diversity in top_k
        unique_results = []
        seen_texts = set()
        seen_contents = set()
        for r in ranked_results:
            # Check normalized Content line if present to deduplicate identical rows extracted across multiple tables
            c_match = re.search(r"(?im)^\s*Content\s*:\s*(.+)$", r["text"])
            if c_match:
                c_body = c_match.group(1).strip().lower()
                if c_body in seen_contents:
                    continue
                seen_contents.add(c_body)

            # Check normalized leading words to avoid repeating duplicate prospectus rows
            core_words = [w for w in r["text"].lower().split() if w not in ("document:", "title:", "category:", "source:", "content:")]
            core_sig = " ".join(core_words[:35])
            if core_sig in seen_texts:
                continue
            seen_texts.add(core_sig)
            unique_results.append(r)
            if len(unique_results) == top_k:
                break

        return unique_results


if __name__ == "__main__":
    reranker = PassageReranker()

    question = "What career opportunities are available after GNM?"

    sample_passages = [
        {
            "id": "example_1",
            "text": (
                "Qualification: M.Sc Nursing\n"
                "Higher study and postgraduate career progression."
            ),
            "metadata": {
                "source_file": "higher_study.json",
                "record_type": "higher_study"
            }
        },
        {
            "id": "example_2",
            "text": (
                "Qualification: General Nursing and Midwifery (GNM)\n"
                "Career roles include Staff Nurse, Ward Nurse, "
                "ICU Nurse, Emergency Nurse and Community Health Nurse."
            ),
            "metadata": {
                "source_file": "career.json",
                "record_type": "career"
            }
        },
        {
            "id": "example_3",
            "text": (
                "Qualification: Post Basic B.Sc Nursing\n"
                "Degree upgrade for GNM diploma holders."
            ),
            "metadata": {
                "source_file": "career.json",
                "record_type": "career"
            }
        }
    ]

    results = reranker.rerank(
        question,
        sample_passages,
        top_k=3
    )

    print("\nQuestion:", question)

    for rank, result in enumerate(results, start=1):
        print(f"\nRank: {rank}")
        print("ID:", result["id"])
        print("Qualification:", result["passage_qualification"])
        print("Raw score:", round(result["reranker_score"], 4))
        print("Adjusted score:", round(result["adjusted_score"], 4))
        print("Text:", result["text"])
