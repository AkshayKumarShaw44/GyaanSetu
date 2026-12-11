# GyaanSetu — University Academic Doubt & Knowledge-Sharing Platform

> **Connecting Knowledge, Empowering Students.**

GyaanSetu is a production-grade university academic Q&A and faculty-verified study material exchange platform built with **Python, Django 6.1, MongoDB (`django-mongodb-backend`), Tailwind CSS, Lucide Icons, Chart.js, and PDF.js**.

---

## Core Capabilities

- **Strict Three-Role Academic Hierarchy**:
  - **Administrator (`/admin-dashboard/`)**: Provisions student & faculty accounts, manages subjects, moderates questions & reports, oversees verifications, publishes announcements, configures platform settings, and inspects MongoDB-backed analytics & audit logs.
  - **Faculty / Teacher (`/teacher-dashboard/`)**: Answers unassigned subject doubts, provides official faculty explanations, grants/revokes the **Verified by Faculty** seal on peer answers, and reviews/approves student-submitted study notes.
  - **Student (`/student-dashboard/`)**: Asks Markdown/code-formatted academic doubts, submits peer answers, accepts solutions, follows subjects, bookmarks resources, uploads study notes, earns reputation & badges, and competes on weekly/monthly/subject-wise leaderboards.
- **Digital Study Material Library**: Custom magic-byte & size validation, faculty review queue, download tracking, and embedded interactive **PDF.js** reader.
- **Global Search & Preferences**: Live suggestion dropdowns, session-backed search history, cookie-backed subject preferences, and session-deduplicated question view counters.

---

## Quick Setup Guide

### 1. Prerequisites
- Python 3.11+ (tested on Python 3.13)
- MongoDB 7.0+ / 8.x running on `mongodb://localhost:27017/`

### 2. Environment & Dependencies
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### 3. Apply Migrations to MongoDB
```bash
python manage.py migrate
```

### 4. Provision Initial Administrator (No Hardcoded Credentials)
Interactive prompt:
```bash
python manage.py create_admin
```
Or non-interactively via environment variable:
```bash
GYAANSETU_ADMIN_PASSWORD="YourStrongPassword!" python manage.py create_admin --username admin --email admin@gyaansetu.ac.in --non-interactive
```

### 5. Seed Realistic Demonstration Data (Optional)
```bash
python manage.py seed_gyaansetu
```
*(Generates subjects, faculty, students, Q&A threads, verified PDFs, achievements, and notifications, printing the generated demo password once to stdout.)*

### 6. Run Automated Test Suite
```bash
python manage.py test -v 2
```

### 7. Start Development Server
```bash
python manage.py runserver
```
Open `http://127.0.0.1:8000/` in your browser.

---

## Further Documentation
See [ARCHITECTURE_AND_MONGODB.md](ARCHITECTURE_AND_MONGODB.md) for the database relationship diagram, MongoDB ORM compatibility matrix, and security controls.
