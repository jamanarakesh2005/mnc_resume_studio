"use client";

import { ChangeEvent, FormEvent, useEffect, useMemo, useState } from "react";

type EligibilityCheck = {
  criterion: string;
  status: "met" | "not_met" | "unknown";
  explanation: string;
};

type ResumeSuggestion = {
  section: string;
  suggestion: string;
  reason: string;
  suggested_text: string;
  source_evidence: string[];
  review_required: boolean;
};

type ProjectRewrite = {
  project_name: string;
  bullets: string[];
  source_evidence: string[];
  review_required: boolean;
};

type Analysis = {
  match_score: number;
  matched_skills: string[];
  missing_skills: string[];
  detected_requirements: string[];
  suggestions: string[];
  note: string;
  analysis_engine?: "gemini" | "keyword_fallback";
  ai_status?: "configured" | "not_configured" | "error";
  ai_message?: string;
  ai_model?: string;
  job_summary?: string;
  required_skills?: string[];
  preferred_skills?: string[];
  eligibility_checks?: EligibilityCheck[];
  recruiter_keywords?: string[];
  resume_suggestions?: ResumeSuggestion[];
  professional_summary_draft?: string;
  summary_evidence?: string[];
  project_rewrites?: ProjectRewrite[];
};

type AIStatus = {
  configured: boolean;
  provider: string;
  model: string;
  message: string;
};

type ParsedResumeFields = {
  name: string;
  email: string;
  phone: string;
  linkedin: string;
  github: string;
  degree: string;
  graduation_year: string;
  skills: string[];
  projects: string[];
  certifications: string[];
  experience: string[];
  education_entries: string[];
};

type ParsedResumeResponse = {
  filename: string;
  page_count: number;
  characters_extracted: number;
  fields: ParsedResumeFields;
  warnings: string[];
  message: string;
  storage: string;
};

type SkillGroup = { label: string; skills: string[] };
type EducationBlock = {
  institution: string; period: string; qualification: string; details: string[]; raw: string;
};
type ProjectBlock = { title: string; technologies: string[]; bullets: string[] };
type ExperienceBlock = { title: string; organization: string; period: string; bullets: string[] };

type ResumeDocument = {
  full_name: string;
  email: string;
  phone: string;
  location: string;
  linkedin: string;
  github: string;
  target_company: string;
  target_role: string;
  professional_summary: string;
  technical_skills: string[];
  skill_groups: SkillGroup[];
  education: string[];
  education_blocks: EducationBlock[];
  projects: string[];
  project_blocks: ProjectBlock[];
  certifications: string[];
  experience: string[];
  experience_blocks: ExperienceBlock[];
};

type ResumeGenerateResponse = {
  resume: ResumeDocument;
  latex_source: string;
  layout: string;
  content_policy: string;
};

const companyRoles: Record<string, string[]> = {
  TCS: ["Ninja", "Digital", "Prime", "Software Engineer"],
  Wipro: ["Project Engineer", "Graduate Engineer Trainee"],
  Infosys: ["Systems Engineer", "Specialist Programmer"],
  Cognizant: ["GenC", "GenC Next"],
  Accenture: ["Associate Software Engineer"],
  Capgemini: ["Analyst", "Software Engineer"],
  HCLTech: ["Graduate Engineer Trainee"],
  "Other company": ["Software Developer", "Software Engineer", "Other role"],
};

const skillOptions = [
  "Java", "Python", "C", "JavaScript", "TypeScript", "HTML", "CSS", "React",
  "Next.js", "Spring Boot", "REST API", "SQL", "MySQL", "MongoDB", "Git",
  "GitHub", "AWS", "Data Structures", "Algorithms", "Object-Oriented Programming",
  "Problem-solving", "YOLO", "Computer Vision",
];

const emptyParsedFields: ParsedResumeFields = {
  name: "", email: "", phone: "", linkedin: "", github: "", degree: "",
  graduation_year: "", skills: [], projects: [], certifications: [], experience: [], education_entries: [],
};

function splitLines(value: string) {
  return value.split("\n").map((item) => item.trim()).filter(Boolean);
}

function mergeLines(existing: string, incoming: string[]) {
  const combined = [...splitLines(existing)];
  const seen = new Set(combined.map((item) => item.toLowerCase()));
  incoming.forEach((item) => {
    const cleaned = item.trim();
    if (cleaned && !seen.has(cleaned.toLowerCase())) {
      combined.push(cleaned);
      seen.add(cleaned.toLowerCase());
    }
  });
  return combined.join("\n");
}

export default function Home() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [location, setLocation] = useState("");
  const [linkedin, setLinkedin] = useState("");
  const [github, setGithub] = useState("");
  const [degree, setDegree] = useState("B.Tech Computer Science and Engineering");
  const [educationDetails, setEducationDetails] = useState("");
  const [graduationYear, setGraduationYear] = useState("2027");
  const [skills, setSkills] = useState<string[]>(["Java", "Python", "React", "MySQL"]);
  const [projects, setProjects] = useState("");
  const [certifications, setCertifications] = useState("");
  const [experience, setExperience] = useState("");
  const [company, setCompany] = useState("TCS");
  const [role, setRole] = useState("Ninja");
  const [jobDescription, setJobDescription] = useState("");
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState("");
  const [uploadMessage, setUploadMessage] = useState("");
  const [resumeInfo, setResumeInfo] = useState<ParsedResumeResponse | null>(null);
  const [resumeDraft, setResumeDraft] = useState<ParsedResumeFields | null>(null);
  const [profileApplied, setProfileApplied] = useState(false);
  const [aiStatus, setAiStatus] = useState<AIStatus | null>(null);
  const [generatedResume, setGeneratedResume] = useState<ResumeDocument | null>(null);
  const [summaryManuallyEdited, setSummaryManuallyEdited] = useState(false);
  const [generatingResume, setGeneratingResume] = useState(false);
  const [exportingResume, setExportingResume] = useState<"pdf" | "latex" | null>(null);
  const [resumeError, setResumeError] = useState("");
  const [resumeMessage, setResumeMessage] = useState("");

  useEffect(() => {
    let active = true;
    fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"}/api/ai/status`)
      .then(async (response) => {
        if (!response.ok) throw new Error("Could not read AI configuration status.");
        return response.json() as Promise<AIStatus>;
      })
      .then((status) => { if (active) setAiStatus(status); })
      .catch(() => { if (active) setAiStatus(null); });
    return () => { active = false; };
  }, []);

  const roles = useMemo(() => companyRoles[company] ?? ["Software Engineer"], [company]);

  function toggleSkill(skill: string) {
    setSkills((current) => current.includes(skill)
      ? current.filter((item) => item !== skill)
      : [...current, skill]);
  }

  function changeCompany(nextCompany: string) {
    setCompany(nextCompany);
    setRole((companyRoles[nextCompany] ?? ["Software Engineer"])[0]);
    setAnalysis(null);
  }

  function updateDraft<K extends keyof ParsedResumeFields>(key: K, value: ParsedResumeFields[K]) {
    setResumeDraft((current) => current ? { ...current, [key]: value } : current);
    setProfileApplied(false);
  }

  async function handleResumeUpload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;

    setUploadError("");
    setUploadMessage("");
    setResumeInfo(null);
    setResumeDraft(null);
    setProfileApplied(false);

    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setUploadError("Please choose a PDF file. DOCX upload will be added in a later milestone.");
      return;
    }
    if (file.size > 8 * 1024 * 1024) {
      setUploadError("The PDF is larger than 8 MB. Please choose a smaller file.");
      return;
    }

    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"}/api/resume/parse`, {
        method: "POST",
        body: formData,
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Resume extraction failed.");
      const parsed = data as ParsedResumeResponse;
      setResumeInfo(parsed);
      setResumeDraft({ ...emptyParsedFields, ...parsed.fields });
      setUploadMessage(parsed.message);
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Could not connect to the resume parser. Check that the backend is running.");
    } finally {
      setUploading(false);
    }
  }

  function applyExtractedDetails() {
    if (!resumeDraft) return;
    if (resumeDraft.name.trim()) setName(resumeDraft.name.trim());
    if (resumeDraft.email.trim()) setEmail(resumeDraft.email.trim());
    if (resumeDraft.phone.trim()) setPhone(resumeDraft.phone.trim());
    if (resumeDraft.linkedin.trim()) setLinkedin(resumeDraft.linkedin.trim());
    if (resumeDraft.github.trim()) setGithub(resumeDraft.github.trim());
    if (resumeDraft.degree.trim()) setDegree(resumeDraft.degree.trim());
    if (resumeDraft.education_entries.length) setEducationDetails((current) => mergeLines(current, resumeDraft.education_entries));
    if (resumeDraft.graduation_year.trim()) setGraduationYear(resumeDraft.graduation_year.trim());
    if (resumeDraft.skills.length) {
      setSkills((current) => Array.from(new Set([...current, ...resumeDraft.skills])));
    }
    if (resumeDraft.projects.length) setProjects((current) => mergeLines(current, resumeDraft.projects));
    if (resumeDraft.certifications.length) setCertifications((current) => mergeLines(current, resumeDraft.certifications));
    if (resumeDraft.experience.length) setExperience((current) => mergeLines(current, resumeDraft.experience));
    setProfileApplied(true);
  }

  async function handleAnalyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setAnalysis(null);
    if (!jobDescription.trim()) {
      setError("Paste the job description before running the analysis.");
      return;
    }
    setLoading(true);
    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"}/api/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          student: {
            name, email, phone, location, linkedin, github, degree,
            education_details: splitLines(educationDetails),
            graduation_year: graduationYear,
            skills,
            projects: splitLines(projects),
            certifications: splitLines(certifications),
            experience: splitLines(experience),
          },
          target_company: company,
          target_role: role,
          job_description: jobDescription,
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "The analysis request failed.");
      setAnalysis(data as Analysis);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not connect to the backend. Check that FastAPI is running.");
    } finally {
      setLoading(false);
    }
  }

  function currentStudentPayload() {
    return {
      name, email, phone, location, linkedin, github, degree,
      education_details: splitLines(educationDetails),
      graduation_year: graduationYear,
      skills,
      projects: splitLines(projects),
      certifications: splitLines(certifications),
      experience: splitLines(experience),
    };
  }

  async function handleGenerateResume() {
    setResumeError("");
    setResumeMessage("");
    if (!name.trim()) {
      setResumeError("Enter your full name in the profile before generating a resume.");
      return;
    }
    setGeneratingResume(true);
    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"}/api/resume/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          student: currentStudentPayload(),
          target_company: company,
          target_role: role,
          job_description: jobDescription,
          summary_override: summaryManuallyEdited ? (generatedResume?.professional_summary ?? "") : "",
        }),
      });
      const data = await response.json() as ResumeGenerateResponse & { detail?: string };
      if (!response.ok) throw new Error(data.detail ?? "Resume generation failed.");
      setGeneratedResume(data.resume);
      setSummaryManuallyEdited(false);
      setResumeMessage(`Resume draft created for ${company} – ${role}. Review it before exporting.`);
    } catch (err) {
      setResumeError(err instanceof Error ? err.message : "Could not generate the resume. Check that the backend is running.");
    } finally {
      setGeneratingResume(false);
    }
  }

  async function handleResumeExport(format: "pdf" | "latex") {
    if (!generatedResume) return;
    setResumeError("");
    setResumeMessage("");
    setExportingResume(format);
    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"}/api/resume/export/${format}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ resume: generatedResume }),
      });
      if (!response.ok) {
        let message = "Resume export failed.";
        try { const data = await response.json(); message = data.detail ?? message; } catch { /* response was not JSON */ }
        throw new Error(message);
      }
      const blob = await response.blob();
      const objectUrl = URL.createObjectURL(blob);
      const safeName = (generatedResume.full_name || "Resume").replace(/[^a-z0-9_-]+/gi, "_");
      const safeCompany = (generatedResume.target_company || "Company").replace(/[^a-z0-9_-]+/gi, "_");
      const anchor = document.createElement("a");
      anchor.href = objectUrl;
      anchor.download = `${safeName}_${safeCompany}_Resume.${format === "pdf" ? "pdf" : "tex"}`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
      setResumeMessage(format === "pdf" ? "PDF resume downloaded." : "Overleaf LaTeX source downloaded.");
    } catch (err) {
      setResumeError(err instanceof Error ? err.message : "Could not export the resume.");
    } finally {
      setExportingResume(null);
    }
  }

  return (
    <main className="shell">
      <header className="topbar">
        <a className="brand" href="#top"><span className="brand-mark">M</span><span>MNC <b>Resume Studio</b></span></a>
        <span className="top-label">PLACEMENT RESUME WORKSPACE</span>
      </header>

      <section className="hero" id="top">
        <div className="eyebrow"><span className="pulse" /> YOUR PLACEMENT RESUME WORKSPACE</div>
        <h1>One profile. <span>Resumes tailored</span><br className="desktop-break" /> to every opportunity.</h1>
        <p className="hero-copy">Upload a text-based PDF resume or enter your details manually. Review extracted information, choose an MNC role, and compare your profile with its job description.</p>
        <div className="hero-pills"><span>✓ One-page focused</span><span>✓ Single-column ATS layout</span><span>✓ Truthful content only</span></div>
      </section>

      <section className={`ai-status-banner ${aiStatus?.configured ? "is-ready" : "is-pending"}`} aria-live="polite">
        <span className="ai-status-dot" />
        <div>
          <strong>{aiStatus ? (aiStatus.configured ? "Gemini AI is configured" : "Gemini AI setup") : "Checking Gemini configuration"}</strong>
          <p>{aiStatus?.message ?? "Checking backend AI configuration…"}</p>
          {aiStatus && !aiStatus.configured && <code>backend/.env → GEMINI_API_KEY=your_key</code>}
        </div>
      </section>

      <form className="workspace" onSubmit={handleAnalyze}>
        <div className="form-column">
          <section className="panel">
            <div className="section-heading"><span className="step">01</span><div><h2>Upload your existing resume</h2><p>Extract details from a PDF and review them before using them.</p></div></div>
            <div className="upload-box">
              <div className="upload-icon">↑</div>
              <div className="upload-copy"><strong>Choose your resume PDF</strong><span>Text-based PDF · Maximum 8 MB · Up to 15 pages</span></div>
              <label className={`upload-button ${uploading ? "disabled" : ""}`} htmlFor="resume-pdf">{uploading ? "Extracting…" : "Choose PDF"}</label>
              <input id="resume-pdf" type="file" accept="application/pdf,.pdf" onChange={handleResumeUpload} disabled={uploading} />
            </div>
            {uploadError && <p className="error-message" role="alert">{uploadError}</p>}
            {uploadMessage && resumeInfo && <p className="success-message" role="status">{uploadMessage}</p>}
            {resumeInfo && resumeDraft && <div className="parsed-review">
              <div className="parsed-heading"><div><strong>Review extracted information</strong><span>{resumeInfo.filename} · {resumeInfo.page_count} page(s) · {resumeInfo.characters_extracted.toLocaleString()} characters</span></div><span className="review-badge">REVIEW REQUIRED</span></div>
              <p className="review-help">Check and correct the fields below. Nothing is added to your profile until you select “Apply extracted details”.</p>
              <div className="two-col">
                <div><label className="field-label" htmlFor="parsed-name">Name</label><input id="parsed-name" value={resumeDraft.name} onChange={(e) => updateDraft("name", e.target.value)} placeholder="Not detected" /></div>
                <div><label className="field-label" htmlFor="parsed-email">Email</label><input id="parsed-email" value={resumeDraft.email} onChange={(e) => updateDraft("email", e.target.value)} placeholder="Not detected" /></div>
                <div><label className="field-label" htmlFor="parsed-phone">Phone</label><input id="parsed-phone" value={resumeDraft.phone} onChange={(e) => updateDraft("phone", e.target.value)} placeholder="Not detected" /></div>
                <div><label className="field-label" htmlFor="parsed-year">Graduation year</label><input id="parsed-year" value={resumeDraft.graduation_year} onChange={(e) => updateDraft("graduation_year", e.target.value)} placeholder="Not detected" /></div>
              </div>
              <label className="field-label" htmlFor="parsed-degree">Degree / Education line</label>
              <input id="parsed-degree" value={resumeDraft.degree} onChange={(e) => updateDraft("degree", e.target.value)} placeholder="Not detected" />
              <label className="field-label" htmlFor="parsed-education">Other education details</label>
              <textarea id="parsed-education" rows={2} value={resumeDraft.education_entries.join("\n")} onChange={(e) => updateDraft("education_entries", splitLines(e.target.value))} placeholder="No Education section detected" />
              <div className="two-col">
                <div><label className="field-label" htmlFor="parsed-linkedin">LinkedIn URL</label><input id="parsed-linkedin" value={resumeDraft.linkedin} onChange={(e) => updateDraft("linkedin", e.target.value)} placeholder="Not detected" /></div>
                <div><label className="field-label" htmlFor="parsed-github">GitHub URL</label><input id="parsed-github" value={resumeDraft.github} onChange={(e) => updateDraft("github", e.target.value)} placeholder="Not detected" /></div>
              </div>
              <label className="field-label" htmlFor="parsed-skills">Detected skills <span className="muted">Comma-separated; remove anything inaccurate.</span></label>
              <input id="parsed-skills" value={resumeDraft.skills.join(", ")} onChange={(e) => updateDraft("skills", e.target.value.split(",").map((item) => item.trim()).filter(Boolean))} placeholder="No known skills detected" />
              <label className="field-label" htmlFor="parsed-projects">Project details <span className="muted">For each project, put its title first, technology stack second, then each contribution on a new line. Start the next project with its title.</span></label>
              <textarea id="parsed-projects" rows={5} value={resumeDraft.projects.join("\n")} onChange={(e) => updateDraft("projects", splitLines(e.target.value))} placeholder="Project title\nReact, Java, MySQL\nDeveloped ...\nImplemented ..." />
              <label className="field-label" htmlFor="parsed-certs">Certification lines</label>
              <textarea id="parsed-certs" rows={2} value={resumeDraft.certifications.join("\n")} onChange={(e) => updateDraft("certifications", splitLines(e.target.value))} placeholder="No Certifications heading detected" />
              <label className="field-label" htmlFor="parsed-experience">Internship / experience details <span className="muted">Title, organization, dates and contribution lines are grouped during generation.</span></label>
              <textarea id="parsed-experience" rows={4} value={resumeDraft.experience.join("\n")} onChange={(e) => updateDraft("experience", splitLines(e.target.value))} placeholder="Internship title\nOrganization\nApril – June 2025\nCompleted ..." />
              <div className="parsed-actions">
                <button type="button" className="primary-button apply-button" onClick={applyExtractedDetails}>Apply extracted details <span>→</span></button>
                {profileApplied && <span className="applied-label">✓ Applied to profile</span>}
              </div>
              <ul className="parser-warnings">{resumeInfo.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>
              <p className="storage-note">{resumeInfo.storage}</p>
            </div>}
          </section>

          <section className="panel">
            <div className="section-heading"><span className="step">02</span><div><h2>Your profile</h2><p>Enter or verify the information that should appear on your resume.</p></div></div>
            <label className="field-label" htmlFor="name">Full name</label>
            <input id="name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Enter your full name" />
            <div className="two-col">
              <div><label className="field-label" htmlFor="email">Email</label><input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" /></div>
              <div><label className="field-label" htmlFor="phone">Phone</label><input id="phone" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="Phone number" /></div>
              <div><label className="field-label" htmlFor="location">Location</label><input id="location" value={location} onChange={(e) => setLocation(e.target.value)} placeholder="City, State" /></div>
              <div><label className="field-label" htmlFor="year">Graduation year</label><input id="year" value={graduationYear} onChange={(e) => setGraduationYear(e.target.value)} inputMode="numeric" /></div>
            </div>
            <div className="two-col">
              <div><label className="field-label" htmlFor="linkedin">LinkedIn URL</label><input id="linkedin" value={linkedin} onChange={(e) => setLinkedin(e.target.value)} placeholder="https://linkedin.com/in/..." /></div>
              <div><label className="field-label" htmlFor="github">GitHub URL</label><input id="github" value={github} onChange={(e) => setGithub(e.target.value)} placeholder="https://github.com/..." /></div>
            </div>
            <label className="field-label" htmlFor="degree">Degree / Branch</label>
            <input id="degree" value={degree} onChange={(e) => setDegree(e.target.value)} />
            <label className="field-label" htmlFor="education-details">Education details <span className="muted">Enter university, attendance years, degree, CGPA and previous academic scores on separate lines. Repeated school names are consolidated.</span></label>
            <textarea id="education-details" rows={4} value={educationDetails} onChange={(e) => setEducationDetails(e.target.value)} placeholder="KL University, Guntur\n2023 – 2027 (Expected)\nCGPA: 8.71/10\nIntermediate: 864/1000" />
            <label className="field-label">Technical skills <span className="muted">Select only skills you can discuss in an interview.</span></label>
            <div className="skill-grid">
              {skillOptions.map((skill) => <button type="button" key={skill} className={`skill-chip ${skills.includes(skill) ? "selected" : ""}`} onClick={() => toggleSkill(skill)}>{skills.includes(skill) ? "✓ " : "+ "}{skill}</button>)}
            </div>
            <label className="field-label" htmlFor="projects">Projects <span className="muted">For each project, enter title, technology stack and contributions on separate lines. Start the next project with its title.</span></label>
            <textarea id="projects" rows={6} value={projects} onChange={(e) => setProjects(e.target.value)} placeholder="StudyNest — AI-Powered Study Browser\nElectron, React, TypeScript\nDeveloped ...\nImplemented ...\nE-Commerce Platform\nReact, Spring Boot, MySQL\nBuilt ..." />
            <label className="field-label" htmlFor="certifications">Certifications <span className="muted">One per line; completed certifications only.</span></label>
            <textarea id="certifications" rows={2} value={certifications} onChange={(e) => setCertifications(e.target.value)} placeholder="AWS Certified Cloud Practitioner&#10;Salesforce AI Associate" />
            <label className="field-label" htmlFor="experience">Internships / experience <span className="muted">Enter title, organization, date range and contribution lines separately.</span></label>
            <textarea id="experience" rows={4} value={experience} onChange={(e) => setExperience(e.target.value)} placeholder="AI-ML Virtual Internship\nAICTE – EduSkills – Google for Developers\nApril – June 2025\nCompleted ..." />
          </section>

          <section className="panel">
            <div className="section-heading"><span className="step">03</span><div><h2>Target company and role</h2><p>Choose a saved placement role or add a custom target.</p></div></div>
            <div className="two-col">
              <div><label className="field-label" htmlFor="company">Company</label><select id="company" value={company} onChange={(e) => changeCompany(e.target.value)}>{Object.keys(companyRoles).map((item) => <option key={item}>{item}</option>)}</select></div>
              <div><label className="field-label" htmlFor="role">Job role</label><select id="role" value={role} onChange={(e) => setRole(e.target.value)}>{roles.map((item) => <option key={item}>{item}</option>)}</select></div>
            </div>
            <div className="notice"><strong>Important:</strong> Company and role presets are starting points. The specific recruitment notice and job description should determine actual eligibility and required skills.</div>
          </section>

          <section className="panel">
            <div className="section-heading"><span className="step">04</span><div><h2>Paste the job description</h2><p>Use the exact job description from the recruitment notice.</p></div></div>
            <label className="field-label" htmlFor="jd">Job description</label>
            <textarea id="jd" className="jd-input" rows={9} value={jobDescription} onChange={(e) => setJobDescription(e.target.value)} placeholder="Paste job responsibilities, required skills, education criteria and eligibility conditions here..." />
            <button className="primary-button" type="submit" disabled={loading}>{loading ? "Analyzing profile…" : "Analyze my resume match"}<span>→</span></button>
            {error && <p className="error-message" role="alert">{error}</p>}
            <p className="privacy-note">When Gemini is enabled, your education, skills, projects, certifications, experience and job description are sent to Google Gemini through the backend. Name, email, phone, location and profile links are excluded. Uploaded PDFs are processed in memory and are not stored by this starter API.</p>
          </section>
        </div>

        <aside className="result-column">
          <section className="result-panel">
            <div className="result-kicker">ANALYSIS PREVIEW</div>
            <h2>{analysis ? "Your match report" : "Your report will appear here"}</h2>
            {!analysis ? <div className="empty-state"><div className="empty-icon">✳</div><p>Review your resume details, paste a job description, and run the analysis.</p><div className="empty-lines"><i /><i /><i /></div></div> : <>
              <div className="engine-row">
                <span className={`engine-badge ${analysis.analysis_engine === "gemini" ? "engine-ai" : "engine-local"}`}>
                  {analysis.analysis_engine === "gemini" ? "✦ GEMINI AI ANALYSIS" : "LOCAL KEYWORD ANALYSIS"}
                </span>
                {analysis.ai_model && <span className="model-label">{analysis.ai_model}</span>}
              </div>
              {analysis.ai_message && <p className="ai-message">{analysis.ai_message}</p>}
              <div className="score-block"><div className="score-number">{analysis.match_score}<small>/100</small></div><div><b>{analysis.analysis_engine === "gemini" ? "AI-assisted job-fit estimate" : "Preliminary profile match"}</b><p>Based on supplied profile evidence and job requirements.</p></div></div>
              {analysis.job_summary && <div className="result-group"><h3>Role summary</h3><p className="result-copy">{analysis.job_summary}</p></div>}
              <div className="result-group"><h3>Matched skills <span className="count good">{analysis.matched_skills.length}</span></h3><div className="result-tags">{analysis.matched_skills.length ? analysis.matched_skills.map((x) => <span className="tag good-tag" key={x}>✓ {x}</span>) : <span className="muted">No direct matches detected yet.</span>}</div></div>
              <div className="result-group"><h3>Skills to review <span className="count warn">{analysis.missing_skills.length}</span></h3><div className="result-tags">{analysis.missing_skills.length ? analysis.missing_skills.map((x) => <span className="tag warn-tag" key={x}>{x}</span>) : <span className="muted">No gaps detected in the returned requirements.</span>}</div></div>
              {((analysis.required_skills?.length ?? 0) > 0 || (analysis.preferred_skills?.length ?? 0) > 0) && <div className="result-group"><h3>Job requirements</h3>{(analysis.required_skills?.length ?? 0) > 0 && <><b className="subheading">Required</b><div className="result-tags">{analysis.required_skills?.map((x) => <span className="tag warn-tag" key={`r-${x}`}>{x}</span>)}</div></>}{(analysis.preferred_skills?.length ?? 0) > 0 && <><b className="subheading">Preferred</b><div className="result-tags">{analysis.preferred_skills?.map((x) => <span className="tag" key={`p-${x}`}>{x}</span>)}</div></>}</div>}
              {(analysis.eligibility_checks?.length ?? 0) > 0 && <div className="result-group"><h3>Eligibility checks</h3><div className="detail-list">{analysis.eligibility_checks?.map((item, index) => <div className="detail-item" key={`${item.criterion}-${index}`}><div><strong>{item.criterion}</strong><p>{item.explanation}</p></div><span className={`eligibility-badge status-${item.status}`}>{item.status.replace("_", " ")}</span></div>)}</div></div>}
              {(analysis.recruiter_keywords?.length ?? 0) > 0 && <div className="result-group"><h3>Relevant keywords to consider</h3><div className="result-tags">{analysis.recruiter_keywords?.map((x) => <span className="tag keyword-tag" key={x}>{x}</span>)}</div></div>}
              {analysis.professional_summary_draft && <div className="result-group"><h3>AI professional summary draft</h3><div className="draft-box">{analysis.professional_summary_draft}</div><p className="evidence-note">Evidence considered: {analysis.summary_evidence?.join(" · ")}</p><span className="review-required">Review and edit before using</span></div>}
              {(analysis.resume_suggestions?.length ?? 0) > 0 && <div className="result-group"><h3>Resume improvement suggestions</h3><div className="detail-list">{analysis.resume_suggestions?.map((item, index) => <div className="detail-item suggestion-item" key={`${item.section}-${index}`}><div><strong>{item.section}</strong><p>{item.suggestion}</p>{item.suggested_text && <div className="draft-box">{item.suggested_text}</div>}{item.source_evidence.length > 0 && <p className="evidence-note">Based on: {item.source_evidence.join(" · ")}</p>}</div></div>)}</div></div>}
              {(analysis.project_rewrites?.length ?? 0) > 0 && <div className="result-group"><h3>Project wording drafts</h3>{analysis.project_rewrites?.map((item, index) => <div className="project-draft" key={`${item.project_name}-${index}`}><strong>{item.project_name}</strong><ul className="suggestions">{item.bullets.map((bullet, bulletIndex) => <li key={bulletIndex}>{bullet}</li>)}</ul><p className="evidence-note">Based on: {item.source_evidence.join(" · ")}</p><span className="review-required">Verify every claim before using</span></div>)}</div>}
              <div className="result-group"><h3>Next steps</h3><ul className="suggestions">{analysis.suggestions.map((x) => <li key={x}>{x}</li>)}</ul></div>
              <p className="result-disclaimer">{analysis.note}</p>
            </>}
          </section>
          <section className="side-tip"><div className="tip-icon">✦</div><div><b>Keep it accurate</b><p>Do not add a skill just because it appears in a job description. Add it only after you have learned it and can explain your experience.</p></div></section>
        </aside>
      </form>

      <section className="resume-generator panel" id="resume-generator">
        <div className="section-heading"><span className="step">05</span><div><h2>Generate your ATS-friendly resume</h2><p>Create a one-page, single-column version for the selected company and role.</p></div></div>
        <div className="generator-intro">
          <div><strong>{company} · {role}</strong><span>Uses your current profile fields. Job-description keywords can prioritize existing skills, but missing skills are never added automatically.</span></div>
          <button type="button" className="primary-button generate-resume-button" onClick={handleGenerateResume} disabled={generatingResume}>{generatingResume ? "Generating resume…" : generatedResume ? "Regenerate resume" : "Generate resume"}<span>→</span></button>
        </div>
        {resumeError && <p className="error-message" role="alert">{resumeError}</p>}
        {resumeMessage && <p className="success-message" role="status">{resumeMessage}</p>}
        {generatedResume && <div className="resume-output">
          <div className="resume-output-heading"><div><strong>Resume preview</strong><span>Review all details, dates, URLs and claims before applying.</span></div><div className="export-actions"><button type="button" className="secondary-button" onClick={() => handleResumeExport("pdf")} disabled={exportingResume !== null}>{exportingResume === "pdf" ? "Preparing PDF…" : "Download PDF"}</button><button type="button" className="secondary-button" onClick={() => handleResumeExport("latex")} disabled={exportingResume !== null}>{exportingResume === "latex" ? "Preparing LaTeX…" : "Download Overleaf .tex"}</button></div></div>
          <label className="field-label" htmlFor="resume-summary-edit">Editable professional summary</label>
          <textarea id="resume-summary-edit" rows={3} value={generatedResume.professional_summary} onChange={(e) => { setSummaryManuallyEdited(true); setGeneratedResume({ ...generatedResume, professional_summary: e.target.value }); }} />
          {analysis?.professional_summary_draft && <div className="ai-resume-draft">
            <div><strong>Gemini summary suggestion</strong><p>{analysis.professional_summary_draft}</p><small>Evidence considered: {analysis.summary_evidence?.join(" · ") || "Profile information supplied for analysis"}. Review and edit before exporting.</small></div>
            <button type="button" className="secondary-button" onClick={() => { setSummaryManuallyEdited(true); setGeneratedResume({ ...generatedResume, professional_summary: analysis.professional_summary_draft ?? generatedResume.professional_summary }); }}>Use AI summary draft</button>
          </div>}
          {(analysis?.project_rewrites?.length ?? 0) > 0 && <div className="ai-project-drafts">
            <strong>Optional AI project wording drafts</strong>
            <p>Apply a draft only after verifying every detail against your actual project work.</p>
            {analysis?.project_rewrites?.map((draft, index) => <div className="ai-project-draft" key={`${draft.project_name}-${index}`}>
              <b>{draft.project_name}</b>
              <ul>{draft.bullets.map((bullet, bulletIndex) => <li key={bulletIndex}>{bullet}</li>)}</ul>
              <small>Evidence considered: {draft.source_evidence.join(" · ") || "No explicit source evidence returned"}</small>
              <button type="button" className="secondary-button" onClick={() => {
                const nextProjects = [...generatedResume.project_blocks];
                const existingIndex = nextProjects.findIndex((item) => item.title.toLowerCase().startsWith(draft.project_name.toLowerCase()));
                if (existingIndex >= 0) nextProjects[existingIndex] = { ...nextProjects[existingIndex], bullets: draft.bullets };
                else nextProjects.push({ title: draft.project_name, technologies: [], bullets: draft.bullets });
                setGeneratedResume({ ...generatedResume, project_blocks: nextProjects });
              }}>Use this project wording</button>
            </div>)}
          </div>}
          <article className="resume-paper">
            <header className="resume-paper-header">
              <h1>{generatedResume.full_name}</h1>
              <p>{[generatedResume.location, generatedResume.phone, generatedResume.email].filter(Boolean).join(" | ")}</p>
              <p className="resume-links">{generatedResume.linkedin && <a href={generatedResume.linkedin} target="_blank" rel="noreferrer">LinkedIn</a>}{generatedResume.linkedin && generatedResume.github && <span> | </span>}{generatedResume.github && <a href={generatedResume.github} target="_blank" rel="noreferrer">GitHub</a>}</p>
            </header>
            {generatedResume.professional_summary && <section className="resume-paper-section"><h2>Professional Summary</h2><p>{generatedResume.professional_summary}</p></section>}
            {generatedResume.skill_groups.length > 0 && <section className="resume-paper-section"><h2>Technical Skills</h2><div className="resume-skill-groups">{generatedResume.skill_groups.map((group) => <p key={group.label}><strong>{group.label}:</strong> {group.skills.join(", ")}</p>)}</div></section>}
            {generatedResume.education_blocks.length > 0 && <section className="resume-paper-section"><h2>Education</h2><div className="resume-education-list">{generatedResume.education_blocks.map((item, index) => <div className="resume-education-entry" key={`edu-${index}`}>
              {item.raw ? <p>{item.raw}</p> : <>
                {(item.institution || item.period) && <p className="resume-entry-heading"><strong>{item.institution}</strong>{item.period && <span>{item.period}</span>}</p>}
                {item.qualification && <p>{item.qualification}{item.details.length > 0 ? ` | ${item.details.join("; ")}` : ""}</p>}
                {!item.qualification && item.details.length > 0 && <p>{item.details.join("; ")}</p>}
              </>}
            </div>)}</div></section>}
            {generatedResume.project_blocks.length > 0 && <section className="resume-paper-section"><h2>Projects</h2><div className="resume-project-list">{generatedResume.project_blocks.map((item, index) => <div className="resume-project-entry" key={`project-${index}`}>
              <strong className="resume-project-title">{item.title}</strong>
              {item.technologies.length > 0 && <p className="resume-tech-stack">{item.technologies.join(", ")}</p>}
              {item.bullets.length > 0 && <ul>{item.bullets.map((bullet, bulletIndex) => <li key={bulletIndex}>{bullet}</li>)}</ul>}
            </div>)}</div></section>}
            {generatedResume.experience_blocks.length > 0 && <section className="resume-paper-section"><h2>Internships and Experience</h2><div className="resume-experience-list">{generatedResume.experience_blocks.map((item, index) => <div className="resume-experience-entry" key={`exp-${index}`}>
              <p className="resume-entry-heading"><strong>{item.title}</strong>{item.period && <span>{item.period}</span>}</p>
              {item.organization && <p className="resume-tech-stack">{item.organization}</p>}
              {item.bullets.length > 0 && <ul>{item.bullets.map((bullet, bulletIndex) => <li key={bulletIndex}>{bullet}</li>)}</ul>}
            </div>)}</div></section>}
            {generatedResume.certifications.length > 0 && <section className="resume-paper-section"><h2>Certifications</h2><p>{generatedResume.certifications.join("  |  ")}</p></section>}
          </article>
          <p className="resume-export-note">PDF export is constrained to one A4 page. If your content is too long, shorten project or experience descriptions and export again. LaTeX source can be uploaded to Overleaf and compiled there.</p>
        </div>}
      </section>
      <footer>MNC Resume Studio <span>•</span> Milestone 4.1 · Structured ATS resume generation and export</footer>
    </main>
  );
}
