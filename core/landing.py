"""
Search landing pages: /jobs/skill/<skill>/, /jobs/in/<city>/,
/jobs/skill/<skill>/in/<city>/, /jobs/remote/ and /jobs/skill/<skill>/remote/.

Each page targets a real search ("python jobs london", "remote react jobs")
and carries its own live statistics — job count, remote share, salary
range, top hiring companies, skills that appear alongside — so it is not
a thin copy of the search results. Pages with too few listings return 404
and are left out of the sitemap.
"""
from collections import Counter
from statistics import median

from django.core.cache import cache
from django.db.models import Count, Q

from jobs.models import Job

# slug -> (display label, JSON skill tags to match, case-insensitive)
SKILLS = {
    'python': ('Python', ['python']),
    'javascript': ('JavaScript', ['javascript']),
    'typescript': ('TypeScript', ['typescript']),
    'react': ('React', ['react']),
    'node-js': ('Node.js', ['node.js', 'nodejs']),
    'java': ('Java', ['java']),
    'go': ('Go', ['go', 'golang']),
    'rust': ('Rust', ['rust']),
    'c-plus-plus': ('C++', ['c++']),
    'c-sharp': ('C#', ['c#', '.net']),
    'kotlin': ('Kotlin', ['kotlin']),
    'swift': ('Swift', ['swift']),
    'php': ('PHP', ['php']),
    'ruby': ('Ruby', ['ruby', 'ruby on rails']),
    'sql': ('SQL', ['sql']),
    'postgresql': ('PostgreSQL', ['postgresql', 'postgres']),
    'aws': ('AWS', ['aws']),
    'azure': ('Azure', ['azure']),
    'gcp': ('Google Cloud', ['gcp', 'google cloud']),
    'kubernetes': ('Kubernetes', ['kubernetes', 'k8s']),
    'docker': ('Docker', ['docker']),
    'terraform': ('Terraform', ['terraform']),
    'kafka': ('Kafka', ['kafka']),
    'spring-boot': ('Spring Boot', ['spring boot', 'spring']),
    'machine-learning': ('Machine Learning', ['machine learning']),
    'llm': ('LLM & Generative AI', ['llm', 'generative ai']),
    'data-science': ('Data Science', ['data science']),
    'cybersecurity': ('Cybersecurity', ['cybersecurity']),
    'salesforce': ('Salesforce', ['salesforce']),
    'devops': ('DevOps', ['devops', 'ci/cd']),
}

# slug -> (display label, location substrings to match, case-insensitive)
CITIES = {
    'london': ('London', ['london']),
    'berlin': ('Berlin', ['berlin']),
    'paris': ('Paris', ['paris']),
    'munich': ('Munich', ['munich', 'münchen', 'muenchen']),
    'amsterdam': ('Amsterdam', ['amsterdam']),
    'hamburg': ('Hamburg', ['hamburg']),
    'zurich': ('Zurich', ['zurich', 'zürich']),
    'cologne': ('Cologne', ['cologne', 'köln']),
    'dusseldorf': ('Düsseldorf', ['düsseldorf', 'dusseldorf']),
    'frankfurt': ('Frankfurt', ['frankfurt']),
    'stuttgart': ('Stuttgart', ['stuttgart']),
    'utrecht': ('Utrecht', ['utrecht']),
    'rotterdam': ('Rotterdam', ['rotterdam']),
    'manchester': ('Manchester', ['manchester']),
    'bristol': ('Bristol', ['bristol']),
    'new-york': ('New York', ['new york']),
}

MIN_JOBS = 10          # below this a page is thin: 404 and no sitemap entry
LIST_SIZE = 30         # listings shown on each page
CACHE_TTL = 60 * 60 * 6


def _any_icontains(field, terms):
    q = Q()
    for t in terms:
        q |= Q(**{f'{field}__icontains': t})
    return q


def skill_q(slug):
    _, tags = SKILLS[slug]
    # skills is a JSON list; matching the quoted tag hits whole elements only
    return _any_icontains('skills', [f'"{t}"' for t in tags])


def city_q(slug):
    return _any_icontains('location', CITIES[slug][1])


REMOTE_Q = Q(remote_type='Remote') | Q(location__icontains='remote') | Q(location__icontains='anywhere')


def page_key(skill=None, city=None, remote=False):
    return f"landing:v2:{skill or '-'}:{city or '-'}:{int(remote)}"


def describe(skill=None, city=None, remote=False):
    """Human label pieces for a page."""
    skill_label = SKILLS[skill][0] if skill else None
    city_label = CITIES[city][0] if city else None
    parts = []
    if remote:
        parts.append('Remote')
    parts.append(f'{skill_label} Jobs' if skill_label else 'Tech Jobs')
    heading = ' '.join(parts)
    if city_label:
        heading += f' in {city_label}'
    return skill_label, city_label, heading


def _queryset(skill=None, city=None, remote=False):
    qs = Job.objects.all()
    if skill:
        qs = qs.filter(skill_q(skill))
    if city:
        qs = qs.filter(city_q(city))
    if remote:
        qs = qs.filter(REMOTE_Q)
    return qs


def build_page(skill=None, city=None, remote=False):
    """Stats + listings for one landing page, or None if it would be thin."""
    key = page_key(skill, city, remote)
    data = cache.get(key)
    if data is not None:
        return data or None

    qs = _queryset(skill, city, remote)
    total = qs.count()
    if total < MIN_JOBS:
        cache.set(key, {}, CACHE_TTL)
        return None

    remote_count = qs.filter(REMOTE_Q).count()
    hybrid_count = qs.filter(remote_type='Hybrid').count()

    salaries = [
        (lo + hi) / 2 if lo and hi else (lo or hi)
        for lo, hi in qs.filter(Q(salary_min_usd__isnull=False) | Q(salary_max_usd__isnull=False))
        .values_list('salary_min_usd', 'salary_max_usd')
    ]
    salaries = sorted(s for s in salaries if s and 10_000 <= s <= 600_000)
    salary = None
    if len(salaries) >= 5:
        salary = {
            'n': len(salaries),
            'median': int(round(median(salaries), -3)),
            'p25': int(round(salaries[len(salaries) // 4], -3)),
            'p75': int(round(salaries[(len(salaries) * 3) // 4], -3)),
        }

    top_companies = list(
        qs.exclude(company='').values('company').annotate(n=Count('id')).order_by('-n')[:8]
    )
    seniority = list(
        qs.exclude(seniority='Not Specified').values('seniority')
        .annotate(n=Count('id')).order_by('-n')[:4]
    )

    own_tags = set(SKILLS[skill][1]) if skill else set()
    co_skills = Counter()
    for tags in qs.exclude(skills=[]).values_list('skills', flat=True)[:4000]:
        for t in tags or []:
            t = str(t).strip()
            if t and t.lower() not in own_tags and t.lower() not in {'less', 'agile', 'git'}:
                co_skills[t] += 1
    top_co_skills = [s for s, _ in co_skills.most_common(10)]

    loc_counter = Counter()
    if not city:
        for loc in qs.values_list('location', flat=True)[:6000]:
            head = (loc or '').split(',')[0].replace('Remote —', '').strip()
            if head and head.lower() not in {'remote', 'not specified', 'remote job', 'homeoffice'}:
                loc_counter[head] += 1
    top_locations = [l for l, _ in loc_counter.most_common(8)]

    jobs = list(
        qs.order_by('-posted_at', '-quality_score')
        .only('id', 'title', 'company', 'location', 'posted_at', 'remote_type',
              'salary_min', 'salary_max', 'currency', 'seniority', 'skills')[:LIST_SIZE]
    )
    newest = jobs[0].posted_at if jobs else None

    data = {
        'total': total,
        'remote_pct': round(remote_count * 100 / total),
        'hybrid_pct': round(hybrid_count * 100 / total),
        'salary': salary,
        'top_companies': top_companies,
        'seniority': seniority,
        'co_skills': top_co_skills,
        'top_locations': top_locations,
        'jobs': jobs,
        'newest': newest,
    }
    cache.set(key, data, CACHE_TTL)
    return data


def page_counts():
    """Job counts for every landing page combination, cached. Used for the
    sitemap, the hub page and related-page links (only link pages that exist)."""
    key = 'landing:v2:counts'
    counts = cache.get(key)
    if counts is not None:
        return counts
    # One pass over the table instead of hundreds of COUNT queries. Matching
    # mirrors skill_q / city_q / REMOTE_Q (case-insensitive substring / tag).
    tag_to_skills = {}
    for s, (_, tags) in SKILLS.items():
        for t in tags:
            tag_to_skills.setdefault(t, set()).add(s)
    counts = Counter()
    rows = Job.objects.values_list('skills', 'location', 'remote_type').iterator(chunk_size=5000)
    for skills, location, remote_type in rows:
        loc = (location or '').lower()
        is_remote = remote_type == 'Remote' or 'remote' in loc or 'anywhere' in loc
        job_skills = set()
        for t in skills or []:
            job_skills |= tag_to_skills.get(str(t).strip().lower(), set())
        job_cities = [c for c, (_, subs) in CITIES.items() if any(x in loc for x in subs)]
        if is_remote:
            counts[(None, None, True)] += 1
        for c in job_cities:
            counts[(None, c, False)] += 1
        for s in job_skills:
            counts[(s, None, False)] += 1
            if is_remote:
                counts[(s, None, True)] += 1
            for c in job_cities:
                counts[(s, c, False)] += 1
    counts = dict(counts)
    cache.set(key, counts, CACHE_TTL)
    return counts


def live_pages():
    """(skill, city, remote, count) for every page that clears MIN_JOBS."""
    return [(s, c, r, n) for (s, c, r), n in page_counts().items() if n >= MIN_JOBS]


def links_for_job(job):
    """Landing-page links relevant to one job: its skills, its city, remote.
    Only pages that clear MIN_JOBS are returned."""
    from django.urls import reverse
    counts = page_counts()
    ok = lambda k: counts.get(k, 0) >= MIN_JOBS  # noqa: E731
    tag_to_slug = {t: slug for slug, (_, tags) in SKILLS.items() for t in tags}

    skill_urls = {}
    skill_slugs = []
    for name in job.skills or []:
        slug = tag_to_slug.get(str(name).strip().lower())
        if slug and ok((slug, None, False)):
            skill_urls[name] = reverse('jobs_skill', args=[slug])
            if slug not in skill_slugs:
                skill_slugs.append(slug)

    loc = (job.location or '').lower()
    city = next((c for c, (_, subs) in CITIES.items() if any(x in loc for x in subs)), None)
    city_url = reverse('jobs_city', args=[city]) if city and ok((None, city, False)) else None

    explore = []
    for slug in skill_slugs[:3]:
        if city and ok((slug, city, False)):
            explore.append((f'{SKILLS[slug][0]} jobs in {CITIES[city][0]}',
                            reverse('jobs_skill_city', args=[slug, city])))
        explore.append((f'{SKILLS[slug][0]} jobs', reverse('jobs_skill', args=[slug])))
        if ok((slug, None, True)):
            explore.append((f'Remote {SKILLS[slug][0]} jobs', reverse('jobs_skill_remote', args=[slug])))
    if city_url:
        explore.append((f'Tech jobs in {CITIES[city][0]}', city_url))
    explore.append(('All remote tech jobs', reverse('jobs_remote')))
    seen, uniq = set(), []
    for label, url in explore:
        if url not in seen:
            seen.add(url)
            uniq.append((label, url))
    return {'skill_urls': skill_urls, 'city_url': city_url, 'explore': uniq[:9]}
