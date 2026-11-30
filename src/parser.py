import pdfplumber
from langsmith import traceable

@traceable(name="extract_text")
def extract_text(pdf_path: str) -> str:
    with pdfplumber.open(pdf_path) as pdf:
        return "\n\n".join(page.extract_text() or "" for page in pdf.pages)