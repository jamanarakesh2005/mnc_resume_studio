# MNC Resume Studio

**Current milestone: ATS resume generation, structured layout and export (Milestone 4.1)**

An AI-assisted placement resume workspace for Indian college students and freshers targeting TCS, Wipro, Infosys, Cognizant, Accenture, Capgemini, HCLTech and other employers.

## Milestones 1–3 – Profile, PDF parsing and Gemini analysis

### Implemented

- Student profile entry and company/role presets.
- Text-based PDF upload (8 MB maximum, 15 pages maximum) and PyMuPDF text extraction.
- Reviewable resume fields: contact details, education, graduation year, skills, projects, certifications and experience.
- Job description analysis using Gemini when an API key is configured.
- Structured output for role summary, required skills, preferred skills, matched skills, missing skills and eligibility checks.
- Matched skills are counted only when Gemini supplies evidence found in the user's provided profile.
- AI-generated professional summary drafts, project wording drafts and resume improvement suggestions, all requiring user review.
- Contact fields (name, email, phone, location, LinkedIn and GitHub) are excluded from the profile context sent to Gemini.
- A deterministic 80% required-skills / 20% preferred-skills score when Gemini provides these requirement groups.
- Local keyword-based analysis remains available when Gemini is not configured or the Gemini request fails.
- AI configuration status is shown in the frontend. The API never returns the secret key.
- Backend tests for PDF extraction, fallback behavior, AI mode routing, secret handling and profile privacy.

### Important limitations

- The match score is an estimate based on the supplied job description and profile. It is not an employer's internal ATS score and cannot guarantee or predict shortlisting.
- Company and role presets are editable starting points. Paste the exact current recruitment job description and check eligibility against the official recruitment notice.
- AI-generated wording is a draft. The student must check every statement and remove anything inaccurate before using it.
- Gemini is optional. Without a key, local keyword matching still works.
- Only text-based PDFs are supported in this milestone. Scanned/image-only PDF OCR and DOCX upload are not implemented.
- This starter does not yet save profiles or resume versions in a database. Uploaded PDF data is processed in memory by the local API.
- Persistent database storage and resume version history are not included yet.

## Prerequisites on Windows

- Node.js LTS and npm.
- Python 3.12 or newer available through the Python launcher (`py`).
- Visual Studio Code.
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey) to enable Gemini features. You can skip the key and use the local fallback.

## Backend setup

Open PowerShell in the project root:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Configure Gemini (optional but recommended)

In the `backend` folder, create your local environment file from the example:

```powershell
Copy-Item .env.example .env
```

Open `backend/.env` and replace the placeholder:

```env
GEMINI_API_KEY=your_actual_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
```

Keep this key private. Do not put it in frontend code, `NEXT_PUBLIC_*` variables, screenshots, or GitHub. The `.env` file is ignored by Git. Restart the backend after changing environment values.

Start FastAPI:

```powershell
python -m uvicorn app.main:app --reload
```

Backend checks:
- Health: http://localhost:8000/health
- AI status: http://localhost:8000/api/ai/status
- Interactive API docs: http://localhost:8000/docs

Keep this terminal open.

## Frontend setup

Open a second PowerShell terminal in the project root:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:3000.

## Deploy (Vercel + Render)

1. Deploy the backend on Render using the repository's `render.yaml` Blueprint.
   Render uses `backend` as the service root and exposes `/health` as its health
   check. Add `GEMINI_API_KEY` in Render's environment settings; never commit
   `backend/.env` or put the key in frontend settings.
2. Deploy the frontend on Vercel with `frontend` as the project root. The
   production build uses `frontend/.env.production` for
   `NEXT_PUBLIC_API_BASE_URL`; if setting it in Vercel instead, use the deployed
   Render service URL with no trailing slash, then redeploy the frontend.
3. In Render, set `CORS_ORIGINS` to the exact Vercel site origin, optionally
   followed by `http://localhost:3000,http://127.0.0.1:3000` for local
   development. For example, use `https://your-site.vercel.app`, not a path.
   Save the setting and redeploy/restart the backend.
4. Verify the backend at `/health` and `/api/ai/status`, then test resume
   analysis and exports from the deployed site.

Do not paste API keys into source files, commits, frontend variables, or chat.
Set the Gemini key directly in the backend host's secret environment settings.

## Test the Gemini analysis

1. Start the backend and frontend.
2. Confirm the app banner says **Gemini AI is configured**. If it says setup is incomplete, check `backend/.env` and restart FastAPI.
3. Upload a text-based PDF resume, or enter your profile details manually.
4. Review and apply extracted details before analysis.
5. Choose a company and a job role.
6. Paste the exact job description from the relevant recruitment notice.
7. Select **Analyze my resume match**.
8. Review the role summary, required/preferred skills, matched and missing skills, eligibility checks, recruiter keywords and AI wording suggestions.
9. Verify each suggestion against your actual experience before using it in a resume.

If the Gemini request fails because of an API key, model, quota or network issue, the application will show a message and return to local keyword matching instead of crashing.

## Run backend tests

From the `backend` folder:

```powershell
pip install -r requirements-dev.txt
python -m pytest -q tests
```

The tests use fake AI responses; they do not consume Gemini API quota. Resume generation tests also validate the one-page PDF and LaTeX exports.

## Common Windows issue: PowerShell blocks activation

Run this once in the current PowerShell window, then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Alternatively, use Command Prompt:

```cmd
.venv\Scripts\activate.bat
```

## Current development status

1. Profile form and preliminary job match – implemented.
2. PDF resume upload and user-reviewed extraction – implemented; text-based PDFs only.
3. Gemini-based structured job-description analysis and grounded rewrite suggestions – implemented; API key required for Gemini mode.
4. ATS resume generator, structured project/education/experience formatting, editable summary, one-page A4 PDF and Overleaf LaTeX export – implemented.
5. Supabase authentication, PostgreSQL profile storage and persistent resume version history – next milestone.
6. DOCX and scanned-PDF support, additional testing, security checks and deployment – planned.

## Privacy and security notes

- API keys stay in the backend `.env` file and are never returned by the status endpoint.
- Name, email, phone, location and profile URLs are excluded from the profile context sent to Gemini. Skills, education, projects, certifications, experience and the job description are sent when Gemini mode is active.
- Do not paste confidential employer or personal data that you do not have permission to process.
- AI output must be reviewed. It must not be treated as proof of eligibility or a promise of recruitment shortlisting.

## Milestone 4 – ATS Resume Generator

This milestone adds a reviewed resume-generation and export workflow.

### Features
- Create a resume from the student profile using one consistent hierarchy across the on-screen preview, PDF and Overleaf LaTeX export.
- Group project information into a bold project title, a separate technology-stack line and accomplishment bullets. Wrapped description lines are joined instead of being rendered as unrelated bullets.
- Group internship details into title, organization, period and contribution bullets.
- Remove repeated institution and degree lines from education, and combine university, period, qualification and academic details.
- Categorize only supplied skills into Programming, Web Development, Databases, Core Concepts, Tools and Platforms, and AI and Computer Vision. Unknown skills remain under Additional Skills.
- Generate a complete, grammatically structured default professional summary from profile facts. A summary is only retained as an override after the user edits it or explicitly selects an AI draft.
- Prioritize only skills already entered by the student when they also appear in the job description. Skills found only in the job description are never added.
- Edit the professional summary in the preview before exporting.
- Generate a real single-page A4 PDF using ReportLab and download a single-column Overleaf-ready `.tex` source.
- Keep sections conditional: empty sections are not printed.
- PDF export returns a clear validation error if the content cannot fit on one page; shorten descriptions rather than shrinking the resume to unreadable text.

### New backend endpoints
- `POST /api/resume/generate` – build resume data from the current profile.
- `POST /api/resume/export/pdf` – export the reviewed resume document as a one-page PDF.
- `POST /api/resume/export/latex` – export Overleaf-compatible LaTeX source.

### Run / update dependencies (Windows PowerShell)
From the `backend` directory with `.venv` activated:

```powershell
pip install -r requirements.txt
```

This adds `reportlab` for server-side PDF generation. Restart FastAPI after installing.

### Frontend
The `Generate resume` panel appears below the profile and match report. Each project should be entered as a title line, a technology-stack line and one contribution per line; start the next project with its title. Experience can be entered as title, organization, date range and contribution lines. The generator groups these fields, removes repeated education details and shows a structured preview. Generate the draft, review/edit the professional summary, then use `Download PDF` or `Download Overleaf .tex`.

### Important
- The resume generator does not guarantee ATS scores or employer shortlisting.
- The job description can prioritize matching skills already in the user's profile, but does not create new skills, certifications, achievements, experience or project metrics.
- Verify all personal details and claims before submitting an application.
- The resume versions are generated from current form data in this milestone; persistent database/version history will be added separately.
