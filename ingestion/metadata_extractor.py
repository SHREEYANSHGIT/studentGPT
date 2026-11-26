import re
from typing import Any, Dict, List, Optional

# Common department aliases for normalization
_DEPARTMENT_PATTERNS = [
    (re.compile(r"(?i)\b(information\s+technology|i\.?t\.?)\b"), "IT"),
    (re.compile(r"(?i)\b(computer\s+science(?:\s*(?:&|and)\s*engineering)?|c\.?s\.?e\.?|cs)\b"), "CSE"),
    (re.compile(r"(?i)\b(electronics\s*(?:&|and)\s*communication|e\.?c\.?e\.?)\b"), "ECE"),
    (re.compile(r"(?i)\b(electrical\s*(?:&|and)?\s*electronics?|e\.?e\.?e\.?|ee)\b"), "EEE"),
    (re.compile(r"(?i)\b(mechanical(?:\s+engineering)?|m\.?e\.?)\b"), "ME"),
    (re.compile(r"(?i)\b(civil(?:\s+engineering)?|c\.?e\.?)\b"), "CE"),
    (re.compile(r"(?i)\b(artificial\s+intelligence(?:\s*(?:&|and)\s*data\s*science)?|ai\s*&?\s*ds)\b"), "AIDS"),
]

_TECH_SKILLS_VOCAB = [
    "Python", "Java", "C++", "C", "JavaScript", "TypeScript", "SQL", "NoSQL",
    "React", "Next.js", "Node.js", "Django", "Flask", "FastAPI", "Streamlit",
    "Machine Learning", "Deep Learning", "NLP", "Data Science", "TensorFlow",
    "PyTorch", "Scikit-learn", "Pandas", "NumPy", "Docker", "Kubernetes",
    "AWS", "Azure", "GCP", "Git", "Linux", "HTML", "CSS", "MongoDB", "PostgreSQL",
    "Power BI", "Tableau", "LangChain", "RAG", "Qdrant"
]


def _search_first(patterns: List[str], text: str) -> Optional[str]:
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE | re.MULTILINE)
        if m:
            val = m.group(1).strip(" :-\t\n\r.,")
            if val:
                return val
    return None


def infer_document_type(filename: str, text: str) -> str:
    """Infers document category from filename and document text."""
    combined = f"{filename} {text[:1000]}".lower()
    if any(k in combined for k in ["resume", "curriculum vitae", "cv", "biodata", "bio-data"]):
        return "Resume / Biodata"
    if any(k in combined for k in ["marksheet", "transcript", "grade card", "semester", "cgpa", "sgpa", "marks"]):
        return "Academic Record"
    if any(k in combined for k in ["certificate", "certified", "completion", "coursera", "udemy", "nptel"]):
        return "Certificate"
    if any(k in combined for k in ["internship", "intern", "offer letter", "training"]):
        return "Internship Record"
    if any(k in combined for k in ["achievement", "award", "hackathon", "winner", "competition"]):
        return "Achievement"
    if filename.lower().endswith((".csv", ".xlsx", ".xls")):
        return "Tabular Student Record"
    return "General Student Document"


def _extract_department(text: str, explicit_val: Optional[str] = None) -> str:
    if explicit_val and explicit_val.strip():
        candidate = explicit_val.strip()
        for pat, norm in _DEPARTMENT_PATTERNS:
            if pat.search(candidate):
                return norm
        return candidate.upper() if len(candidate) <= 6 else candidate

    dept_field = _search_first(
        [
            r"(?:department|dept|branch|stream)\s*[:\-]\s*([A-Za-z &.\-/]{2,50})",
        ],
        text,
    )
    if dept_field:
        for pat, norm in _DEPARTMENT_PATTERNS:
            if pat.search(dept_field):
                return norm
        return dept_field

    for pat, norm in _DEPARTMENT_PATTERNS:
        if pat.search(text[:2000]):
            return norm
    return "Unknown"


def _extract_semester(text: str, explicit_val: Optional[str] = None) -> str:
    if explicit_val and str(explicit_val).strip():
        digits = re.findall(r"\d+", str(explicit_val))
        return digits[0] if digits else str(explicit_val).strip()

    sem = _search_first(
        [
            r"(?:current\s+)?(?:semester|sem)\s*[:\-]?\s*([1-8]|I{1,3}V?|VI{0,3})",
            r"\b([1-8])(?:st|nd|rd|th)?\s+sem(?:ester)?\b",
        ],
        text,
    )
    if sem:
        roman_map = {"I": "1", "II": "2", "III": "3", "IV": "4", "V": "5", "VI": "6", "VII": "7", "VIII": "8"}
        return roman_map.get(sem.upper(), sem)
    return "Unknown"


def _extract_float(patterns: List[str], text: str, min_val: float = 0.0, max_val: float = 10.0) -> Optional[float]:
    val_str = _search_first(patterns, text)
    if val_str:
        try:
            num = float(val_str)
            if min_val <= num <= max_val:
                return round(num, 2)
        except ValueError:
            pass
    return None


def _extract_int(patterns: List[str], text: str, min_val: int = 0, max_val: int = 50) -> Optional[int]:
    val_str = _search_first(patterns, text)
    if val_str:
        if val_str.lower() in ("none", "nil", "no", "zero"):
            return 0
        try:
            num = int(float(val_str))
            if min_val <= num <= max_val:
                return num
        except ValueError:
            pass
    return None


def _extract_skills(text: str) -> List[str]:
    found = []
    for skill in _TECH_SKILLS_VOCAB:
        escaped = re.escape(skill)
        if re.search(rf"(?<!\w){escaped}(?!\w)", text, re.IGNORECASE):
            found.append(skill)
    return found


def extract_metadata_from_text(
    text: str,
    filename: str,
    override_student_id: Optional[str] = None,
    override_student_name: Optional[str] = None,
    override_department: Optional[str] = None,
    override_semester: Optional[str] = None,
    override_doc_type: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Extracts structured student metadata from cleaned document text using regex/heuristics,
    respecting explicit faculty overrides when provided.
    """
    student_id = (override_student_id or "").strip() or _search_first(
        [
            r"(?:enrollment\s*(?:no|number|id)|enrol(?:lment)?\s*#|roll\s*(?:no|number)|student\s*id|reg(?:istration)?\s*(?:no|number))\s*[:\-]\s*([A-Za-z0-9_\-/]{3,30})",
            r"\bEnrollment\s+([A-Za-z0-9_\-]{3,25})\b",
        ],
        text,
    ) or "UNKNOWN"

    student_name = (override_student_name or "").strip() or _search_first(
        [
            r"(?:student\s*name|full\s*name|candidate\s*name|name)\s*[:\-]\s*([A-Za-z][A-Za-z .]{1,50})",
        ],
        text,
    ) or "Unknown"
    # Clean trailing labels accidentally captured on the same line
    if "\n" in student_name:
        student_name = student_name.split("\n")[0].strip()

    department = _extract_department(text, override_department)
    semester = _extract_semester(text, override_semester)
    document_type = (override_doc_type or "").strip() or infer_document_type(filename, text)

    cgpa = _extract_float(
        [
            r"(?:current\s+)?(?:cgpa|c\.g\.p\.a\.?|cumulative\s+gpa)\s*[:\-]?\s*(\d{1,2}(?:\.\d{1,2})?)",
            r"(?:sgpa|gpa)\s*[:\-]?\s*(\d{1,2}(?:\.\d{1,2})?)",
        ],
        text,
        0.0,
        10.0,
    )

    backlogs = _extract_int(
        [
            r"(?:active\s+|current\s+|total\s+)?(?:backlogs?|arrears?|kt)\s*[:\-]?\s*(\d+|none|nil|no|zero)",
        ],
        text,
    )

    attendance = _extract_float(
        [
            r"(?:attendance|att\.?)\s*[:\-]?\s*(\d{1,3}(?:\.\d{1,2})?)\s*%?",
        ],
        text,
        0.0,
        100.0,
    )

    course = _search_first(
        [
            r"(?:course|program(?:me)?|degree)\s*[:\-]\s*([A-Za-z0-9 .\-/()]{2,40})",
        ],
        text,
    ) or "Unknown"

    skills = _extract_skills(text)

    return {
        "student_id": student_id,
        "student_name": student_name,
        "department": department,
        "semester": semester,
        "course": course,
        "document_type": document_type,
        "cgpa": cgpa,
        "backlogs": backlogs,
        "attendance": attendance,
        "skills": skills,
    }


def extract_metadata_from_row(
    row: Dict[str, Any],
    filename: str,
    fallback_student_id: Optional[str] = None,
    fallback_department: Optional[str] = None,
    fallback_semester: Optional[str] = None,
    fallback_doc_type: Optional[str] = None,
) -> tuple[str, Dict[str, Any]]:
    """
    Extracts structured student metadata from a single CSV/XLSX row dict
    and builds a clean text representation of that student's record.
    """
    normalized_keys = {str(k).strip().lower().replace("_", " "): str(v).strip() for k, v in row.items() if str(v).strip()}

    def find_col(candidates: List[str]) -> Optional[str]:
        for cand in candidates:
            for k, v in normalized_keys.items():
                if cand == k or cand in k:
                    return v
        return None

    student_id = find_col(["enrollment", "roll", "student id", "reg", "id"]) or fallback_student_id or "UNKNOWN"
    student_name = find_col(["student name", "full name", "name"]) or "Unknown"
    dept_raw = find_col(["department", "dept", "branch", "stream"]) or fallback_department
    sem_raw = find_col(["semester", "sem"]) or fallback_semester
    course_raw = find_col(["course", "program", "degree"]) or "Unknown"
    cgpa_raw = find_col(["current cgpa", "cgpa", "gpa", "sgpa"])
    backlogs_raw = find_col(["backlog", "arrears", "kt"])
    attendance_raw = find_col(["attendance"])

    # Convert row into readable text for semantic chunking & LLM context
    lines = [f"{k}: {v}" for k, v in row.items() if k != "_sheet_name" and str(v).strip()]
    row_text = "\n".join(lines)

    meta = extract_metadata_from_text(
        text=row_text,
        filename=filename,
        override_student_id=student_id,
        override_student_name=student_name,
        override_department=dept_raw,
        override_semester=sem_raw,
        override_doc_type=fallback_doc_type or "Tabular Student Record",
    )

    if course_raw != "Unknown":
        meta["course"] = course_raw

    if cgpa_raw is not None:
        try:
            val = float(re.findall(r"\d+(?:\.\d+)?", cgpa_raw)[0])
            if 0.0 <= val <= 10.0:
                meta["cgpa"] = round(val, 2)
        except Exception:
            pass

    if backlogs_raw is not None:
        if backlogs_raw.lower() in ("none", "nil", "no", "zero", "-"):
            meta["backlogs"] = 0
        else:
            nums = re.findall(r"\d+", backlogs_raw)
            if nums:
                meta["backlogs"] = int(nums[0])

    if attendance_raw is not None:
        nums = re.findall(r"\d+(?:\.\d+)?", attendance_raw)
        if nums:
            att = float(nums[0])
            if 0.0 <= att <= 100.0:
                meta["attendance"] = round(att, 2)

    return row_text, meta
