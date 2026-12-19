from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

import fitz  # PyMuPDF
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.ai_service import GeminiServiceError, analyze_with_gemini
from app.resume_builder import build_pdf_bytes, build_resume_document, build_latex_source, safe_filename_part

load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)
logger = logging.getLogger("mnc_resume_studio")

app = FastAPI(title="MNC Resume Studio API", version="0.4.1")

allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_PDF_BYTES = 8 * 1024 * 1024
MAX_PDF_PAGES = 15


class StudentProfile(BaseModel):
    name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin: str = ""
    github: str = ""
    degree: str = ""
    education_details: list[str] = Field(default_factory=list)
    graduation_year: str = ""
    skills: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    experience: list[str] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    student: StudentProfile
    target_company: str
    target_role: str
    job_description: str = Field(min_length=20, max_length=20000)


class ResumeGenerateRequest(BaseModel):
    student: StudentProfile
    target_company: str = ""
    target_role: str = "Software Engineer"
    job_description: str = Field(default="", max_length=20000)
    summary_override: str = Field(default="", max_length=1200)


class SkillGroup(BaseModel):
    label: str = ""
    skills: list[str] = Field(default_factory=list)


class EducationBlock(BaseModel):
    institution: str = ""
    period: str = ""
    qualification: str = ""
    details: list[str] = Field(default_factory=list)
    raw: str = ""


class ProjectBlock(BaseModel):
    title: str = ""
    technologies: list[str] = Field(default_factory=list)
    bullets: list[str] = Field(default_factory=list)


class ExperienceBlock(BaseModel):
    title: str = ""
    organization: str = ""
    period: str = ""
    bullets: list[str] = Field(default_factory=list)


class ResumeDocument(BaseModel):
    full_name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin: str = ""
    github: str = ""
    target_company: str = ""
    target_role: str = ""
    professional_summary: str = Field(default="", max_length=1200)
    technical_skills: list[str] = Field(default_factory=list)
    skill_groups: list[SkillGroup] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)  # legacy flat field
    education_blocks: list[EducationBlock] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)  # legacy flat field
    project_blocks: list[ProjectBlock] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    experience: list[str] = Field(default_factory=list)  # legacy flat field
    experience_blocks: list[ExperienceBlock] = Field(default_factory=list)


class ResumeExportRequest(BaseModel):
    resume: ResumeDocument


# Initial MVP dictionary. Expand it with a curated skill taxonomy in a later milestone.
SKILL_ALIASES = {
    "java": ["java", "core java"],
    "python": ["python"],
    "c": [" c ", "c programming", "c language"],
    "javascript": ["javascript", "js"],
    "typescript": ["typescript"],
    "html": ["html", "html5"],
    "css": ["css", "css3"],
    "react": ["react", "react.js", "reactjs"],
    "next.js": ["next.js", "nextjs"],
    "spring boot": ["spring boot", "springboot"],
    "rest api": ["rest api", "restful api", "rest apis"],
    "sql": ["sql", "structured query language"],
    "mysql": ["mysql"],
    "mongodb": ["mongodb", "mongo db"],
    "git": ["git"],
    "github": ["github"],
    "aws": ["aws", "amazon web services"],
    "data structures": ["data structures", "data structure"],
    "algorithms": ["algorithms", "algorithm"],
    "object-oriented programming": ["object-oriented programming", "oop", "oops"],
    "problem-solving": ["problem-solving", "problem solving"],
    "computer vision": ["computer vision"],
    "machine learning": ["machine learning", " ml "],
    "docker": ["docker"],
    "linux": ["linux"],
}

SECTION_ALIASES = {
    "education": {"education", "academic details", "academic background", "educational qualifications"},
    "skills": {"skills", "technical skills", "technical expertise", "core competencies"},
    "projects": {"projects", "academic projects", "technical projects", "project experience"},
    "certifications": {"certifications", "certificates", "licenses and certifications"},
    "experience": {"experience", "work experience", "internship", "internships", "professional experience"},
}


def normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9+#.\s-]", " ", text)
    return f" {re.sub(r'\s+', ' ', text).strip()} "


def contains_alias(text: str, alias: str) -> bool:
    normalized_text = normalize(text)
    term = normalize(alias).strip()
    if not term:
        return False
    pattern = rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])"
    return re.search(pattern, normalized_text) is not None


def extract_requirements(job_description: str) -> list[str]:
    found: list[str] = []
    for skill, aliases in SKILL_ALIASES.items():
        if any(contains_alias(job_description, alias) for alias in aliases):
            found.append(skill)
    return found


def _section_name(line: str) -> str | None:
    cleaned = re.sub(r"[^a-zA-Z &]", " ", line).lower()
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    for section, aliases in SECTION_ALIASES.items():
        if cleaned in aliases:
            return section
    return None


def _section_content(lines: list[str], requested: str) -> list[str]:
    current: str | None = None
    content: list[str] = []
    for line in lines:
        section = _section_name(line)
        if section:
            current = section
            continue
        if current == requested and line.strip():
            cleaned = re.sub(r"^\s*[•●▪◦*\-–]+\s*", "", line).strip()
            if cleaned:
                content.append(cleaned)
    return content


def _guess_name(lines: list[str]) -> str:
    ignored = {"resume", "curriculum vitae", "profile", "personal details"}
    for line in lines[:10]:
        candidate = line.strip()
        if not candidate or candidate.lower() in ignored:
            continue
        if "@" in candidate or "linkedin" in candidate.lower() or "github" in candidate.lower():
            continue
        if re.search(r"\d", candidate):
            continue
        if re.fullmatch(r"[A-Za-z][A-Za-z .'-]{2,58}", candidate) and len(candidate.split()) <= 5:
            return candidate
    return ""


def extract_resume_fields(text: str) -> dict[str, Any]:
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    lines = [line for line in lines if line]
    education_lines = _section_content(lines, "education")
    project_lines = _section_content(lines, "projects")
    certification_lines = _section_content(lines, "certifications")
    experience_lines = _section_content(lines, "experience")
    all_text = "\n".join(lines)

    email_match = re.search(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", all_text, re.I)
    phone_match = re.search(r"(?<!\d)(?:\+?91[\s.-]?)?[6-9]\d{9}(?!\d)", all_text)
    linkedin_match = re.search(r"(?:https?://)?(?:www\.)?linkedin\.com/(?:in|pub)/[^\s|,]+", all_text, re.I)
    github_match = re.search(r"(?:https?://)?(?:www\.)?github\.com/[^\s|,]+", all_text, re.I)

    education_source = "\n".join(education_lines) if education_lines else all_text
    degree_patterns = re.compile(
        r"\b(B\.?\s?Tech|B\.?E\.?|Bachelor(?:'s)?|M\.?\s?Tech|M\.?E\.?|Master(?:'s)?|BCA|MCA|B\.?\s?Sc|M\.?\s?Sc|Intermediate|SSC)\b",
        re.I,
    )
    degree = ""
    for line in (education_lines or lines):
        if degree_patterns.search(line):
            degree = line[:180]
            break

    years = [int(value) for value in re.findall(r"\b20(?:2[0-9]|3[0-5])\b", education_source)]
    graduation_year = str(max(years)) if years else ""

    extracted_skills: list[str] = []
    skill_source = "\n".join(_section_content(lines, "skills")) or all_text
    skill_labels = {
        "next.js": "Next.js",
        "javascript": "JavaScript",
        "typescript": "TypeScript",
        "mysql": "MySQL",
        "mongodb": "MongoDB",
        "github": "GitHub",
        "aws": "AWS",
        "rest api": "REST API",
        "object-oriented programming": "Object-Oriented Programming",
        "problem-solving": "Problem-solving",
        "computer vision": "Computer Vision",
        "machine learning": "Machine Learning",
    }
    for skill, aliases in SKILL_ALIASES.items():
        # Avoid treating a standalone letter C as a skill unless explicitly presented as a language.
        if skill == "c":
            if any(contains_alias(skill_source, alias) for alias in ["c programming", "c language"]):
                extracted_skills.append("C")
            continue
        if any(contains_alias(skill_source, alias) for alias in aliases):
            extracted_skills.append(skill_labels.get(skill, skill.title()))

    # If a resume has no labeled project/certification section, avoid inventing entries.
    return {
        "name": _guess_name(lines),
        "email": email_match.group(0) if email_match else "",
        "phone": phone_match.group(0) if phone_match else "",
        "linkedin": linkedin_match.group(0).rstrip(".,;)") if linkedin_match else "",
        "github": github_match.group(0).rstrip(".,;)") if github_match else "",
        "degree": degree,
        "graduation_year": graduation_year,
        "skills": extracted_skills,
        "projects": project_lines,
        "certifications": certification_lines,
        "experience": experience_lines,
        "education_entries": education_lines,
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "MNC Resume Studio API"}


@app.get("/")
def root() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "MNC Resume Studio API",
        "docs": "/docs",
        "health": "/health",
    }


@app.post("/api/resume/parse")
async def parse_resume(file: UploadFile = File(...)) -> dict[str, Any]:
    """Extract reviewable profile fields from a text-based PDF, without saving the file."""
    filename = Path(file.filename or "resume.pdf").name
    if Path(filename).suffix.lower() != ".pdf":
        raise HTTPException(status_code=415, detail="Please upload a PDF file. DOCX support will be added in a later milestone.")

    content = await file.read(MAX_PDF_BYTES + 1)
    await file.close()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(content) > MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="The PDF is larger than 8 MB. Please upload a smaller file.")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="The file does not appear to be a valid PDF.")

    try:
        with fitz.open(stream=content, filetype="pdf") as document:
            if document.is_encrypted:
                raise HTTPException(status_code=400, detail="Password-protected PDFs are not supported. Upload an unlocked PDF.")
            if document.page_count > MAX_PDF_PAGES:
                raise HTTPException(status_code=413, detail=f"The PDF has {document.page_count} pages. Please upload a resume with {MAX_PDF_PAGES} pages or fewer.")
            extracted_text = "\n".join(page.get_text("text") for page in document)
            page_count = document.page_count
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Could not read this PDF. Try exporting it again as a standard PDF.") from exc

    if len(extracted_text.strip()) < 40:
        raise HTTPException(
            status_code=422,
            detail="No readable text was found. This may be a scanned/image-only PDF. OCR support is planned for a later milestone; for now, upload a text-based PDF.",
        )

    fields = extract_resume_fields(extracted_text[:200_000])
    warnings = [
        "Review every extracted field before applying it. PDF layouts can cause extraction errors.",
        "Only text-based PDFs are supported in this milestone; scanned PDFs need OCR.",
        "Projects and certifications are imported only when their section headings are recognized.",
    ]
    return {
        "filename": filename,
        "page_count": page_count,
        "characters_extracted": len(extracted_text),
        "fields": fields,
        "warnings": warnings,
        "message": "Resume text extracted. Review and edit the fields before applying them to your profile.",
        "storage": "The starter API processes the PDF in memory and does not save the uploaded file.",
    }


@app.get("/api/ai/status")
def ai_status() -> dict[str, Any]:
    """Expose configuration status only; never return a secret API key."""
    configured = bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))
    return {
        "configured": configured,
        "provider": "Google Gemini",
        "model": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        "message": (
            "Gemini AI is configured."
            if configured
            else "Gemini API key is not configured. Add GEMINI_API_KEY to backend/.env to enable AI analysis."
        ),
    }


@app.post("/api/analyze")
def analyze_resume_match(payload: AnalyzeRequest) -> dict[str, Any]:
    """Run Gemini analysis when configured; otherwise keep the local MVP working."""
    jd = payload.job_description
    requirements = extract_requirements(jd)
    profile_text = " ".join(
        [payload.student.degree, payload.student.graduation_year]
        + payload.student.education_details
        + payload.student.skills
        + payload.student.projects
        + payload.student.certifications
        + payload.student.experience
    )
    matched = [skill for skill in requirements if contains_alias(profile_text, skill) or any(
        contains_alias(profile_text, alias) for alias in SKILL_ALIASES.get(skill, [])
    )]
    missing = [skill for skill in requirements if skill not in matched]

    score = round((len(matched) / len(requirements)) * 100) if requirements else 0
    suggestions: list[str] = []
    if not requirements:
        suggestions.append("The job description did not contain skills from the current starter skill dictionary. Add specific requirements to the curated skills taxonomy or use Gemini analysis.")
    if missing:
        suggestions.append("Review the listed missing skills. Add a skill only if you genuinely have it and can explain or demonstrate it.")
    if payload.student.projects:
        suggestions.append("Describe each relevant project using your real contribution, technologies used, and a verifiable outcome.")
    else:
        suggestions.append("Add at least one relevant technical project with your actual contribution and technology stack.")
    if payload.student.graduation_year:
        suggestions.append(f"Check that your graduation year ({payload.student.graduation_year}) meets the eligibility criteria in the official recruitment notice.")
    suggestions.append("Use the employer's official job notice to verify degree, CGPA, backlog, batch and location requirements; this starter analysis does not verify eligibility.")

    fallback = {
        "match_score": score,
        "matched_skills": matched,
        "missing_skills": missing,
        "detected_requirements": requirements,
        "required_skills": requirements,
        "preferred_skills": [],
        "job_summary": "",
        "eligibility_checks": [],
        "recruiter_keywords": [],
        "resume_suggestions": [],
        "professional_summary_draft": "",
        "summary_evidence": [],
        "project_rewrites": [],
        "suggestions": suggestions,
        "analysis_engine": "keyword_fallback",
        "ai_status": "not_configured",
        "ai_message": "Gemini API key is not configured. Add GEMINI_API_KEY to backend/.env to enable AI analysis. This result uses local keyword matching.",
        "note": (
            f"Preliminary keyword coverage for {payload.target_company} – {payload.target_role}. "
            "This is not an official ATS score, does not predict shortlisting, and currently uses a simple local matching rule."
        ),
    }

    if not (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")):
        return fallback

    try:
        ai_result = analyze_with_gemini(
            student=payload.student.model_dump(),
            target_company=payload.target_company,
            target_role=payload.target_role,
            job_description=jd,
        )
        return ai_result
    except GeminiServiceError as exc:
        logger.warning("Gemini analysis unavailable: %s", str(exc))
        fallback["ai_status"] = "error"
        fallback["ai_message"] = f"{str(exc)} Showing local keyword matching instead."
        fallback["note"] += " Gemini was unavailable for this request, so the displayed score is keyword-based."
        return fallback
    except Exception:
        logger.exception("Unexpected error during Gemini analysis")
        fallback["ai_status"] = "error"
        fallback["ai_message"] = "Gemini analysis failed unexpectedly. Showing local keyword matching instead; check the backend terminal for details."
        return fallback


@app.post("/api/resume/generate")
def generate_resume(payload: ResumeGenerateRequest) -> dict[str, Any]:
    """Create an editable, company-specific resume from verified profile fields."""
    if not payload.student.name.strip():
        raise HTTPException(status_code=422, detail="Enter your full name in the student profile before generating a resume.")
    resume = build_resume_document(
        student=payload.student.model_dump(),
        target_company=payload.target_company,
        target_role=payload.target_role,
        summary_override=payload.summary_override,
        job_description=payload.job_description,
    )
    return {
        "resume": resume,
        "latex_source": build_latex_source(resume),
        "layout": "one-page A4, single-column, ATS-friendly",
        "content_policy": "Generated from supplied profile facts. Review every section before applying.",
    }


@app.post("/api/resume/export/latex")
def export_resume_latex(payload: ResumeExportRequest) -> Response:
    resume = payload.resume.model_dump()
    source = build_latex_source(resume)
    filename = (
        f"{safe_filename_part(resume.get('full_name', ''), 'Resume')}_"
        f"{safe_filename_part(resume.get('target_company', ''), 'Company')}_Resume.tex"
    )
    return Response(
        content=source,
        media_type="application/x-tex; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/resume/export/pdf")
def export_resume_pdf(payload: ResumeExportRequest) -> Response:
    resume = payload.resume.model_dump()
    try:
        pdf_bytes = build_pdf_bytes(resume)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception:
        logger.exception("Resume PDF export failed")
        raise HTTPException(status_code=500, detail="Could not generate the PDF. Check the backend terminal for details.")
    filename = (
        f"{safe_filename_part(resume.get('full_name', ''), 'Resume')}_"
        f"{safe_filename_part(resume.get('target_company', ''), 'Company')}_Resume.pdf"
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
