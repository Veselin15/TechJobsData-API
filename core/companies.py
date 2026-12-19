"""
Company pages: /companies/ and /company/<slug>/.

Every company with at least MIN_JOBS open listings gets a page with its open
roles, where it hires, how much of its hiring is remote, the salaries it
publishes and the skills it asks for. Smaller employers stay reachable
through search but get no page (a one-listing page would be thin).
"""
from collections import Counter
from statistics import median

from django.core.cache import cache
from django.db.models import Count
from django.utils.text import slugify

from jobs.models import Job

MIN_JOBS = 3
CACHE_TTL = 60 * 60 * 3
LIST_SIZE = 40
_JUNK = {'', 'confidential', 'n/a', 'unknown', 'not specified', 'company'}


def directory():
    """{slug: (name, open_jobs)} for every company that gets a page."""
    data = cache.get('companies:v1:dir')
    if data is not None:
        return data
    data = {}
    rows = (
        Job.objects.exclude(company='')
        .values('company').annotate(n=Count('id')).filter(n__gte=MIN_JOBS).order_by('-n')
    )
    for row in rows:
        name = row['company'].strip()
        slug = slugify(name)[:80]
        if not slug or name.lower() in _JUNK or slug in data:
            continue
        data[slug] = (name, row['n'])
    cache.set('companies:v1:dir', data, CACHE_TTL)
    return data


def slug_for(name):
    """The page slug for a company name, or None if it has no page."""
    slug = slugify((name or '').strip())[:80]
    entry = directory().get(slug)
    return slug if entry and entry[0] == (name or '').strip() else None


def _salary_stats(qs):
    vals = [
        (lo + hi) / 2 if lo and hi else (lo or hi)
        for lo, hi in qs.values_list('salary_min_usd', 'salary_max_usd')
    ]
    vals = sorted(v for v in vals if v and 10_000 <= v <= 600_000)
    if len(vals) < 3:
        return None
    return {
        'n': len(vals),
        'median': int(round(median(vals), -3)),
        'low': int(round(vals[0], -3)),
        'high': int(round(vals[-1], -3)),
    }


def build(slug):
    entry = directory().get(slug)
    if not entry:
        return None
    key = f'companies:v1:page:{slug}'
    data = cache.get(key)
    if data is not None:
        return data
    name, _ = entry
    qs = Job.objects.filter(company=name)
    total = qs.count()
    if total < MIN_JOBS:
        return None

    remote = qs.filter(remote_type='Remote').count()
    hybrid = qs.filter(remote_type='Hybrid').count()

    skills = Counter()
    for tags in qs.values_list('skills', flat=True)[:2000]:
        skills.update(str(t).strip() for t in tags or [] if str(t).strip())
    locations = Counter()
    for loc in qs.values_list('location', flat=True)[:2000]:
        head = (loc or '').split(',')[0].strip()
        if head and head.lower() not in {'not specified', 'remote job'}:
            locations[head] += 1

    logo = qs.exclude(company_logo='').values_list('company_logo', flat=True).first() or ''
    jobs = list(
        qs.order_by('-posted_at', '-quality_score')
        .only('id', 'title', 'company', 'location', 'posted_at', 'remote_type',
              'salary_min', 'salary_max', 'currency', 'seniority', 'skills', 'company_logo')[:LIST_SIZE]
    )
    data = {
        'slug': slug,
        'name': name,
        'total': total,
        'logo': logo,
        'remote_pct': round(remote * 100 / total),
        'hybrid_pct': round(hybrid * 100 / total),
        'salary': _salary_stats(qs.exclude(salary_min_usd__isnull=True, salary_max_usd__isnull=True)),
        'skills': [s for s, _ in skills.most_common(14)],
        'locations': locations.most_common(8),
        'categories': list(
            qs.exclude(category__in=['', 'Other']).values('category')
            .annotate(n=Count('id')).order_by('-n')[:6]
        ),
        'seniority': list(
            qs.exclude(seniority='Not Specified').values('seniority')
            .annotate(n=Count('id')).order_by('-n')[:5]
        ),
        'sources': list(qs.values('source').annotate(n=Count('id')).order_by('-n')[:5]),
        'jobs': jobs,
        'newest': jobs[0].posted_at if jobs else None,
    }
    cache.set(key, data, CACHE_TTL)
    return data


def similar(slug, limit=8):
    """Other companies hiring for the same skills, for internal linking."""
    page = build(slug)
    if not page or not page['skills']:
        return []
    top = {s.lower() for s in page['skills'][:5]}
    out = []
    for other_slug, (name, n) in list(directory().items())[:400]:
        if other_slug == slug:
            continue
        other = cache.get(f'companies:v1:page:{other_slug}')
        if other and top & {s.lower() for s in other['skills'][:8]}:
            out.append((other_slug, name, n))
        if len(out) >= limit:
            break
    if len(out) < limit:
        for other_slug, (name, n) in list(directory().items())[:limit * 2]:
            if other_slug != slug and all(o[0] != other_slug for o in out):
                out.append((other_slug, name, n))
            if len(out) >= limit:
                break
    return out
