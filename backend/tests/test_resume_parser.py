import fitz
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def make_pdf(text: str) -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_textbox(fitz.Rect(45, 45, 550, 780), text, fontsize=10)
    data = document.tobytes()
    document.close()
    return data


def test_extracts_common_resume_fields():
    resume_text = """JAMANA RAKESH
jamanarakesh2004@gmail.com | +91 9502553704
https://linkedin.com/in/jamana-rakesh-a376852b0
https://github.com/jamana-rakesh2005

EDUCATION
B.Tech Computer Science and Engineering, KL University, 2023 - 2027

TECHNICAL SKILLS
Java, Python, React, MySQL, Spring Boot, Git

PROJECTS
StudyNest - Electron, React, TypeScript
E-Commerce Platform - React, Spring Boot, MySQL

CERTIFICATIONS
AWS Certified Cloud Practitioner
Salesforce AI Associate

INTERNSHIPS
AI-ML Virtual Internship, Apr-Jun 2025
"""
    response = client.post(
        "/api/resume/parse",
        files={"file": ("resume.pdf", make_pdf(resume_text), "application/pdf")},
    )
    assert response.status_code == 200
    fields = response.json()["fields"]
    assert fields["name"] == "JAMANA RAKESH"
    assert fields["email"] == "jamanarakesh2004@gmail.com"
    assert fields["graduation_year"] == "2027"
    assert fields["linkedin"].startswith("https://linkedin.com/")
    assert fields["github"].startswith("https://github.com/")
    assert "Java" in fields["skills"]
    assert "TypeScript" not in fields["skills"]  # Appears only under Projects, not Technical Skills.
    assert len(fields["projects"]) == 2
    assert len(fields["certifications"]) == 2
    assert len(fields["experience"]) == 1


def test_rejects_non_pdf_upload():
    response = client.post(
        "/api/resume/parse",
        files={"file": ("resume.txt", b"plain text", "text/plain")},
    )
    assert response.status_code == 415


def test_explains_scanned_or_image_only_pdf():
    document = fitz.open()
    document.new_page()
    pdf_bytes = document.tobytes()
    document.close()
    response = client.post(
        "/api/resume/parse",
        files={"file": ("scan.pdf", pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 422
    assert "scanned/image-only" in response.json()["detail"]
