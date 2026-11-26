import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from ingestion.metadata_extractor import _DEPARTMENT_PATTERNS


@dataclass
class QueryAnalysis:
    original_query: str
    matched_student_ids: List[str] = field(default_factory=list)
    matched_student_names: List[str] = field(default_factory=list)
    department: Optional[str] = None
    semester: Optional[str] = None
    cgpa_op: Optional[str] = None       # "gt", "gte", "lt", "lte"
    cgpa_threshold: Optional[float] = None
    has_backlogs: Optional[bool] = None
    sort_by_cgpa_desc: bool = False
    is_comparison: bool = False
    is_profile_summary: bool = False
    is_multi_student_discovery: bool = False
    is_structured_query: bool = False


def analyze_query(
    query: str,
    known_students: Optional[List[Dict[str, str]]] = None,
) -> QueryAnalysis:
    """
    Parses a faculty chat query to identify target student IDs/names,
    department/semester filters, numerical CGPA/backlog conditions, and query intent.
    """
    q = query.strip()
    q_lower = q.lower()
    analysis = QueryAnalysis(original_query=q)

    # 1. Match against known students in Qdrant (both ID and Name)
    if known_students:
        for stu in known_students:
            sid = str(stu.get("student_id", "")).strip()
            sname = str(stu.get("student_name", "")).strip()

            if sid and sid not in ("UNKNOWN", "Unknown"):
                if re.search(rf"(?<!\w){re.escape(sid)}(?!\w)", q, re.IGNORECASE):
                    if sid not in analysis.matched_student_ids:
                        analysis.matched_student_ids.append(sid)

            if sname and sname.lower() not in ("unknown", ""):
                # Match full name or significant multi-char name tokens if unambiguous
                if re.search(rf"(?<!\w){re.escape(sname)}(?!\w)", q, re.IGNORECASE):
                    if sid and sid != "UNKNOWN" and sid not in analysis.matched_student_ids:
                        analysis.matched_student_ids.append(sid)
                    if sname not in analysis.matched_student_names:
                        analysis.matched_student_names.append(sname)

    # 2. Regex fallback for explicit student / enrollment ID mentioned in query
    explicit_id_patterns = [
        r"(?:enrollment\s*(?:no|number|id)?|roll\s*(?:no|number)?|student\s*id|id)\s*(?:is|of|:|#)?\s*([A-Za-z0-9_\-]{3,25})",
    ]
    for pat in explicit_id_patterns:
        for m in re.finditer(pat, q, re.IGNORECASE):
            cand = m.group(1).strip()
            if cand.lower() not in ("of", "is", "the", "and", "with", "number", "no") and cand not in analysis.matched_student_ids:
                analysis.matched_student_ids.append(cand)

    # 3. Department detection
    for pat, norm in _DEPARTMENT_PATTERNS:
        if pat.search(q):
            analysis.department = norm
            break

    # 4. Semester detection
    sem_match = re.search(r"(?:semester|sem)\s*[:\-]?\s*([1-8])\b|\b([1-8])(?:st|nd|rd|th)?\s+sem(?:ester)?\b", q_lower)
    if sem_match:
        analysis.semester = sem_match.group(1) or sem_match.group(2)

    # 5. Numerical CGPA conditions
    gt_match = re.search(
        r"cgpa\s*(?:above|greater\s+than|more\s+than|over|>)\s*(\d+(?:\.\d+)?)",
        q_lower,
    )
    gte_match = re.search(
        r"cgpa\s*(?:at\s+least|>=|minimum|min)\s*(\d+(?:\.\d+)?)",
        q_lower,
    )
    lt_match = re.search(
        r"cgpa\s*(?:below|less\s+than|under|<)\s*(\d+(?:\.\d+)?)",
        q_lower,
    )
    lte_match = re.search(
        r"cgpa\s*(?:at\s+most|<=|maximum|max)\s*(\d+(?:\.\d+)?)",
        q_lower,
    )

    if gte_match:
        analysis.cgpa_op = "gte"
        analysis.cgpa_threshold = float(gte_match.group(1))
        analysis.is_structured_query = True
    elif gt_match:
        analysis.cgpa_op = "gt"
        analysis.cgpa_threshold = float(gt_match.group(1))
        analysis.is_structured_query = True
    elif lte_match:
        analysis.cgpa_op = "lte"
        analysis.cgpa_threshold = float(lte_match.group(1))
        analysis.is_structured_query = True
    elif lt_match:
        analysis.cgpa_op = "lt"
        analysis.cgpa_threshold = float(lt_match.group(1))
        analysis.is_structured_query = True

    # 6. Top / Highest CGPA ranking
    if any(k in q_lower for k in ["highest cgpa", "top cgpa", "topper", "top student", "top performing", "best cgpa", "rank"]):
        analysis.sort_by_cgpa_desc = True
        analysis.is_structured_query = True

    # 7. Backlogs detection
    if any(k in q_lower for k in ["no backlog", "zero backlog", "without backlog", "0 backlog"]):
        analysis.has_backlogs = False
        analysis.is_structured_query = True
    elif any(k in q_lower for k in ["backlog", "backlogs", "arrear", "arrears"]):
        if not analysis.matched_student_ids:
            analysis.has_backlogs = True
            analysis.is_structured_query = True

    # 8. Intent flags
    if any(k in q_lower for k in ["compare", "comparison", "versus", " vs ", "difference between"]):
        analysis.is_comparison = True

    if any(k in q_lower for k in ["summarize", "summary", "complete profile", "complete academic", "full profile", "all details"]):
        analysis.is_profile_summary = True

    if any(k in q_lower for k in ["which students", "find students", "list students", "show students", "all students", "who have"]):
        analysis.is_multi_student_discovery = True

    return analysis
