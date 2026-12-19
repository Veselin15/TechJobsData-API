"""
Resume match: paste a CV (or a list of skills) and get open jobs ranked by
how well they fit.

Pure keyword matching against the skills vocabulary the scraper already
extracts, so it costs nothing per request and the CV text is never stored:
it is read, matched and discarded within the request.
"""
import re
from collections import Counter

from django.core.cache import cache
from django.db.models import Q

from jobs.models import Job

MAX_TEXT = 20_000
CANDIDATES = 4000
RESULTS = 30

_SENIORITY_HINTS = [
    ('Principal', r'\bprincipal\b'),
    ('Lead', r'\b(tech lead|team lead|lead (engineer|developer))\b'),
    ('Senior', r'\b(senior|sr\.?)\b'),
    ('Junior', r'\b(junior|jr\.?|graduate|entry[- ]level|intern(ship)?)\b'),
]
_YEARS = re.compile(r'(\d{1,2})\+?\s*(?:years|yrs)', re.I)
_GENERIC = {'less', 'agile', 'git', 'go', 'r', 'c', 'english', 'communication', 'rest'}


def vocabulary():
    """Skill tags seen in at least 15 listings, lowercase -> display form."""
    vocab = cache.get('resume:v1:vocab')
    if vocab is not None:
        return vocab
    counter, display = Counter(), {}
    for tags in Job.objects.exclude(skills=[]).values_list('skills', flat=True).iterator(chunk_size=5000):
        for t in tags or []:
            t = str(t).strip()
            if 1 < len(t) <= 40:
                counter[t.lower()] += 1
                display.setdefault(t.lower(), t)
    vocab = {k: display[k] for k, n in counter.items() if n >= 15}
    cache.set('resume:v1:vocab', vocab, 60 * 60 * 12)
    return vocab


def _pattern(term):
    # word-ish boundaries that still work for c++, c#, node.js, ci/cd
    return re.compile(r'(?<![\w+#.])' + re.escape(term) + r'(?![\w+#])', re.I)


def extract(text):
    """Skills, seniority guess and years of experience found in the text."""
    text = (text or '')[:MAX_TEXT]
    low = text.lower()
    vocab = vocabulary()
    found = Counter()
    first = {}
    for key, label in vocab.items():
        if key in _GENERIC and key not in ('go', 'rest'):
            continue
        if key == 'go':
            hits = len(re.findall(r'\bgolang\b|\bgo (developer|engineer|programming)\b', low))
        elif key in low:
            hits = len(_pattern(key).findall(text))
        else:
            hits = 0
        if hits:
            found[label] += hits
            m = re.search(r'golang|\bgo\b', low) if key == 'go' else _pattern(key).search(text)
            pos = m.start() if m else len(text)
            first[label] = min(first.get(label, pos), pos)
    seniority = next((label for label, rx in _SENIORITY_HINTS if re.search(rx, low)), None)
    years = max((int(y) for y in _YEARS.findall(text) if int(y) <= 40), default=None)
    if not seniority and years is not None:
        seniority = 'Senior' if years >= 5 else 'Junior' if years <= 1 else 'Mid-Level'
    # Most-mentioned first; ties go to whatever the CV mentions earliest
    # (headlines and summaries name the main stack before the extras).
    ranked = sorted(found, key=lambda s: (-found[s], first.get(s, 0)))
    head = low[:400]
    roles = [r for r, rx in _ROLES if re.search(rx, head)]
    return {
        'skills': ranked[:25],
        'seniority': seniority,
        'years': years,
        'roles': roles,
    }


# Role families: a backend CV should not be matched to frontend jobs just
# because both mention TypeScript.
_ROLES = [
    ('backend', r'back[- ]?end'),
    ('frontend', r'front[- ]?end'),
    ('fullstack', r'full[- ]?stack'),
    ('devops', r'devops|\bsre\b|site reliability|platform engineer|infrastructure'),
    ('data', r'data engineer|data scientist|data analyst|analytics engineer'),
    ('ml', r'machine learning|\bml\b|\bai engineer|deep learning'),
    ('mobile', r'\bios\b|android|mobile'),
    ('qa', r'\bqa\b|test automation|quality assurance'),
    ('security', r'security|appsec|penetration'),
    ('design', r'designer|ux|ui/ux'),
]
_COMPATIBLE = {
    'backend': {'backend', 'fullstack', 'devops'},
    'frontend': {'frontend', 'fullstack', 'design'},
    'fullstack': {'fullstack', 'backend', 'frontend'},
    'devops': {'devops', 'backend'},
    'data': {'data', 'ml', 'backend'},
    'ml': {'ml', 'data'},
}


def _title_roles(title):
    low = (title or '').lower()
    return {r for r, rx in _ROLES if re.search(rx, low)}


def match(text, location='', remote_only=False):
    profile = extract(text)
    skills = profile['skills']
    if not skills:
        return profile, []
    mine = {s.lower() for s in skills}
    core = {s.lower() for s in skills[:5]}
    my_roles = set(profile.get('roles') or [])
    ok_roles = set().union(*(_COMPATIBLE.get(r, {r}) for r in my_roles)) if my_roles else set()

    q = Q()
    for s in skills[:12]:
        q |= Q(skills__icontains=f'"{s}"')
    qs = Job.objects.filter(q)
    if location:
        qs = qs.filter(Q(location__icontains=location) | Q(remote_type='Remote'))
    if remote_only:
        qs = qs.filter(Q(remote_type='Remote') | Q(location__icontains='remote'))
    rows = list(
        qs.order_by('-posted_at', '-quality_score')
        .only('id', 'title', 'company', 'location', 'posted_at', 'remote_type', 'seniority',
              'salary_min', 'salary_max', 'currency', 'skills', 'company_logo')[:CANDIDATES]
    )

    scored = []
    for job in rows:
        tags = [str(t).strip() for t in job.skills or [] if str(t).strip()]
        tags_l = {t.lower() for t in tags}
        if not tags_l:
            continue
        overlap = tags_l & mine
        if not overlap:
            continue
        # How much of the job you cover (+1 so a 3-tag job can't hit 100%),
        # how much of YOUR main stack it uses, and how many skills overlap.
        coverage = len(overlap) / (len(tags_l) + 1)
        core_hit = len(overlap & core) / max(1, min(5, len(core)))
        breadth = min(1.0, len(overlap) / 5.0)
        score = 0.40 * coverage + 0.40 * core_hit + 0.20 * breadth
        title_l = (job.title or '').lower()
        if any(s.lower() in title_l for s in skills[:3]):
            score += 0.08
        if my_roles:
            job_roles = _title_roles(job.title)
            if job_roles & my_roles:
                score += 0.08
            elif job_roles and not job_roles & ok_roles:
                score -= 0.15
        if profile['seniority'] and job.seniority not in ('', 'Not Specified'):
            score += 0.05 if job.seniority == profile['seniority'] else -0.05
        pct = max(5, min(99, round(score * 100)))
        job.match_pct = pct
        job.match_skills = [t for t in tags if t.lower() in overlap][:6]
        job.missing_skills = [t for t in tags if t.lower() not in overlap][:4]
        scored.append(job)
    scored.sort(key=lambda j: (-j.match_pct, -(j.posted_at.toordinal() if j.posted_at else 0)))
    seen, unique = set(), []
    for job in scored:  # the same posting is sometimes scraped twice
        key = ((job.title or '').strip().lower(), (job.company or '').strip().lower())
        if key not in seen:
            seen.add(key)
            unique.append(job)
    return profile, unique[:RESULTS]
