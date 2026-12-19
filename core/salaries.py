"""
Salary explorer: /salaries/, /salaries/<skill>/, /salaries/<skill>/in/<city>/
and /salaries/in/<city>/.

Built from the salary ranges employers publish in listings (normalised to
USD at scrape time). A page exists only when enough listings publish a
salary for its figures to mean something (MIN_SAMPLES).
"""
from collections import defaultdict
from statistics import median

from django.core.cache import cache
from django.db.models import Q

from jobs.models import Job
from .landing import CITIES, SKILLS, REMOTE_Q, city_q, skill_q

MIN_SAMPLES = 8
CACHE_TTL = 60 * 60 * 6
BIN = 20_000
LOW, HIGH = 10_000, 600_000
SENIORITY_ORDER = ['Intern', 'Junior', 'Mid-Level', 'Mid', 'Senior', 'Lead', 'Staff', 'Principal', 'Manager', 'Director']


def _mid(lo, hi):
    v = (lo + hi) / 2 if lo and hi else (lo or hi)
    return v if v and LOW <= v <= HIGH else None


def _with_salary(qs):
    return qs.filter(Q(salary_min_usd__isnull=False) | Q(salary_max_usd__isnull=False))


def counts():
    """{(skill, city): samples} for every combination, in one pass."""
    data = cache.get('salaries:v1:counts')
    if data is not None:
        return data
    tag_to_slug = {t: s for s, (_, tags) in SKILLS.items() for t in tags}
    city_subs = [(c, subs) for c, (_, subs) in CITIES.items()]
    data = defaultdict(int)
    rows = _with_salary(Job.objects.all()).values_list('skills', 'location', 'salary_min_usd', 'salary_max_usd')
    for tags, loc, lo, hi in rows.iterator(chunk_size=5000):
        if _mid(lo, hi) is None:
            continue
        slugs = {tag_to_slug[str(t).strip().lower()] for t in tags or [] if str(t).strip().lower() in tag_to_slug}
        loc_l = (loc or '').lower()
        cities = {c for c, subs in city_subs if any(s in loc_l for s in subs)}
        data[(None, None)] += 1
        for s in slugs:
            data[(s, None)] += 1
            for c in cities:
                data[(s, c)] += 1
        for c in cities:
            data[(None, c)] += 1
    data = dict(data)
    cache.set('salaries:v1:counts', data, CACHE_TTL)
    return data


def live_pages():
    return [k for k, n in counts().items() if n >= MIN_SAMPLES and k != (None, None)]


def _pct(vals, p):
    return int(round(vals[min(len(vals) - 1, int(len(vals) * p))], -3))


def _stats(vals):
    vals = sorted(vals)
    return {
        'n': len(vals),
        'median': int(round(median(vals), -3)),
        'p10': _pct(vals, 0.10),
        'p25': _pct(vals, 0.25),
        'p75': _pct(vals, 0.75),
        'p90': _pct(vals, 0.90),
    }


def build(skill=None, city=None):
    if counts().get((skill, city), 0) < MIN_SAMPLES:
        return None
    key = f"salaries:v1:{skill or '-'}:{city or '-'}"
    data = cache.get(key)
    if data is not None:
        return data

    qs = Job.objects.all()
    if skill:
        qs = qs.filter(skill_q(skill))
    if city:
        qs = qs.filter(city_q(city))
    qs = _with_salary(qs)

    rows = list(qs.values_list('salary_min_usd', 'salary_max_usd', 'seniority', 'remote_type', 'location'))
    mids = []
    by_seniority = defaultdict(list)
    remote_vals, office_vals = [], []
    by_city = defaultdict(list)
    city_subs = [(c, subs) for c, (_, subs) in CITIES.items()]
    for lo, hi, sen, rtype, loc in rows:
        v = _mid(lo, hi)
        if v is None:
            continue
        mids.append(v)
        if sen and sen != 'Not Specified':
            by_seniority[sen].append(v)
        (remote_vals if rtype == 'Remote' else office_vals).append(v)
        if not city:
            loc_l = (loc or '').lower()
            for c, subs in city_subs:
                if any(s in loc_l for s in subs):
                    by_city[c].append(v)
    if len(mids) < MIN_SAMPLES:
        return None

    stats = _stats(mids)
    top = max(mids)
    bins = defaultdict(int)
    for v in mids:
        bins[min(int(v // BIN), 15)] += 1
    peak = max(bins.values())
    histogram = [
        {'from': b * BIN, 'to': (b + 1) * BIN, 'n': bins.get(b, 0),
         'pct': round(bins.get(b, 0) * 100 / peak), 'open_end': b == 15}
        for b in range(min(bins), max(bins) + 1)
    ]

    seniority = sorted(
        ({'label': s, 'median': int(round(median(v), -3)), 'n': len(v)} for s, v in by_seniority.items() if len(v) >= 3),
        key=lambda r: SENIORITY_ORDER.index(r['label']) if r['label'] in SENIORITY_ORDER else 99,
    )
    cities = sorted(
        ({'slug': c, 'label': CITIES[c][0], 'median': int(round(median(v), -3)), 'n': len(v)}
         for c, v in by_city.items() if len(v) >= 5),
        key=lambda r: -r['median'],
    )[:10]
    max_city = max((c['median'] for c in cities), default=1)
    for c in cities:
        c['pct'] = round(c['median'] * 100 / max_city)

    best_paid = list(
        qs.filter(salary_max_usd__lte=HIGH).order_by('-salary_max_usd', '-posted_at')
        .only('id', 'title', 'company', 'location', 'posted_at', 'remote_type',
              'salary_min', 'salary_max', 'currency')[:10]
    )
    data = {
        'stats': stats,
        'top': int(top),
        'histogram': histogram,
        'seniority': seniority,
        'cities': cities,
        'remote': _stats(remote_vals) if len(remote_vals) >= 5 else None,
        'office': _stats(office_vals) if len(office_vals) >= 5 else None,
        'best_paid': best_paid,
    }
    cache.set(key, data, CACHE_TTL)
    return data


def describe(skill=None, city=None):
    skill_label = SKILLS[skill][0] if skill else None
    city_label = CITIES[city][0] if city else None
    who = f'{skill_label} developer' if skill_label else 'Tech'
    if skill in ('machine-learning', 'data-science', 'llm', 'cybersecurity', 'devops'):
        who = f'{skill_label} engineer' if skill != 'data-science' else 'Data scientist'
    heading = f'{who} salaries' if skill_label else 'Tech salaries'
    heading = heading[0].upper() + heading[1:]
    if city_label:
        heading += f' in {city_label}'
    return skill_label, city_label, heading


def hub():
    """Rows for the /salaries/ index: skills and cities with their medians."""
    data = cache.get('salaries:v1:hub')
    if data is not None:
        return data
    c = counts()
    skills = []
    for slug, (label, _) in SKILLS.items():
        if c.get((slug, None), 0) >= MIN_SAMPLES:
            page = build(slug)
            if page:
                skills.append({'slug': slug, 'label': label, 'median': page['stats']['median'], 'n': page['stats']['n']})
    cities = []
    for slug, (label, _) in CITIES.items():
        if c.get((None, slug), 0) >= MIN_SAMPLES:
            page = build(None, slug)
            if page:
                cities.append({'slug': slug, 'label': label, 'median': page['stats']['median'], 'n': page['stats']['n']})
    skills.sort(key=lambda r: -r['median'])
    cities.sort(key=lambda r: -r['median'])
    top = max([r['median'] for r in skills + cities] or [1])
    for r in skills + cities:
        r['pct'] = round(r['median'] * 100 / top)
    overall = build_overall()
    data = {'skills': skills, 'cities': cities, 'overall': overall}
    cache.set('salaries:v1:hub', data, CACHE_TTL)
    return data


def build_overall():
    vals = [
        v for v in (_mid(lo, hi) for lo, hi in _with_salary(Job.objects.all())
                    .values_list('salary_min_usd', 'salary_max_usd').iterator(chunk_size=5000))
        if v
    ]
    return _stats(vals) if len(vals) >= MIN_SAMPLES else None
