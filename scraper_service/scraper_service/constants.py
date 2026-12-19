# scraper_service/scraper_service/constants.py

# 1. Expanded Tech Keywords (Languages, Frameworks, Cloud, Tools)
TECH_KEYWORDS = [
    # Languages
    "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "Go", "Rust", "Ruby", "PHP",
    "Swift", "Kotlin", "Dart", "Scala", "Elixir", "Haskell", "Lua", "Perl", "R", "Julia",
    "Bash", "Shell", "PowerShell", "SQL", "HTML", "CSS", "Sass", "Less",

    # Web Frameworks
    "Django", "Flask", "FastAPI", "React", "Angular", "Vue.js", "Next.js", "Nuxt.js",
    "Svelte", "Node.js", "Express", "NestJS", "Spring Boot", "ASP.NET", ".NET Core",
    "Laravel", "Symfony", "Ruby on Rails", "Phoenix", "jQuery", "Bootstrap", "Tailwind CSS",

    # Mobile
    "React Native", "Flutter", "Android", "iOS", "SwiftUI", "Jetpack Compose", "Xamarin", "Ionic",

    # Database & Storage
    "PostgreSQL", "MySQL", "MongoDB", "Redis", "Elasticsearch", "Cassandra", "MariaDB",
    "SQLite", "DynamoDB", "Cosmos DB", "Neo4j", "Oracle", "SQL Server", "Firebase", "Supabase",

    # Cloud & DevOps
    "AWS", "Azure", "GCP", "Google Cloud", "Docker", "Kubernetes", "Terraform", "Ansible",
    "Jenkins", "GitLab CI", "GitHub Actions", "CircleCI", "Travis CI", "Puppet", "Chef",
    "Prometheus", "Grafana", "Datadog", "New Relic", "Splunk", "ELK Stack", "Nginx", "Apache",

    # AI & Data
    "Machine Learning", "Deep Learning", "Data Science", "Artificial Intelligence", "NLP",
    "Computer Vision", "TensorFlow", "PyTorch", "Keras", "Scikit-learn", "Pandas", "NumPy",
    "Matplotlib", "Seaborn", "OpenCV", "Hugging Face", "LLM", "Generative AI", "Spark", "Hadoop",
    "Airflow", "Databricks", "Snowflake", "BigQuery", "Redshift", "Tableau", "Power BI",

    # Messaging & Streaming
    "Kafka", "RabbitMQ", "Celery", "ActiveMQ", "SQS", "Pub/Sub", "NATS",

    # Testing & Automation
    "Selenium", "Playwright", "Cypress", "Jest", "Pytest", "JUnit", "Mocha",
    "Scrapy", "Puppeteer",

    # Frontend Tooling
    "Vite", "Webpack", "Redux", "Zustand", "Remix", "Astro", "Storybook",
    "Deno", "Bun", "Electron",

    # AI Ecosystem (modern)
    "LangChain", "OpenAI", "Anthropic", "RAG", "MLOps", "Vector Database",
    "Pinecone", "Weaviate", "MLflow", "Kubeflow", "Ray", "ETL",

    # Blockchain & Games
    "Solidity", "Web3", "Blockchain", "Ethereum", "Unity", "Unreal Engine", "Godot",

    # Enterprise & Platforms
    "Salesforce", "SAP", "ServiceNow", "Shopify", "WordPress", "Magento", "Stripe",
    "Vercel", "Netlify", "Heroku", "DigitalOcean", "Cloudflare",

    # Tools & Concepts
    "Git", "GitHub", "GitLab", "Bitbucket", "Jira", "Confluence", "Slack", "Trello", "Asana",
    "Agile", "Scrum", "Kanban", "TDD", "BDD", "CI/CD", "REST API", "GraphQL", "gRPC",
    "WebSockets", "Microservices", "Serverless", "Linux", "Unix", "Ubuntu", "CentOS",
    "OAuth", "SSO", "Cybersecurity", "Penetration Testing", "SRE", "Observability",
    "OpenTelemetry", "Vault", "Istio", "Helm", "ArgoCD"
]

# 2. Negation Phrases (Phrases that indicate a skill is NOT required)
NEGATION_PATTERNS = [
    r"no experience",
    r"not required",
    r"not mandatory",
    r"no knowledge",
    r"don't need",
    r"without experience",
    r"no prior experience",
    r"is a plus",  # Often means "nice to have" but not strict requirement for the core role
    r"would be an asset",
    r"desirable but not",
    r"advantageous",
]

# 4. Salary Ignore Terms (Expanded)
SALARY_IGNORE_TERMS = [
    r"people", r"employees", r"staff", r"members", r"users", r"customers",
    r"clients", r"downloads", r"active users", r"followers", r"subscribers",
    r"locations", r"countries", r"cities", r"offices", r"branches",
    r"products", r"services", r"projects", r"applications",
    r"servers", r"nodes", r"requests", r"lines of code",
    r"registered users", r"students", r"graduates", r"partners",
    r"reviews", r"stars", r"companies", r"developers", r"businesses", r"merchants",

    # --- NEW: Time & Metric units to ignore ---
    r"hours", r"hour", r"hrs", r"days", r"day", r"weeks", r"week",
    r"months", r"month", r"years", r"year",
    r"shifts", r"calls", r"tickets", r"items", r"units"
]

SALARY_HINTS = [
    r"salary", r"salary range", r"compensation", r"remuneration",
    r"pay", r"yearly", r"annually", r"per year", r"per annum",
    r"base", r"package", r"ote", r"earnings",
    # Period hints (crucial for detecting '4000 per month')
    r"per month", r"monthly", r"/mo", r"p\.m\.",
    r"per hour", r"hourly", r"/hr", r"p\.h\.",
    r"per day", r"daily",
    # Common European wording (Arbeitnow carries NL/DE/FR/IT listings)
    r"salaris", r"maandsalaris", r"gehalt", r"jahresgehalt", r"salaire",
    r"r[ée]mun[ée]ration", r"retribuzione", r"ral", r"stipendio", r"brutto", r"bruto",
]

# Words just before a figure that make it a monthly amount
SALARY_MONTHLY_BEFORE = [
    r"monthly salary", r"maandsalaris", r"monatsgehalt", r"salaire mensuel",
    r"per month", r"stipendio mensile",
]

# 6. Period Multipliers (To convert everything to Annual)
SALARY_MULTIPLIERS = {
    'monthly': [r'per month', r'/\s*month', r'/\s*mo\b', r'monthly', r'p\.m\.',
                r'per maand', r'pro monat', r'im monat', r'par mois', r'al mese', r'mensuel'],
    'yearly': [r'per year', r'/\s*year', r'/\s*yr\b', r'yearly', r'annually', r'p\.a\.', r'per annum'],
    'hourly': [r'per hour', r'/\s*hour', r'/\s*hr\b', r'hourly', r'p\.h\.', r'an hour'],
    'daily': [r'per day', r'/\s*day', r'daily']
}

# 7. Skill aliases — source tags come in many spellings; map them onto the
# canonical names used in TECH_KEYWORDS so "golang", "Go" and "GO" all count
# as one skill. Keys must be lowercase.
SKILL_ALIASES = {
    "golang": "Go",
    "js": "JavaScript",
    "javascript es6": "JavaScript",
    "ts": "TypeScript",
    "node": "Node.js",
    "nodejs": "Node.js",
    "node js": "Node.js",
    "reactjs": "React",
    "react js": "React",
    "react.js": "React",
    "vue": "Vue.js",
    "vuejs": "Vue.js",
    "nextjs": "Next.js",
    "next": "Next.js",
    "nuxt": "Nuxt.js",
    "angularjs": "Angular",
    "postgres": "PostgreSQL",
    "postgre": "PostgreSQL",
    "psql": "PostgreSQL",
    "mongo": "MongoDB",
    "k8s": "Kubernetes",
    "kube": "Kubernetes",
    "amazon web services": "AWS",
    "google cloud platform": "GCP",
    "gcloud": "GCP",
    "ms azure": "Azure",
    "microsoft azure": "Azure",
    "c sharp": "C#",
    "csharp": "C#",
    "cpp": "C++",
    "c plus plus": "C++",
    "dotnet": ".NET Core",
    ".net": ".NET Core",
    "rails": "Ruby on Rails",
    "ror": "Ruby on Rails",
    "ml": "Machine Learning",
    "ai": "Artificial Intelligence",
    "artificial intelligence (ai)": "Artificial Intelligence",
    "large language models": "LLM",
    "llms": "LLM",
    "genai": "Generative AI",
    "gen ai": "Generative AI",
    "nlp (natural language processing)": "NLP",
    "natural language processing": "NLP",
    "sklearn": "Scikit-learn",
    "scikit learn": "Scikit-learn",
    "tf": "TensorFlow",
    "ci/cd pipelines": "CI/CD",
    "cicd": "CI/CD",
    "ci cd": "CI/CD",
    "restful api": "REST API",
    "restful apis": "REST API",
    "rest apis": "REST API",
    "rest": "REST API",
    "springboot": "Spring Boot",
    "spring": "Spring Boot",
    "tailwind": "Tailwind CSS",
    "tailwindcss": "Tailwind CSS",
    "es": "Elasticsearch",
    "elastic search": "Elasticsearch",
    "wp": "WordPress",
    "react-native": "React Native",
    "react native development": "React Native",
    "sre (site reliability engineering)": "SRE",
    "site reliability": "SRE",
    "devops engineer": "CI/CD",
    "gh actions": "GitHub Actions",
    "sass/scss": "Sass",
    "scss": "Sass",
}

# 8. Noise tags — generic source tags that are not skills; never store them.
# Lowercase, matched after alias resolution.
NOISE_TAGS = {
    "dev", "developer", "development", "engineer", "engineering", "software",
    "software development", "tech", "technology", "it", "digital nomad",
    "remote", "remote work", "work from home", "wfh", "hybrid", "onsite",
    "full time", "full-time", "part time", "part-time", "contract",
    "freelance", "internship", "job", "jobs", "career", "careers", "hiring",
    "urgent", "startup", "senior", "junior", "mid", "lead", "manager",
    "english", "german", "french", "spanish", "benefits", "equity", "401k",
    "health insurance", "salary", "competitive salary", "other", "misc",
    "non tech", "non-tech", "web", "backend", "back-end", "back end",
    "frontend", "front-end", "front end", "full stack", "fullstack",
    "full-stack", "code", "coding", "computer science", "team player",
    "communication", "growth", "flexible hours", "apply now",
}

# 9. Title noise — decorations recruiters add to titles that carry no signal.
# Applied in order by clean_title().
TITLE_NOISE_PATTERNS = [
    r'\((?:m/f/d|f/m/d|w/m/d|m/w/d|m/f/x|f/m/x|m/w/x|w/m/x|all genders?|h/f|f/h)\)',
    r'\b(?:m/f/d|f/m/d|w/m/d|m/w/d|m/f/x|f/m/x)\b',
    r'\((?:remote|100%\s*remote|fully\s*remote|hybrid|on-?site)[^)]*\)',
    r'\[(?:remote|hybrid|on-?site|hiring)[^\]]*\]',
    r'(?:^|\s)[-–—|/]\s*(?:100%\s*)?remote\s*$',
    r'^\s*(?:urgent|hiring|now hiring|hot)\s*[:!-]\s*',
    r'[\U0001F300-\U0001FAFF☀-➿️]',  # emoji & dingbats
]

# 10. Work-model detection (remote / hybrid / on-site)
HYBRID_PATTERNS = [r'\bhybrid\b', r'\bhybride?s?\b',
                   r'\d\s*(?:-\s*\d\s*)?days?\s+(?:a|per)?\s*(?:week\s+)?(?:in|at|from)\s+(?:the\s+|our\s+)?office',
                   r'\bhome[- ]?office\b', r'\bmobiles? arbeiten\b', r'\bt[ée]l[ée]travail\b',
                   r'\bthuiswerk\w*', r'\bremote[- ]friendly\b', r'\bflexible (?:working|work) (?:model|location)\b']
ONSITE_PATTERNS = [r'\bon-?site\b', r'\bin-?office\b', r'\bin person\b', r'\brelocation required\b',
                   r'\bvor ort\b', r'\bsur site\b', r'\bpr[ée]sentiel\b', r'\boffice[- ]based\b',
                   r'\bfully on-?site\b', r'\b5 days (?:a|per) week (?:in|at) (?:the )?office\b']
REMOTE_PATTERNS = [r'\bremote\b', r'\bwork from home\b', r'\bwork from anywhere\b',
                   r'\bdistributed team\b', r'\btelecommute\b', r'\bwfh\b', r'\bremote[- ]first\b',
                   r'\bfully remote\b', r'\b100\s?% remote\b', r'\bfull remote\b']

# 11. Employment-type detection
# Title patterns: any mention is trusted. Order = priority.
EMPLOYMENT_PATTERNS = {
    'Internship': [r'\binternship\b', r'\bintern\b', r'\bworking student\b', r'\bwerkstudent\w*',
                   r'\bpraktik\w*', r'\bstagiaire\b', r'\bstage\b', r'\balternan\w*', r'\bco-?op\b',
                   r'\btrainee\b', r'\bausbildung\b', r'\bapprentice\w*'],
    'Freelance': [r'\bfreelanc\w*', r'\bself-?employed\b', r'\bfreiberuf\w*', r'\bselbstst[äa]ndig\w*'],
    'Contract': [r'\bcontract(?:or)?\b', r'\bfixed[- ]term\b', r'\bb2b\b', r'\btemporary\b', r'\btemp\b',
                 r'\b\d+[- ]months? contract\b', r'\bcdd\b', r'\binterim\b', r'(?<!un)befristet'],
    'Part-time': [r'\bpart[- ]time\b', r'\bteilzeit\b', r'\bminijob\b', r'\btemps partiel\b', r'\bdeeltijd\b'],
    'Full-time': [r'\bfull[- ]time\b', r'\bpermanent\b', r'\bunbefristet\w*', r'\bvollzeit\b', r'\bcdi\b',
                  r'\bfestanstellung\b', r'\bvoltijd\b', r'\btemps plein\b'],
}

# Description patterns: a body text mentions "contract", "intern" or
# "freelance" in passing ("employment contract", "our interns"), so only
# phrases that describe THIS role count, and full-time is checked first.
EMPLOYMENT_DESC_PATTERNS = [
    ('Internship', [r'\b(?:this|the|an?|paid|summer|\d+[- ]months?) internship\b', r'\binternship (?:position|role)\b',
                    r'\bwerkstudent\w*', r'\bworking student\b', r'\bpflichtpraktikum\b']),
    ('Full-time', [r'\bfull[- ]time\b', r'\bpermanent (?:position|role|contract|employment)\b', r'\bvollzeit\b',
                   r'\bunbefristet\w*', r'\bfestanstellung\b', r'\bcdi\b', r'\b40 hours\b']),
    ('Part-time', [r'\bpart[- ]time\b', r'\bteilzeit\b', r'\bdeeltijd\b', r'\b(?:20|24|30) hours per week\b']),
    ('Contract', [r'\bcontract(?:or)? (?:role|position|basis|assignment|opportunity)\b', r'\bfixed[- ]term\b',
                  r'\b\d+[- ]months? (?:contract|assignment|project)\b', r'\bb2b contract\b', r'\bcdd\b',
                  r'\bcontract length\b', r'(?<!un)befristet']),
    ('Freelance', [r'\bfreelance (?:role|position|basis|project|opportunity)\b', r'\bas a freelancer\b',
                   r'\bfreiberuflich\b']),
]

# Seniority from the title. Ordered: the first level whose pattern matches
# wins, so "Junior Marketing Manager" is Junior and "Senior Art Director"
# is Lead. Plain "manager" is deliberately NOT a level: a Social Media
# Manager is not a lead role.
SENIORITY_TITLE_RULES = [
    ('Junior', [r'\bjunior\b', r'\bjr\b\.?', r'\bentry[- ]level\b', r'\bgraduate\b', r'\bnew grad\b',
                r'\btrainee\b', r'\bapprentice\w*', r'\bintern(?:ship)?\b', r'\bwerkstudent\w*',
                r'\bworking student\b', r'\bpraktik\w*', r'\bausbildung\b', r'\bazubi\b', r'\bstagiaire\b',
                r'\balternan\w*', r'^associate\b', r'\bassociate (?:software|engineer|developer|data|product manager)\b',
                r'\b(?:engineer|developer) i\b(?!\w)', r'\blevel 1\b']),
    ('Lead', [r'\blead\b', r'\bprincipal\b', r'\bhead of\b', r'\bdirector\b', r'\bvp\b', r'\bvice president\b',
              r'\bchief\b', r'\bc[tio]o\b', r'\bciso\b', r'\bfounding\b', r'\bdistinguished\b', r'\bfellow\b',
              r'\barchitect\b', r'\bteam ?lead\w*', r'\bteamleit\w*', r'\bleiter\w*', r'\bleitung\b',
              r'\b(?:engineering|development|software|technical|it) manager\b',
              r'\bstaff (?:software|engineer|data|machine|ml|product|designer|scientist|developer|security|site|backend|frontend|full)']),
    ('Senior', [r'\bsenior\b', r'\bsr\b\.?', r'\bsnr\b', r'\bexpert\b', r'\b(?:engineer|developer|scientist) (?:iii|iv|3|4)\b',
                r'\bmember of technical staff\b']),
    ('Mid-Level', [r'\bmid[- ]?level\b', r'\bmid[- ]senior\b', r'\bmedior\b', r'\bintermediate\b',
                   r'\b(?:engineer|developer|scientist|analyst) (?:ii|2)\b']),
]

# Explicit level phrases in a description ("this is a senior-level role")
SENIORITY_DESC_RULES = [
    ('Junior', [r'\bentry[- ]level (?:role|position|job)\b', r'\bjunior[- ]level\b', r'\bno (?:prior )?experience (?:is )?required\b',
                r'\bberufseinsteiger\w*', r'\bgraduates? welcome\b']),
    ('Mid-Level', [r'\bmid[- ]level (?:role|position|engineer|developer)\b']),
    ('Senior', [r'\bsenior[- ]level\b', r'\bseasoned (?:engineer|developer|professional)\b']),
]

# "5+ years of experience", "3-5 years of professional experience",
# "mindestens 3 Jahre Berufserfahrung", "2 ans d'expérience"
EXPERIENCE_YEARS_PATTERN = (
    r'(?<![\d.,])(\d{1,2})\s*(?:\+|plus)?\s*(?:(?:-|–|to|bis|à|a)\s*(\d{1,2})\s*\+?\s*)?'
    r'(?:years?|yrs?|jahre?n?|ans|años|jaar|anni)\b'
    r'(?:\s+(?:of\s+|de\s+)?(?:[\w/&+.-]+\s+){0,5}?)?\s*'
    r"(?:experience|exp\b|berufserfahrung|erfahrung|d['’]exp[ée]rience|exp[ée]rience|experiencia|ervaring|esperienza)"
)

# Visa sponsorship / relocation offered (negated phrases are rejected)
VISA_POSITIVE_PATTERNS = [
    r'\bvisa sponsorship\b', r'\bsponsor(?:ship)? (?:of )?(?:your |a |work |the )?(?:work )?visas?\b',
    r'\bwe (?:can|will|do|are able to) sponsor\b', r'\bvisa (?:support|assistance|and relocation)\b',
    r'\brelocation (?:and visa )?(?:support|assistance|package)\b', r'\bh-?1b (?:sponsorship|transfer)\b',
    r'\bblue card\b', r'\bwork permit (?:support|assistance|sponsorship)\b',
]
VISA_NEGATION_PATTERN = (
    r"\b(?:no|not|unable to|cannot|can't|can ?not|don't|do not|won't|will not|without|neither|nor|unfortunately)\b"
    r"[^.!?\n]{0,60}$"
)

# Language detection: tiny stop-word lists are plenty to tell the major
# job-posting languages apart.
LANGUAGE_STOPWORDS = {
    'en': {'the', 'and', 'you', 'with', 'for', 'our', 'will', 'are', 'your', 'this', 'that', 'have', 'we'},
    'de': {'und', 'die', 'der', 'mit', 'für', 'wir', 'sie', 'ist', 'das', 'eine', 'auf', 'bei', 'dein', 'deine', 'ihre'},
    'fr': {'et', 'les', 'des', 'pour', 'vous', 'une', 'avec', 'dans', 'est', 'nous', 'sur', 'vos', 'votre'},
    'nl': {'en', 'het', 'een', 'van', 'voor', 'met', 'wij', 'je', 'jouw', 'zijn', 'bij', 'ons', 'onze'},
    'es': {'y', 'los', 'las', 'para', 'con', 'una', 'del', 'por', 'que', 'tu', 'nuestro', 'sus', 'como'},
    'it': {'e', 'il', 'per', 'con', 'una', 'della', 'che', 'del', 'sono', 'nel', 'nostro', 'gli'},
    'pt': {'e', 'os', 'para', 'com', 'uma', 'você', 'que', 'dos', 'nossa', 'nosso', 'são', 'das'},
    'pl': {'i', 'w', 'na', 'z', 'do', 'się', 'jest', 'oraz', 'dla', 'nas', 'od', 'będzie'},
}
LANGUAGE_NAMES = {'en': 'English', 'de': 'German', 'fr': 'French', 'nl': 'Dutch', 'es': 'Spanish',
                  'it': 'Italian', 'pt': 'Portuguese', 'pl': 'Polish'}

# 12. Role categories — ordered: first match on the title wins, then skills
# vote. Patterns are regexes tested against the lowercase title.
ROLE_CATEGORY_TITLE_RULES = [
    ("DevOps & SRE", [r'devops', r'\bsre\b', r'site reliability', r'platform engineer',
                      r'infrastructure engineer', r'cloud (?:engineer|architect|platform|ops)', r'devsecops',
                      r'\bmlops\b', r'kubernetes', r'release engineer', r'build engineer', r'systems? engineer']),
    ("Data & ML", [r'\bdata\b(?! ?cent(?:er|re)| ?entry)', r'machine learning', r'\bml\b', r'\bai\b', r'deep learning', r'\bdaten\w*',
                   r'analytics', r'(?:data|business|bi|product|reporting|insights?|quantitative|marketing|web) analyst',
                   r'business intelligence', r'\bbi\b', r'\bnlp\b', r'computer vision', r'research scientist',
                   r'applied scientist', r'\bllm', r'\bgenai\b', r'statistician', r'\bquant\b']),
    ("Security", [r'security (?:engineer|analyst|architect|specialist|consultant|operations)', r'penetration', r'pentest',
                  r'appsec', r'infosec', r'\bsoc\b', r'cyber', r'it[- ]sicherheit', r'informationssicherheit',
                  r'\biam\b', r'identity (?:and|&) access', r'security$', r'^security']),
    ("QA & Testing", [r'\bqa\b', r'quality assurance', r'\btest(?:er|ing)?\b', r'automation engineer',
                      r'\bsdet\b', r'software quality', r'\bqs\b']),
    ("Embedded & Hardware", [r'embedded', r'firmware', r'hardware', r'\biot\b', r'robotics', r'\bfpga\b',
                             r'electronics', r'\basic\b', r'\bplc\b', r'\bscada\b', r'\bautosar\b']),
    ("Blockchain", [r'blockchain', r'web3', r'solidity', r'smart contract', r'\bcrypto\b', r'\bdefi\b']),
    ("Mobile", [r'\bios\b', r'android', r'mobile (?:engineer|developer|app)', r'flutter', r'react native',
                r'\bswift\b', r'\bkotlin\b']),
    ("Frontend", [r'front[- ]?end', r'\bui (?:developer|engineer)\b', r'react (?:developer|engineer)',
                  r'angular (?:developer|engineer)', r'\bvue', r'web designer', r'javascript (?:developer|engineer)',
                  r'typescript (?:developer|engineer)', r'design (?:system|engineer)']),
    ("Backend", [r'back[- ]?end', r'\bapi\b', r'\b(?:python|java|php|ruby|golang|go|scala|elixir|rust|c\+\+|c#|\.net|node(?:\.?js)?|django|rails|spring|kotlin) (?:developer|engineer|entwickler|programmer)\b',
                 r'\b(?:entwickler|d[ée]veloppeur|desarrollador|ontwikkelaar)\w* (?:java|python|php|\.net|c#|backend)\b',
                 r'golang', r'\.net', r'\bjava\b', r'\bphp\b', r'distributed systems', r'database (?:engineer|administrator)', r'\bdba\b']),
    ("Full-Stack", [r'full[- ]?stack', r'web developer', r'software engineer', r'software developer',
                    r'software engineering', r'\bswe\b', r'\bprogrammer\b', r'programmierer', r'softwareentwickl\w*',
                    r'entwickler', r'd[ée]veloppeur', r'desarrollador', r'ontwikkelaar', r'\bdeveloper\b', r'\bcoder\b',
                    r'member of technical staff', r'application engineer', r'solutions? engineer', r'forward deployed',
                    r'informatiker']),
    ("Design", [r'designer', r'\bux\b', r'\bui/ux\b', r'product design', r'art director', r'creative director',
                r'illustrator', r'\bmotion\b', r'user research']),
    ("Product & Management", [r'product (?:manager|owner|lead|director|management|ops|operations)', r'\bpm\b',
                              r'head of (?:product|engineering|technology|architecture|software|platform|it\b|development)',
                              r'(?:director|vp|vice president)\b[^,|]*\b(?:engineering|technology|architecture|technical|software|platform|product|development)',
                              r'project manager', r'program(?:me)? manager', r'scrum master', r'agile coach',
                              r'engineering manager', r'delivery manager', r'\bcto\b', r'\bcio\b',
                              r'(?:it|technical|technology) (?:director|manager|lead)', r'projektleit\w*',
                              r'projektmanager', r'chef de projet']),
    ("IT & Support", [r'\bit[- ]support', r'helpdesk', r'help desk', r'service desk', r'desktop support',
                      r'system ?administrator', r'sysadmin', r'systemadministrat\w*', r'\bit[- ]specialist',
                      r'it[- ]supporter', r'fachinformatiker', r'network (?:engineer|administrator|technician)',
                      r'netzwerk', r'\bit[- ](?:consultant|berater|administrator|technician|engineer|manager|operations)',
                      r'\bsap\b', r'\berp\b', r'salesforce (?:admin|developer|consultant)', r'technical support',
                      r'support engineer', r'it-?administrator', r'\bit\b']),
    ("Sales & Marketing", [r'\bsales\b', r'account (?:executive|manager|director)', r'business development',
                           r'\bsdr\b', r'\bbdr\b', r'marketing', r'\bseo\b', r'\bsem\b', r'\bppc\b', r'growth',
                           r'content', r'copywriter', r'social media', r'communications?', r'\bpr\b',
                           r'brand', r'vertrieb\w*', r'außendienst', r'partnerships?', r'go-to-market', r'\bgtm\b',
                           r'demand gen', r'community manager', r'solutions? consultant', r'pre-?sales']),
    ("Customer Success", [r'customer (?:success|support|service|experience|care|operations)', r'client (?:success|services)',
                          r'support (?:specialist|agent|representative|associate)', r'kundenservice', r'kundenbetreuer',
                          r'onboarding (?:specialist|manager)', r'implementation (?:specialist|manager|consultant)']),
    ("Business & Operations", [r'operations', r'\bfinance\b', r'financial', r'accountant', r'accounting', r'controller',
                               r'controlling', r'buchhalt\w*', r'\bhr\b', r'human resources', r'recruit\w*',
                               r'talent', r'people (?:partner|operations|team)', r'personal\w*', r'legal', r'counsel',
                               r'compliance', r'paralegal', r'office manager', r'executive assistant', r'assistant',
                               r'payroll', r'procurement', r'einkauf', r'strategy', r'consultant', r'berater',
                               r'chief of staff', r'risk', r'audit', r'treasury', r'tax', r'business analyst']),
]

# Categories kept from general-purpose job boards (Arbeitnow, Himalayas):
# the business categories are only kept there when the posting is clearly
# technical (several tech skills). Company career boards keep everything.
TECH_CATEGORIES = {
    "DevOps & SRE", "Data & ML", "Security", "QA & Testing", "Embedded & Hardware", "Blockchain",
    "Mobile", "Frontend", "Backend", "Full-Stack", "Design", "Product & Management", "IT & Support",
}

# Titles that are technical whatever their category: engineers, developers,
# architects, scientists, technical writers (in a few languages)
TECH_TITLE_PATTERN = (
    r'\b(?:engineer\w*|ingenieur\w*|ing[ée]nieur\w*|ingeniero|developer|entwickler\w*|d[ée]veloppeur\w*|'
    r'architect\w*|architekt\w*|scientist|programmer|technical writer|technische[rn]? redakteur\w*|'
    r'informatik\w*|informaticien\w*)\b'
)

# Skills that strongly indicate a category — used when the title is generic.
ROLE_CATEGORY_SKILL_HINTS = {
    "DevOps & SRE": {"Kubernetes", "Terraform", "Ansible", "Docker", "Jenkins", "Prometheus",
                     "Grafana", "Helm", "ArgoCD", "SRE", "Istio", "Vault", "CI/CD"},
    "Data & ML": {"Machine Learning", "Deep Learning", "TensorFlow", "PyTorch", "Pandas",
                  "NumPy", "Scikit-learn", "Data Science", "Spark", "Airflow", "Databricks",
                  "Snowflake", "BigQuery", "NLP", "LLM", "Tableau", "Power BI"},
    "Frontend": {"React", "Angular", "Vue.js", "Next.js", "Svelte", "Tailwind CSS", "CSS",
                 "Sass", "Redux", "Vite", "Webpack"},
    "Backend": {"Django", "Flask", "FastAPI", "Spring Boot", "Laravel", "Ruby on Rails",
                "NestJS", "Express", "ASP.NET", ".NET Core", "Phoenix", "gRPC"},
    "Mobile": {"Flutter", "React Native", "SwiftUI", "Jetpack Compose", "Android", "iOS",
               "Kotlin", "Swift"},
    "QA & Testing": {"Selenium", "Playwright", "Cypress", "Pytest", "Jest", "JUnit"},
    "Blockchain": {"Solidity", "Web3", "Ethereum", "Blockchain"},
}

# 13. Fixed reference rates for cross-currency comparison. These are
# deliberately static (updated with releases): the goal is comparable
# magnitudes for sorting/analytics, not exchange-rate precision.
CURRENCY_TO_USD = {
    "USD": 1.0,
    "EUR": 1.09,
    "GBP": 1.27,
    "BGN": 0.56,
    "AUD": 0.66,
    "CAD": 0.73,
    "CHF": 1.13,
    "PLN": 0.25,
    "SEK": 0.095,
    "NOK": 0.093,
    "DKK": 0.146,
    "INR": 0.012,
    "JPY": 0.0067,
}

# 14. Description boilerplate headings — summaries should skip past these to
# the first sentence that says something about the actual role.
SUMMARY_BOILERPLATE_PATTERNS = [
    r'^about (?:us|the (?:company|team|role|job|position)|[\w\s&.,-]{2,40})[:\s]*$',
    r'^(?:who|what) we (?:are|do)[:\s]*$',
    r'^(?:the )?(?:role|position|opportunity|company|team)[:\s]*$',
    r'^job (?:description|summary|overview)[:\s]*$',
    r'^(?:overview|description|summary|introduction)[:\s]*$',
    r'^headquarters?[:\s]', r'^url[:\s]', r'^location[:\s]',
]

# 15. Skill names that are also everyday English words. Extracted from prose
# only when the surrounding text looks technical — otherwise German listings
# saying 'das "Go" geben' or English ones saying "ready to go" get tagged
# with the Go language (this actually happened: 154 of 1,066 jobs).
AMBIGUOUS_PROSE_SKILLS = {
    "go", "r", "c", "dart", "shell", "ray", "spark", "chef", "puppet",
    "express", "unity", "rust", "flask",
}

# Words that mark a context window as "technical" for the check above.
TECH_CONTEXT_PATTERN = (
    r'develop|engineer|program|language|backend|frontend|full.?stack|'
    r'microservice|framework|experience|proficien|knowledge|stack|coding|'
    r'\bcode\b|\bapi\b|\bsdk\b|written in|database|server|script|'
    r'kubernetes|docker|cloud|distributed|concurren'
)
