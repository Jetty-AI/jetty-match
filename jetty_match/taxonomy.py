"""Standard lists: canonical skills, titles and fields, with the variants people write.

Matching goes through these lists, never through exact words, so "roadmap ownership",
"roadmaps" and "roadmapping" all become the skill "roadmapping", and "PM" becomes the
title "product manager" in the field "product". Extend the lists here; nothing else
needs to change.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

# canonical skill -> variants (lowercase). The canonical name is matched too.
SKILLS: Dict[str, List[str]] = {
    # languages and frameworks
    "python": ["py"], "java": [], "javascript": ["js", "ecmascript"], "typescript": ["ts"],
    "go": ["golang"], "r": [],  # matched by CASE_SENSITIVE below, since both are also common words
    "rust": [], "c++": ["cpp"], "c#": ["csharp", ".net", "dotnet"], "scala": [], "kotlin": [],
    "swift": [], "ruby": ["rails", "ruby on rails"], "php": [], "sql": ["t-sql", "pl/sql", "sql queries"],
    "react": ["react.js", "reactjs"], "node.js": ["nodejs", "node"],
    "django": [], "fastapi": [], "flask": [], "spring": ["spring boot"], "graphql": [],
    "rest api": ["rest apis", "restful", "api design", "apis", "web services"],
    "microservices": ["microservice", "service oriented", "distributed systems"],
    # infra and data
    "aws": ["amazon web services", "ec2", "s3", "lambda"], "gcp": ["google cloud", "bigquery"],
    "azure": [], "docker": ["containers", "containerization"], "kubernetes": ["k8s", "eks", "gke"],
    "terraform": ["infrastructure as code", "iac"], "ci/cd": ["continuous integration", "continuous delivery", "github actions", "jenkins"],
    "postgres": ["postgresql", "psql"], "mysql": [], "mongodb": ["mongo"], "redis": [],
    "kafka": ["event streaming", "pub/sub"], "spark": ["pyspark", "databricks"], "airflow": [],
    "snowflake": [], "dbt": [], "etl": ["data pipelines", "data pipeline", "elt"], "linux": ["unix"],
    "observability": ["monitoring", "datadog", "prometheus", "grafana"], "security": ["appsec", "infosec"],
    # data science and ml
    "machine learning": ["ml", "predictive modeling", "predictive models", "classification models", "gradient boosting", "xgboost", "scikit-learn", "sklearn"],
    "deep learning": ["neural networks", "neural network"], "nlp": ["natural language processing", "text classification"],
    "llm": ["llms", "large language models", "large language model", "generative ai", "genai", "gpt"],
    "pytorch": ["torch"], "tensorflow": ["keras"], "mlops": ["model deployment", "model serving", "feature store"],
    "statistics": ["statistical", "regression", "hypothesis testing", "causal inference", "bayesian"],
    "experimentation": ["a/b testing", "a/b tests", "ab testing", "a/b test", "split testing", "experimentation platform"],
    "data analysis": ["analytics", "data analytics", "analyzing data", "data analysis"],
    "data visualization": ["tableau", "looker", "power bi", "dashboards", "dashboard"],
    "excel": ["spreadsheets", "google sheets", "pivot tables"],
    # product and design
    "product management": ["product manager", "product owner", "product strategy", "product lifecycle"],
    "roadmapping": ["roadmap", "roadmaps", "roadmap ownership", "product roadmap"],
    "user research": ["customer interviews", "usability testing", "user interviews", "product discovery"],
    "stakeholder management": ["cross-functional", "cross functional", "stakeholders"],
    "agile": ["scrum", "kanban", "sprint planning"], "jira": [],
    "figma": ["sketch"], "prototyping": ["prototypes", "prototype", "wireframes", "wireframing"],
    "design systems": ["design system", "component library"], "interaction design": ["ux design", "ui design", "ux", "ui/ux"],
    # go to market
    "enterprise sales": ["enterprise accounts", "enterprise deals", "closing deals", "quota", "full-cycle sales", "full cycle sales", "new logo"],
    "saas sales": ["software sales", "selling saas"], "salesforce": ["sfdc"], "hubspot": [],
    "negotiation": ["negotiating", "contract negotiation"], "pipeline management": ["pipeline generation", "sales forecasting", "pipeline reviews"],
    "seo": ["search engine optimization"], "content marketing": ["content strategy"], "growth marketing": ["demand generation", "paid acquisition"],
    "customer success": ["account management", "renewals", "client success", "customer retention", "onboarding customers", "churn reduction"],
    # people and leadership
    "people management": ["managed a team", "direct reports", "hiring and mentoring", "managing engineers", "team lead", "led a team", "managed engineers", "performance reviews"],
    "mentoring": ["mentored", "mentor", "coaching"], "recruiting": ["talent acquisition"], "sourcing": [],
    # operations
    "inventory management": ["inventory control", "cycle counts", "cycle counting", "stock levels"],
    "warehouse operations": ["wms", "warehouse management system", "inbound", "outbound", "pick and pack", "picking", "fulfillment center"],
    "lean": ["six sigma", "kaizen", "continuous improvement", "5s", "value stream"],
    "workplace safety": ["osha", "lost-time", "safety committee", "safety program", "incident rate"],
    "workforce planning": ["labor planning", "staffing plans", "headcount planning", "shift scheduling", "headcount plan"],
    "operational metrics": ["productivity rates", "throughput", "on-time", "units per hour", "sla"],
    # people
    "employee relations": ["workplace investigations", "investigations", "conflict resolution", "er cases", "er case"],
    "performance management": ["performance reviews", "performance cycles", "calibration"],
    "compensation": ["comp cycles", "pay bands", "total rewards", "salary benchmarking", "merit cycle", "merit cycles"],
    "hris": ["workday hcm", "bamboohr", "rippling", "hr systems"],
    "talent development": ["learning and development", "career frameworks", "leadership development"],
    "organizational design": ["org design", "reorganization", "restructuring"],
    # finance and other
    "financial modeling": ["financial models", "dcf", "three-statement", "driver-based model", "unit economics"],
    "budgeting and forecasting": ["forecasting", "budgeting", "annual operating plan", "aop", "rolling forecast", "variance analysis", "budget vs actual"], "accounting": ["gaap"], "risk management": ["credit risk", "fraud"],
    "compliance": ["regulatory", "sox", "hipaa"],
}

# canonical title -> (field, variants). Seniority words are stripped before matching.
TITLES: Dict[str, Tuple[str, List[str]]] = {
    "software engineer": ("engineering", ["member of technical staff", "mts", "graduate engineer", "new grad engineer", "software engineer ii", "application developer", "software developer", "developer", "programmer", "swe", "software development engineer"]),
    "backend engineer": ("engineering", ["back-end engineer", "backend developer", "back end engineer", "server engineer"]),
    "frontend engineer": ("engineering", ["ui developer", "web developer", "javascript developer", "react developer", "front-end engineer", "frontend developer", "front end engineer", "ui engineer"]),
    "full stack engineer": ("engineering", ["fullstack engineer", "full-stack engineer", "full stack developer"]),
    "mobile engineer": ("engineering", ["ios engineer", "android engineer", "ios developer", "android developer"]),
    "devops engineer": ("engineering", ["reliability engineer", "production engineer", "systems engineer", "release engineer", "site reliability engineer", "sre", "platform engineer", "infrastructure engineer", "cloud engineer"]),
    "security engineer": ("engineering", ["application security engineer"]),
    "engineering manager": ("engineering_mgmt", ["head of platform", "head of infrastructure", "engineering lead", "tech lead manager", "development manager", "software engineering manager", "manager of engineering", "head of engineering", "director of engineering", "vp engineering", "vp of engineering", "cto"]),
    "machine learning engineer": ("ml", ["recommendations engineer", "search relevance engineer", "ml engineer", "ai engineer", "applied scientist", "research engineer", "mlops engineer"]),
    "data scientist": ("data", ["biostatistician", "epidemiologist", "quantitative researcher", "decision scientist", "data science manager", "research scientist", "quantitative analyst", "statistician"]),
    "head of data": ("data", ["head of analytics", "director of data", "director of analytics", "vp data", "vp of data",
                               "chief data officer", "analytics director", "data director"]),
    "ux researcher": ("design", ["design researcher", "user researcher", "user experience researcher", "research lead ux"]),
    "data engineer": ("data_eng", ["analytics engineer", "etl developer", "big data engineer"]),
    "data analyst": ("analytics", ["business intelligence associate", "bi associate", "operations analyst", "data analytics intern", "analytics intern", "junior analyst", "analytics specialist", "data specialist", "business analyst", "bi analyst", "business intelligence analyst", "reporting analyst", "insights analyst", "marketing analyst"]),
    "product manager": ("product", ["pm", "product owner", "group product manager", "director of product", "head of product", "vp product", "vp of product", "technical product manager", "cpo"]),
    "product designer": ("design", ["product design lead", "ux lead", "experience designer", "ux designer", "ui designer", "ux/ui designer", "interaction designer", "visual designer", "designer"]),
    "project manager": ("project", ["program manager", "technical program manager", "tpm", "delivery manager"]),
    "account executive": ("sales", ["sales executive", "enterprise account executive", "account manager", "sales representative", "sales manager", "vp sales", "vp of sales", "mid-market account executive", "commercial account executive"]),
    "sales development representative": ("sales_dev", ["business development representative", "bdr", "sdr", "sales development rep", "inside sales representative"]),
    "marketing manager": ("marketing", ["growth marketer", "marketing specialist", "content marketer", "brand manager", "demand generation manager", "seo specialist"]),
    "customer success manager": ("customer_success", ["technical account manager", "account manager, customer success", "client success lead", "customer success lead", "customer success specialist", "account success manager", "client partner", "customer success", "client success manager", "implementation manager"]),
    "recruiter": ("recruiting", ["technical recruiter", "talent acquisition", "sourcer", "talent partner"]),
    "operations manager": ("operations", ["fulfillment operations manager", "fulfillment manager", "warehouse manager", "site lead",
                                          "site manager", "area manager", "production manager", "distribution center manager",
                                          "logistics manager", "operations supervisor", "plant manager", "shift manager",
                                          "operations lead", "production supervisor", "general manager"]),
    "operations associate": ("operations", ["warehouse associate", "lead associate", "process assistant", "fulfillment associate",
                                            "material handler", "inventory associate"]),
    "hr business partner": ("people", ["people and culture advisor", "people & culture partner", "people and culture partner", "hr advisor", "people advisor", "chief people officer", "vp people", "vp of people", "people partner", "hrbp", "hr manager", "hr generalist", "people operations manager",
                                       "head of people", "hr director", "people lead", "employee relations manager",
                                       "human resources manager", "people business partner", "lead people partner"]),
    "financial analyst": ("finance", ["chief financial officer", "cfo", "vp finance", "vp of finance", "director of fp&a", "finance director", "head of finance", "business finance partner", "finance business partner", "controller", "fp&a manager", "financial planning analyst", "finance analyst", "fp&a lead", "fp&a analyst", "finance manager", "investment analyst"]),
    "accountant": ("finance", ["staff accountant", "auditor", "senior accountant"]),
}

# Fields close enough that a move between them is plausible.
ADJACENT = {
    frozenset({"engineering", "engineering_mgmt"}), frozenset({"engineering", "ml"}), frozenset({"engineering", "data_eng"}),
    frozenset({"data", "ml"}), frozenset({"data", "analytics"}), frozenset({"data", "data_eng"}), frozenset({"data_eng", "ml"}),
    frozenset({"product", "project"}), frozenset({"product", "design"}), frozenset({"sales", "customer_success"}),
    frozenset({"marketing", "sales"}), frozenset({"sales", "sales_dev"}), frozenset({"people", "recruiting"}),
    frozenset({"operations", "project"}), frozenset({"analytics", "finance"}),
}

# Skills that show a resume is about software work, used to tell a software PM from a
# physical-product PM, or a software account executive from a media seller.
SOFTWARE_CONTEXT = ["software", "saas", "app", "platform", "api", "apis", "cloud", "web", "mobile", "b2b software",
                    "engineering team", "engineers", "developers", "sprint", "feature", "features", "users", "fintech"]

# Skills that only exist in software work. Two of them used in real work count as software experience.
SOFTWARE_SKILLS = {"python", "java", "javascript", "typescript", "go", "rust", "c++", "c#", "scala", "kotlin", "swift",
                   "ruby", "php", "react", "node.js", "django", "fastapi", "flask", "spring", "graphql", "rest api",
                   "microservices", "aws", "gcp", "azure", "docker", "kubernetes", "terraform", "ci/cd", "postgres",
                   "mysql", "mongodb", "redis", "kafka", "jira", "figma", "salesforce", "saas sales"}

# The one definition of the two data fields, used by both readers' standard list and the model's instructions.
FIELD_DEFINITIONS = {
    "analytics": "reporting and analysis of business data: data analysts, BI and insights analysts",
    "data": "statistical modeling and data science: data scientists, statisticians, quantitative researchers",
}
FIELD_DEFINITIONS_TEXT = " ".join(f'"{k}" means {v}.' for k, v in FIELD_DEFINITIONS.items())

LEVELS = ["junior", "mid", "senior", "lead", "executive"]
LEVEL_WORDS = [
    ("executive", ["chief", "cto", "ceo", "cpo", "vp", "vice president", "head of", "svp", "evp"]),
    ("lead", ["staff", "principal", "lead", "director", "engineering manager", "group product manager", "manager of"]),
    ("senior", ["senior", "sr", "sr.", "iii", "iv"]),
    ("mid", ["ii", "intermediate", "mid-level", "mid level", "midlevel", "mid-senior"]),
    ("junior", ["junior", "jr", "jr.", "intern", "entry level", "entry-level", "associate", "graduate", "new grad", "new graduate", "recent graduate", "trainee", "apprentice", "entry"]),
]

_SUFFIX = r"(?:s|es|ing|ed|ping|ped|ming|ment)?"


def _pattern(term: str) -> str:
    esc = re.escape(term).replace(r"\ ", r"[\s\-]+")
    # allow simple inflections on the last word of plain alphabetic terms
    if re.search(r"[a-z]$", term) and len(term) > 3:
        esc += _SUFFIX
    return r"(?<![a-z0-9+#])" + esc + r"(?![a-z0-9+#])"


# Short names that are also common words: matched case-sensitively, as written in resumes.
CASE_SENSITIVE = {
    "go": re.compile(r"(?<![\w])(?:Go|Golang|golang)(?![\w-])"),
    "r": re.compile(r"(?<![\w&])(?:R|RStudio)(?![\w&.'-])"),
}


@lru_cache(maxsize=1)
def _skill_regex() -> List[Tuple[str, "re.Pattern[str]"]]:
    out = list(CASE_SENSITIVE.items())
    for canon, variants in SKILLS.items():
        if canon in CASE_SENSITIVE:
            continue
        terms = sorted({canon, *variants}, key=len, reverse=True)
        out.append((canon, re.compile("|".join(_pattern(t) for t in terms), re.I)))
    return out


@lru_cache(maxsize=1)
def _title_regex() -> List[Tuple[str, "re.Pattern[str]"]]:
    out = []
    for canon, (_, variants) in TITLES.items():
        terms = sorted({canon, *variants}, key=len, reverse=True)
        out.append((canon, re.compile("|".join(_pattern(t) for t in terms), re.I)))
    return out


def skill_lines(text: str) -> Dict[str, str]:
    """Each canonical skill mentioned in the text, with the line that mentions it."""
    out = {}
    for canon, rx in _skill_regex():
        m = rx.search(text)
        if m:
            end = text.find("\n", m.end())
            out[canon] = text[text.rfind("\n", 0, m.start()) + 1: end if end != -1 else len(text)].strip()
    return out


def skills_in(text: str) -> List[str]:
    """Canonical skills mentioned in the text."""
    return sorted(skill_lines(text))


def canonical_skill(term: str) -> str:
    """Map one written skill to the standard list; unknown terms are kept as written."""
    t = term.strip().lower()
    found = skills_in(t)
    return found[0] if len(found) == 1 else t


def titles_in(text: str) -> List[Tuple[int, str]]:
    """(position, canonical title) for every title found, in text order."""
    hits = []
    for canon, rx in _title_regex():
        for m in rx.finditer(text):
            hits.append((m.start(), canon))
    hits.sort()
    # drop a shorter title that sits inside a longer one at the same spot
    return hits


def field_of(title: Optional[str]) -> Optional[str]:
    return TITLES[title][0] if title in TITLES else None


def field_fit(job_field: Optional[str], cand_field: Optional[str]) -> float:
    if not job_field or not cand_field:
        return 0.5
    if job_field == cand_field:
        return 1.0
    return 0.4 if frozenset({job_field, cand_field}) in ADJACENT else 0.0


def level_in(text: str) -> Optional[str]:
    t = " " + text.lower() + " "
    for level, words in LEVEL_WORDS:
        for w in words:
            if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", t):
                return level
    return None


def level_rank(level: Optional[str]) -> Optional[int]:
    return LEVELS.index(level) if level in LEVELS else None


def level_from_years(years: Optional[float]) -> Optional[str]:
    if years is None:
        return None
    return "junior" if years < 2 else "mid" if years < 5 else "senior" if years < 9 else "lead"
