import re

# Canonical skill name -> other spellings. The canonical name always matches too.
SKILL_ALIASES: dict[str, tuple[str, ...]] = {
    # Programming languages
    "Python": ("Python3",),
    "Java": (),
    "JavaScript": ("JS", "ES6"),
    "TypeScript": ("TS",),
    "C": (),
    "C++": ("CPP", "C++11", "C++14", "C++17", "C++20"),
    "C#": ("C Sharp",),
    "Go": ("Golang",),
    "Rust": (),
    "Ruby": (),
    "PHP": (),
    "Kotlin": (),
    "Swift": (),
    "Objective-C": (),
    "Scala": (),
    "R": (),
    "MATLAB": (),
    "Bash": ("Shell Scripting",),
    "PowerShell": (),
    "SQL": (),
    # Backend
    "FastAPI": (),
    "Django": (),
    "Flask": (),
    "Spring": ("Spring Boot", "SpringBoot"),
    "Node.js": ("NodeJS", "Node"),
    "Express": ("Express.js", "ExpressJS"),
    "NestJS": ("Nest.js",),
    "Ruby on Rails": ("Rails",),
    "Laravel": (),
    ".NET": ("ASP.NET", ".NET Core", "ASP.NET Core", "dotnet"),
    "REST API": ("REST APIs", "RESTful API", "RESTful APIs", "RESTful", "REST"),
    "GraphQL": (),
    "gRPC": (),
    "Microservices": ("Microservice",),
    # Frontend
    "HTML": ("HTML5",),
    "CSS": ("CSS3",),
    "Sass": ("SCSS",),
    "React": ("React.js", "ReactJS"),
    "React Native": (),
    "Angular": ("AngularJS",),
    "Vue.js": ("VueJS", "Vue"),
    "Next.js": ("NextJS",),
    "Svelte": (),
    "Redux": (),
    "Tailwind CSS": ("Tailwind", "TailwindCSS"),
    "Bootstrap": (),
    # Databases and messaging
    "Postgres": ("PostgreSQL",),
    "MySQL": (),
    "SQLite": (),
    "SQL Server": ("MSSQL", "MS SQL"),
    "Oracle Database": ("Oracle DB",),
    "MongoDB": ("Mongo",),
    "Redis": (),
    "Cassandra": (),
    "DynamoDB": (),
    "Elasticsearch": ("Elastic Search",),
    "Firebase": (),
    "NoSQL": (),
    "Kafka": (),
    "RabbitMQ": (),
    # Cloud and DevOps
    "AWS": ("Amazon Web Services",),
    "Azure": (),
    "Google Cloud": ("GCP", "Google Cloud Platform"),
    "Docker": (),
    "Kubernetes": ("K8s",),
    "Terraform": (),
    "Ansible": (),
    "Jenkins": (),
    "GitHub Actions": (),
    "GitLab": ("GitLab CI",),
    "CI/CD": (
        "CICD",
        "Continuous Integration",
        "Continuous Delivery",
        "Continuous Deployment",
    ),
    "Linux": (),
    "Nginx": (),
    "Prometheus": (),
    "Grafana": (),
    # AI and machine learning
    "Machine Learning": ("ML",),
    "Deep Learning": (),
    "Artificial Intelligence": ("AI",),
    "Natural Language Processing": ("NLP",),
    "Computer Vision": (),
    "Generative AI": ("GenAI", "Gen AI"),
    "Large Language Models": ("Large Language Model", "LLM", "LLMs"),
    "PyTorch": (),
    "TensorFlow": (),
    "Keras": (),
    "Scikit-learn": ("sklearn",),
    "Hugging Face": ("HuggingFace",),
    "LangChain": (),
    "OpenCV": (),
    # Data analysis
    "Pandas": (),
    "NumPy": (),
    "Matplotlib": (),
    "Data Analysis": ("Data Analytics",),
    "Data Visualization": ("Data Visualisation",),
    "Statistics": (),
    "Excel": ("Microsoft Excel", "MS Excel"),
    "Power BI": ("PowerBI",),
    "Tableau": (),
    "Spark": ("Apache Spark", "PySpark"),
    "Hadoop": (),
    "Airflow": (),
    "ETL": (),
    # Engineering tools and practices
    "Git": (),
    "GitHub": (),
    "Jira": (),
    "Postman": (),
    "Figma": (),
    "Pytest": (),
    "JUnit": (),
    "Selenium": (),
    "Unit Testing": ("Unit Tests",),
    "Data Structures": (),
    "Algorithms": (),
    "Object-Oriented Programming": ("OOP",),
    "Agile": (),
    "Scrum": (),
    # Professional skills
    "Communication": (),
    "Leadership": (),
    "Teamwork": ("Team Player",),
    "Problem Solving": (),
    "Project Management": (),
}

# These are also everyday words or letters, so they only match as written here.
CASE_SENSITIVE_TERMS = {
    "C",
    "Excel",
    "Express",
    "Go",
    "Node",
    "R",
    "REST",
    "Rails",
    "Rust",
    "Spark",
    "Spring",
    "Swift",
}

# "C-level", "R&D" and "Go-to-market" are not programming languages.
SHORT_NAMES = {"C", "Go", "R"}


def _normalize(term: str) -> str:
    return re.sub(r"[\s-]+", " ", term).lower()


def _term_pattern(term: str) -> str:
    # Accept spaces, hyphens and line breaks between words ("problem-solving").
    pattern = r"[\s-]+".join(re.escape(word) for word in re.split(r"[\s-]+", term))
    if term in SHORT_NAMES:
        pattern += r"(?![-&]\w)"
    if term in CASE_SENSITIVE_TERMS:
        pattern = f"(?-i:{pattern})"
    return pattern


CANONICAL_NAMES = {
    _normalize(term): name
    for name, aliases in SKILL_ALIASES.items()
    for term in (name, *aliases)
}


def _build_skill_regex() -> re.Pattern[str]:
    terms = {
        term for name, aliases in SKILL_ALIASES.items() for term in (name, *aliases)
    }
    # Longest first, so "React Native" is not read as "React".
    alternatives = "|".join(
        _term_pattern(term) for term in sorted(terms, key=lambda t: (-len(t), t))
    )
    # "+" and "#" count as word characters to keep C, C++ and C# apart.
    # The last lookahead skips links such as github.com/name.
    return re.compile(
        rf"(?<![\w+#])(?:{alternatives})(?![\w+#])(?!\.(?:com|io|org)\b)",
        re.IGNORECASE,
    )


SKILL_REGEX = _build_skill_regex()


def extract_skills(text: str) -> set[str]:
    return {
        CANONICAL_NAMES[_normalize(match.group())]
        for match in SKILL_REGEX.finditer(text)
    }
