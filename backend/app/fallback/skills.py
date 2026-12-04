"""Rule-based skill dictionary: the safety net when the LLM is unavailable.

The shared core picks these names up automatically (keep them exactly as they are):
- `extract_skills_by_keyword(text)` is used by services/extraction.py when the LLM fails.
- `SYNONYMS` extends the alias table in services/matching.py::normalize().

Categories are the same ones the extraction prompts use; they become the domain
nodes of the recruiter skill graph. Nothing in this module may raise: it runs
exactly when something else has already gone wrong.
"""

from __future__ import annotations

import logging
import re

log = logging.getLogger("skillbridge.fallback")

CATEGORIES = (
    "Frontend", "Backend", "Mobile", "Cloud", "DevOps", "Data", "AI/ML", "Database",
    "Testing", "Security", "Design", "Management", "Soft Skill", "Other",
)

# Canonical display name -> category.
SKILLS: dict[str, str] = {
    # Languages (grouped by where they are mostly used)
    "JavaScript": "Frontend", "TypeScript": "Frontend", "HTML": "Frontend", "CSS": "Frontend",
    "Python": "Backend", "Java": "Backend", "C#": "Backend", "C++": "Backend", "C": "Backend",
    "Go": "Backend", "Rust": "Backend", "PHP": "Backend", "Ruby": "Backend", "Scala": "Backend",
    "Elixir": "Backend", "Kotlin": "Mobile", "Swift": "Mobile", "Objective-C": "Mobile", "Dart": "Mobile",
    "R": "Data", "MATLAB": "Data", "Bash": "DevOps", "PowerShell": "DevOps",
    # Frontend
    "React": "Frontend", "Angular": "Frontend", "Vue.js": "Frontend", "Next.js": "Frontend",
    "Nuxt.js": "Frontend", "Svelte": "Frontend", "Redux": "Frontend", "Tailwind CSS": "Frontend",
    "Bootstrap": "Frontend", "Sass": "Frontend", "jQuery": "Frontend", "Webpack": "Frontend",
    "Vite": "Frontend", "Storybook": "Frontend", "Web Accessibility": "Frontend", "Three.js": "Frontend",
    # Backend
    "Node.js": "Backend", "Express": "Backend", "NestJS": "Backend", "Django": "Backend",
    "Flask": "Backend", "FastAPI": "Backend", "Spring Boot": "Backend", "Spring": "Backend",
    ".NET": "Backend", "ASP.NET": "Backend", "Laravel": "Backend", "Ruby on Rails": "Backend",
    "REST API": "Backend", "GraphQL": "Backend", "gRPC": "Backend", "Microservices": "Backend",
    "WebSockets": "Backend", "RabbitMQ": "Backend", "Kafka": "Backend", "Celery": "Backend",
    # Mobile
    "React Native": "Mobile", "Flutter": "Mobile", "Android": "Mobile", "iOS": "Mobile",
    "SwiftUI": "Mobile", "Jetpack Compose": "Mobile", "Xamarin": "Mobile", "Ionic": "Mobile",
    # Cloud
    "AWS": "Cloud", "Azure": "Cloud", "GCP": "Cloud", "AWS Lambda": "Cloud", "Amazon S3": "Cloud",
    "Amazon EC2": "Cloud", "Serverless": "Cloud", "Firebase": "Cloud", "Heroku": "Cloud",
    "Vercel": "Cloud", "Cloudflare": "Cloud", "DigitalOcean": "Cloud",
    # DevOps
    "Docker": "DevOps", "Kubernetes": "DevOps", "Terraform": "DevOps", "Ansible": "DevOps",
    "Helm": "DevOps", "CI/CD": "DevOps", "Jenkins": "DevOps", "GitHub Actions": "DevOps",
    "GitLab CI": "DevOps", "Linux": "DevOps", "Nginx": "DevOps", "Git": "DevOps",
    "Prometheus": "DevOps", "Grafana": "DevOps", "ELK Stack": "DevOps", "Site Reliability Engineering": "DevOps",
    # Data
    "SQL": "Data", "Pandas": "Data", "NumPy": "Data", "Apache Spark": "Data", "Hadoop": "Data",
    "Airflow": "Data", "dbt": "Data", "ETL": "Data", "Data Warehousing": "Data", "Snowflake": "Data",
    "BigQuery": "Data", "Power BI": "Data", "Tableau": "Data", "Excel": "Data",
    "Data Analysis": "Data", "Data Visualization": "Data", "Statistics": "Data",
    # AI/ML
    "Machine Learning": "AI/ML", "Deep Learning": "AI/ML", "TensorFlow": "AI/ML", "PyTorch": "AI/ML",
    "scikit-learn": "AI/ML", "Keras": "AI/ML", "NLP": "AI/ML", "Computer Vision": "AI/ML",
    "LLM": "AI/ML", "Prompt Engineering": "AI/ML", "LangChain": "AI/ML", "Hugging Face": "AI/ML",
    "MLOps": "AI/ML", "OpenCV": "AI/ML", "RAG": "AI/ML",
    # Database
    "PostgreSQL": "Database", "MySQL": "Database", "SQL Server": "Database", "Oracle": "Database",
    "SQLite": "Database", "MongoDB": "Database", "Redis": "Database", "Elasticsearch": "Database",
    "Cassandra": "Database", "DynamoDB": "Database", "Neo4j": "Database", "Supabase": "Database",
    # Testing
    "Unit Testing": "Testing", "Jest": "Testing", "Pytest": "Testing", "JUnit": "Testing",
    "Selenium": "Testing", "Cypress": "Testing", "Playwright": "Testing", "Postman": "Testing",
    "Test Automation": "Testing", "TDD": "Testing", "Vitest": "Testing",
    # Security
    "OWASP": "Security", "OAuth": "Security", "JWT": "Security", "Penetration Testing": "Security",
    "Cryptography": "Security", "IAM": "Security", "Network Security": "Security",
    # Design
    "Figma": "Design", "Adobe XD": "Design", "Sketch": "Design", "Photoshop": "Design",
    "Illustrator": "Design", "UI Design": "Design", "UX Design": "Design", "Wireframing": "Design",
    "Prototyping": "Design", "User Research": "Design",
    # Management
    "Agile": "Management", "Scrum": "Management", "Kanban": "Management", "Jira": "Management",
    "Project Management": "Management", "Product Management": "Management",
    "Stakeholder Management": "Management", "Confluence": "Management",
    # Soft skills
    "Team Leadership": "Soft Skill", "Communication": "Soft Skill", "Mentoring": "Soft Skill",
    "Problem Solving": "Soft Skill", "Teamwork": "Soft Skill", "Time Management": "Soft Skill",
    "Critical Thinking": "Soft Skill", "Presentation": "Soft Skill", "Negotiation": "Soft Skill",
    "Adaptability": "Soft Skill",
    # Other
    "System Design": "Other", "Data Structures": "Other", "Algorithms": "Other",
    "Object-Oriented Programming": "Other", "Design Patterns": "Other", "Blockchain": "Other",
}

# Lowercase alias -> canonical name in SKILLS. Also extends matching.normalize().
SYNONYMS: dict[str, str] = {
    "js": "JavaScript", "ecmascript": "JavaScript", "es6": "JavaScript", "ts": "TypeScript",
    "html5": "HTML", "css3": "CSS", "golang": "Go", "c sharp": "C#", "cpp": "C++",
    "reactjs": "React", "react.js": "React", "react js": "React", "angularjs": "Angular",
    "vue": "Vue.js", "vuejs": "Vue.js", "nextjs": "Next.js", "nuxt": "Nuxt.js", "tailwind": "Tailwind CSS",
    "scss": "Sass", "threejs": "Three.js", "a11y": "Web Accessibility", "accessibility": "Web Accessibility",
    "node": "Node.js", "nodejs": "Node.js", "node js": "Node.js", "express.js": "Express", "expressjs": "Express",
    "nest.js": "NestJS", "spring framework": "Spring", "dotnet": ".NET", ".net core": ".NET",
    "asp.net core": "ASP.NET", "rails": "Ruby on Rails", "ror": "Ruby on Rails",
    "rest": "REST API", "restful api": "REST API", "restful apis": "REST API", "rest apis": "REST API",
    "microservice": "Microservices", "apache kafka": "Kafka",
    "rn": "React Native", "jetpack": "Jetpack Compose",
    "amazon web services": "AWS", "google cloud": "GCP", "google cloud platform": "GCP",
    "microsoft azure": "Azure", "lambda": "AWS Lambda", "s3": "Amazon S3", "ec2": "Amazon EC2",
    "k8s": "Kubernetes", "ci cd": "CI/CD", "cicd": "CI/CD", "continuous integration": "CI/CD",
    "github action": "GitHub Actions", "gitlab": "GitLab CI", "elk": "ELK Stack", "sre": "Site Reliability Engineering",
    "spark": "Apache Spark", "pyspark": "Apache Spark", "apache airflow": "Airflow", "powerbi": "Power BI",
    "ms excel": "Excel", "microsoft excel": "Excel", "data analytics": "Data Analysis",
    "ml": "Machine Learning", "dl": "Deep Learning", "sklearn": "scikit-learn",
    "natural language processing": "NLP", "large language models": "LLM", "llms": "LLM",
    "huggingface": "Hugging Face", "retrieval augmented generation": "RAG",
    "postgres": "PostgreSQL", "psql": "PostgreSQL", "mssql": "SQL Server", "ms sql": "SQL Server",
    "mongo": "MongoDB", "elastic": "Elasticsearch",
    "unit tests": "Unit Testing", "test driven development": "TDD", "automated testing": "Test Automation",
    "oauth2": "OAuth", "pen testing": "Penetration Testing", "pentesting": "Penetration Testing",
    "ui": "UI Design", "ux": "UX Design", "ui/ux": "UX Design", "user experience": "UX Design",
    "scrum master": "Scrum", "jira software": "Jira",
    "team lead": "Team Leadership", "leadership": "Team Leadership", "led a team": "Team Leadership",
    "team leadership": "Team Leadership", "communication skills": "Communication",
    "problem-solving": "Problem Solving", "oop": "Object-Oriented Programming",
    "object oriented programming": "Object-Oriented Programming",
}

# Skills that are also ordinary words or single letters: only match them as written
# ("Go", not "go"; "Spring", not "spring 2024"), so normal prose isn't read as a skill.
_CASE_SENSITIVE = {"Go", "R", "C", "Express", "Spring", "Excel", "Sketch", "Presentation", "Oracle", "Helm"}
_AMBIGUOUS_ALIASES = {"rn", "ui", "ux", "rest", "elastic", "lambda", "node", "spark", "jetpack", "ts", "dl", "ml"}


def _pattern(terms: list[str], flags: int) -> re.Pattern[str] | None:
    if not terms:
        return None
    alternation = "|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True))
    # (?<!\w) / (?!\w) instead of \b, so C++, C# and .NET match as whole words too.
    return re.compile(rf"(?<![\w.+#-])(?:{alternation})(?![\w+#]|-\w)", flags)


def _build() -> tuple[dict[str, str], re.Pattern[str] | None, re.Pattern[str] | None]:
    lookup: dict[str, str] = {}
    insensitive: list[str] = []
    sensitive: list[str] = []
    for name in SKILLS:
        if name in _CASE_SENSITIVE:
            sensitive.append(name)
            lookup[name] = name
        else:
            insensitive.append(name)
            lookup[name.lower()] = name
    for alias, canonical in SYNONYMS.items():
        if alias in _AMBIGUOUS_ALIASES:
            continue  # used by normalize(), but too noisy to search for in free text
        insensitive.append(alias)
        lookup.setdefault(alias, canonical)
    return lookup, _pattern(insensitive, re.IGNORECASE), _pattern(sensitive, 0)


_LOOKUP, _INSENSITIVE_RE, _SENSITIVE_RE = _build()


def extract_skills_by_keyword(text: str) -> list[str]:
    """Canonical skill names found in text (whole-word, case-insensitive, aliases included), no duplicates, in order found."""
    if not isinstance(text, str) or not text.strip():
        return []
    try:
        hits: list[tuple[int, str]] = []
        for pattern in (_INSENSITIVE_RE, _SENSITIVE_RE):
            if pattern is None:
                continue
            for m in pattern.finditer(text):
                token = m.group(0)
                canonical = _LOOKUP.get(token) or _LOOKUP.get(token.lower())
                if canonical:
                    hits.append((m.start(), canonical))
        hits.sort(key=lambda h: h[0])
        return list(dict.fromkeys(name for _, name in hits))
    except Exception:  # noqa: BLE001 - the fallback must never break a request
        log.exception("keyword skill extraction failed")
        return []


_category_index: dict[str, str] | None = None


def category_of(skill_name: str) -> str:
    """Category for a skill name (uses normalize() from app.services.matching), 'Other' if unknown."""
    global _category_index
    try:
        # Imported here, not at the top: matching.py imports SYNONYMS from this module.
        from app.services.matching import normalize

        if _category_index is None:
            _category_index = {normalize(name): cat for name, cat in SKILLS.items()}
        return _category_index.get(normalize(skill_name or ""), "Other")
    except Exception:  # noqa: BLE001
        return "Other"
