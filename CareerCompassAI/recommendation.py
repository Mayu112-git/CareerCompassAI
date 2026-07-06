"""
recommendation.py
------------------
The Career Compass AI recommendation engine.

This replaces the old, brittle if/elif skill-matching logic with a
weighted, multi-factor scoring model that considers:

    1. Skill match       (60%) - overlap between the student's skills
                                  (with proficiency) and each career's
                                  required skill set.
    2. Interest match     (25%) - overlap between the student's stated
                                  interests and the career's related
                                  interest tags.
    3. Academic fit       (15%) - how the student's CGPA compares with
                                  the minimum CGPA generally expected
                                  for that career.

For every career in the ``careers`` table a confidence score (0-100)
is produced. The top matches are returned along with:
    - the missing skills needed to strengthen that match
    - a step-by-step learning roadmap
    - suggested courses for each missing skill

No external ML libraries are required, keeping the project easy to
run with `python app.py`, while still being meaningfully smarter than
a simple keyword if/else chain.
"""

from database import get_connection


def _normalize(text):
    """Lowercase + strip a comma separated string into a clean list."""
    if not text:
        return []
    return [item.strip().lower() for item in text.split(",") if item.strip()]


def _skill_score(user_skills, required_skills):
    """
    user_skills: dict {skill_name_lower: proficiency (0-100)}
    required_skills: list of skill names (lower)

    Returns a 0..1 score representing how well the user's skills
    (weighted by proficiency) cover the required skill set.
    """
    if not required_skills:
        return 0.0

    total_possible = len(required_skills) * 100
    earned = 0
    for skill in required_skills:
        proficiency = user_skills.get(skill, 0)
        earned += proficiency

    return earned / total_possible if total_possible else 0.0


def _interest_score(user_interests, related_interests):
    if not related_interests:
        return 0.5  # neutral score when a career has no tagged interests
    matches = set(user_interests) & set(related_interests)
    return len(matches) / len(related_interests)


def _cgpa_score(user_cgpa, min_cgpa):
    if user_cgpa is None:
        return 0.5  # neutral if unknown
    if min_cgpa <= 0:
        return 1.0
    if user_cgpa >= min_cgpa:
        return 1.0
    ratio = user_cgpa / min_cgpa
    return max(0.0, min(ratio, 1.0))


def generate_recommendations(user_skills, degree, cgpa, interests, top_n=3):
    """
    Main entry point for the recommendation engine.

    Parameters
    ----------
    user_skills : dict  {skill_name: proficiency}
    degree      : str
    cgpa        : float or None
    interests   : str (comma separated)

    Returns
    -------
    list of dicts, sorted by confidence score descending, each containing:
        title, category, description, confidence, missing_skills,
        matched_skills, roadmap (list of str), courses (list of dict),
        avg_salary_range
    """
    user_skills_lower = {k.lower(): v for k, v in user_skills.items()}
    user_interests = _normalize(interests)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM careers")
    careers = cursor.fetchall()

    results = []
    for career in careers:
        required_skills = _normalize(career["required_skills"])
        related_interests = _normalize(career["related_interests"])

        s_score = _skill_score(user_skills_lower, required_skills)
        i_score = _interest_score(user_interests, related_interests)
        c_score = _cgpa_score(cgpa, career["min_cgpa"])

        final_score = (s_score * 0.60) + (i_score * 0.25) + (c_score * 0.15)
        confidence = round(final_score * 100, 1)

        matched_skills = [s for s in required_skills if user_skills_lower.get(s, 0) > 0]
        missing_skills = [s for s in required_skills if user_skills_lower.get(s, 0) == 0]

        results.append({
            "title": career["title"],
            "category": career["category"],
            "description": career["description"],
            "confidence": confidence,
            "matched_skills": matched_skills,
            "missing_skills": missing_skills,
            "avg_salary_range": career["avg_salary_range"],
        })

    results.sort(key=lambda x: x["confidence"], reverse=True)
    top_results = results[:top_n]

    # Attach roadmap + suggested courses to each top result
    for item in top_results:
        item["roadmap"] = build_roadmap(item["missing_skills"], item["matched_skills"])
        item["courses"] = get_courses_for_skills(item["missing_skills"][:5], cursor)

    conn.close()
    return top_results


def build_roadmap(missing_skills, matched_skills):
    """Generate a simple, readable step-by-step learning roadmap."""
    roadmap = []

    if matched_skills:
        roadmap.append(
            f"Strengthen your existing skills ({', '.join(matched_skills[:5])}) "
            "by building 1-2 real-world projects."
        )

    for i, skill in enumerate(missing_skills, start=1):
        roadmap.append(f"Step {i}: Learn {skill.title()} through an online course and a hands-on mini project.")

    roadmap.append("Build a portfolio project that combines your top skills.")
    roadmap.append("Prepare your resume and apply for internships or entry-level roles.")
    roadmap.append("Practice interview questions and mock technical rounds.")

    return roadmap


def get_courses_for_skills(skills, cursor=None):
    """Fetch up to 2 suggested courses per skill from learning_resources."""
    own_conn = False
    if cursor is None:
        conn = get_connection()
        cursor = conn.cursor()
        own_conn = True

    courses = []
    for skill in skills:
        cursor.execute(
            "SELECT title, provider, url, level FROM learning_resources WHERE skill_name = ? LIMIT 2",
            (skill,)
        )
        rows = cursor.fetchall()
        for row in rows:
            courses.append({
                "skill": skill,
                "title": row["title"],
                "provider": row["provider"],
                "url": row["url"],
                "level": row["level"],
            })

    if own_conn:
        cursor.connection.close()

    return courses


def profile_completion_percentage(profile_row, skills_count):
    """Return an integer 0-100 representing how complete a profile is."""
    if profile_row is None:
        return 10 if skills_count == 0 else 20

    fields = [
        profile_row["fullname"], profile_row["age"], profile_row["phone"],
        profile_row["college"], profile_row["degree"], profile_row["cgpa"],
        profile_row["interests"], profile_row["bio"], profile_row["linkedin_url"],
        profile_row["github_url"],
    ]
    filled = sum(1 for f in fields if f not in (None, "", 0))
    base_score = (filled / len(fields)) * 80  # profile fields worth 80%
    skill_score = min(skills_count, 5) / 5 * 20  # skills worth 20%
    return int(round(base_score + skill_score))
