"""Local resume extraction; generated skill suggestions require confirmation."""
import argparse
import json
import re
from pathlib import Path
from profile import normalize_skill

SKILLS = ("React.js","React","JavaScript","TypeScript","Node.js","Next.js","Redux","HTML","CSS","Tailwind CSS","Bootstrap","MongoDB","SQL","Python","Git","REST API","Express.js","Docker","AWS")

def extract(path):
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        text = "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    elif path.suffix.lower() == ".docx":
        from docx import Document
        doc = Document(path)
        text = "\n".join([p.text for p in doc.paragraphs] + [cell.text for table in doc.tables for row in table.rows for cell in row.cells])
    elif path.suffix.lower() == ".txt":
        text = path.read_text(encoding="utf-8")
    else:
        raise ValueError("Supported formats: PDF, DOCX, TXT")
    if not text.strip():
        raise ValueError("No extractable text; scanned resumes require OCR")
    return text

def suggest(text):
    skills = {normalize_skill(s) for s in SKILLS if re.search(r"(?<!\w)"+re.escape(s)+r"(?!\w)",text,re.I)}
    return {"skills":sorted(skills),"experience_years":None,"review_required":True}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("resume")
    args = parser.parse_args()
    print(json.dumps(suggest(extract(args.resume)),indent=2))
