from app.resume_builder import build_pdf_bytes, build_resume_document, build_latex_source
import fitz


def sample_student():
    return {
        "name": "Jamana Rakesh",
        "email": "jamanarakesh2004@gmail.com",
        "phone": "+91-9502553704",
        "location": "Srikakulam, Andhra Pradesh",
        "linkedin": "https://linkedin.com/in/jamana-rakesh-a376852b0",
        "github": "https://github.com/jamanarakesh2005",
        "degree": "B.Tech – Computer Science and Engineering",
        "education_details": [
            "KL University",
            "KL University, Guntur",
            "2023 – 2027 (Expected)",
            "B.Tech – Computer Science and Engineering",
            "CGPA: 8.71/10",
            "Intermediate: 864/1000",
            "Class X: 570/600",
            "Academic Backlogs: No active backlogs",
        ],
        "graduation_year": "2027",
        "skills": ["Java", "Python", "React", "MySQL", "JavaScript", "Spring Boot", "Git", "Data Structures", "AWS", "YOLO"],
        "projects": [
            "StudyNest – AI-Powered Distraction-Free Desktop Browser",
            "Electron, React, TypeScript, Gemini AI, Vitest, Playwright",
            "Developed a desktop browser application for students with an AI-assisted Study Mode to evaluate webpages and",
            "restrict distracting content while preserving study material.",
            "Integrated Gemini AI through an application gateway and implemented browsing analytics to support focused study sessions.",
            "E-Commerce Platform",
            "React, Vite, Spring Boot, MySQL",
            "Developed a full-stack e-commerce application with product listings, shopping cart, checkout, order tracking, and",
            "merchant inventory management.",
            "Built backend REST APIs using Spring Boot and integrated MySQL for application data management.",
            "Human Fall Detection System",
            "Python, YOLOv8, MediaPipe, Flask, SQLite",
            "Developed a computer-vision prototype using YOLOv8 and MediaPipe to identify potential fall-related movements.",
        ],
        "certifications": ["AWS Certified Cloud Practitioner", "Salesforce AI Associate"],
        "experience": [
            "AI-ML Virtual Internship",
            "April – June 2025",
            "AICTE – EduSkills – Google for Developers",
            "Completed a 10-week practical internship focused on Artificial Intelligence and Machine Learning concepts.",
            "Practiced machine learning model development approaches through practical tasks.",
        ],
    }


def test_resume_document_groups_content_and_removes_duplicate_education():
    resume = build_resume_document(
        sample_student(), "TCS", "Ninja", job_description="Must know MySQL and Java, plus Kubernetes."
    )
    assert resume["technical_skills"][:2] == ["Java", "MySQL"]
    assert "Kubernetes" not in resume["technical_skills"]
    assert len(resume["project_blocks"]) == 3
    assert resume["project_blocks"][0]["title"].startswith("StudyNest")
    assert resume["project_blocks"][0]["technologies"][:2] == ["Electron", "React"]
    assert len(resume["project_blocks"][0]["bullets"]) == 2
    assert resume["education"][0].count("KL University") == 1
    assert "2023 – 2027 (Expected)" in resume["education"][0]
    assert "CGPA: 8.71/10" in resume["education"][1]
    assert resume["experience_blocks"][0]["period"] == "April – June 2025"
    assert resume["experience_blocks"][0]["organization"] == "AICTE – EduSkills – Google for Developers"
    assert "2027. with" not in resume["professional_summary"]
    assert "Technical skills include" in resume["professional_summary"]
    assert resume["full_name"] == "Jamana Rakesh"


def test_latex_source_uses_structured_single_column_layout():
    resume = build_resume_document(sample_student(), "Wipro", "Project Engineer")
    source = build_latex_source(resume)
    assert r"\documentclass[10pt,a4paper]{article}" in source
    assert r"\usepackage[margin=0.56in]{geometry}" in source
    assert r"\begin{tabular}" not in source
    assert r"\section*{Education}" in source
    assert r"\textbf{KL University, Guntur}" in source
    assert r"\textbf{StudyNest – AI-Powered Distraction-Free Desktop Browser}" in source
    assert r"\textit{Electron, React, TypeScript, Gemini AI, Vitest, Playwright}" in source
    assert r"\item Developed a desktop browser application" in source
    assert r"\textbf{AI-ML Virtual Internship}" in source
    escaped = build_latex_source({"full_name": "A&B", "professional_summary": "C# and 100%"})
    assert r"A\&B" in escaped
    assert r"100\%" in escaped


def test_pdf_export_produces_one_page_and_structured_project_hierarchy():
    resume = build_resume_document(sample_student(), "Infosys", "Systems Engineer")
    pdf_bytes = build_pdf_bytes(resume)
    assert pdf_bytes.startswith(b"%PDF-")
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        assert doc.page_count == 1
        text = "\n".join(page.get_text() for page in doc)
        assert "Jamana Rakesh" in text
        assert "StudyNest" in text
        assert "Electron, React, TypeScript" in text
        assert "KL University, Guntur" in text
        assert "AI-ML Virtual Internship" in text
        assert "Developed a desktop browser application" in text


from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_resume_generate_endpoint_returns_structured_preview_and_latex():
    payload = {
        "student": sample_student(),
        "target_company": "TCS",
        "target_role": "Ninja",
        "job_description": "Entry-level role requiring Java, MySQL and teamwork.",
    }
    response = client.post("/api/resume/generate", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["resume"]["full_name"] == "Jamana Rakesh"
    assert body["resume"]["target_company"] == "TCS"
    assert len(body["resume"]["project_blocks"]) == 3
    assert r"\documentclass" in body["latex_source"]


def test_resume_generate_requires_name():
    payload = {
        "student": {"degree": "B.Tech"},
        "target_company": "Wipro",
        "target_role": "Project Engineer",
    }
    response = client.post("/api/resume/generate", json=payload)
    assert response.status_code == 422
    assert "full name" in response.json()["detail"].lower()


def test_resume_export_endpoints_accept_structured_document():
    resume = build_resume_document(sample_student(), "Infosys", "Systems Engineer")
    latex_response = client.post("/api/resume/export/latex", json={"resume": resume})
    assert latex_response.status_code == 200
    assert latex_response.headers["content-type"].startswith("application/x-tex")
    assert r"\begin{document}" in latex_response.text
    pdf_response = client.post("/api/resume/export/pdf", json={"resume": resume})
    assert pdf_response.status_code == 200
    assert pdf_response.headers["content-type"] == "application/pdf"
    assert pdf_response.content.startswith(b"%PDF-")
