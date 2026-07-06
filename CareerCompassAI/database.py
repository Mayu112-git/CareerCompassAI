"""
database.py
------------
Handles all database setup for Career Compass AI.

Responsibilities:
    - Create the SQLite database and all required tables.
    - Seed the database with master data (careers + learning resources)
      the first time the application is run.

Run this file directly (``python database.py``) to (re)initialize the
database, or simply run ``python app.py`` -- app.py calls
``init_db()`` automatically on startup, so the database is always
created/upgraded before the server starts.
"""

import sqlite3
import os

DB_NAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "database.db")


def get_connection():
    """Return a new SQLite connection with foreign keys enabled."""
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create every table used by the application (if it does not exist)."""
    conn = get_connection()
    cursor = conn.cursor()

    # ---------------------------------------------------------------
    # USERS
    # ---------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ---------------------------------------------------------------
    # STUDENT PROFILES (1-to-1 with users)
    # ---------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS student_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE NOT NULL,
            fullname TEXT,
            age INTEGER,
            phone TEXT,
            college TEXT,
            degree TEXT,
            cgpa REAL,
            interests TEXT,
            bio TEXT,
            linkedin_url TEXT,
            github_url TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    # ---------------------------------------------------------------
    # SKILLS (many-to-1 with users)
    # ---------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            skill_name TEXT NOT NULL,
            proficiency INTEGER DEFAULT 50,
            added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            UNIQUE(user_id, skill_name)
        )
    """)

    # ---------------------------------------------------------------
    # CAREERS (master / reference data used by the recommendation engine)
    # ---------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS careers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT UNIQUE NOT NULL,
            category TEXT,
            description TEXT,
            required_skills TEXT,
            min_cgpa REAL DEFAULT 5.0,
            related_interests TEXT,
            avg_salary_range TEXT
        )
    """)

    # ---------------------------------------------------------------
    # RECOMMENDATIONS (history of every AI recommendation run)
    # ---------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS recommendations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            career_title TEXT NOT NULL,
            confidence_score REAL,
            missing_skills TEXT,
            roadmap TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    # ---------------------------------------------------------------
    # RESUMES (uploaded files + builder-generated resumes)
    # ---------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS resumes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            resume_type TEXT NOT NULL,          -- 'uploaded' or 'generated'
            filename TEXT,
            filepath TEXT,
            content TEXT,                        -- JSON payload for generated resumes
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    # ---------------------------------------------------------------
    # LEARNING RESOURCES (suggested courses per skill)
    # ---------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS learning_resources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            skill_name TEXT NOT NULL,
            title TEXT NOT NULL,
            provider TEXT,
            url TEXT,
            level TEXT
        )
    """)

    # ---------------------------------------------------------------
    # CONTACT MESSAGES (from the public "Contact Us" page)
    # ---------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS contact_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT,
            subject TEXT,
            message TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    _seed_careers(cursor)
    _seed_learning_resources(cursor)
    conn.commit()
    conn.close()
    print("Database initialized successfully.")


def _seed_careers(cursor):
    """Insert master career data if the table is empty."""
    cursor.execute("SELECT COUNT(*) FROM careers")
    if cursor.fetchone()[0] > 0:
        return

    careers = [
        ("Data Analyst", "Data & Analytics",
         "Collects, cleans and analyzes data to help organizations make better decisions.",
         "python,sql,excel,power bi,statistics", 6.0, "data,analytics,business", "4-9 LPA"),

        ("Data Scientist", "Data & Analytics",
         "Builds predictive models and extracts insights from large datasets using statistics and machine learning.",
         "python,machine learning,statistics,sql,pandas,numpy", 7.0, "data,ai,research,mathematics", "8-18 LPA"),

        ("Machine Learning Engineer", "Artificial Intelligence",
         "Designs, builds and deploys machine learning models into production systems.",
         "python,machine learning,deep learning,tensorflow,sql", 7.0, "ai,research,data", "9-20 LPA"),

        ("AI Engineer", "Artificial Intelligence",
         "Develops AI-driven applications, chatbots and intelligent automation systems.",
         "python,machine learning,deep learning,nlp,tensorflow", 7.0, "ai,automation,research", "9-20 LPA"),

        ("Python Developer", "Software Development",
         "Builds backend applications, APIs and automation scripts using Python.",
         "python,django,flask,sql,rest api", 5.5, "programming,backend,automation", "4-10 LPA"),

        ("Java Developer", "Software Development",
         "Develops enterprise applications and backend systems using Java technologies.",
         "java,spring boot,sql,oop,rest api", 5.5, "programming,backend,enterprise", "4-10 LPA"),

        ("Full Stack Web Developer", "Software Development",
         "Builds both the frontend and backend of web applications end-to-end.",
         "html,css,javascript,python,sql,react", 5.0, "programming,web,design", "5-12 LPA"),

        ("Frontend Web Developer", "Software Development",
         "Creates responsive, user-friendly interfaces for websites and web applications.",
         "html,css,javascript,react,bootstrap", 5.0, "design,web,ui/ux", "4-9 LPA"),

        ("Backend Developer", "Software Development",
         "Builds and maintains the server-side logic, databases and APIs of applications.",
         "python,sql,rest api,django,flask", 5.5, "programming,backend,databases", "5-11 LPA"),

        ("Business Intelligence Analyst", "Data & Analytics",
         "Turns raw business data into dashboards and reports that drive strategic decisions.",
         "power bi,sql,excel,data visualization,statistics", 5.5, "business,analytics,data", "5-11 LPA"),

        ("Database Administrator", "Infrastructure",
         "Manages, secures and optimizes an organization's databases.",
         "sql,database design,mysql,backup & recovery", 5.5, "databases,infrastructure", "5-11 LPA"),

        ("Cloud Engineer", "Infrastructure",
         "Designs, deploys and manages scalable applications on cloud platforms such as AWS/Azure.",
         "aws,linux,networking,docker,python", 6.0, "cloud,infrastructure,devops", "6-14 LPA"),

        ("DevOps Engineer", "Infrastructure",
         "Automates and streamlines software build, test and deployment pipelines.",
         "linux,docker,git,ci/cd,python", 6.0, "automation,cloud,infrastructure", "7-15 LPA"),

        ("Cybersecurity Analyst", "Security",
         "Protects systems and networks from cyber threats and security breaches.",
         "networking,linux,security,python,ethical hacking", 6.0, "security,networking,research", "6-14 LPA"),

        ("Mobile App Developer", "Software Development",
         "Designs and builds mobile applications for Android and iOS platforms.",
         "java,kotlin,flutter,android,ui/ux", 5.0, "programming,mobile,design", "5-11 LPA"),

        ("UI/UX Designer", "Design",
         "Designs intuitive and visually appealing user experiences for digital products.",
         "figma,ui/ux,html,css,design thinking", 5.0, "design,creativity,web", "4-10 LPA"),

        ("Software Test Engineer", "Software Development",
         "Ensures software quality through manual and automated testing.",
         "manual testing,selenium,sql,java,test automation", 5.0, "testing,programming,quality", "4-9 LPA"),

        ("Network Engineer", "Infrastructure",
         "Designs, implements and maintains computer networks for organizations.",
         "networking,linux,security,ccna", 5.0, "networking,infrastructure", "4-9 LPA"),

        ("Digital Marketing Analyst", "Business",
         "Uses data and analytics tools to optimize digital marketing campaigns.",
         "excel,sql,seo,google analytics,data visualization", 5.0, "marketing,business,analytics", "4-8 LPA"),

        ("Product Manager", "Business",
         "Bridges business, design and engineering to guide a product's strategy and roadmap.",
         "communication,sql,excel,data visualization,project management", 6.5, "business,strategy,leadership", "8-18 LPA"),
    ]

    cursor.executemany("""
        INSERT INTO careers (title, category, description, required_skills, min_cgpa, related_interests, avg_salary_range)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, careers)


def _seed_learning_resources(cursor):
    """Insert suggested learning resources per skill if the table is empty."""
    cursor.execute("SELECT COUNT(*) FROM learning_resources")
    if cursor.fetchone()[0] > 0:
        return

    resources = [
        ("python", "Python Programming Fundamentals", "Coursera", "https://www.coursera.org/", "Beginner"),
        ("python", "Intermediate Python for Developers", "Udemy", "https://www.udemy.com/", "Intermediate"),
        ("sql", "SQL for Data Analysis", "Coursera", "https://www.coursera.org/", "Beginner"),
        ("sql", "Advanced SQL Queries", "Udemy", "https://www.udemy.com/", "Intermediate"),
        ("excel", "Microsoft Excel - Data Analysis Essentials", "edX", "https://www.edx.org/", "Beginner"),
        ("power bi", "Power BI for Business Analytics", "Coursera", "https://www.coursera.org/", "Intermediate"),
        ("statistics", "Statistics and Probability", "Khan Academy", "https://www.khanacademy.org/", "Beginner"),
        ("machine learning", "Machine Learning Specialization", "Coursera", "https://www.coursera.org/", "Intermediate"),
        ("deep learning", "Deep Learning Specialization", "Coursera", "https://www.coursera.org/", "Advanced"),
        ("tensorflow", "TensorFlow Developer Certificate Prep", "Udemy", "https://www.udemy.com/", "Intermediate"),
        ("pandas", "Data Analysis with Pandas", "DataCamp", "https://www.datacamp.com/", "Beginner"),
        ("numpy", "Numerical Computing with NumPy", "DataCamp", "https://www.datacamp.com/", "Beginner"),
        ("nlp", "Natural Language Processing Basics", "Coursera", "https://www.coursera.org/", "Intermediate"),
        ("django", "Django Web Framework Bootcamp", "Udemy", "https://www.udemy.com/", "Intermediate"),
        ("flask", "Flask Web Development", "Udemy", "https://www.udemy.com/", "Beginner"),
        ("rest api", "Building REST APIs", "Udemy", "https://www.udemy.com/", "Intermediate"),
        ("java", "Java Programming Masterclass", "Udemy", "https://www.udemy.com/", "Beginner"),
        ("spring boot", "Spring Boot for Enterprise Apps", "Udemy", "https://www.udemy.com/", "Intermediate"),
        ("oop", "Object-Oriented Programming Concepts", "Coursera", "https://www.coursera.org/", "Beginner"),
        ("html", "HTML5 Fundamentals", "freeCodeCamp", "https://www.freecodecamp.org/", "Beginner"),
        ("css", "CSS3 and Responsive Design", "freeCodeCamp", "https://www.freecodecamp.org/", "Beginner"),
        ("javascript", "JavaScript Essentials", "freeCodeCamp", "https://www.freecodecamp.org/", "Beginner"),
        ("react", "React - The Complete Guide", "Udemy", "https://www.udemy.com/", "Intermediate"),
        ("bootstrap", "Responsive Web Design with Bootstrap", "Udemy", "https://www.udemy.com/", "Beginner"),
        ("data visualization", "Data Visualization Techniques", "Coursera", "https://www.coursera.org/", "Beginner"),
        ("database design", "Database Design Fundamentals", "edX", "https://www.edx.org/", "Beginner"),
        ("mysql", "MySQL for Developers", "Udemy", "https://www.udemy.com/", "Beginner"),
        ("backup & recovery", "Database Backup and Recovery Strategies", "Pluralsight", "https://www.pluralsight.com/", "Intermediate"),
        ("aws", "AWS Cloud Practitioner Essentials", "AWS Training", "https://aws.amazon.com/training/", "Beginner"),
        ("linux", "Linux Command Line Basics", "freeCodeCamp", "https://www.freecodecamp.org/", "Beginner"),
        ("networking", "Computer Networking Fundamentals", "Coursera", "https://www.coursera.org/", "Beginner"),
        ("docker", "Docker and Containerization", "Udemy", "https://www.udemy.com/", "Intermediate"),
        ("git", "Git and GitHub for Beginners", "freeCodeCamp", "https://www.freecodecamp.org/", "Beginner"),
        ("ci/cd", "CI/CD Pipelines with GitHub Actions", "Udemy", "https://www.udemy.com/", "Intermediate"),
        ("security", "Introduction to Cybersecurity", "Coursera", "https://www.coursera.org/", "Beginner"),
        ("ethical hacking", "Ethical Hacking Essentials", "Udemy", "https://www.udemy.com/", "Intermediate"),
        ("kotlin", "Kotlin for Android Development", "Udemy", "https://www.udemy.com/", "Intermediate"),
        ("flutter", "Flutter & Dart - Complete Guide", "Udemy", "https://www.udemy.com/", "Intermediate"),
        ("android", "Android App Development", "Udacity", "https://www.udacity.com/", "Intermediate"),
        ("figma", "UI Design with Figma", "Coursera", "https://www.coursera.org/", "Beginner"),
        ("ui/ux", "UI/UX Design Fundamentals", "Coursera", "https://www.coursera.org/", "Beginner"),
        ("design thinking", "Design Thinking Process", "edX", "https://www.edx.org/", "Beginner"),
        ("manual testing", "Software Testing Fundamentals", "Udemy", "https://www.udemy.com/", "Beginner"),
        ("selenium", "Selenium WebDriver Automation", "Udemy", "https://www.udemy.com/", "Intermediate"),
        ("test automation", "Test Automation Frameworks", "Udemy", "https://www.udemy.com/", "Intermediate"),
        ("ccna", "CCNA Networking Certification Prep", "Cisco Networking Academy", "https://www.netacad.com/", "Intermediate"),
        ("seo", "SEO Fundamentals", "HubSpot Academy", "https://academy.hubspot.com/", "Beginner"),
        ("google analytics", "Google Analytics for Beginners", "Google Skillshop", "https://skillshop.withgoogle.com/", "Beginner"),
        ("communication", "Business Communication Skills", "Coursera", "https://www.coursera.org/", "Beginner"),
        ("project management", "Project Management Basics", "Coursera", "https://www.coursera.org/", "Beginner"),
    ]

    cursor.executemany("""
        INSERT INTO learning_resources (skill_name, title, provider, url, level)
        VALUES (?, ?, ?, ?, ?)
    """, resources)


if __name__ == "__main__":
    init_db()
