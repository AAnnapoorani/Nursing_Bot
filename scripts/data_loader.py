"""
Data Loader for Nursing Chatbot Knowledge Base.

Loads, validates, and normalizes diverse JSON datasets from data/processed/json:
- Career information by qualification (career.json)
- Higher study and career pathways (higher_study.json, etc.)
- Sectioned documents and vacancy tables (jobs.json, BSC R1 VACANCY.json, etc.)
- RAG knowledge base circulars and regulations (noc_foreign_verification.json, TN_MSc_..., etc.)
- Counselling schedules and online rounds (counselling_schedule.json, SCHEDULE_FINAL.json)
- Registration guidelines and FAQs (tnnmc_registrations_faqs.json)
- Top-level college allotment cutoffs (BSC_COLLEGE_ALLOTMENT.json, BSC_NURSING_COLLEGE_ALLOTMENT.json)
- Generic JSON fallback for unexpected schemas
"""

import json
import re
from pathlib import Path 
from typing import Any, Optional, Union, Dict, List


# ---------------------------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------------------------

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "processed" / "json"
CAREER_INDIA_DIR = Path(__file__).resolve().parent / "data" / "processed" / "career_india"
CAREER_INTL_DIR = Path(__file__).resolve().parent / "data" / "processed" / "career_international"


# ---------------------------------------------------------------------------
# CORE HELPERS
# ---------------------------------------------------------------------------

def load_json_file(file_path: Path) -> Any:
    """Load a JSON file using UTF-8-sig encoding to tolerate optional BOMs."""
    try:
        with file_path.open("r", encoding="utf-8-sig") as file:
            return json.load(file)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Invalid JSON in {file_path.name}, line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc


def safe_id(value: Any) -> str:
    """Convert an arbitrary identifier into a safe alphanumeric string."""
    value = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(value))
    return value.strip("_") or "record"


def make_record(record_id: str, text: str, metadata: dict) -> dict:
    """Create a standardized record dictionary expected by text_processor & vector_store."""
    clean_metadata: dict[str, Union[str, int, float, bool]] = {}
    for k, v in metadata.items():
        if isinstance(v, (str, int, float, bool)):
            clean_metadata[k] = v
        elif isinstance(v, list):
            clean_metadata[k] = "; ".join(str(item) for item in v if item is not None)
        elif v is not None:
            clean_metadata[k] = str(v)

    return {
        "id": safe_id(record_id),
        "text": text.strip(),
        "metadata": clean_metadata
    }


def scalar_text(value: Any) -> str:
    """Convert any arbitrary scalar or structure into readable text."""
    if value is None:
        return ""
    if isinstance(value, (str, int, float, bool)):
        return str(value)
    if isinstance(value, list):
        return "\n".join(f"- {scalar_text(item)}" for item in value if item is not None)
    if isinstance(value, dict):
        lines = []
        for k, v in value.items():
            if isinstance(v, (dict, list)):
                nested = scalar_text(v)
                lines.append(f"{k}:\n{nested}")
            elif v is not None:
                lines.append(f"{k}: {v}")
        return "\n".join(lines)
    return str(value)


def record_from_object(item: Any, base_id: str, base_metadata: dict) -> Optional[dict]:
    """Convert an arbitrary dict or object into a standardized text record."""
    if not isinstance(item, dict):
        text = scalar_text(item)
        if not text.strip():
            return None
        return make_record(base_id, text, base_metadata)

    text_parts: list[str] = []
    metadata = dict(base_metadata)

    # Allotment / Cutoff item formatting
    if "college_name" in item and "communities" in item:
        college_name = item.get("college_name", "Unknown College")
        course = item.get("course", "Unknown Course")
        serial_no = item.get("serial_no", "")

        text_parts.append(f"College: {college_name}")
        text_parts.append(f"Course: {course}")
        if serial_no:
            text_parts.append(f"Serial Number: {serial_no}")

        communities = item.get("communities", {})
        if isinstance(communities, dict):
            text_parts.append("Community Allotment & Cutoff Details:")
            for comm_name, quotas in communities.items():
                if not isinstance(quotas, dict):
                    continue
                for quota_name, details in quotas.items():
                    if not isinstance(details, dict):
                        continue
                    seats = details.get("seats_allocated")
                    min_mark = details.get("min_mark")
                    max_mark = details.get("max_mark")
                    min_rank = details.get("min_rank")
                    max_rank = details.get("max_rank")
                    text_parts.append(
                        f"  - Community: {comm_name} | Quota: {quota_name} | "
                        f"Seats: {seats} | Marks: {min_mark} to {max_mark} | "
                        f"Ranks: {min_rank} to {max_rank}"
                    )

        metadata["record_type"] = "college_allotment"
        metadata["college_name"] = str(college_name)[:120]
        metadata["course"] = str(course)[:100]
        if serial_no:
            metadata["serial_no"] = str(serial_no)

        return make_record(base_id, "\n".join(text_parts), metadata)

    # Generic object formatting
    for k, v in item.items():
        if v is None or v == "" or v == []:
            continue
        key_label = k.replace("_", " ").title()
        if isinstance(v, (str, int, float, bool)):
            text_parts.append(f"{key_label}: {v}")
            if len(str(v)) < 120 and k not in metadata:
                metadata[k] = v
        elif isinstance(v, list):
            items_str = "; ".join(str(x) for x in v if x is not None)
            text_parts.append(f"{key_label}: {items_str}")
        elif isinstance(v, dict):
            text_parts.append(f"{key_label}:\n{scalar_text(v)}")

    full_text = "\n".join(text_parts)
    if not full_text.strip():
        return None

    return make_record(base_id, full_text, metadata)


# ---------------------------------------------------------------------------
# FORMAT LOADERS
# ---------------------------------------------------------------------------

def load_career_records(data: dict, file_path: Path) -> list[dict]:
    """Load career information organized by qualification (career.json)."""
    records: list[dict] = []
    qualifications = data.get("career_roles_by_qualification", {})
    if not isinstance(qualifications, dict):
        return records

    for code, details in qualifications.items():
        if not isinstance(details, dict):
            continue

        title = details.get("qualification_title", code)
        description = details.get("description", "")
        roles = details.get("roles", [])
        if not isinstance(roles, list):
            roles = [str(roles)]

        roles_text = "\n".join(f"- {role}" for role in roles)
        text = (
            f"Qualification: {title}\n"
            f"Qualification Code: {code}\n"
            f"Description: {description}\n"
            f"Career Roles:\n{roles_text}"
        )

        records.append(
            make_record(
                record_id=f"career_{safe_id(code)}",
                text=text,
                metadata={
                    "record_type": "career",
                    "qualification_code": str(code),
                    "qualification_title": str(title),
                    "source_file": file_path.name
                }
            )
        )

    return records


def load_career_path_records(data: dict, file_path: Path) -> list[dict]:
    """Load higher-study and career pathways (higher_study.json)."""
    records: list[dict] = []
    study_records = data.get("career_records", [])
    if not isinstance(study_records, list):
        return records

    searchable_fields = [
        "higher_study",
        "specialization",
        "career_area",
        "career_role",
        "role_description",
        "workplace",
        "qualification_required",
        "registration_required",
        "experience_required",
        "additional_requirements",
        "responsibilities",
        "government_private",
        "organization",
        "pay_information",
        "career_progression",
        "further_study",
        "international_opportunity",
        "interpretation",
        "notes"
    ]

    for index, item in enumerate(study_records):
        if not isinstance(item, dict):
            continue

        source_record_id = str(item.get("career_record_id", f"HS-{index + 1:04d}"))
        text_parts = []
        for field in searchable_fields:
            value = item.get(field)
            if value is None or value == "":
                continue
            if isinstance(value, list):
                value = "; ".join(str(v) for v in value if v is not None)
            text_parts.append(f"{field.replace('_', ' ').title()}: {value}")

        text = "\n".join(text_parts)
        if not text.strip():
            continue

        source_ids = item.get("source_ids", [])
        if isinstance(source_ids, list):
            source_ids_str = ", ".join(str(s) for s in source_ids if s is not None)
        else:
            source_ids_str = str(source_ids)

        jurisdiction = item.get("jurisdiction") or ("India" if "india" in file_path.stem.lower() else "International")

        metadata = {
            "record_type": "higher_study",
            "career_record_id": source_record_id,
            "source_ids": source_ids_str,
            "career_role": str(item.get("career_role", "")),
            "higher_study": str(item.get("higher_study", "")),
            "specialization": str(item.get("specialization", "")),
            "jurisdiction": str(jurisdiction),
            "source_file": file_path.name
        }

        records.append(
            make_record(
                record_id=f"hs_{safe_id(source_record_id)}",
                text=text,
                metadata=metadata
            )
        )

    return records


# Backward compatibility alias
load_higher_study_records = load_career_path_records


def load_root_records(data: dict, file_path: Path) -> list[dict]:
    """Load standard RAG knowledge base records (e.g. noc_foreign_verification.json, TN_MSc_...)."""
    records: list[dict] = []
    root_records = data.get("records", [])
    if not isinstance(root_records, list):
        return records

    doc_title = data.get("document_title") or data.get("knowledge_base") or file_path.stem
    scope = data.get("dataset_scope") or data.get("requested_state_scope") or ""

    for index, item in enumerate(root_records):
        if not isinstance(item, dict):
            continue

        rec_id = str(item.get("id") or f"rec_{index + 1}")
        category = item.get("category", "")
        title = item.get("title", "")
        content = item.get("content", "")
        keywords = item.get("keywords", [])
        source = item.get("source", "")

        if isinstance(keywords, list):
            keywords_text = ", ".join(str(k) for k in keywords if k)
        else:
            keywords_text = str(keywords)

        text_parts = [
            f"Document: {doc_title}",
            f"Title: {title}",
            f"Category: {category}",
        ]
        if keywords_text:
            text_parts.append(f"Keywords: {keywords_text}")
        if source:
            text_parts.append(f"Source: {source}")
        text_parts.append(f"\nContent:\n{content}")

        item_metadata = item.get("metadata", {})
        metadata = {
            "record_type": "rag_knowledge_record",
            "document_title": str(doc_title),
            "doc_id": rec_id,
            "category": str(category),
            "title": str(title),
            "dataset_scope": str(scope),
            "source_file": file_path.name
        }
        if isinstance(item_metadata, dict):
            for mk, mv in item_metadata.items():
                if isinstance(mv, (str, int, float, bool)):
                    metadata[mk] = mv

        full_text = "\n".join(text_parts)
        if full_text.strip():
            records.append(make_record(f"record_{safe_id(rec_id)}", full_text, metadata))

    return records


def _content_item_to_text(item: Any) -> str:
    """Format an individual content item block from a section."""
    if isinstance(item, str):
        return item
    if not isinstance(item, dict):
        return str(item)

    content_type = item.get("type", "text")
    text = item.get("text", "")
    if content_type == "heading":
        return f"\n{text}\n" if text else ""
    if content_type == "text":
        return str(text) if text else ""
    if content_type == "list":
        items = item.get("items", [])
        if isinstance(items, list):
            return "\n".join(f"- {val}" for val in items if val)
        return str(items)
    return str(text) if text else scalar_text(item)


def load_sections(data: dict, file_path: Path) -> list[dict]:
    """Load section-based documents (jobs.json, vacancy tables, etc.)."""
    records: list[dict] = []
    sections = data.get("sections", [])
    if not isinstance(sections, list):
        return records

    document_title = data.get("document_title", file_path.stem)
    category = data.get("category", "Uncategorized")
    filename = file_path.stem.lower()

    # Extract top-level file metadata if available (e.g. vacancy tables)
    file_meta = data.get("metadata", {})
    academic_session = file_meta.get("academic_session", "")
    vacancy_round = file_meta.get("vacancy_round", "")
    published_date = file_meta.get("published_date", "")
    dataset_title = file_meta.get("dataset_title") or document_title

    if "education" in filename:
        record_type = "education"
    elif "job" in filename or "career" in filename:
        record_type = "jobs"
    elif "nursing" in filename and "vacancy" in filename:
        record_type = "nursing_vacancy"
    elif "vacancy" in filename:
        record_type = "vacancy_breakdown"
    else:
        record_type = "section_document"

    for index, section in enumerate(sections):
        if not isinstance(section, dict):
            continue

        section_number = section.get("number") or section.get("section_id") or (index + 1)
        orig_section_id = section.get("original_section_id") or section_number
        
        # Course resolution: prefer verified course, fallback to section course or nursing default
        raw_course = section.get("course")
        if raw_course and str(raw_course).strip() and str(raw_course).strip() != "None":
            course = str(raw_course).strip()
        elif "nursing" in filename:
            course = "B.Sc Nursing"
        else:
            course = "Paramedical Degree Course (Unspecified)"

        institution_type = section.get("institution_type", "")
        gender_category = section.get("gender_category", "")
        section_title = section.get("section_title") or section.get("title") or course

        # Case A: Section with vacancy colleges table (e.g. BSC_NURSING_R1/R2_VACANCY.json)
        colleges = section.get("colleges", [])
        if isinstance(colleges, list) and colleges:
            # Batch 2 colleges per record (~400-480 chars) so that EVERY record fits entirely 
            # within a single 700-char chunk, eliminating empty heading chunks and ensuring 
            # header context and college records remain 100% unified without splitting.
            batch_size = 2
            total_parts = (len(colleges) + batch_size - 1) // batch_size

            for b_idx in range(0, len(colleges), batch_size):
                batch_colleges = colleges[b_idx:b_idx + batch_size]
                part_num = (b_idx // batch_size) + 1

                college_rows: list[str] = []
                for col in batch_colleges:
                    if not isinstance(col, dict):
                        continue
                    c_name = col.get("college_name", "")
                    c_sno = col.get("serial_no", "")
                    c_tot = col.get("total_vacancies", "")
                    c_vac = col.get("community_vacancies", {})
                    vac_str = ", ".join(f"{k}: {v}" for k, v in c_vac.items() if v is not None) if isinstance(c_vac, dict) else str(c_vac)
                    college_rows.append(
                        f"- College: {c_name} (S.No: {c_sno})\n"
                        f"  Course: {course}\n"
                        f"  Total Vacancies: {c_tot} | Community Quotas: {vac_str}"
                    )

                header_lines = [
                    f"Document: {dataset_title}",
                    f"Round: {vacancy_round} (Session: {academic_session})" if vacancy_round or academic_session else "",
                    f"Course: {course}",
                ]
                if institution_type:
                    header_lines.append(f"Institution Type: {institution_type}")
                if gender_category:
                    header_lines.append(f"Category: {gender_category}")
                header_lines.append(f"Section: {section_title} (Part {part_num} of {total_parts})")
                header_lines.append("College Vacancies:")

                header_text = "\n".join(line for line in header_lines if line)
                full_text = header_text + "\n" + "\n".join(college_rows)

                record_meta = {
                    "record_type": record_type,
                    "document_title": str(dataset_title),
                    "section_number": str(section_number),
                    "original_section_id": str(orig_section_id),
                    "section_title": str(section_title),
                    "course": str(course),
                    "institution_type": str(institution_type),
                    "gender_category": str(gender_category),
                    "academic_session": str(academic_session),
                    "vacancy_round": str(vacancy_round),
                    "published_date": str(published_date),
                    "source_file": file_path.name
                }

                records.append(
                    make_record(
                        record_id=f"{safe_id(filename)}_sec_{safe_id(str(orig_section_id))}_part_{part_num}",
                        text=full_text,
                        metadata={k: v for k, v in record_meta.items() if v}
                    )
                )
            continue

        # Case B: Standard section with content items
        content_items = section.get("content", [])
        if isinstance(content_items, list):
            text_parts = [
                f"Document: {document_title}",
                f"Category: {category}" if category and category != "Uncategorized" else "",
                f"Section: {section_title}"
            ]

            source_authority = section.get("source_authority") or data.get("source_authority") or ""
            source_reference_docs = section.get("source_reference_docs") or data.get("source_reference_docs") or []
            verification_date = section.get("verification_date") or data.get("verification_date") or ""
            confidence_level = section.get("confidence_level") or data.get("confidence_level") or ""
            jurisdiction = section.get("jurisdiction") or data.get("jurisdiction") or ("India" if "india" in filename else ("International" if "international" in filename else ""))

            if jurisdiction:
                text_parts.append(f"Jurisdiction: {jurisdiction}")
            if source_authority:
                text_parts.append(f"Statutory Authority: {source_authority}")
            if source_reference_docs:
                docs_str = "; ".join(str(d) for d in source_reference_docs)
                text_parts.append(f"Reference Documents: {docs_str}")

            for c_item in content_items:
                c_text = _content_item_to_text(c_item)
                if c_text.strip():
                    text_parts.append(c_text)

            full_text = "\n\n".join(part for part in text_parts if part)
            if full_text.strip():
                record_meta = {
                    "record_type": record_type,
                    "document_title": str(document_title),
                    "section_number": str(section_number),
                    "section_title": str(section_title),
                    "source_file": file_path.name
                }
                if category and category != "Uncategorized":
                    record_meta["category"] = str(category)
                if jurisdiction:
                    record_meta["jurisdiction"] = str(jurisdiction)
                if source_authority:
                    record_meta["source_authority"] = str(source_authority)[:120]
                if source_reference_docs:
                    record_meta["source_reference_docs"] = "; ".join(str(d) for d in source_reference_docs)[:200]
                if verification_date:
                    record_meta["verification_date"] = str(verification_date)
                if confidence_level:
                    record_meta["confidence_level"] = str(confidence_level)

                records.append(
                    make_record(
                        record_id=f"{safe_id(filename)}_section_{safe_id(str(section_number))}",
                        text=full_text,
                        metadata=record_meta
                    )
                )

    return records


# Backward compatibility alias
load_section_records = load_sections


def load_rounds(data: dict, file_path: Path) -> list[dict]:
    """Load counselling schedule rounds (counselling_schedule.json, SCHEDULE_FINAL.json)."""
    records: list[dict] = []
    rounds = data.get("rounds", [])
    if not isinstance(rounds, list):
        return records

    doc_title = data.get("document_title", "Counselling Schedule")
    authority = data.get("source_authority", "")
    session = data.get("academic_session", "")
    course_scope = data.get("course_scope", "")

    for idx, r in enumerate(rounds):
        if not isinstance(r, dict):
            continue

        round_name = r.get("round", f"Round {idx + 1}")
        round_title = r.get("title", "")
        scope = r.get("scope", course_scope)
        schedule_items = r.get("schedule", [])
        instructions = r.get("instructions", [])
        notes = r.get("notes", [])

        text_parts = [
            f"Document: {doc_title}",
            f"Round: {round_name}",
            f"Title: {round_title}",
            f"Authority: {authority}",
            f"Academic Session: {session}",
            f"Scope: {scope}\n",
            "Counselling Timeline & Schedule:"
        ]

        if isinstance(schedule_items, list):
            for s in schedule_items:
                if isinstance(s, dict):
                    activity = s.get("activity") or s.get("process") or "Activity"
                    start = s.get("start_date") or s.get("date_from") or ""
                    end = s.get("end_date") or s.get("date_to") or ""
                    rank = s.get("rank") or s.get("general_rank") or ""
                    mark = s.get("mark") or s.get("total_mark") or ""
                    text_parts.append(
                        f"- Activity: {activity} | From: {start} | To: {end} | Rank: {rank} | Marks: {mark}"
                    )
                else:
                    text_parts.append(f"- {s}")

        if instructions:
            text_parts.append("\nInstructions:")
            text_parts.append(scalar_text(instructions))

        if notes:
            text_parts.append("\nNotes:")
            text_parts.append(scalar_text(notes))

        records.append(
            make_record(
                record_id=f"counselling_{safe_id(round_name)}",
                text="\n".join(text_parts),
                metadata={
                    "record_type": "counselling_schedule",
                    "document_title": str(doc_title),
                    "round": str(round_name),
                    "academic_session": str(session),
                    "authority": str(authority),
                    "source_file": file_path.name
                }
            )
        )

    # General instructions record
    general_inst = data.get("general_instructions")
    if general_inst:
        records.append(
            make_record(
                record_id="counselling_general_instructions",
                text=f"Document: {doc_title}\nGeneral Instructions:\n{scalar_text(general_inst)}",
                metadata={
                    "record_type": "counselling_general_instructions",
                    "document_title": str(doc_title),
                    "source_file": file_path.name
                }
            )
        )

    return records


def load_content_blocks(data: dict, file_path: Path) -> list[dict]:
    """Load content blocks (e.g. tnnmc_registrations_faqs.json)."""
    records: list[dict] = []
    blocks = data.get("content_blocks", [])
    if not isinstance(blocks, list) or not blocks:
        return records

    text_parts: list[str] = [f"Source: {file_path.name}"]
    for b in blocks:
        if isinstance(b, dict):
            b_text = b.get("text") or b.get("content") or ""
            if b_text:
                text_parts.append(str(b_text))
        elif isinstance(b, str) and b.strip():
            text_parts.append(b.strip())

    full_text = "\n\n".join(text_parts)
    if full_text.strip():
        records.append(
            make_record(
                record_id=f"{safe_id(file_path.stem)}_content_blocks",
                text=full_text,
                metadata={
                    "record_type": "registration_content_blocks",
                    "source_file": file_path.name
                }
            )
        )
    return records


def load_faqs(data: dict, file_path: Path) -> list[dict]:
    """Load FAQs (e.g. tnnmc_registrations_faqs.json)."""
    records: list[dict] = []
    faq_list = data.get("faqs") or data.get("FAQ") or data.get("frequently_asked_questions") or []
    if not isinstance(faq_list, list):
        return records

    for idx, item in enumerate(faq_list):
        if not isinstance(item, dict):
            continue

        q = item.get("question") or item.get("q") or ""
        a = item.get("answer") or item.get("answer_blocks") or item.get("a") or ""
        answer_text = scalar_text(a)

        if not q.strip() and not answer_text.strip():
            continue

        text = f"Question: {q}\nAnswer:\n{answer_text}"
        records.append(
            make_record(
                record_id=f"faq_{idx + 1}",
                text=text,
                metadata={
                    "record_type": "faq",
                    "question": str(q)[:120],
                    "faq_index": idx + 1,
                    "source_file": file_path.name
                }
            )
        )

    return records


def load_top_level_list(data: list, file_path: Path) -> list[dict]:
    """Load JSON files whose root is an array of objects (e.g. college allotment cutoffs)."""
    records: list[dict] = []
    for i, item in enumerate(data):
        rec = record_from_object(
            item=item,
            base_id=f"{file_path.stem}_item_{i + 1}",
            base_metadata={
                "source_file": file_path.name,
                "record_type": "allotment_or_structured_record",
                "source_item_index": i + 1,
            }
        )
        if rec:
            records.append(rec)
    return records


def load_generic(data: Any, file_path: Path) -> list[dict]:
    """Fallback: preserve otherwise-unrecognized JSON instead of silently skipping it."""
    base = {"source_file": file_path.name, "record_type": "generic_json"}
    if isinstance(data, dict):
        for key in ("data", "items", "institutions", "colleges", "programmes", "programs", "courses", "eligibility", "content"):
            value = data.get(key)
            if isinstance(value, list) and value:
                out = []
                for i, item in enumerate(value):
                    rec = record_from_object(
                        item,
                        f"{file_path.stem}_{safe_id(key)}_{i + 1}",
                        {**base, "record_group": key, "record_index": i + 1}
                    )
                    if rec:
                        out.append(rec)
                if out:
                    return out
        rec = record_from_object(data, f"{file_path.stem}_document", base)
        return [rec] if rec else []

    if isinstance(data, list):
        return load_top_level_list(data, file_path)

    rec = make_record(f"{file_path.stem}_document", scalar_text(data), base)
    return [rec] if rec else []


# ---------------------------------------------------------------------------
# ENHANCED CAREER V2 LOADERS (INDIA & INTERNATIONAL)
# ---------------------------------------------------------------------------

def load_career_pathways_v2(data: dict, file_path: Path) -> list[dict]:
    """Load India Career Pathways V2 (qualifications, specializations, workplaces, matrix)."""
    records: list[dict] = []
    
    # A. 5 Qualifications
    quals = data.get("career_roles_by_qualification", {})
    if isinstance(quals, dict):
        for code, details in quals.items():
            if not isinstance(details, dict):
                continue
            title = details.get("qualification_title", code)
            desc = details.get("description", "")
            roles = details.get("roles", [])
            roles_text = "\n".join(f"- {r}" for r in roles) if isinstance(roles, list) else str(roles)
            text = (
                f"Qualification Title: {title}\n"
                f"Qualification Code: {code}\n"
                f"Jurisdiction: India\n"
                f"Description: {desc}\n\n"
                f"Career Roles in India:\n{roles_text}"
            )
            records.append(
                make_record(
                    record_id=f"qual_{safe_id(code)}",
                    text=text,
                    metadata={
                        "record_type": "qualification_pathway",
                        "qualification_code": str(code),
                        "qualification_title": str(title),
                        "jurisdiction": "India",
                        "source_file": file_path.name
                    }
                )
            )

    # B. 14 Specializations
    specializations = data.get("specializations", [])
    if isinstance(specializations, list):
        for spec in specializations:
            if not isinstance(spec, dict):
                continue
            sid = spec.get("id", "specialization")
            sname = spec.get("name", sid)
            domain = spec.get("domain", "")
            overview = spec.get("overview", "")
            roles = spec.get("roles_and_responsibilities", [])
            roles_text = "\n".join(f"- {r}" for r in roles) if isinstance(roles, list) else str(roles)
            
            iqp = spec.get("indian_qualification_pathway", {})
            takeaways = spec.get("key_rag_takeaways", [])
            takeaways_text = "\n".join(f"- {t}" for t in takeaways) if isinstance(takeaways, list) else str(takeaways)
            advisory = spec.get("international_advisory", "")
            
            text_lines = [
                f"Clinical Specialization: {sname} ({sid})",
                f"Domain: {domain}",
                f"Jurisdiction: India",
                f"\nClinical Overview:\n{overview}",
                f"\nRoles and Responsibilities:\n{roles_text}",
                "\nIndian Qualification & Licensure Pathway:"
            ]
            if isinstance(iqp, dict):
                if iqp.get("undergraduate_qualification"):
                    text_lines.append(f"- Undergraduate: {iqp.get('undergraduate_qualification')}")
                if iqp.get("postgraduate_specialization"):
                    text_lines.append(f"- Postgraduate Specialization: {iqp.get('postgraduate_specialization')}")
                if iqp.get("council_registration"):
                    text_lines.append(f"- Council Registration: {iqp.get('council_registration')}")
                if iqp.get("clinical_experience_requirement"):
                    text_lines.append(f"- Clinical Experience: {iqp.get('clinical_experience_requirement')}")
                if iqp.get("indian_pay_norm"):
                    text_lines.append(f"- Indian Compensation Norm: {iqp.get('indian_pay_norm')}")
            
            if takeaways_text:
                text_lines.append(f"\nKey Clinical Competencies & Takeaways:\n{takeaways_text}")
            if advisory:
                text_lines.append(f"\nInternational Advisory:\n{advisory}")
                
            records.append(
                make_record(
                    record_id=f"spec_{safe_id(sid)}",
                    text="\n".join(text_lines),
                    metadata={
                        "record_type": "clinical_specialization",
                        "specialization_id": str(sid),
                        "specialization_name": str(sname),
                        "domain": str(domain),
                        "jurisdiction": "India",
                        "source_file": file_path.name
                    }
                )
            )

    # C. 12 Workplace Categories
    workplaces = data.get("workplace_categories", [])
    if isinstance(workplaces, list):
        for idx, wp in enumerate(workplaces):
            if not isinstance(wp, dict):
                continue
            cat = wp.get("category", f"Category {idx + 1}")
            desc = wp.get("description", "")
            sub_types = wp.get("sub_types", [])
            st_text = "\n".join(f"- {st}" for st in sub_types) if isinstance(sub_types, list) else str(sub_types)
            text = (
                f"Workplace Category {idx + 1}: {cat}\n"
                f"Jurisdiction: {'International (Overseas Practice)' if 'international' in cat.lower() else 'India'}\n"
                f"Description: {desc}\n\n"
                f"Facilities & Healthcare Settings:\n{st_text}"
            )
            records.append(
                make_record(
                    record_id=f"wp_cat_{idx + 1}_{safe_id(cat)}",
                    text=text,
                    metadata={
                        "record_type": "workplace_category",
                        "category_id": idx + 1,
                        "category_name": str(cat),
                        "jurisdiction": "International" if "international" in cat.lower() else "India",
                        "source_file": file_path.name
                    }
                )
            )

    # D. 21 Workplace Qualification Matrix Rows
    matrix = data.get("workplace_qualification_matrix", [])
    if isinstance(matrix, list):
        for idx, m in enumerate(matrix):
            if not isinstance(m, dict):
                continue
            setting = m.get("setting", f"Setting {idx + 1}")
            notice = m.get("jurisdiction_notice") or m.get("note") or ""
            juris = "International" if "international" in setting.lower() or "overseas" in setting.lower() else "India"
            lines = [
                f"Healthcare Setting {idx + 1}: {setting}",
                f"Jurisdiction: {juris}"
            ]
            if notice:
                lines.append(f"Notice: {notice}")
            lines.append("\nRole Allocations by Qualification Group:")
            for qkey in ["ANM", "GNM", "Post_Basic_BSc", "BSc_Nursing", "MSc_Nursing", "BSc_with_Exp", "MSc_with_Exp"]:
                if qkey in m:
                    qval = m[qkey]
                    val_str = ", ".join(str(x) for x in qval) if isinstance(qval, list) else str(qval)
                    lines.append(f"- {qkey}: {val_str}")
                    
            records.append(
                make_record(
                    record_id=f"matrix_setting_{idx + 1}_{safe_id(setting)}",
                    text="\n".join(lines),
                    metadata={
                        "record_type": "workplace_qualification_matrix",
                        "setting_id": idx + 1,
                        "setting_name": str(setting)[:120],
                        "jurisdiction": juris,
                        "source_file": file_path.name
                    }
                )
            )

    return records


def load_higher_education_v2(data: dict, file_path: Path) -> list[dict]:
    """Load Higher Education dataset (career records, pathway edges, evidence gaps)."""
    records: list[dict] = []
    filename = file_path.stem.lower()
    default_jurisdiction = "International" if "international" in filename else "India"

    # A. Career Records
    records.extend(load_career_path_records(data, file_path))

    # B. Pathway Edges
    edges = data.get("pathway_edges", [])
    if isinstance(edges, list):
        for e in edges:
            if not isinstance(e, dict):
                continue
            eid = e.get("edge_id", "PE-UNKNOWN")
            from_st = e.get("from_stage", "")
            to_st = e.get("to_stage", "")
            status = e.get("status", "Verified")
            local_ev = e.get("local_evidence_records") or e.get("evidence_records", [])
            ext_ev = e.get("external_evidence_records", [])
            authority = e.get("authority") or e.get("governing_regulatory_bodies", "")
            if isinstance(authority, list):
                authority = "; ".join(str(a) for a in authority)
            notes = e.get("notes", "")

            lines = [
                f"Pathway Progression Edge: {eid}",
                f"Edge Category: {e.get('edge_category', 'Academic/Professional Progression')}",
                f"From Stage: {from_st}",
                f"To Stage: {to_st}",
                f"Status: {status}",
            ]
            if authority:
                lines.append(f"Regulatory Authority: {authority}")
            if local_ev:
                lines.append(f"Evidence Records: {', '.join(str(x) for x in local_ev)}")
            if ext_ev:
                ext_lines = []
                for x in ext_ev:
                    if isinstance(x, dict):
                        ext_lines.append(f"{x.get('record_id')}: {x.get('description')} ({x.get('source_dataset', '')})")
                    else:
                        ext_lines.append(str(x))
                lines.append(f"External Prerequisite Evidence: {'; '.join(ext_lines)}")
            if notes:
                lines.append(f"Notes & Guidance: {notes}")

            edge_juris = "International" if eid == "PE-14" or default_jurisdiction == "International" else "India"

            records.append(
                make_record(
                    record_id=f"edge_{safe_id(eid)}",
                    text="\n".join(lines),
                    metadata={
                        "record_type": "pathway_edge",
                        "edge_id": str(eid),
                        "from_stage": str(from_st)[:100],
                        "to_stage": str(to_st)[:100],
                        "status": str(status)[:80],
                        "jurisdiction": edge_juris,
                        "source_file": file_path.name
                    }
                )
            )

    # C. Evidence Gaps (in Indian dataset)
    gaps = data.get("gaps", [])
    if isinstance(gaps, list):
        for g in gaps:
            if not isinstance(g, dict):
                continue
            gid = g.get("gap_id", "G-UNKNOWN")
            issue = g.get("issue", "")
            notes = g.get("notes", "")
            text = (
                f"Documented Evidence Gap: {gid}\n"
                f"Jurisdiction: India\n"
                f"Issue / Unverified Parameter: {issue}\n"
                f"Analytical Notes: {notes}"
            )
            records.append(
                make_record(
                    record_id=f"gap_{safe_id(gid)}",
                    text=text,
                    metadata={
                        "record_type": "evidence_gap",
                        "gap_id": str(gid),
                        "jurisdiction": "India",
                        "source_file": file_path.name
                    }
                )
            )

    return records


def load_international_certifications_v2(data: dict, file_path: Path) -> list[dict]:
    """Load International Career Certifications (14 discrete clinical specialization records)."""
    records: list[dict] = []
    specs = data.get("certifications_by_specialization", [])
    if not isinstance(specs, list):
        return records

    for spec in specs:
        if not isinstance(spec, dict):
            continue
        sid = spec.get("specialization_id", "specialization")
        sname = spec.get("specialization_name", sid)
        domain = spec.get("domain", "")
        notice = spec.get("applicability_notice", "")
        us_comp = spec.get("us_compensation_benchmark", "")
        certs = spec.get("certifications", [])

        cert_blocks = []
        for c in certs:
            if not isinstance(c, dict):
                continue
            c_name = c.get("name", "")
            acronym = c.get("acronym", "")
            prov = c.get("provider", "")
            web = c.get("website", "")
            req = c.get("requirements", "")
            status = c.get("source_status", "")

            cert_blocks.append(
                f"Certification: {c_name} ({acronym})\n"
                f"Accrediting Body / Provider: {prov}\n"
                f"Official Portal: {web}\n"
                f"Prerequisites & Requirements:\n{req}\n"
                f"Source Verification Status: {status}"
            )

        text_lines = [
            f"International Clinical Specialization: {sname} ({sid})",
            f"Domain: {domain}",
            f"Jurisdiction: International (USA / Foreign Specialty Boards)\n"
        ]
        if us_comp:
            text_lines.append(f"US Compensation Benchmark: {us_comp}\n")
        text_lines.append("Accredited Post-Licensure Certifications:\n")
        text_lines.append("\n\n".join(cert_blocks))
        if notice:
            text_lines.append(f"\nLegal Applicability Notice:\n{notice}")

        records.append(
            make_record(
                record_id=f"intl_cert_{safe_id(sid)}",
                text="\n".join(text_lines),
                metadata={
                    "record_type": "international_certification",
                    "specialization_id": str(sid),
                    "specialization_name": str(sname),
                    "domain": str(domain),
                    "jurisdiction": "International",
                    "credential_count": len(certs),
                    "source_file": file_path.name
                }
            )
        )

    return records


# ---------------------------------------------------------------------------
# MAIN DISPATCHER & DIRECTORY LOADER
# ---------------------------------------------------------------------------

def load_file_records(data: Any, file_path: Path) -> list[dict]:
    """Detect known formats first, prioritizing dedicated Career V2 loaders, then use a safe generic fallback."""
    if isinstance(data, list):
        return load_top_level_list(data, file_path)
    if not isinstance(data, dict):
        return load_generic(data, file_path)

    # 1. Dedicated Career V2 loaders
    if "certifications_by_specialization" in data:
        return load_international_certifications_v2(data, file_path)
    if "specializations" in data and "career_roles_by_qualification" in data:
        return load_career_pathways_v2(data, file_path)
    if "pathway_edges" in data or ("career_records" in data and ("india_higher_education" in file_path.stem or "international_higher_education" in file_path.stem)):
        return load_higher_education_v2(data, file_path)

    # 2. Standard and Legacy loaders
    records: list[dict] = []
    if "career_roles_by_qualification" in data:
        records.extend(load_career_records(data, file_path))
    if "career_records" in data:
        records.extend(load_career_path_records(data, file_path))
    if "records" in data:
        records.extend(load_root_records(data, file_path))
    if "sections" in data:
        records.extend(load_sections(data, file_path))
    if "content_blocks" in data:
        records.extend(load_content_blocks(data, file_path))
    if any(key in data for key in ("faqs", "FAQ", "frequently_asked_questions")):
        records.extend(load_faqs(data, file_path))
    if "rounds" in data:
        records.extend(load_rounds(data, file_path))

    # Avoid dropping JSONs that have an unanticipated schema.
    if not records:
        records = load_generic(data, file_path)
    return records


EXCLUDE_ARCHIVE_FILES = {
    # Superseded unseparated paramedical vacancies (replaced by BSC_NURSING_R1/R2_VACANCY.json)
    "BSC R1 VACANCY.json",
    "BSC R2 VACANCY.json",
    # Superseded raw allotment (replaced by BSC_NURSING_COLLEGE_ALLOTMENT.json)
    "BSC_COLLEGE_ALLOTMENT.json",
    # Superseded schedule duplicate (replaced by counselling_schedule.json)
    "SCHEDULE_FINAL.json",
    # Superseded unvetted career files (replaced by validated datasets in career_india and career_international)
    "career.json",
    "jobs.json",
    "higher_study.json",
    "Copy of Higher Education Sample by Web Search.json",
    # Duplicate files in data/processed/json (superseded by canonical verified versions)
    "TNNMC Registrations and FAQS.json",
    "noc_foreign_verification.json",
    # Unvetted prospectus variants (superseded by verified canonical prospectuses)
    "TN_BSc_Nursing_2026_27_RAG_Knowledge_Base.json",
    "TN_MSc_Nursing_2026_27_RAG_Knowledge_Base_v2.json",
    "TN_MSc_Nursing_Regulation_RAG_Knowledge_Base.json",
    "TN_Post_Basic_BSc_Nursing_2026_27_RAG_Knowledge_Base.json",
}


def load_all_records(exclude_raw_archives: bool = True) -> list[dict]:
    """Load and normalize all unified JSON files across admissions, careers, and international directories."""
    if not DATA_DIR.exists():
        raise FileNotFoundError(
            f"JSON directory not found: {DATA_DIR}\n"
            "Create data/processed/json and place your JSON files there."
        )

    # Collect all candidate files from admissions, India careers, and International careers
    candidate_files = []
    
    # 1. Admissions & Regulations
    if DATA_DIR.exists():
        for fp in sorted(DATA_DIR.glob("*.json")):
            candidate_files.append((fp, "India"))
            
    # 2. Indian Careers
    if CAREER_INDIA_DIR.exists():
        for fp in sorted(CAREER_INDIA_DIR.glob("*.json")):
            candidate_files.append((fp, "India"))
            
    # 3. International Careers
    if CAREER_INTL_DIR.exists():
        for fp in sorted(CAREER_INTL_DIR.glob("*.json")):
            candidate_files.append((fp, "International"))

    all_records: list[dict] = []
    failed_files: list[tuple[str, str]] = []
    print(f"Candidate JSON files found: {len(candidate_files)}\n")

    for file_path, default_jur in candidate_files:
        if exclude_raw_archives and file_path.name in EXCLUDE_ARCHIVE_FILES:
            print(f"[ARCHIVE - SKIPPED] {file_path.name}: Superseded by clean unified datasets")
            continue

        try:
            data = load_json_file(file_path)
            records = load_file_records(data, file_path)
            # Namespace every ID by filename to prevent collisions across files.
            for record in records:
                record["id"] = safe_id(f"{file_path.stem}_{record['id']}")
                record["metadata"]["source_file"] = file_path.name
                if "jurisdiction" not in record["metadata"] or not record["metadata"]["jurisdiction"]:
                    record["metadata"]["jurisdiction"] = default_jur
            all_records.extend(records)
            print(f"[OK] {file_path.name}: {len(records)} records")
            if not records:
                print(f"[WARN] {file_path.name}: valid JSON but no text records extracted")
        except Exception as exc:
            failed_files.append((file_path.name, str(exc)))
            print(f"[ERROR] {file_path.name}: {exc}")

    # Ensure IDs are unique even if a malformed or unusual source repeats identifiers.
    seen = set()
    for record in all_records:
        original = record["id"]
        candidate = original
        suffix = 2
        while candidate in seen:
            candidate = f"{original}_{suffix}"
            suffix += 1
        record["id"] = candidate
        seen.add(candidate)

    print("\n" + "=" * 60)
    print("INGESTION PREVIEW")
    print("=" * 60)
    print(f"Candidate files discovered: {len(candidate_files)}")
    print(f"Files with errors: {len(failed_files)}")
    print(f"Records extracted: {len(all_records)}")
    print(f"Unique record IDs: {len(seen)}")
    if failed_files:
        print("\nFiles needing attention:")
        for name, error in failed_files:
            print(f"- {name}: {error}")
    return all_records


def load_career_v2_records() -> list[dict]:
    """Load and normalize all 6 refactored career knowledge base files from career_india and career_international."""
    if not CAREER_INDIA_DIR.exists() or not CAREER_INTL_DIR.exists():
        raise FileNotFoundError(
            f"Career directories not found:\n- {CAREER_INDIA_DIR}\n- {CAREER_INTL_DIR}"
        )

    target_files = [
        CAREER_INDIA_DIR / "india_nursing_jobs.json",
        CAREER_INDIA_DIR / "india_career_pathways.json",
        CAREER_INDIA_DIR / "india_higher_education.json",
        CAREER_INTL_DIR / "international_nursing_jobs.json",
        CAREER_INTL_DIR / "international_career_certifications.json",
        CAREER_INTL_DIR / "international_higher_education.json"
    ]

    all_records: list[dict] = []
    print("=" * 60)
    print("LOADING REFACTORED CAREER V2 DATASETS")
    print("=" * 60)

    for file_path in target_files:
        if not file_path.exists():
            raise FileNotFoundError(f"Missing required career file: {file_path}")

        data = load_json_file(file_path)
        records = load_file_records(data, file_path)

        # Namespace IDs by file stem
        for r in records:
            r["id"] = safe_id(f"{file_path.stem}_{r['id']}")
            r["metadata"]["source_file"] = file_path.name

        all_records.extend(records)
        print(f"[OK] {file_path.name} ({file_path.parent.name}): {len(records)} records extracted")

    # Ensure unique IDs
    seen = set()
    for record in all_records:
        orig = record["id"]
        candidate = orig
        suffix = 2
        while candidate in seen:
            candidate = f"{orig}_{suffix}"
            suffix += 1
        record["id"] = candidate
        seen.add(candidate)

    print(f"\nTotal Career V2 Records: {len(all_records)} (Unique IDs: {len(seen)})\n")
    return all_records


if __name__ == "__main__":
    records = load_all_records()
    print("\nSample extracted records:")
    for record in records[:5]:
        print("\nRecord ID:", record["id"])
        print("Metadata:", record["metadata"])
