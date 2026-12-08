"""Write the synthetic sample data. Every person and company here is made up."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "jetty_match" / "sample_data"
NOTE = "SYNTHETIC SAMPLE RESUME. This person and these companies are fictional.\n"

R = [
    # id, name, title line, years, location, summary, skills
    ("r01", "Avery Quinn", "Senior Backend Engineer", 8, "Remote", "Built payment ledger services at a fintech startup (Fictopay). Led migration to Kubernetes.", "Python, Django, FastAPI, Postgres, Kafka, AWS, Docker, Kubernetes, REST API"),
    ("r02", "Jordan Lake", "Backend Engineer", 4, "New York", "Worked on lending platform APIs at a banking company (Example Bank).", "Python, Postgres, Redis, AWS, Docker, REST API"),
    ("r03", "Riley Moss", "Staff Software Engineer", 12, "San Francisco", "Owned trading systems for a fintech marketplace. Mentored engineers.", "Go, Python, Kafka, Postgres, Kubernetes, Terraform, AWS, CI/CD"),
    ("r04", "Casey Brook", "Software Engineer", 2, "Austin", "Junior engineer on an ecommerce checkout team.", "JavaScript, React, Node.js, MongoDB"),
    ("r05", "Morgan Vale", "Senior Backend Engineer", 7, "Remote", "Built healthcare claims APIs. Strong on reliability.", "Java, Spring, Postgres, AWS, Docker, Kafka"),
    ("r06", "Taylor Reed", "Frontend Engineer", 5, "Seattle", "Design systems and dashboards for a SaaS analytics product.", "TypeScript, React, GraphQL, Figma, CI/CD"),
    ("r07", "Drew Hart", "Senior Product Manager", 9, "New York", "Led payments and credit card products at a fintech company. Shipped an LLM support assistant (generative AI).", "Product Management, Roadmapping, A/B Testing, SQL, User Research, Stakeholder Management, LLM"),
    ("r08", "Sam Ellis", "Product Manager", 4, "Remote", "PM for a B2B SaaS subscription billing product.", "Product Management, Jira, Agile, SQL, User Research"),
    ("r09", "Parker Wynn", "Director of Product", 14, "Boston", "Head of product for a lending and banking app. Built ML credit risk features.", "Product Management, Roadmapping, Machine Learning, Risk Management, Stakeholder Management"),
    ("r10", "Jamie Cole", "Senior Product Manager", 7, "San Francisco", "Owned the marketplace search product at an ecommerce company.", "Product Management, A/B Testing, SQL, Roadmapping, User Research"),
    ("r11", "Rowan Shaw", "Product Designer", 6, "Remote", "Designed onboarding for a fintech payments app.", "Figma, User Research, A/B Testing"),
    ("r12", "Quinn Ash", "Senior Product Manager", 8, "London", "Built AI and machine learning features for a healthcare platform.", "Product Management, Machine Learning, LLM, Roadmapping, SQL"),
    ("r13", "Harper Lin", "Senior Data Scientist", 7, "Boston", "Built clinical risk models for a hospital network. Patient outcome prediction.", "Python, Machine Learning, Statistics, SQL, PyTorch, Data Analysis"),
    ("r14", "Emerson Kai", "Data Scientist", 3, "Remote", "Churn and pricing models at a SaaS company.", "Python, Machine Learning, SQL, Statistics, Tableau"),
    ("r15", "Logan Pierce", "Machine Learning Engineer", 6, "Seattle", "NLP and LLM pipelines for healthcare documents (EHR).", "Python, PyTorch, NLP, LLM, AWS, Docker, Machine Learning"),
    ("r16", "Skyler Dunn", "Data Analyst", 2, "Chicago", "Dashboards and reports for a retail company.", "SQL, Excel, Tableau, Data Analysis"),
    ("r17", "Reese Ortiz", "Data Engineer", 5, "Denver", "Pipelines for a logistics and supply chain company.", "Python, Spark, Airflow, Snowflake, dbt, SQL"),
    ("r18", "Blake Fenn", "Recruiter", 6, "Atlanta", "Full cycle technical recruiting at an HR tech company.", "Recruiting, Sourcing, Negotiation, Salesforce"),
    ("r19", "Hayden Cross", "Marketing Manager", 8, "Los Angeles", "Growth and SEO for an edtech learning platform.", "SEO, Content Marketing, Growth Marketing, HubSpot, A/B Testing"),
    ("r20", "Finley Grant", "Senior Data Scientist", 9, "Remote", "Statistics and experimentation lead at a fintech lending company. Some healthcare consulting.", "Python, Statistics, Machine Learning, SQL, A/B Testing, Spark"),
]

JOBS = {
    "j1_senior_backend_fintech": """Senior Backend Engineer
Fictional company: Ledgerly (fintech payments, Remote)
We are hiring a senior backend engineer to build payment and ledger services.
You have 6+ years building backend systems in Python with Postgres, Kafka, AWS and Docker.
Kubernetes and REST API design are a plus.
Must have: Python, Postgres
""",
    "j2_senior_pm_fintech_ai": """Senior Product Manager
Fictional company: Coinwise (fintech, New York or Remote)
Own our credit card and payments product. Bring AI and LLM features to customers.
You have 6+ years of product management with roadmapping, A/B testing, SQL and user research.
Must have: Product Management
""",
    "j3_data_scientist_health": """Senior Data Scientist
Fictional company: Wellspring Health (healthcare, Boston or Remote)
Build machine learning models that predict patient outcomes from clinical data.
You have 5+ years with Python, statistics, SQL and PyTorch.
Must have: Python, Machine Learning
""",
}

# Labeled relevant candidates per job (hand judged on the synthetic text).
LABELS = {
    "j1_senior_backend_fintech": ["r01", "r02", "r03", "r05"],
    "j2_senior_pm_fintech_ai": ["r07", "r09", "r10", "r12"],
    "j3_data_scientist_health": ["r13", "r15", "r20", "r14"],
}


def main() -> None:
    (ROOT / "resumes").mkdir(parents=True, exist_ok=True)
    (ROOT / "jobs").mkdir(parents=True, exist_ok=True)
    for rid, name, title, years, loc, summary, skills in R:
        used = [x.strip() for x in skills.split(",")]
        half = max(1, len(used) // 2)
        start = 2026 - years
        mid = start + years // 2
        text = (f"{name}\n{title}\n{loc}\n\n{NOTE}\nSummary: {years} years of experience. {summary}\n\n"
                f"Experience\n"
                f"Fictional Co {rid.upper()}, {title}, Jan {mid} - Present\n"
                f"- {summary} Day to day work used {', '.join(used[:half])}.\n"
                f"Example Corp, {title.replace('Senior ', '').replace('Staff ', '').replace('Director of', 'Manager,')}, "
                f"Jan {start} - Dec {mid - 1}\n"
                f"- Delivered projects using {', '.join(used[half:]) or used[0]}.\n\n"
                f"Skills: {skills}\n\nEducation: Bachelor of Science, Fictional State University\n")
        (ROOT / "resumes" / f"{rid}_{name.split()[0].lower()}.txt").write_text(text)
    for jid, text in JOBS.items():
        (ROOT / "jobs" / f"{jid}.txt").write_text(text + "\nSYNTHETIC SAMPLE JOB. This company is fictional.\n")
    import json
    (ROOT / "labels.json").write_text(json.dumps(LABELS, indent=2) + "\n")


if __name__ == "__main__":
    main()
