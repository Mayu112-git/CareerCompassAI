"""
app.py
------
Career Compass AI - Main Flask Application

An AI-assisted career guidance platform for students. Students register,
build a profile, add their skills, and receive AI-generated career
recommendations complete with a confidence score, missing-skill gap
analysis, a learning roadmap, and suggested courses. The app also
includes a resume builder/uploader, dashboard statistics, and
recommendation history.

Run with:
    python app.py
"""

import os
import json
from functools import wraps
from datetime import datetime

from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, send_from_directory, abort
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from database import get_connection, init_db, DB_NAME
from recommendation import (
    generate_recommendations, profile_completion_percentage, get_courses_for_skills
)

# ----------------------------------------------------------------------
# APP CONFIGURATION
# ----------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
app.secret_key = os.environ.get("CAREER_COMPASS_SECRET_KEY", "career-compass-ai-dev-secret-key-2026")

app.config["UPLOAD_FOLDER"] = os.path.join(BASE_DIR, "uploads", "resumes")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB max upload
ALLOWED_RESUME_EXTENSIONS = {"pdf", "doc", "docx"}

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)


# ----------------------------------------------------------------------
# HELPERS
# ----------------------------------------------------------------------
def login_required(view_func):
    """Redirect to login if the user does not have an active session."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)
    return wrapped


def allowed_resume_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_RESUME_EXTENSIONS


def get_current_user():
    """Fetch the full user row for the logged-in user, or None."""
    if "user_id" not in session:
        return None
    conn = get_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    conn.close()
    return user


def get_profile(user_id):
    conn = get_connection()
    profile = conn.execute(
        "SELECT * FROM student_profiles WHERE user_id = ?", (user_id,)
    ).fetchone()
    conn.close()
    return profile


def get_user_skills(user_id):
    """Return dict {skill_name: proficiency}"""
    conn = get_connection()
    rows = conn.execute(
        "SELECT skill_name, proficiency FROM skills WHERE user_id = ?", (user_id,)
    ).fetchall()
    conn.close()
    return {row["skill_name"].lower(): row["proficiency"] for row in rows}


@app.context_processor
def inject_globals():
    """Make the current user's name available to every template (navbar)."""
    return {
        "current_user_name": session.get("user_name"),
        "current_year": datetime.now().year,
    }


# ----------------------------------------------------------------------
# AUTH ROUTES
# ----------------------------------------------------------------------
@app.route("/", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter both email and password.", "danger")
            return render_template("login.html")

        conn = get_connection()
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            flash(f"Welcome back, {user['name']}!", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid email or password. Please try again.", "danger")

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password:
            flash("All fields are required.", "danger")
            return render_template("register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        conn = get_connection()
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            conn.close()
            flash("An account with this email already exists. Please log in.", "danger")
            return redirect(url_for("login"))

        hashed_password = generate_password_hash(password)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
            (name, email, hashed_password)
        )
        conn.commit()
        conn.close()

        flash("Registration successful! Please log in to continue.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out successfully.", "success")
    return redirect(url_for("login"))


# ----------------------------------------------------------------------
# DASHBOARD
# ----------------------------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    user_id = session["user_id"]
    profile = get_profile(user_id)
    skills = get_user_skills(user_id)

    conn = get_connection()
    recommendation_count = conn.execute(
        "SELECT COUNT(*) FROM recommendations WHERE user_id = ?", (user_id,)
    ).fetchone()[0]

    latest_recommendation = conn.execute(
        "SELECT * FROM recommendations WHERE user_id = ? ORDER BY created_at DESC LIMIT 1",
        (user_id,)
    ).fetchone()

    resume_count = conn.execute(
        "SELECT COUNT(*) FROM resumes WHERE user_id = ?", (user_id,)
    ).fetchone()[0]
    conn.close()

    completion = profile_completion_percentage(profile, len(skills))
    avg_proficiency = round(sum(skills.values()) / len(skills), 1) if skills else 0

    return render_template(
        "dashboard.html",
        profile=profile,
        skills_count=len(skills),
        recommendation_count=recommendation_count,
        resume_count=resume_count,
        latest_recommendation=latest_recommendation,
        completion=completion,
        avg_proficiency=avg_proficiency,
    )


# ----------------------------------------------------------------------
# STUDENT PROFILE
# ----------------------------------------------------------------------
@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user_id = session["user_id"]

    if request.method == "POST":
        fullname = request.form.get("fullname", "").strip()
        age = request.form.get("age") or None
        phone = request.form.get("phone", "").strip()
        college = request.form.get("college", "").strip()
        degree = request.form.get("degree", "").strip()
        cgpa = request.form.get("cgpa") or None
        interests = request.form.get("interests", "").strip()
        bio = request.form.get("bio", "").strip()
        linkedin_url = request.form.get("linkedin_url", "").strip()
        github_url = request.form.get("github_url", "").strip()

        conn = get_connection()
        existing = conn.execute(
            "SELECT id FROM student_profiles WHERE user_id = ?", (user_id,)
        ).fetchone()

        if existing:
            conn.execute("""
                UPDATE student_profiles
                SET fullname=?, age=?, phone=?, college=?, degree=?, cgpa=?,
                    interests=?, bio=?, linkedin_url=?, github_url=?, updated_at=CURRENT_TIMESTAMP
                WHERE user_id=?
            """, (fullname, age, phone, college, degree, cgpa, interests, bio,
                  linkedin_url, github_url, user_id))
        else:
            conn.execute("""
                INSERT INTO student_profiles
                (user_id, fullname, age, phone, college, degree, cgpa, interests, bio, linkedin_url, github_url)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (user_id, fullname, age, phone, college, degree, cgpa, interests, bio,
                  linkedin_url, github_url))

        conn.commit()
        conn.close()

        flash("Profile saved successfully!", "success")
        return redirect(url_for("profile"))

    profile_data = get_profile(user_id)
    return render_template("profile.html", profile=profile_data)


# ----------------------------------------------------------------------
# SKILLS MANAGEMENT
# ----------------------------------------------------------------------
@app.route("/skills", methods=["GET", "POST"])
@login_required
def skills():
    user_id = session["user_id"]
    conn = get_connection()

    if request.method == "POST":
        skill_name = request.form.get("skill_name", "").strip()
        proficiency = request.form.get("proficiency", "50")

        if skill_name:
            try:
                proficiency = max(0, min(100, int(proficiency)))
            except ValueError:
                proficiency = 50

            existing = conn.execute(
                "SELECT id FROM skills WHERE user_id=? AND skill_name=?",
                (user_id, skill_name.lower())
            ).fetchone()

            if existing:
                conn.execute(
                    "UPDATE skills SET proficiency=? WHERE id=?",
                    (proficiency, existing["id"])
                )
                flash(f"Updated proficiency for '{skill_name}'.", "success")
            else:
                conn.execute(
                    "INSERT INTO skills (user_id, skill_name, proficiency) VALUES (?, ?, ?)",
                    (user_id, skill_name.lower(), proficiency)
                )
                flash(f"Added new skill: '{skill_name}'.", "success")

            conn.commit()
        else:
            flash("Skill name cannot be empty.", "danger")

        conn.close()
        return redirect(url_for("skills"))

    user_skills = conn.execute(
        "SELECT * FROM skills WHERE user_id=? ORDER BY proficiency DESC", (user_id,)
    ).fetchall()
    conn.close()

    return render_template("skills.html", skills=user_skills)


@app.route("/skills/delete/<int:skill_id>", methods=["POST"])
@login_required
def delete_skill(skill_id):
    user_id = session["user_id"]
    conn = get_connection()
    conn.execute("DELETE FROM skills WHERE id=? AND user_id=?", (skill_id, user_id))
    conn.commit()
    conn.close()
    flash("Skill removed.", "success")
    return redirect(url_for("skills"))


# ----------------------------------------------------------------------
# AI CAREER RECOMMENDATION
# ----------------------------------------------------------------------
@app.route("/career", methods=["GET", "POST"])
@login_required
def career():
    user_id = session["user_id"]
    profile_data = get_profile(user_id)
    user_skills = get_user_skills(user_id)

    recommendations = None

    if request.method == "POST":
        if not user_skills:
            flash("Please add at least one skill before generating a recommendation.", "warning")
            return redirect(url_for("skills"))

        degree = profile_data["degree"] if profile_data else ""
        cgpa = float(profile_data["cgpa"]) if profile_data and profile_data["cgpa"] else None
        interests = profile_data["interests"] if profile_data else ""

        recommendations = generate_recommendations(user_skills, degree, cgpa, interests, top_n=3)

        # Save the top recommendation to history
        if recommendations:
            top = recommendations[0]
            conn = get_connection()
            conn.execute("""
                INSERT INTO recommendations (user_id, career_title, confidence_score, missing_skills, roadmap)
                VALUES (?, ?, ?, ?, ?)
            """, (
                user_id, top["title"], top["confidence"],
                ", ".join(top["missing_skills"]), json.dumps(top["roadmap"])
            ))
            conn.commit()
            conn.close()

    return render_template(
        "career.html",
        recommendations=recommendations,
        has_skills=bool(user_skills),
        has_profile=bool(profile_data)
    )


# ----------------------------------------------------------------------
# ROADMAP (based on the most recent recommendation)
# ----------------------------------------------------------------------
@app.route("/roadmap")
@login_required
def roadmap():
    user_id = session["user_id"]
    conn = get_connection()
    latest = conn.execute(
        "SELECT * FROM recommendations WHERE user_id=? ORDER BY created_at DESC LIMIT 1",
        (user_id,)
    ).fetchone()
    conn.close()

    roadmap_steps = json.loads(latest["roadmap"]) if latest and latest["roadmap"] else []
    return render_template("roadmap.html", latest=latest, roadmap_steps=roadmap_steps)


# ----------------------------------------------------------------------
# RECOMMENDED COURSES
# ----------------------------------------------------------------------
@app.route("/courses")
@login_required
def courses():
    user_id = session["user_id"]
    user_skills = get_user_skills(user_id)

    conn = get_connection()
    latest = conn.execute(
        "SELECT * FROM recommendations WHERE user_id=? ORDER BY created_at DESC LIMIT 1",
        (user_id,)
    ).fetchone()

    missing_skills = []
    if latest and latest["missing_skills"]:
        missing_skills = [s.strip() for s in latest["missing_skills"].split(",") if s.strip()]

    cursor = conn.cursor()
    suggested_courses = get_courses_for_skills(missing_skills, cursor) if missing_skills else []

    # If the student has no recommendation yet, suggest courses for their current skills
    if not suggested_courses and user_skills:
        suggested_courses = get_courses_for_skills(list(user_skills.keys())[:5], cursor)

    conn.close()
    return render_template("courses.html", courses=suggested_courses, latest=latest)


# ----------------------------------------------------------------------
# RECOMMENDATION HISTORY
# ----------------------------------------------------------------------
@app.route("/history")
@login_required
def history():
    user_id = session["user_id"]
    conn = get_connection()
    records = conn.execute(
        "SELECT * FROM recommendations WHERE user_id=? ORDER BY created_at DESC", (user_id,)
    ).fetchall()
    conn.close()
    return render_template("history.html", records=records)


# ----------------------------------------------------------------------
# RESUME BUILDER + UPLOAD
# ----------------------------------------------------------------------
@app.route("/resume", methods=["GET", "POST"])
@login_required
def resume():
    user_id = session["user_id"]

    if request.method == "POST":
        resume_data = {
            "full_name": request.form.get("full_name", "").strip(),
            "email": request.form.get("email", "").strip(),
            "phone": request.form.get("phone", "").strip(),
            "summary": request.form.get("summary", "").strip(),
            "education": request.form.get("education", "").strip(),
            "experience": request.form.get("experience", "").strip(),
            "skills": request.form.get("skills", "").strip(),
            "projects": request.form.get("projects", "").strip(),
            "certifications": request.form.get("certifications", "").strip(),
        }

        conn = get_connection()
        conn.execute("""
            INSERT INTO resumes (user_id, resume_type, content)
            VALUES (?, 'generated', ?)
        """, (user_id, json.dumps(resume_data)))
        conn.commit()
        conn.close()

        flash("Resume generated and saved successfully!", "success")
        return redirect(url_for("resume"))

    conn = get_connection()
    saved_resumes = conn.execute(
        "SELECT * FROM resumes WHERE user_id=? ORDER BY created_at DESC", (user_id,)
    ).fetchall()
    conn.close()

    generated_resumes = []
    uploaded_resumes = []
    for r in saved_resumes:
        if r["resume_type"] == "generated":
            data = json.loads(r["content"]) if r["content"] else {}
            generated_resumes.append({"id": r["id"], "created_at": r["created_at"], "data": data})
        else:
            uploaded_resumes.append(r)

    return render_template(
        "resume.html",
        generated_resumes=generated_resumes,
        uploaded_resumes=uploaded_resumes
    )


@app.route("/resume/upload", methods=["POST"])
@login_required
def upload_resume():
    user_id = session["user_id"]

    if "resume_file" not in request.files:
        flash("No file selected.", "danger")
        return redirect(url_for("resume"))

    file = request.files["resume_file"]

    if file.filename == "":
        flash("No file selected.", "danger")
        return redirect(url_for("resume"))

    if not allowed_resume_file(file.filename):
        flash("Only PDF, DOC, and DOCX files are allowed.", "danger")
        return redirect(url_for("resume"))

    filename = secure_filename(file.filename)
    unique_name = f"user{user_id}_{int(datetime.now().timestamp())}_{filename}"
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], unique_name)
    file.save(filepath)

    conn = get_connection()
    conn.execute("""
        INSERT INTO resumes (user_id, resume_type, filename, filepath)
        VALUES (?, 'uploaded', ?, ?)
    """, (user_id, filename, unique_name))
    conn.commit()
    conn.close()

    flash("Resume uploaded successfully!", "success")
    return redirect(url_for("resume"))


@app.route("/resume/download/<int:resume_id>")
@login_required
def download_resume(resume_id):
    user_id = session["user_id"]
    conn = get_connection()
    record = conn.execute(
        "SELECT * FROM resumes WHERE id=? AND user_id=? AND resume_type='uploaded'",
        (resume_id, user_id)
    ).fetchone()
    conn.close()

    if not record:
        abort(404)

    return send_from_directory(
        app.config["UPLOAD_FOLDER"], record["filepath"], as_attachment=True,
        download_name=record["filename"]
    )


@app.route("/resume/delete/<int:resume_id>", methods=["POST"])
@login_required
def delete_resume(resume_id):
    user_id = session["user_id"]
    conn = get_connection()
    record = conn.execute(
        "SELECT * FROM resumes WHERE id=? AND user_id=?", (resume_id, user_id)
    ).fetchone()

    if record:
        if record["resume_type"] == "uploaded" and record["filepath"]:
            filepath = os.path.join(app.config["UPLOAD_FOLDER"], record["filepath"])
            if os.path.exists(filepath):
                os.remove(filepath)
        conn.execute("DELETE FROM resumes WHERE id=? AND user_id=?", (resume_id, user_id))
        conn.commit()
        flash("Resume deleted.", "success")

    conn.close()
    return redirect(url_for("resume"))


# ----------------------------------------------------------------------
# SETTINGS
# ----------------------------------------------------------------------
@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    user_id = session["user_id"]
    conn = get_connection()
    user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()

    if request.method == "POST":
        form_type = request.form.get("form_type")

        if form_type == "account":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()

            if name and email:
                duplicate = conn.execute(
                    "SELECT id FROM users WHERE email=? AND id != ?", (email, user_id)
                ).fetchone()
                if duplicate:
                    flash("That email is already used by another account.", "danger")
                else:
                    conn.execute("UPDATE users SET name=?, email=? WHERE id=?", (name, email, user_id))
                    conn.commit()
                    session["user_name"] = name
                    flash("Account details updated successfully.", "success")

        elif form_type == "password":
            current_password = request.form.get("current_password", "")
            new_password = request.form.get("new_password", "")
            confirm_new_password = request.form.get("confirm_new_password", "")

            if not check_password_hash(user["password"], current_password):
                flash("Current password is incorrect.", "danger")
            elif len(new_password) < 6:
                flash("New password must be at least 6 characters long.", "danger")
            elif new_password != confirm_new_password:
                flash("New passwords do not match.", "danger")
            else:
                hashed = generate_password_hash(new_password)
                conn.execute("UPDATE users SET password=? WHERE id=?", (hashed, user_id))
                conn.commit()
                flash("Password changed successfully.", "success")

        conn.close()
        return redirect(url_for("settings"))

    conn.close()
    return render_template("settings.html", user=user)


# ----------------------------------------------------------------------
# STATIC INFO PAGES
# ----------------------------------------------------------------------
@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        subject = request.form.get("subject", "").strip()
        message = request.form.get("message", "").strip()

        if not name or not email or not message:
            flash("Please fill in all required fields.", "danger")
        else:
            conn = get_connection()
            conn.execute("""
                INSERT INTO contact_messages (name, email, subject, message)
                VALUES (?, ?, ?, ?)
            """, (name, email, subject, message))
            conn.commit()
            conn.close()
            flash("Thank you for reaching out! We'll get back to you soon.", "success")
            return redirect(url_for("contact"))

    return render_template("contact.html")


# ----------------------------------------------------------------------
# ERROR HANDLERS
# ----------------------------------------------------------------------
@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(500)
def server_error(e):
    return render_template("500.html"), 500


# ----------------------------------------------------------------------
# APP ENTRY POINT
# ----------------------------------------------------------------------
if __name__ == "__main__":
    init_db()
    app.run(debug=True)
else:
    # Ensure the database exists even when imported (e.g. by a WSGI server)
    if not os.path.exists(DB_NAME):
        init_db()
