"""Truth-preserving, structured one-page resume preview, LaTeX and PDF generation."""
from __future__ import annotations

from html import escape as html_escape
from io import BytesIO
import re
from typing import Any
from urllib.parse import quote, urlsplit

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer


ACTION_VERBS = {
    "built", "created", "developed", "designed", "implemented", "integrated", "maintained",
    "worked", "used", "added", "applied", "completed", "gained", "contributed", "engineered",
    "configured", "tested", "deployed", "managed", "enabled", "performed", "analyzed", "analysed",
    "combined", "connected", "wrote", "led", "researched", "improved", "automated", "trained",
    "conducted", "delivered", "prepared", "supported", "collaborated", "evaluated", "utilized",
}
TECH_TOKENS = {
    "python", "java", "javascript", "typescript", "react", "next.js", "vite", "spring boot",
    "mysql", "mongodb", "sql", "html", "css", "rest api", "electron", "gemini ai", "aws",
    "docker", "git", "github", "yolo", "yolov8", "mediapipe", "flask", "sqlite", "opencv",
    "vitest", "playwright", "machine learning", "computer vision", "fastapi", "node.js",
}
DEGREE_PATTERN = re.compile(
    r"\b(B\.?\s?Tech|B\.?E\.?|Bachelor(?:'s)?|M\.?\s?Tech|M\.?E\.?|Master(?:'s)?|BCA|MCA|B\.?\s?Sc|M\.?\s?Sc)\b",
    re.I,
)
PERIOD_PATTERN = re.compile(
    r"\b(?:20\d{2}\s*(?:-|–|—|to)\s*(?:20\d{2}|present|current)|"
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(?:20\d{2})?\s*(?:-|–|—|to)\s*"
    r"(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+)?(?:20\d{2}|present|current))\b",
    re.I,
)


def _clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _flatten_lines(values: Any) -> list[str]:
    """Preserve meaningful line breaks from textarea and PDF extraction content."""
    if not isinstance(values, (list, tuple)):
        return []
    result: list[str] = []
    for item in values:
        for raw_line in str(item or "").replace("\r", "").split("\n"):
            line = re.sub(r"\s+", " ", raw_line).strip()
            line = re.sub(r"^[•●▪◦*\-–]+\s*", "", line)
            if line:
                result.append(line)
    return result


def _clean_list(values: Any) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in _flatten_lines(values):
        key = re.sub(r"[^a-z0-9]", "", value.casefold())
        if key and key not in seen:
            result.append(value)
            seen.add(key)
    return result


def _safe_http_url(value: str) -> str:
    value = _clean(value)
    try:
        parts = urlsplit(value)
        if parts.scheme not in {"https", "http"} or not parts.hostname or any(char.isspace() for char in value):
            return ""
        return quote(value, safe=":/?#[]@!$'()*+,;=-._~")
    except ValueError:
        return ""


def _is_action_line(value: str) -> bool:
    first_word = re.match(r"[A-Za-z]+", value)
    return bool(first_word and first_word.group(0).casefold() in ACTION_VERBS)


def _looks_like_technology_stack(value: str) -> bool:
    line = value.strip()
    lowered = line.casefold()
    if lowered.startswith(("technologies:", "technology stack:", "tech stack:", "built with:")):
        return True
    parts = [part.strip() for part in re.split(r"[,|·]", line) if part.strip()]
    if len(line) > 180 or line.endswith((".", "!", "?")):
        return False
    if len(parts) == 1 and line.casefold() in TECH_TOKENS:
        return True
    if len(parts) < 2:
        return False
    matches = sum(1 for token in TECH_TOKENS if re.search(rf"(?<![a-z0-9]){re.escape(token)}(?![a-z0-9])", lowered))
    return matches >= 2 and not _is_action_line(line)


def _looks_like_title(value: str) -> bool:
    line = value.strip()
    if not line or _is_action_line(line) or _looks_like_technology_stack(line):
        return False
    if len(line) > 100 or len(line.split()) > 13 or line.endswith((".", "!", "?", ";")):
        return False
    if line.count(",") >= 1 or line.lower().startswith(("note:", "responsibilities:", "description:")):
        return False
    # Project headings commonly use a title/tagline separator.
    if re.search(r"\s[–—-]\s", line):
        return True
    words = re.findall(r"[A-Za-z][A-Za-z0-9+#.]*", line)
    if not words:
        return False
    title_case_words = sum(1 for word in words if word[0].isupper() or word.isupper())
    has_project_noun = bool(re.search(r"\b(project|system|platform|application|app|browser|tool|dashboard|assistant)\b", line, re.I))
    return title_case_words / len(words) >= 0.55 or has_project_noun


def _split_title_stack(value: str) -> tuple[str, list[str]]:
    for separator in (" — ", " – ", " | ", " - "):
        if separator in value:
            left, right = value.split(separator, 1)
            if _looks_like_technology_stack(right):
                return left.strip(), [x.strip() for x in re.split(r"[,|·]", right) if x.strip()]
    return value.strip(), []


def _append_wrapped_text(items: list[str], line: str) -> None:
    if items and not items[-1].endswith((".", "!", "?", ":")) and line[:1].islower():
        items[-1] = f"{items[-1].rstrip()} {line}"
    else:
        items.append(line)


def _build_project_blocks(values: Any) -> list[dict[str, Any]]:
    lines = _flatten_lines(values)
    blocks: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    def start_block(title_line: str) -> dict[str, Any]:
        title, embedded_stack = _split_title_stack(title_line)
        return {"title": title, "technologies": embedded_stack, "bullets": []}

    for line in lines:
        if current is None:
            current = start_block(line)
            continue

        is_new_title = _looks_like_title(line)
        # A new heading after any project content begins another project record.
        if is_new_title and (current["technologies"] or current["bullets"]):
            blocks.append(current)
            current = start_block(line)
            continue

        if _looks_like_technology_stack(line) and not current["technologies"] and not current["bullets"]:
            stack_text = re.sub(r"^(?:technologies|technology stack|tech stack|built with):\s*", "", line, flags=re.I)
            current["technologies"] = [part.strip() for part in re.split(r"[,|·]", stack_text) if part.strip()]
            continue

        if _is_action_line(line):
            current["bullets"].append(line)
        elif current["bullets"]:
            _append_wrapped_text(current["bullets"], line)
        elif is_new_title and not current["bullets"] and not current["technologies"]:
            # A sequence of title-only project entries.
            blocks.append(current)
            current = start_block(line)
        else:
            # Keep otherwise ambiguous content as a factual description rather than dropping it.
            current["bullets"].append(line)

    if current:
        blocks.append(current)

    cleaned: list[dict[str, Any]] = []
    seen: set[str] = set()
    for block in blocks:
        title = _clean(block.get("title"))
        if not title:
            continue
        key = re.sub(r"[^a-z0-9]", "", title.casefold())
        if key in seen:
            continue
        seen.add(key)
        cleaned.append({
            "title": title,
            "technologies": _clean_list(block.get("technologies", [])),
            "bullets": _clean_list(block.get("bullets", [])),
        })
    return cleaned


def _is_institution_line(value: str) -> bool:
    return bool(re.search(r"\b(university|college|institute|school)\b", value, re.I))


def _build_education_blocks(student: dict[str, Any]) -> tuple[list[str], list[dict[str, Any]]]:
    lines = _flatten_lines(student.get("education_details"))
    degree = _clean(student.get("degree"))
    graduation_year = _clean(student.get("graduation_year"))

    # Deduplicate exact entries first, preserving their original spelling.
    unique: list[str] = []
    seen: set[str] = set()
    for line in lines:
        key = re.sub(r"[^a-z0-9]", "", line.casefold())
        if key and key not in seen:
            unique.append(line)
            seen.add(key)

    # Keep the more informative institution spelling, e.g. "KL University, Guntur".
    filtered: list[str] = []
    for line in unique:
        if _is_institution_line(line) and any(
            line.casefold() in other.casefold() and len(other) > len(line)
            for other in unique if other != line and _is_institution_line(other)
        ):
            continue
        filtered.append(line)

    year_line = ""
    institution = ""
    for line in filtered:
        if re.search(r"20\d{2}\s*(?:-|–|—|to)\s*20\d{2}", line, re.I):
            year_line = line
        elif not institution and _is_institution_line(line):
            institution = line

    # If an expected period was entered as a separate row, attach it to the institution.
    period = ""
    if year_line:
        period_match = re.search(r"20\d{2}\s*(?:-|–|—|to)\s*20\d{2}(?:\s*\([^)]*\))?", year_line, re.I)
        period = _clean(period_match.group(0)) if period_match else year_line
        if graduation_year and re.search(rf"[-–—]\s*{re.escape(graduation_year)}\b", period) and "expected" not in period.casefold():
            period += " (Expected)"
        if institution:
            institution = re.sub(r"20\d{2}\s*(?:-|–|—|to)\s*20\d{2}(?:\s*\([^)]*\))?", "", institution, flags=re.I).strip(" |,;–—-")
    elif graduation_year:
        period = f"Expected graduation: {graduation_year}"

    degree_line = degree
    if not degree_line:
        degree_line = next((line for line in filtered if DEGREE_PATTERN.search(line)), "")
    elif not any(degree_line.casefold() in line.casefold() or line.casefold() in degree_line.casefold() for line in filtered):
        pass
    else:
        matched = next((line for line in filtered if DEGREE_PATTERN.search(line) and (degree_line.casefold() in line.casefold() or line.casefold() in degree_line.casefold())), "")
        if matched:
            degree_line = matched

    metrics: list[str] = []
    other: list[str] = []
    for line in filtered:
        if line == institution or line == year_line or line == degree_line:
            continue
        if degree_line and (line.casefold() in degree_line.casefold() or degree_line.casefold() in line.casefold()) and DEGREE_PATTERN.search(line):
            continue
        if re.search(r"\b(CGPA|GPA|percentage|backlogs?|coursework|marks)\b", line, re.I):
            if line.casefold() not in {item.casefold() for item in metrics}:
                metrics.append(line)
        else:
            other.append(line)

    if degree_line and degree_line not in [*filtered, degree]:
        degree_line = degree

    education_blocks: list[dict[str, Any]] = []
    if institution or degree_line or period or metrics:
        education_blocks.append({
            "institution": institution,
            "period": period,
            "qualification": degree_line,
            "details": metrics,
            "raw": "",
        })
    education_blocks.extend({"institution": "", "period": "", "qualification": "", "details": [], "raw": line} for line in other)

    flat: list[str] = []
    if institution:
        flat.append(f"{institution} | {period}" if period else institution)
    elif period:
        flat.append(period)
    if degree_line:
        flat.append(" | ".join([degree_line, *metrics]) if metrics else degree_line)
        metrics = []
    flat.extend(metrics)
    flat.extend(other)
    # Collapse any duplicate school/qualification lines while retaining distinct score lines.
    normalized_flat: list[str] = []
    seen_flat: set[str] = set()
    for entry in flat:
        key = re.sub(r"[^a-z0-9]", "", entry.casefold())
        if key and key not in seen_flat:
            normalized_flat.append(entry)
            seen_flat.add(key)
    return normalized_flat, education_blocks


def _build_experience_blocks(values: Any) -> list[dict[str, Any]]:
    lines = _flatten_lines(values)
    if not lines:
        return []
    blocks: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    def new_block(title: str) -> dict[str, Any]:
        return {"title": title, "organization": "", "period": "", "bullets": []}

    for line in lines:
        period_match = PERIOD_PATTERN.search(line)
        is_title = bool(re.search(r"\b(internship|intern|trainee|engineer|developer|analyst|associate|experience)\b", line, re.I)) and not _is_action_line(line)
        if current is None:
            current = new_block(line)
            continue
        if is_title and (current["period"] or current["organization"] or current["bullets"]):
            blocks.append(current)
            current = new_block(line)
            continue
        if period_match and not current["period"]:
            current["period"] = _clean(period_match.group(0))
            # Preserve any contextual prefix/suffix outside the captured date as organization text.
            remainder = _clean((line[:period_match.start()] + " " + line[period_match.end():]).strip(" |–—-"))
            if remainder:
                current["organization"] = remainder
            continue
        if _is_action_line(line):
            current["bullets"].append(line)
        elif not current["organization"] and not current["bullets"]:
            current["organization"] = line
        elif current["bullets"]:
            _append_wrapped_text(current["bullets"], line)
        else:
            current["bullets"].append(line)
    if current:
        blocks.append(current)

    cleaned: list[dict[str, Any]] = []
    for block in blocks:
        title = _clean(block.get("title"))
        if title:
            cleaned.append({
                "title": title,
                "organization": _clean(block.get("organization")),
                "period": _clean(block.get("period")),
                "bullets": _clean_list(block.get("bullets", [])),
            })
    return cleaned


def _skill_groups(skills: list[str]) -> list[dict[str, Any]]:
    categories = [
        ("Programming", {"java", "python", "c", "javascript", "typescript"}),
        ("Web Development", {"react", "next.js", "html", "css", "spring boot", "rest api"}),
        ("Databases", {"sql", "mysql", "mongodb", "sqlite"}),
        ("Core Concepts", {"data structures", "algorithms", "object-oriented programming", "problem-solving"}),
        ("Tools and Platforms", {"git", "github", "aws", "docker", "flask", "fastapi", "electron", "vitest", "playwright"}),
        ("AI and Computer Vision", {"yolo", "yolov8", "mediapipe", "computer vision", "machine learning", "gemini ai", "opencv"}),
    ]
    grouped: list[dict[str, Any]] = []
    used: set[str] = set()
    for label, members in categories:
        matches = [skill for skill in skills if skill.casefold() in members]
        if matches:
            grouped.append({"label": label, "skills": matches})
            used.update(skill.casefold() for skill in matches)
    remaining = [skill for skill in skills if skill.casefold() not in used]
    if remaining:
        grouped.append({"label": "Additional Skills", "skills": remaining})
    return grouped


def _default_summary(student: dict[str, Any], project_blocks: list[dict[str, Any]], skills: list[str]) -> str:
    raw_degree = _clean(student.get("degree"))
    degree_lower = raw_degree.casefold()
    if "computer science" in degree_lower and "engineering" in degree_lower or re.search(r"\bCSE\b", raw_degree, re.I):
        degree_label = "Computer Science and Engineering undergraduate"
    elif "computer science" in degree_lower:
        degree_label = "Computer Science undergraduate"
    elif "b.tech" in degree_lower or "btech" in degree_lower:
        degree_label = "B.Tech undergraduate"
    elif raw_degree:
        degree_label = f"{raw_degree} student"
    else:
        degree_label = "Undergraduate"

    year = _clean(student.get("graduation_year"))
    opening = f"{degree_label} graduating in {year}" if year else degree_label
    titles = [block["title"] for block in project_blocks[:2]]
    if titles:
        opening += ", with academic project experience in " + " and ".join(titles)
    summary = opening + "."
    if skills:
        selected = skills[:6]
        if len(selected) == 1:
            skill_text = selected[0]
        elif len(selected) == 2:
            skill_text = " and ".join(selected)
        else:
            skill_text = ", ".join(selected[:-1]) + ", and " + selected[-1]
        summary += f" Technical skills include {skill_text}."
    return summary


def build_resume_document(
    student: dict[str, Any],
    target_company: str,
    target_role: str,
    summary_override: str = "",
    job_description: str = "",
) -> dict[str, Any]:
    """Create structured, ATS-friendly resume content using only user-provided facts."""
    skills = _clean_list(student.get("skills"))
    jd = _clean(job_description).casefold()
    if jd:
        def mentioned(skill: str) -> bool:
            pattern = rf"(?<![a-z0-9]){re.escape(skill.casefold())}(?![a-z0-9])"
            return re.search(pattern, jd) is not None
        skills = [value for _, value in sorted(enumerate(skills), key=lambda pair: (0 if mentioned(pair[1]) else 1, pair[0]))]

    education, education_blocks = _build_education_blocks(student)
    project_blocks = _build_project_blocks(student.get("projects"))
    experience_blocks = _build_experience_blocks(student.get("experience"))
    certifications = _clean_list(student.get("certifications"))
    summary = _clean(summary_override) or _default_summary(student, project_blocks, skills)

    # Keep legacy flat fields for existing clients while new preview/export code uses blocks.
    return {
        "full_name": _clean(student.get("name")),
        "email": _clean(student.get("email")),
        "phone": _clean(student.get("phone")),
        "location": _clean(student.get("location")),
        "linkedin": _safe_http_url(_clean(student.get("linkedin"))),
        "github": _safe_http_url(_clean(student.get("github"))),
        "target_company": _clean(target_company),
        "target_role": _clean(target_role),
        "professional_summary": summary,
        "technical_skills": skills,
        "skill_groups": _skill_groups(skills),
        "education": education,
        "education_blocks": education_blocks,
        "projects": _flatten_lines(student.get("projects")),
        "project_blocks": project_blocks,
        "certifications": certifications,
        "experience": _flatten_lines(student.get("experience")),
        "experience_blocks": experience_blocks,
    }


def _latex_escape(value: Any) -> str:
    text = str(value or "")
    replacements = {
        "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
        "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
        "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(char, char) for char in text)


def _resume_blocks(resume: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    education_blocks = resume.get("education_blocks") or []
    project_blocks = resume.get("project_blocks") or []
    experience_blocks = resume.get("experience_blocks") or []
    if not education_blocks and resume.get("education"):
        education_blocks = [{"raw": item, "institution": "", "period": "", "qualification": "", "details": []} for item in _clean_list(resume.get("education"))]
    if not project_blocks and resume.get("projects"):
        project_blocks = _build_project_blocks(resume.get("projects"))
    if not experience_blocks and resume.get("experience"):
        experience_blocks = _build_experience_blocks(resume.get("experience"))
    return education_blocks, project_blocks, experience_blocks


def build_latex_source(resume: dict[str, Any]) -> str:
    name = _latex_escape(resume.get("full_name")) or "Your Name"
    contact_parts: list[str] = []
    for key in ("location", "phone"):
        value = _clean(resume.get(key))
        if value:
            contact_parts.append(_latex_escape(value))
    email = _clean(resume.get("email"))
    if email:
        contact_parts.append(r"\href{mailto:" + quote(email, safe="@._+-") + "}{" + _latex_escape(email) + "}")
    for key, label in (("linkedin", "LinkedIn"), ("github", "GitHub")):
        url = _safe_http_url(_clean(resume.get(key)))
        if url:
            contact_parts.append(r"\href{" + url + "}{" + label + "}")
    contact = r"\; $|$ \; ".join(contact_parts)

    education_blocks, project_blocks, experience_blocks = _resume_blocks(resume)
    skill_groups = resume.get("skill_groups") or _skill_groups(_clean_list(resume.get("technical_skills")))
    certifications = _clean_list(resume.get("certifications"))

    lines = [
        r"\documentclass[10pt,a4paper]{article}",
        r"\usepackage[margin=0.56in]{geometry}",
        r"\usepackage[T1]{fontenc}",
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage{lmodern}",
        r"\usepackage{microtype}",
        r"\usepackage[hidelinks]{hyperref}",
        r"\usepackage{enumitem}",
        r"\usepackage{titlesec}",
        r"\pagestyle{empty}",
        r"\setlength{\parindent}{0pt}",
        r"\setlength{\parskip}{1pt}",
        r"\urlstyle{same}",
        r"\titleformat{\section}{\normalsize\bfseries}{}{0pt}{}[\titlerule]",
        r"\titlespacing*{\section}{0pt}{6pt}{3pt}",
        r"\setlist[itemize]{leftmargin=14pt,topsep=1pt,itemsep=1pt,parsep=0pt,partopsep=0pt}",
        r"\begin{document}",
        r"\small",
        r"\begin{center}",
        r"{\LARGE\textbf{" + name + r"}}\\[2pt]",
        contact + r"\\" if contact else "",
        r"\end{center}",
        r"\vspace{-7pt}",
    ]

    summary = _clean(resume.get("professional_summary"))
    if summary:
        lines += [r"\section*{Professional Summary}", _latex_escape(summary)]

    if skill_groups:
        lines.append(r"\section*{Technical Skills}")
        for group in skill_groups:
            label = _latex_escape(group.get("label", "Skills"))
            skills = _clean_list(group.get("skills", []))
            if skills:
                lines.append(r"\textbf{" + label + r":} " + _latex_escape(", ".join(skills)) + r"\\")

    if education_blocks:
        lines.append(r"\section*{Education}")
        for entry in education_blocks:
            raw = _clean(entry.get("raw"))
            institution = _clean(entry.get("institution"))
            period = _clean(entry.get("period"))
            qualification = _clean(entry.get("qualification"))
            details = _clean_list(entry.get("details", []))
            if raw:
                lines.append(_latex_escape(raw) + r"\\")
                continue
            if institution:
                lines.append(r"\textbf{" + _latex_escape(institution) + r"}" + (r"\hfill " + _latex_escape(period) if period else "") + r"\\")
            elif period:
                lines.append(_latex_escape(period) + r"\\")
            if qualification:
                lines.append(_latex_escape(qualification) + (r" \;|\; " + _latex_escape("; ".join(details)) if details else "") + r"\\")
            elif details:
                lines.append(_latex_escape("; ".join(details)) + r"\\")

    if project_blocks:
        lines.append(r"\section*{Projects}")
        for project in project_blocks:
            title = _latex_escape(project.get("title"))
            technologies = _clean_list(project.get("technologies", []))
            bullets = _clean_list(project.get("bullets", []))
            if title:
                lines.append(r"\textbf{" + title + r"}\\[-2pt]")
            if technologies:
                lines.append(r"\textit{" + _latex_escape(", ".join(technologies)) + r"}\\[-3pt]")
            if bullets:
                lines.append(r"\begin{itemize}")
                lines.extend(r"\item " + _latex_escape(bullet) for bullet in bullets)
                lines.append(r"\end{itemize}")
            else:
                lines.append(r"\vspace{1pt}")

    if experience_blocks:
        lines.append(r"\section*{Internship and Experience}")
        for entry in experience_blocks:
            title = _latex_escape(entry.get("title"))
            organization = _latex_escape(entry.get("organization"))
            period = _latex_escape(entry.get("period"))
            bullets = _clean_list(entry.get("bullets", []))
            if title:
                lines.append(r"\textbf{" + title + r"}" + (r"\hfill " + period if period else "") + r"\\")
            if organization:
                lines.append(r"\textit{" + organization + r"}\\[-2pt]")
            if bullets:
                lines.append(r"\begin{itemize}")
                lines.extend(r"\item " + _latex_escape(bullet) for bullet in bullets)
                lines.append(r"\end{itemize}")

    if certifications:
        lines.append(r"\section*{Certifications}")
        lines.append(r"\; $|$ \; ".join(_latex_escape(item) for item in certifications))

    lines.append(r"\end{document}")
    return "\n".join(line for line in lines if line is not None) + "\n"


def _p(text: str, style: ParagraphStyle, markup: bool = False) -> Paragraph:
    content = str(text or "") if markup else html_escape(str(text or ""), quote=False)
    content = content.replace("\n", "<br/>")
    return Paragraph(content, style)


def _build_pdf_story(resume: dict[str, Any], body_size: float) -> list[Any]:
    styles = getSampleStyleSheet()
    name_style = ParagraphStyle(
        "ResumeName", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=16.5,
        leading=18, alignment=TA_CENTER, textColor=colors.HexColor("#172033"), spaceAfter=2,
    )
    contact_style = ParagraphStyle(
        "ResumeContact", parent=styles["Normal"], fontName="Helvetica", fontSize=7.4,
        leading=9, alignment=TA_CENTER, textColor=colors.HexColor("#414b5e"), spaceAfter=3,
    )
    section_style = ParagraphStyle(
        "ResumeSection", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=body_size + 0.4,
        leading=body_size + 1.4, textColor=colors.HexColor("#172033"), spaceBefore=4.2, spaceAfter=1.8,
        keepWithNext=True,
    )
    body_style = ParagraphStyle(
        "ResumeBody", parent=styles["Normal"], fontName="Helvetica", fontSize=body_size,
        leading=body_size + 1.45, alignment=TA_LEFT, textColor=colors.HexColor("#202938"), spaceAfter=1.2,
    )
    small_style = ParagraphStyle(
        "ResumeSmall", parent=body_style, fontSize=max(7.0, body_size - 0.4),
        leading=max(8.2, body_size + 0.8), textColor=colors.HexColor("#4b5565"),
    )
    project_title_style = ParagraphStyle(
        "ResumeProjectTitle", parent=body_style, fontName="Helvetica-Bold", spaceBefore=2.1,
        spaceAfter=0.2, keepWithNext=True,
    )
    tech_style = ParagraphStyle(
        "ResumeTech", parent=small_style, fontName="Helvetica-Oblique", textColor=colors.HexColor("#596579"),
        spaceAfter=0.3, keepWithNext=True,
    )
    bullet_style = ParagraphStyle(
        "ResumeBullet", parent=body_style, leftIndent=10, firstLineIndent=-7,
        bulletIndent=0, spaceAfter=0.4,
    )
    entry_style = ParagraphStyle(
        "ResumeEntry", parent=body_style, spaceAfter=0.8,
    )

    story: list[Any] = [_p(_clean(resume.get("full_name")) or "Your Name", name_style)]
    contact_parts: list[str] = []
    for key in ("location", "phone"):
        value = _clean(resume.get(key))
        if value:
            contact_parts.append(html_escape(value))
    email = _clean(resume.get("email"))
    if email:
        contact_parts.append(f'<link href="mailto:{html_escape(email, quote=True)}" color="#344fc4">{html_escape(email)}</link>')
    for key, label in (("linkedin", "LinkedIn"), ("github", "GitHub")):
        url = _safe_http_url(_clean(resume.get(key)))
        if url:
            contact_parts.append(f'<link href="{html_escape(url, quote=True)}" color="#344fc4">{label}</link>')
    if contact_parts:
        story.append(Paragraph(" &nbsp; | &nbsp; ".join(contact_parts), contact_style))
    story.append(HRFlowable(width="100%", thickness=0.65, color=colors.HexColor("#566176"), spaceBefore=1, spaceAfter=2))

    def section(title: str) -> None:
        story.append(Paragraph(html_escape(title.upper()), section_style))
        story.append(HRFlowable(width="100%", thickness=0.45, color=colors.HexColor("#9aa4b4"), spaceBefore=0, spaceAfter=1.7))

    summary = _clean(resume.get("professional_summary"))
    if summary:
        section("Professional Summary")
        story.append(_p(summary, body_style))

    skill_groups = resume.get("skill_groups") or _skill_groups(_clean_list(resume.get("technical_skills")))
    if skill_groups:
        section("Technical Skills")
        for group in skill_groups:
            skills = _clean_list(group.get("skills", []))
            if skills:
                label = html_escape(_clean(group.get("label")) or "Skills")
                story.append(Paragraph(f"<b>{label}:</b> {html_escape(', '.join(skills))}", entry_style))

    education_blocks, project_blocks, experience_blocks = _resume_blocks(resume)
    if education_blocks:
        section("Education")
        for entry in education_blocks:
            raw = _clean(entry.get("raw"))
            if raw:
                story.append(_p(raw, entry_style))
                continue
            institution = _clean(entry.get("institution"))
            period = _clean(entry.get("period"))
            qualification = _clean(entry.get("qualification"))
            details = _clean_list(entry.get("details", []))
            if institution:
                right = f" &nbsp; | &nbsp; {html_escape(period)}" if period else ""
                story.append(Paragraph(f"<b>{html_escape(institution)}</b>{right}", entry_style))
            elif period:
                story.append(_p(period, entry_style))
            if qualification:
                trailing = f" &nbsp; | &nbsp; {html_escape('; '.join(details))}" if details else ""
                story.append(Paragraph(f"{html_escape(qualification)}{trailing}", entry_style))
            elif details:
                story.append(_p("; ".join(details), entry_style))

    if project_blocks:
        section("Projects")
        for project in project_blocks:
            title = _clean(project.get("title"))
            technologies = _clean_list(project.get("technologies", []))
            bullets = _clean_list(project.get("bullets", []))
            if title:
                story.append(Paragraph(html_escape(title), project_title_style))
            if technologies:
                story.append(Paragraph(f"<i>{html_escape(', '.join(technologies))}</i>", tech_style))
            for bullet in bullets:
                story.append(Paragraph(html_escape(bullet), bullet_style, bulletText="•"))
            if not bullets and not technologies:
                story.append(Spacer(1, 1))

    if experience_blocks:
        section("Internships and Experience")
        for entry in experience_blocks:
            title = _clean(entry.get("title"))
            organization = _clean(entry.get("organization"))
            period = _clean(entry.get("period"))
            bullets = _clean_list(entry.get("bullets", []))
            if title:
                right = f" &nbsp; | &nbsp; {html_escape(period)}" if period else ""
                story.append(Paragraph(f"<b>{html_escape(title)}</b>{right}", entry_style))
            if organization:
                story.append(Paragraph(f"<i>{html_escape(organization)}</i>", small_style))
            for bullet in bullets:
                story.append(Paragraph(html_escape(bullet), bullet_style, bulletText="•"))

    certifications = _clean_list(resume.get("certifications"))
    if certifications:
        section("Certifications")
        story.append(_p("  |  ".join(certifications), body_style))

    return story


def build_pdf_bytes(resume: dict[str, Any]) -> bytes:
    """Render a one-page A4 PDF using the same structured hierarchy as the LaTeX export."""
    for body_size in (9.0, 8.7, 8.4, 8.1, 7.8):
        buffer = BytesIO()
        page_numbers: list[int] = []
        doc = SimpleDocTemplate(
            buffer, pagesize=A4,
            rightMargin=0.57 * inch, leftMargin=0.57 * inch,
            topMargin=0.43 * inch, bottomMargin=0.43 * inch,
            title=f"{_clean(resume.get('full_name')) or 'Resume'} Resume",
            author=_clean(resume.get("full_name")),
        )
        def on_page(canvas: Any, document: Any) -> None:
            page_numbers.append(document.page)
        doc.build(_build_pdf_story(resume, body_size), onFirstPage=on_page, onLaterPages=on_page)
        if len(set(page_numbers)) == 1:
            return buffer.getvalue()
    raise ValueError("This content is too long for one page. Shorten project or experience descriptions, then export again.")


def safe_filename_part(value: str, fallback: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", _clean(value)).strip("_")
    return cleaned[:48] or fallback
