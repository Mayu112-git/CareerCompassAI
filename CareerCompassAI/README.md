# Career Compass AI

An AI-assisted career guidance web application built with **Python, Flask, SQLite, HTML5, CSS3, Bootstrap 5 and JavaScript**.
This project was upgraded from a basic student prototype into a professional, portfolio-ready MCA final-year submission.

## Features

- Secure authentication (login, register, logout) with hashed passwords and session management
- Student profile management (degree, CGPA, interests, bio, social links)
- Skills management with proficiency tracking (0-100%)
- AI-powered career recommendation engine (multi-factor weighted scoring: skills, interests, CGPA)
- Confidence score, matched/missing skills, and a personalized learning roadmap
- Recommended courses per missing skill
- Recommendation history
- Resume builder (form-based) and resume upload (PDF/DOC/DOCX)
- Dashboard with live statistics (skills, recommendations, resumes, profile completion)
- Settings page (update account details, change password)
- About & Contact pages
- Modern, responsive Bootstrap 5 UI with sidebar navigation, cards, progress bars, and icons
- Custom 404 / 500 error pages

## Project Structure

```
CareerCompassAI/
│
├── app.py                     # Main Flask application (all routes)
├── database.py                 # Database schema creation + seed data
├── recommendation.py           # AI recommendation engine
├── requirements.txt
├── README.md
├── database.db                 # SQLite database (auto-created on first run)
│
├── static/
│   ├── css/style.css
│   ├── js/script.js
│   └── images/
│
├── uploads/
│   └── resumes/                # Uploaded resume files are stored here
│
└── templates/
    ├── base.html                # Shared layout (sidebar/navbar) for logged-in pages
    ├── login.html
    ├── register.html
    ├── dashboard.html
    ├── profile.html
    ├── skills.html
    ├── career.html
    ├── roadmap.html
    ├── courses.html
    ├── history.html
    ├── resume.html
    ├── settings.html
    ├── about.html
    ├── contact.html
    ├── 404.html
    └── 500.html
```

## How to Run

1. **Install dependencies** (Python 3.9+ recommended):

   ```bash
   pip install -r requirements.txt
   ```

2. **Run the application**:

   ```bash
   python app.py
   ```

   The database (`database.db`) is created automatically on first run, complete with
   seed data for careers and learning resources — no manual setup required.

3. **Open your browser** and go to:

   ```
   http://127.0.0.1:5000/
   ```

4. **Register a new account**, log in, complete your profile, add your skills,
   and click **"Get My Career Recommendation"** on the Career Recommendation page.

## Database Schema

| Table               | Purpose                                                   |
|---------------------|------------------------------------------------------------|
| `users`             | Stores login credentials (hashed passwords)                |
| `student_profiles`  | One-to-one profile data per user (degree, CGPA, interests) |
| `skills`             | Many skills per user, each with a proficiency percentage   |
| `careers`           | Master list of careers used by the recommendation engine   |
| `recommendations`   | History of every AI recommendation generated for a user    |
| `resumes`           | Uploaded resume files and builder-generated resumes         |
| `learning_resources`| Suggested courses mapped to individual skills               |
| `contact_messages`  | Messages submitted through the public Contact page          |

## Recommendation Engine

The engine scores every career in the database using three weighted factors:

- **Skill Match (60%)** — overlap between your skills (weighted by proficiency) and the skills required for the career
- **Interest Match (25%)** — overlap between your interests and the career's related interest tags
- **Academic Fit (15%)** — how your CGPA compares to the typical minimum CGPA for that career

The top 3 careers are returned with a confidence score, matched/missing skills,
a step-by-step learning roadmap, and suggested courses for each missing skill.

## Notes

- Default Flask secret key is set via `CAREER_COMPASS_SECRET_KEY` environment variable
  (falls back to a development key if not set). For production deployment, always set
  a strong, unique secret key.
- `debug=True` is enabled for local development in `app.py` — turn this off in production.
