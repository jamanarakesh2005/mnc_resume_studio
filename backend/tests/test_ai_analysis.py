from fastapi.testclient import TestClient

import app.main as main_module
from app.ai_service import _profile_for_ai, _verified_evidence
from app.main import app

client = TestClient(app)


def sample_payload():
    return {
        "student": {
            "name": "Test Student",
            "email": "private@example.com",
            "phone": "+919999999999",
            "degree": "B.Tech Computer Science and Engineering",
            "education_details": ["KL University, Guntur"],
            "graduation_year": "2027",
            "skills": ["Java", "Python", "MySQL"],
            "projects": ["E-Commerce Platform — React, Spring Boot, MySQL"],
            "certifications": ["AWS Certified Cloud Practitioner"],
            "experience": ["AI-ML Virtual Internship — Apr-Jun 2025"],
        },
        "target_company": "TCS",
        "target_role": "Ninja",
        "job_description": "Software engineer fresher role requiring Java, Python, SQL and REST API knowledge.",
    }


def test_ai_status_does_not_expose_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-test-key")
    response = client.get("/api/ai/status")
    assert response.status_code == 200
    body = response.json()
    assert body["configured"] is True
    assert "secret-test-key" not in response.text


def test_analysis_falls_back_when_no_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    response = client.post("/api/analyze", json=sample_payload())
    assert response.status_code == 200
    body = response.json()
    assert body["analysis_engine"] == "keyword_fallback"
    assert body["ai_status"] == "not_configured"
    assert isinstance(body["match_score"], int)


def test_gemini_result_is_returned_when_configured(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-test-key")
    fake_result = {
        "match_score": 100,
        "matched_skills": ["Java", "Python"],
        "matched_skill_evidence": [
            {"skill": "Java", "evidence": "Java"},
            {"skill": "Python", "evidence": "Python"},
        ],
        "missing_skills": ["REST API"],
        "detected_requirements": ["Java", "Python", "REST API"],
        "required_skills": ["Java", "Python", "REST API"],
        "preferred_skills": [],
        "job_summary": "Entry-level software engineering role.",
        "eligibility_checks": [],
        "recruiter_keywords": ["Java", "REST API"],
        "resume_suggestions": [],
        "professional_summary_draft": "",
        "summary_evidence": [],
        "project_rewrites": [],
        "suggestions": ["Add evidence of REST API work if you have it."],
        "analysis_engine": "gemini",
        "ai_status": "configured",
        "ai_message": "Gemini analyzed the profile.",
        "ai_model": "test-model",
        "note": "Not an official ATS score.",
    }
    monkeypatch.setattr(main_module, "analyze_with_gemini", lambda **kwargs: fake_result)
    response = client.post("/api/analyze", json=sample_payload())
    assert response.status_code == 200
    assert response.json()["analysis_engine"] == "gemini"
    assert response.json()["ai_model"] == "test-model"


def test_contact_details_are_excluded_from_ai_profile():
    safe = _profile_for_ai({
        "name": "Student Name", "email": "private@example.com", "phone": "9999999999",
        "skills": ["Java"], "projects": [], "certifications": [], "experience": [],
        "education_details": [], "degree": "B.Tech", "graduation_year": "2027",
    })
    assert "email" not in safe
    assert "phone" not in safe
    assert "name" not in safe


def test_evidence_must_exist_in_profile():
    assert _verified_evidence(["Java", "Spring Boot"], "Java and MySQL projects") == ["Java"]
