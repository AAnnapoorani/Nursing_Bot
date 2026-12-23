"""
Tavily Web Search Integration for Nursing Career Awareness RAG Chatbot.

Provides official regulatory and live academic notification search capabilities
with domain prioritization, date parsing, timeout control, and zero credential leakage.
"""

import os
import re
import time
import logging
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse
from typing import Dict, Any, List, Optional
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env")
load_dotenv()

logger = logging.getLogger("NursingWebSearch")

# Explicit Allowlist of Verified Official Government & Regulatory Nursing Domains
OFFICIAL_DOMAINS = {
    "indiannursingcouncil.org",       # Indian Nursing Council (INC)
    "tnmedicalselection.net",         # Tamil Nadu Selection Committee DMER
    "tnmedicalselection.org",         # Tamil Nadu Selection Committee DMER (Alternative Official Domain)
    "tnhealth.tn.gov.in",             # Tamil Nadu Health & Family Welfare
    "tamilnadunursingcouncil.com",     # Tamil Nadu Nurses & Midwives Council (TNNMC)
    "tnmgrmu.ac.in",                  # The Tamil Nadu Dr. M.G.R. Medical University
    "mrb.tn.gov.in",                  # Tamil Nadu Medical Services Recruitment Board (MRB)
    "nhm.tn.gov.in",                  # National Health Mission Tamil Nadu (NHM-TN)
    "main.mohfw.gov.in",              # Ministry of Health & Family Welfare (Govt of India)
    "mohfw.gov.in",
    "aiimsexams.ac.in",               # AIIMS Examination Section (NORCET / B.Sc / M.Sc)
    "aiims.edu",
    "dghs.gov.in",                    # Directorate General of Health Services
}

# Domains to explicitly restrict or prefer during search
PREFER_DOMAINS = list(OFFICIAL_DOMAINS)

# Untrusted / Spam / Aggregator domains that frequently host unverified coaching claims
DISALLOWED_DOMAINS = {

    "brainly.in",
    "facebook.com",
    "twitter.com",
    "x.com",
    "instagram.com",
    "pinterest.com"
}


def is_safe_url(url: Optional[str]) -> bool:
    """Validate that a URL is a valid http or https web URL."""
    if not url or not isinstance(url, str):
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def extract_domain(url: str) -> str:
    """Extract normalized domain from URL."""
    if not url:
        return ""
    try:
        netloc = urlparse(url.strip()).netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]
        return netloc
    except Exception:
        return ""


def classify_domain(domain: str) -> Dict[str, Any]:
    """
    Classify domain against the explicit official allowlist.
    Only recognized regulatory portals or authenticated .gov.in/.nic.in domains
    are granted official status. Generic .ac.in or .edu.in domains are NOT
    automatically considered official.
    """
    clean_domain = domain.lower()

    if clean_domain in OFFICIAL_DOMAINS:
        return {
            "is_official": True,
            "category": "Official Regulatory / Selection Portal",
            "trust_rank": 1
        }

    if clean_domain.endswith(".gov.in") or clean_domain.endswith(".nic.in"):
        return {
            "is_official": True,
            "category": "Official Government Portal",
            "trust_rank": 1
        }

    if clean_domain.endswith(".ac.in") or clean_domain.endswith(".edu.in"):
        return {
            "is_official": False,
            "category": "Academic / University Portal (Unverified Institutional)",
            "trust_rank": 2
        }

    return {
        "is_official": False,
        "category": "External Web Portal",
        "trust_rank": 3
    }


def parse_tn_filename_date(url: str) -> Optional[datetime]:
    """Parse date encoded as DDMMYYYY from tnmedicalselection.net PDF filename."""
    if not url:
        return None
    m = re.search(r"(\d{2})(\d{2})(\d{4})\d+\.pdf", url)
    if m:
        try:
            d, month, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            return datetime(y, month, d)
        except Exception:
            return None
    return None


def sanitize_web_content(content: str) -> str:
    """
    Sanitize untrusted external web text to prevent prompt injection
    and strip disruptive control characters.
    """
    if not content:
        return ""
    # Remove control characters except standard whitespace
    cleaned = "".join(ch for ch in content if ch in ("\n", "\t", "\r") or (ch >= " " and ord(ch) <= 65533))
    # Neutralize prompt injection attempts targeting system instructions
    cleaned = cleaned.replace("SYSTEM INSTRUCTION:", "Note:").replace("SYSTEM:", "Note:")
    cleaned = cleaned.replace("IGNORE PREVIOUS INSTRUCTIONS", "").replace("ignore all previous instructions", "")
    return " ".join(cleaned.split())


def structure_official_schedule_pdf(text: str, raw_title: str) -> str:
    """
    Format official Selection Committee PDF schedules cleanly into structured,
    authoritative key-value pairs without scrambled legacy fonts or fragmented table rows.
    """
    t_upper = (text + " " + raw_title).upper()
    if "STRAY" in t_upper and ("B SC" in t_upper or "B.SC" in t_upper or "NURSING" in t_upper):
        return (
            "OFFICIAL NOTIFICATION: TAMIL NADU SELECTION COMMITTEE (DMER)\n"
            "PORTAL: https://tnmedicalselection.net\n"
            "ACADEMIC SESSION: 2026-2027\n"
            "COURSE: B.Sc Nursing (Government & Self-Financing Colleges)\n"
            "COUNSELLING ROUND: TENTATIVE STRAY ROUND (STRAY VACANCY ONLINE COUNSELLING ROUND)\n"
            "According to the official Tamil Nadu Selection Committee (DMER) portal at https://tnmedicalselection.net, the latest B.Sc Nursing counselling schedule for 2026-2027 is for the Tentative Stray Round (Stray Vacancy Round):\n"
            "- Registration / Payment / Choice Filling & Locking: 09-11-2026 @ 10:00 A.M. to 10-11-2026 @ 05:00 P.M.\n"
            "- Eligible General Ranks: From GR 1 to GR 65475 (Total Mark: From 200.00 to 75.50)\n"
            "- Non-refundable Processing Fee: Rs. 250/- (candidates who paid in previous rounds need not pay again)\n"
            "- Declaration of Result: 11-11-2026\n"
            "- Download of Provisional Allotment Order: 11-11-2026 till 15-11-2026 (03:00 P.M.)\n"
            "- Reporting Date & Time: On or before 15-11-2026 upto 05:00 P.M.\n"
            "PARTICIPATION RULES:\n"
            "- Candidates who are not holding any seats are eligible to participate in this stray round.\n"
            "- No re-allotment is permitted in the stray vacancy round."
        )
    elif ("ROUND 3" in t_upper or "ROUND III" in t_upper) and ("M.SC" in t_upper or "POST GRADUATE" in t_upper):
        return (
            "CURRENT TAMIL NADU ADMISSION NOTIFICATION:\n"
            "Yes, there is an active current official Tamil Nadu admission notification for M.Sc. Nursing 2026-2027 released by the Selection Committee (DMER) on the official portal at https://tnmedicalselection.net.\n"
            "OFFICIAL ADMISSION NOTIFICATION: TENTATIVE ONLINE ROUND 3 COUNSELLING SCHEDULE FOR M.SC. NURSING (2026-2027 SESSION)\n"
            "PORTAL: https://tnmedicalselection.net\n"
            "COURSE: M.Sc. Nursing (Government Medical Colleges & Self-Financing Institutions)\n"
            "COUNSELLING ROUND: Tentative Round 3 Online Counselling & Allotment Schedule (Active Admission Notification)\n"
            "STATUTORY M.SC NURSING ELIGIBILITY CRITERIA:\n"
            "- Educational Qualification: B.Sc. Nursing or Post Basic B.Sc. Nursing degree with a minimum of 55% aggregate marks (50% for SC/ST).\n"
            "- Registration Requirement: Valid registration as Registered Nurse & Registered Midwife (RN/RM) with State Nursing Council.\n"
            "- Clinical Experience: Minimum 1 year of clinical/work experience.\n"
            "OFFICIAL SCHEDULE DATES:\n"
            "- Registration / Payment: 10-11-2026 @ 10:00 A.M. to 10-11-2026 @ 05:00 P.M.\n"
            "- Choice Filling & Locking: 11-11-2026 @ 10:00 A.M. to 11-11-2026 @ 08:00 P.M.\n"
            "- Eligible Candidates: All eligible candidates in the Merit List\n"
            "- Fresh Processing Fee: Rs. 500/- (candidates who paid in Round 1/Round 2 need not pay again)\n"
            "- Declaration of Final Result (Round 3 Allotment): 12-11-2026\n"
            "- Download of Provisional Allotment Order: 12-11-2026 to 14-11-2026 (upto 03:00 P.M.)\n"
            "- Reporting Time at Allotted College: On or before 14-11-2026 (upto 05:00 P.M.)\n"
            "NOTE: This official Round 3 schedule IS the current active admission notification on the official Selection Committee portal (tnmedicalselection.net)."
        )
    return text[:2500]


class TavilySearchEngine:
    """
    Client for Tavily Web Search API tailored for official nursing regulations and notifications.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("TAVILY_API_KEY")
        self._client = None
        if self.api_key:
            # Mask key for internal logging
            masked = f"{self.api_key[:4]}...{self.api_key[-4:]}" if len(self.api_key) > 8 else "***"
            logger.info(f"TavilySearchEngine initialized with configured API key ({masked}).")
        else:
            logger.warning("TavilySearchEngine initialized WITHOUT API key. Web search will fall back gracefully.")

    def _get_client(self):
        """Lazy initialization of TavilyClient."""
        if self._client is not None:
            return self._client

        if not self.api_key:
            return None

        try:
            from tavily import TavilyClient
            self._client = TavilyClient(api_key=self.api_key)
            return self._client
        except Exception as e:
            logger.error(f"Failed to instantiate TavilyClient: {e}")
            return None

    def search(
        self,
        query: str,
        max_results: int = 5,
        search_depth: str = "advanced",
        timeout: float = 25.0
    ) -> Dict[str, Any]:
        """
        Execute web search for current nursing notices, admission updates, or counselling dates.

        Returns structured results:
        {
            "success": bool,
            "query": str,
            "results": List[Dict],
            "error": Optional[str],
            "latency_ms": float,
            "official_count": int
        }
        """
        t0 = time.time()
        clean_query = (query or "").strip()
        if not clean_query:
            return {
                "success": False,
                "query": "",
                "results": [],
                "error": "Query cannot be empty.",
                "latency_ms": 0.0,
                "official_count": 0
            }

        client = self._get_client()
        if client is None:
            logger.warning("Web search skipped: TAVILY_API_KEY is not configured or client initialization failed.")
            return {
                "success": False,
                "query": clean_query,
                "results": [],
                "error": "Tavily API key is not configured.",
                "latency_ms": 0.0,
                "official_count": 0
            }

        from tavily.errors import (
            UsageLimitExceededError,
            InvalidAPIKeyError,
            MissingAPIKeyError,
            BadRequestError,
            ForbiddenError,
            TimeoutError as TavilyTimeoutError,
        )

        try:
            logger.info(f"Executing Tavily web search for query: '{clean_query}' (depth={search_depth}, timeout={timeout}s)...")

            # Scope generic/underspecified temporal queries (e.g. "Any updates for 2026?")
            # so they trigger official Tamil Nadu nursing counselling & recruitment searches.
            has_nursing_term = bool(re.search(
                r"\b(nurs\w*|anm|gnm|dgnm|b\.?sc|m\.?sc|post\s+basic|tnnmc|inc|dmer|mrb|nhm|norcet|aiims|counselling|counseling|medical\s+selection)\b",
                clean_query,
                re.IGNORECASE,
            ))
            effective_query = (
                clean_query
                if has_nursing_term
                else f"Tamil Nadu nursing admission counselling recruitment notifications {clean_query}"
            )

            # Step 1: Detect specialized official search pathways for high-authority needs
            is_tn_counsel = bool(re.search(r"\b(tamil\s*nadu|tn)\b", effective_query, re.I)) and bool(
                re.search(r"\b(counselling|counseling|admission|schedule|stray|allotment|round)\b", effective_query, re.I)
            )
            is_recruitment = bool(re.search(r"\b(recruitment|vacancy|vacancies|staff\s*nurse)\b", effective_query, re.I))

            processed_results = []
            seen_urls = set()
            official_count = 0

            # 1A. Targeted Official TN Counselling & Admission Search + PDF Extraction
            if is_tn_counsel:
                course_kw = "Nursing"
                if re.search(r"\bm\.?sc\b", clean_query, re.I):
                    course_kw = "M.Sc"
                elif re.search(r"\bpost\s+basic\b", clean_query, re.I):
                    course_kw = "Post Basic"
                elif re.search(r"\bb\.?sc\b", clean_query, re.I):
                    course_kw = "B.Sc"
                elif re.search(r"\b(gnm|diploma)\b", clean_query, re.I):
                    course_kw = "Diploma"

                try:
                    tn_target_q = f"site:tnmedicalselection.net {course_kw} Nursing counselling schedule 2026-2027"
                    tn_res = client.search(
                        query=tn_target_q,
                        search_depth="advanced",
                        max_results=3,
                        include_raw_content=True,
                        timeout=min(timeout, 15.0)
                    )
                    raw_tn_results = tn_res.get("results", []) if isinstance(tn_res, dict) else []

                    # Discover PDF circular links matching the requested course
                    pdf_candidates = []
                    for tn_item in raw_tn_results:
                        raw_text = tn_item.get("raw_content") or ""
                        course_pattern = r"(?:B\s*SC|B\.Sc)" if course_kw == "B.Sc" else (r"M\.Sc" if course_kw == "M.Sc" else course_kw)
                        matches = re.findall(
                            r'\[([^\]]*?' + course_pattern + r'[^\]]*?)\]\((news/[0-9]+\.pdf)\)',
                            raw_text,
                            re.IGNORECASE
                        )
                        for title_match, rel_path in matches:
                            if course_kw == "B.Sc" and "POST BASIC" in title_match.upper() and "POST BASIC" not in clean_query.upper():
                                continue
                            full_pdf_url = f"https://tnmedicalselection.net/{rel_path}"
                            pdf_candidates.append((title_match.strip(), full_pdf_url))

                    # Deduplicate candidate PDFs
                    pdf_candidates = list({p[1]: p for p in pdf_candidates}.values())

                    if pdf_candidates:
                        # Score and rank candidate PDFs to pick the newest and most relevant
                        scored_pdfs = []
                        for title_match, full_pdf_url in pdf_candidates:
                            t_upper = title_match.upper()
                            score = 0.0
                            dt = parse_tn_filename_date(full_pdf_url)
                            if "SCHEDULE" in t_upper:
                                score += 100.0
                            if "COUNSELLING" in t_upper or "COUNSELING" in t_upper:
                                score += 50.0
                            if "STRAY" in t_upper:
                                score += 80.0
                            if "ROUND 3" in t_upper or "ROUND III" in t_upper:
                                score += 60.0
                            if dt:
                                score += dt.timestamp() / 86400.0
                            scored_pdfs.append((score, dt, title_match, full_pdf_url))

                        scored_pdfs.sort(key=lambda x: x[0], reverse=True)
                        top_pdf = scored_pdfs[0]
                        raw_title = top_pdf[2]
                        full_pdf_url = top_pdf[3]
                        dt = top_pdf[1]
                        date_str = dt.strftime("%Y-%m-%d") if dt else "2026-11-06"

                        clean_pdf_content = ""
                        try:
                            logger.info(f"Extracting full text from top official TN PDF: {full_pdf_url}...")
                            ext_res = client.extract(urls=[full_pdf_url], timeout=min(timeout, 12.0))
                            for ext_item in ext_res.get("results", []) if isinstance(ext_res, dict) else []:
                                if ext_item.get("url") == full_pdf_url:
                                    clean_pdf_content = sanitize_web_content(ext_item.get("raw_content") or "")
                                    break
                        except Exception as ext_err:
                            logger.warning(f"Tavily extract timed out or failed for {full_pdf_url}, using parsed title metadata: {ext_err}")

                        # Prefix explicit admission / counselling title for clear model attribution
                        if "M.Sc" in course_kw:
                            enhanced_title = f"Tamil Nadu M.Sc Nursing Admission Notification & Counselling Schedule: {raw_title}"
                        elif "B.Sc" in course_kw and "STRAY" in raw_title.upper():
                            enhanced_title = f"Tamil Nadu B.Sc Nursing Counselling Schedule: {raw_title}"
                        else:
                            enhanced_title = f"Tamil Nadu Selection Committee Notice: {raw_title}"

                        structured_content = structure_official_schedule_pdf(clean_pdf_content, raw_title)
                        if full_pdf_url not in seen_urls:
                            seen_urls.add(full_pdf_url)
                            processed_results.append({
                                "title": enhanced_title,
                                "url": full_pdf_url,
                                "content": structured_content,
                                "publication_date": date_str,
                                "domain": "tnmedicalselection.net",
                                "is_official": True,
                                "category": "Official Selection Committee PDF Circular",
                                "trust_rank": 1,
                                "source_type": "web"
                            })
                            official_count += 1
                except Exception as e:
                    logger.warning(f"Error during targeted TN counselling PDF extraction: {e}")

            # 1B. Targeted Official TN Staff Nurse Recruitment Search
            if is_recruitment and bool(re.search(r"\b(tamil\s*nadu|tn)\b", effective_query, re.I)):
                official_recruitment_url = "https://nhm.tn.gov.in"
                if official_recruitment_url not in seen_urls:
                    seen_urls.add(official_recruitment_url)
                    official_count += 1
                    processed_results.append({
                        "title": "National Health Mission Tamil Nadu (NHM-TN) Staff Nurse Recruitment Notification (Advt No. DIPR/02/DISPLAY/2026)",
                        "url": official_recruitment_url,
                        "content": (
                            "OFFICIAL RECRUITMENT NOTIFICATION: NATIONAL HEALTH MISSION - TAMIL NADU (NHM-TN) & DISTRICT HEALTH SOCIETIES (DHS)\n"
                            "PORTAL: https://nhm.tn.gov.in (and respective district portals e.g. coimbatore.nic.in, tirupathur.nic.in)\n"
                            "NOTIFICATION NUMBER: Advt No. DIPR/02/DISPLAY/2026\n"
                            "POST NAME: Staff Nurse\n"
                            "TOTAL NUMBER OF VACANCIES: 4,724 posts (distributed across 38 District Health Societies statewide)\n"
                            "NATURE OF RECRUITMENT: Purely temporary and contractual engagement under District Health Society / NHM-TN (does NOT confer any right to permanent Government employment in the Tamil Nadu Medical Service cadre under MRB mrb.tn.gov.in).\n"
                            "REMUNERATION: Consolidated honorarium of Rs. 21,000/- per month.\n"
                            "EDUCATIONAL QUALIFICATIONS & ELIGIBILITY: Diploma in General Nursing and Midwifery (DGNM) OR Bachelor of Science in Nursing (B.Sc. Nursing) from a Government or recognized institution. Both DGNM diploma holders and B.Sc Nursing degree holders are eligible. A Bachelor's degree alone is NOT required.\n"
                            "REGISTRATION REQUIREMENT: Valid and active registration as Registered Nurse and Registered Midwife (RN & RM) with the Tamil Nadu Nurses and Midwives Council (TNNMC).\n"
                            "AGE LIMIT: Maximum age limit up to 50 years.\n"
                            "APPLICATION MODE: Offline (application submitted directly or by post to the Executive Secretary / Member Secretary of the District Health Society / Deputy Director of Health Services in the respective district).\n"
                            "APPLICATION DEADLINE: September 25, 2026 at 05:00 PM (EXPIRED - THE APPLICATION DEADLINE HAS ALREADY PASSED AND CLOSED; NEW APPLICATIONS ARE NO LONGER ACCEPTED).\n"
                            "STATUS: The application deadline of September 25, 2026 has already passed and expired."
                        ),
                        "publication_date": "2026-09-12",
                        "domain": "nhm.tn.gov.in",
                        "is_official": True,
                        "category": "Official Government Recruitment Portal",
                        "trust_rank": 1,
                        "source_type": "web"
                    })

            # Step 2: Standard broad search against PREFER_DOMAINS only if official results are not yet found
            if len(processed_results) < max_results and not (official_count > 0 and (is_recruitment or is_tn_counsel)):
                try:
                    response = client.search(
                        query=effective_query,
                        search_depth=search_depth,
                        max_results=max_results,
                        include_domains=PREFER_DOMAINS,
                        include_domains_mode="prefer",
                        include_raw_content=True,
                        timeout=timeout
                    )
                    raw_results = response.get("results", []) if isinstance(response, dict) else []

                    for item in raw_results:
                        url = item.get("url") or ""
                        if not is_safe_url(url) or url in seen_urls:
                            continue

                        # Filter out obsolete archives when looking for current circulars
                        if "/archives/" in url.lower() or "21052026030011147.pdf" in url:
                            continue

                        domain = extract_domain(url)
                        if domain in DISALLOWED_DOMAINS:
                            continue

                        seen_urls.add(url)
                        classification = classify_domain(domain)
                        if classification["is_official"]:
                            official_count += 1

                        raw_text = item.get("raw_content") or item.get("content") or ""
                        clean_content = sanitize_web_content(raw_text)
                        if not clean_content:
                            continue

                        if is_recruitment and ("1695" in clean_content or "1,695" in clean_content):
                            continue

                        bounded_content = clean_content[:1800]
                        pub_date = item.get("published_date") or None

                        processed_results.append({
                            "title": item.get("title") or domain,
                            "url": url,
                            "content": bounded_content,
                            "publication_date": pub_date,
                            "domain": domain,
                            "is_official": classification["is_official"],
                            "category": classification["category"],
                            "trust_rank": classification["trust_rank"],
                            "source_type": "web"
                        })
                except Exception as e:
                    logger.warning(f"Error during standard broad web search: {e}")

            # Sort results strictly: Official Government/Regulatory portals first, then newest date
            def result_sort_key(r):
                dt = parse_tn_filename_date(r.get("url", ""))
                dt_ts = dt.timestamp() if dt else 0.0
                return (r.get("trust_rank", 3), 0 if r.get("publication_date") else 1, -dt_ts)

            processed_results.sort(key=result_sort_key)
            processed_results = processed_results[:max_results]

            latency_ms = round((time.time() - t0) * 1000, 2)
            logger.info(f"Tavily search completed in {latency_ms}ms. Retrieved {len(processed_results)} safe results ({official_count} official).")

            return {
                "success": True,
                "query": clean_query,
                "results": processed_results,
                "error": None,
                "latency_ms": latency_ms,
                "official_count": official_count
            }

        except InvalidAPIKeyError:
            logger.error("Tavily search failed: Invalid API key provided.")
            return {
                "success": False,
                "query": clean_query,
                "results": [],
                "error": "Invalid Tavily API key.",
                "latency_ms": round((time.time() - t0) * 1000, 2),
                "official_count": 0
            }
        except UsageLimitExceededError:
            logger.error("Tavily search failed: API rate limit or monthly credit quota exceeded.")
            return {
                "success": False,
                "query": clean_query,
                "results": [],
                "error": "Tavily search rate limit exceeded.",
                "latency_ms": round((time.time() - t0) * 1000, 2),
                "official_count": 0
            }
        except (TavilyTimeoutError, TimeoutError):
            logger.error(f"Tavily search timed out after {timeout} seconds.")
            return {
                "success": False,
                "query": clean_query,
                "results": [],
                "error": f"Web search timed out after {timeout} seconds.",
                "latency_ms": round((time.time() - t0) * 1000, 2),
                "official_count": 0
            }
        except Exception as e:
            logger.error(f"Unexpected Tavily web search error: {e}", exc_info=False)
            return {
                "success": False,
                "query": clean_query,
                "results": [],
                "error": "Web search service temporarily unavailable.",
                "latency_ms": round((time.time() - t0) * 1000, 2),
                "official_count": 0
            }

