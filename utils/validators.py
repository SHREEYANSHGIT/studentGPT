import os
import re
from typing import Tuple, Optional

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".csv", ".xlsx"}
MAX_FILE_SIZE_MB = 25
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024

def validate_uploaded_file(uploaded_file) -> Tuple[bool, str]:
    """
    Validates uploaded file against allowed extensions and size limits.
    """
    if uploaded_file is None:
        return False, "No file uploaded."
    
    filename = uploaded_file.name
    _, ext = os.path.splitext(filename.lower())
    
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"Unsupported file format '{ext}'. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
    
    if uploaded_file.size > MAX_FILE_SIZE_BYTES:
        return False, f"File exceeds maximum allowed size of {MAX_FILE_SIZE_MB}MB."
    
    return True, "File is valid."

def validate_student_id(student_id: Optional[str]) -> Tuple[bool, str]:
    """
    Validates student enrollment/roll number format.
    Allows alphanumeric characters, dashes, and underscores (min 3 chars).
    """
    if not student_id or not str(student_id).strip():
        return False, "Student ID cannot be empty."
    
    clean_id = str(student_id).strip()
    if len(clean_id) < 3 or len(clean_id) > 50:
        return False, "Student ID must be between 3 and 50 characters."
    
    if not re.match(r"^[A-Za-z0-9_\-]+$", clean_id):
        return False, "Student ID must only contain letters, numbers, hyphens, and underscores."
        
    return True, "Student ID is valid."
