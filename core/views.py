import re
from collections import Counter
from datetime import timedelta
from urllib.parse import urlencode

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib.auth import login
from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.http import Http404, HttpResponse
from django.core.paginator import Paginator
from django.db.models import Avg, Count, F, Q
from django.urls import reverse
from django.utils import timezone
from rest_framework_api_key.models import APIKey

from .forms import RegisterForm  # Assuming you renamed your form or use the one from before
from .guides import GUIDES, GUIDES_BY_SLUG
from .models import JobAlert, SavedJob
from jobs.models import Job
from jobs.search import annotate_headlines, search_jobs


# --- 1. Main Pages ---

def index(request):
    """The Landing Page (Public)"""
    stats = cache.get('homepage_stats_v1')
    if stats is None:
        week_ago = timezone.now().date() - timedelta(days=7)
        skill_counter = Counter()
        for skills in Job.objects.exclude(skills=[]).values_list('skills', flat=True):
            skill_counter.update(s for s in skills if s)
        stats = {
            'job_count': Job.objects.count(),
            'new_this_week': Job.objects.filter(posted_at__gte=week_ago).count(),
            'company_count': Job.objects.values('company').distinct().count(),
            'top_categories': list(
                Job.objects.exclude(category='').exclude(category='Other')
                .values('category').annotate(n=Count('id')).order_by('-n')[:8]
            ),
            'top_skills': [name for name, _ in skill_counter.most_common(12)],
        }
        cache.set('homepage_stats_v1', stats, 60 * 60)
    latest = cache.get('homepage_latest_v1')
    if latest is None:
        latest = list(
            Job.objects.filter(quality_score__gte=35)
            .order_by('-posted_at', '-quality_score', '-id')
            .only('id', 'title', 'company', 'location', 'remote_type', 'posted_at',
                  'salary_min', 'salary_max', 'currency')[:8]
        )
        cache.set('homepage_latest_v1', latest, 60 * 15)
    extras = cache.get('homepage_extras_v1')
    if extras is None:
        from . import companies as _co, salaries as _sal
        hub = cache.get('salaries:v1:hub')  # warmed by warm_caches; never built inline here
        extras = {
            'remote_count': Job.objects.filter(Q(remote_type='Remote') | Q(location__icontains='remote')).count(),
            'top_companies': [(slug, name, n) for slug, (name, n) in list(_co.directory().items())[:10]],
            'salary_teaser': hub['skills'][:6] if hub else [],
        }
        cache.set('homepage_extras_v1', extras, 60 * 30 if hub else 60 * 5)
    return render(request, 'core/index.html', {
        **stats, **extras, 'latest_jobs': latest,
        'match_demo': [(94, 82), (87, 70), (78, 58)],
    })


def developer_guide(request):
    """Static page for API documentation."""
    context = {}

    # Generate the absolute API URL for the docs
    context['api_url'] = request.build_absolute_uri('/api/v1/jobs/')

    if request.user.is_authenticated:
        # Try to find an existing key to show the prefix
        # We use "user-{id}" naming convention for uniqueness
        api_key = APIKey.objects.filter(name=request.user.email).first()

        context['has_key'] = api_key is not None
        context['key_prefix'] = api_key.prefix if api_key else "YOUR_PREFIX"
    else:
        # Default placeholder for guests
        context['has_key'] = False
        context['key_prefix'] = "YOUR_API_KEY"

    return render(request, 'core/developer_guide.html', context)


def about(request):
    """About page: who we are and how the data is collected."""
    context = {
        'job_count': Job.objects.count(),
        'source_count': Job.objects.values('source').distinct().count(),
    }
    return render(request, 'core/about.html', context)


def contact(request):
    """Contact page with company details and support channels."""
    return render(request, 'core/contact.html')


def privacy(request):
    """Standalone, crawlable privacy policy."""
    return render(request, 'core/privacy.html')


def terms(request):
    """Standalone, crawlable terms of service."""
    return render(request, 'core/terms.html')


def guide_list(request):
    """Index of all career guides."""
    return render(request, 'core/guides/guide_list.html', {'guides': GUIDES})


def guide_detail(request, slug):
    """A single hand-written career guide."""
    guide = GUIDES_BY_SLUG.get(slug)
    if guide is None:
        raise Http404("No such guide")
    others = [g for g in GUIDES if g['slug'] != slug][:3]
    return render(request, f"core/guides/{slug}.html",
                  {'guide': guide, 'other_guides': others})


INSIGHTS_CACHE_KEY = 'market_insights_v1'
INSIGHTS_CACHE_TTL = 60 * 60  # 1 hour


def _build_insights():
    """Aggregate statistics computed from our own job database."""
    now = timezone.now()
    total_jobs = Job.objects.count()
    if total_jobs == 0:
        return None

    week_ago = now.date() - timedelta(days=7)
    new_this_week = Job.objects.filter(posted_at__gte=week_ago).count()

    # Skill demand: count every skill tag across all listings.
    skill_counter = Counter()
    for skills in Job.objects.exclude(skills=[]).values_list('skills', flat=True):
        skill_counter.update(s for s in skills if s)
    top_skills = skill_counter.most_common(15)
    max_skill_count = top_skills[0][1] if top_skills else 1
    top_skills = [
        {'name': name, 'count': count, 'pct': round(count * 100 / max_skill_count)}
        for name, count in top_skills
    ]

    # Salary transparency and averages by seniority (yearly, salaried posts only).
    with_salary = Job.objects.filter(Q(salary_min__isnull=False) | Q(salary_max__isnull=False))
    salary_share = round(with_salary.count() * 100 / total_jobs)
    # Averages use USD-normalized values (fixed reference rates) so EUR/GBP
    # listings are comparable instead of being excluded.
    salary_by_seniority = list(
        Job.objects.filter(salary_max_usd__isnull=False)
        .exclude(seniority='Not Specified')
        .values('seniority')
        .annotate(avg_min=Avg('salary_min_usd'), avg_max=Avg('salary_max_usd'), n=Count('id'))
        .filter(n__gte=5)
        .order_by('-avg_max')
    )

    remote_share = round(
        Job.objects.filter(
            Q(remote_type='Remote') | Q(location__icontains='remote')
        ).count() * 100 / total_jobs
    )

    top_companies = list(
        Job.objects.exclude(company='')
        .values('company')
        .annotate(n=Count('id'))
        .order_by('-n')[:10]
    )

    by_source = list(
        Job.objects.values('source').annotate(n=Count('id')).order_by('-n')
    )
    max_source = by_source[0]['n'] if by_source else 1
    for row in by_source:
        row['pct'] = round(row['n'] * 100 / max_source)

    seniority_mix = list(
        Job.objects.exclude(seniority='Not Specified')
        .values('seniority')
        .annotate(n=Count('id'))
        .order_by('-n')
    )

    return {
        'total_jobs': total_jobs,
        'new_this_week': new_this_week,
        'top_skills': top_skills,
        'salary_share': salary_share,
        'salary_by_seniority': salary_by_seniority,
        'remote_share': remote_share,
        'top_companies': top_companies,
        'by_source': by_source,
        'seniority_mix': seniority_mix,
        'generated_at': now,
    }


def insights(request):
    """Tech job market insights computed from our aggregated dataset."""
    stats = cache.get(INSIGHTS_CACHE_KEY)
    if stats is None:
        stats = _build_insights()
        if stats is not None:
            cache.set(INSIGHTS_CACHE_KEY, stats, INSIGHTS_CACHE_TTL)
    return render(request, 'core/insights.html', {'stats': stats})


# --- 2. Authentication ---

def register(request):
    """Handles User Registration"""
    if request.method == 'POST':
        # Ensure you import the correct form class here
        # If your form is named 'EmailRequiredSignupForm', use that.
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Account created successfully! Welcome to the dashboard.")
            return redirect('dashboard')
    else:
        form = RegisterForm()
    return render(request, 'registration/register.html', {'form': form})


# --- 3. Job Board Logic ---

SALARY_OPTIONS = [
    (30000, '$30k+'),
    (50000, '$50k+'),
    (75000, '$75k+'),
    (100000, '$100k+'),
    (150000, '$150k+'),
]

DATE_OPTIONS = [
    (1, 'Last 24 hours'),
    (3, 'Last 3 days'),
    (7, 'Last week'),
    (14, 'Last 2 weeks'),
    (30, 'Last month'),
]

# '' = automatic: relevance when a query is present, newest otherwise. The
# select always submits a value, so the auto default must be a real option.
SORT_OPTIONS = [
    ('', 'Best match'),
    ('newest', 'Newest first'),
    ('oldest', 'Oldest first'),
    ('salary_high', 'Highest salary'),
    ('detailed', 'Most detailed'),
    ('company', 'Company A–Z'),
]

# Facet fields whose filter can be lifted to count the other options
# ("what would I get if I picked LinkedIn instead?")
# Filter name -> model field, for filters whose options get "(12)" counts
FACET_FIELDS = {
    'source': 'source', 'seniority': 'seniority', 'category': 'category',
    'work': 'remote_type', 'type': 'employment_type', 'lang': 'language',
}

WORK_OPTIONS = ['Remote', 'Hybrid', 'On-site']
EMPLOYMENT_OPTIONS = ['Full-time', 'Part-time', 'Contract', 'Freelance', 'Internship']
EXPERIENCE_OPTIONS = [
    (1, 'Up to 1 year'),
    (2, 'Up to 2 years'),
    (3, 'Up to 3 years'),
    (5, 'Up to 5 years'),
]
LANGUAGE_NAMES = {'en': 'English', 'de': 'German', 'fr': 'French', 'nl': 'Dutch', 'es': 'Spanish',
                  'it': 'Italian', 'pt': 'Portuguese', 'pl': 'Polish'}


def job_list(request):
    query = request.GET.get('q', '').strip()
    location = request.GET.get('loc', '').strip()
    source = request.GET.get('source', '')
    seniority = request.GET.get('seniority', '')
    category = request.GET.get('category', '')
    min_salary = request.GET.get('min_salary', '')
    posted_within = request.GET.get('posted_within', '')
    work = request.GET.get('work', '')
    if work not in WORK_OPTIONS:
        # Old links and the homepage use ?remote=1
        work = 'Remote' if request.GET.get('remote') == '1' else ''
    remote_only = work == 'Remote'
    employment = request.GET.get('type', '')
    if employment not in EMPLOYMENT_OPTIONS:
        employment = ''
    language = request.GET.get('lang', '')
    if language not in LANGUAGE_NAMES:
        language = ''
    max_experience = request.GET.get('exp', '')
    if not max_experience.isdigit():
        max_experience = ''
    visa_only = request.GET.get('visa') == '1'
    salary_only = request.GET.get('salary') == '1'
    company = request.GET.get('company', '').strip()[:200]
    exclude = request.GET.get('exclude', '').strip()[:200]
    exclude_words = [w.strip() for w in re.split(r'[,\s]+', exclude) if len(w.strip()) >= 2][:8]
    # With a query, relevance is the natural default; without one, freshness
    sort_param = request.GET.get('sort', '')
    sort = sort_param or ('best' if query else 'newest')

    # 1. Search first: the layered engine (FTS -> prefix -> typo-fix ->
    #    trigram -> substring) picks its fallback based on the query alone,
    #    so a typo is corrected even when active filters would hide results.
    search_meta = None
    jobs = Job.objects.all()
    if query:
        search_meta = search_jobs(jobs, query)
        jobs = search_meta.queryset

    # 2. Composable non-search filters. Kept as (name, Q) pairs so facet
    #    counts below can re-apply "all except mine".
    filter_qs = {}
    if location:
        filter_qs['loc'] = Q(location__icontains=location)
    if source:
        filter_qs['source'] = Q(source=source)
    if seniority:
        filter_qs['seniority'] = Q(seniority=seniority)
    if category:
        filter_qs['category'] = Q(category=category)
    if work == 'Remote':
        # Detected remote_type first; location text covers pre-enrichment rows
        filter_qs['work'] = Q(remote_type='Remote') | Q(location__icontains='remote')
    elif work:
        filter_qs['work'] = Q(remote_type=work)
    if employment:
        filter_qs['type'] = Q(employment_type=employment)
    if language:
        filter_qs['lang'] = Q(language=language)
    if max_experience:
        filter_qs['exp'] = Q(experience_years__lte=int(max_experience))
    if visa_only:
        filter_qs['visa'] = Q(visa_sponsorship=True)
    if salary_only:
        filter_qs['salary'] = Q(salary_min__isnull=False) | Q(salary_max__isnull=False)
    if company:
        filter_qs['company'] = Q(company__iexact=company)
    if exclude_words:
        excluded = Q()
        for word in exclude_words:
            excluded |= Q(title__icontains=word)
        filter_qs['exclude'] = ~excluded
    if min_salary.isdigit():
        floor = int(min_salary)
        # Compare in USD so a €90k job clears a $75k floor correctly
        filter_qs['min_salary'] = (
            Q(salary_min_usd__gte=floor) | Q(salary_max_usd__gte=floor) |
            Q(salary_min__gte=floor) | Q(salary_max__gte=floor)
        )
    if posted_within.isdigit():
        cutoff = timezone.now().date() - timedelta(days=int(posted_within))
        filter_qs['posted_within'] = Q(posted_at__gte=cutoff)

    for q_obj in filter_qs.values():
        jobs = jobs.filter(q_obj)

    if sort == 'oldest':
        jobs = jobs.order_by('posted_at', 'id')
    elif sort == 'salary_high':
        jobs = jobs.order_by(F('salary_max_usd').desc(nulls_last=True),
                             F('salary_max').desc(nulls_last=True),
                             F('salary_min').desc(nulls_last=True), '-posted_at')
    elif sort == 'company':
        jobs = jobs.order_by('company', '-posted_at')
    elif sort == 'detailed':
        jobs = jobs.order_by('-quality_score', '-posted_at', '-id')
    elif sort == 'best':
        if query and search_meta and search_meta.matched_with != 'none':
            jobs = jobs.order_by('-rank', '-posted_at', '-id')
        else:
            jobs = jobs.order_by('-quality_score', '-posted_at', '-id')
    else:
        sort = 'newest'
        jobs = jobs.order_by('-posted_at', '-id')

    total_count = jobs.count()

    # 3. Facet counts: for each facet, count matches with every OTHER active
    #    filter applied. Powers the "(12)" hints in the filter dropdowns.
    facet_base = search_meta.queryset if search_meta else Job.objects.all()
    facet_counts = {}
    for facet in FACET_FIELDS:
        fqs = facet_base
        for name, q_obj in filter_qs.items():
            if name != facet:
                fqs = fqs.filter(q_obj)
        facet_counts[facet] = {
            row[FACET_FIELDS[facet]]: row['n']
            for row in fqs.values(FACET_FIELDS[facet]).annotate(n=Count('id'))
        }

    # 4. Highlight what matched (title + description snippet) — annotated on
    #    the final queryset so ts_headline only runs for the page's 20 rows.
    if search_meta is not None:
        jobs = annotate_headlines(jobs, search_meta.query_obj)

    paginator = Paginator(jobs, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    saved_job_ids = []
    if request.user.is_authenticated:
        saved_job_ids = list(SavedJob.objects.filter(user=request.user).values_list('job_id', flat=True))

    available_sources = list(
        Job.objects.values_list('source', flat=True).distinct().order_by('source')
    )
    available_seniorities = list(
        Job.objects.exclude(seniority='Not Specified')
        .values_list('seniority', flat=True).distinct().order_by('seniority')
    )
    available_categories = list(
        Job.objects.exclude(category='').exclude(category='Other')
        .values_list('category', flat=True).distinct().order_by('category')
    )

    # Querystring with every active filter except 'page' — pagination links
    # append their own page number to it.
    params = request.GET.copy()
    params.pop('page', None)
    qs = params.urlencode()

    # Same, minus 'category' — category chips swap their own value in
    params_no_cat = params.copy()
    params_no_cat.pop('category', None)
    qs_no_category = params_no_cat.urlencode()

    advanced_filters = [language, max_experience, source, visa_only, salary_only, exclude]
    has_filters = any([seniority, category, min_salary, posted_within, work, employment, company,
                       *advanced_filters]) or bool(sort_param)

    # Removable chips for every active filter: (label, URL without it)
    def _without(*names):
        rest = params.copy()
        for name in names:
            rest.pop(name, None)
        encoded = rest.urlencode()
        return reverse('job_list') + (f'?{encoded}' if encoded else '')

    active_filters = []
    if work:
        active_filters.append((work, _without('work', 'remote')))
    if employment:
        active_filters.append((employment, _without('type')))
    if seniority:
        active_filters.append((seniority, _without('seniority')))
    if category:
        active_filters.append((category, _without('category')))
    if posted_within.isdigit():
        active_filters.append((dict(DATE_OPTIONS).get(int(posted_within), f'Last {posted_within} days'),
                               _without('posted_within')))
    if min_salary.isdigit():
        active_filters.append((dict(SALARY_OPTIONS).get(int(min_salary), f'${min_salary}+'), _without('min_salary')))
    if salary_only:
        active_filters.append(('Salary listed', _without('salary')))
    if visa_only:
        active_filters.append(('Visa sponsorship', _without('visa')))
    if language:
        active_filters.append((f'In {LANGUAGE_NAMES[language]}', _without('lang')))
    if max_experience:
        active_filters.append((f'≤ {max_experience} yrs experience', _without('exp')))
    if source:
        active_filters.append((f'Source: {source}', _without('source')))
    if company:
        active_filters.append((f'Company: {company}', _without('company')))
    if exclude_words:
        active_filters.append((f'Excluding: {", ".join(exclude_words)}', _without('exclude')))

    # Search results and filter permutations are useful to visitors but are
    # thin, near-duplicate pages to a crawler (Google's spam policy calls
    # out indexable internal search). Keep them out of the index and point
    # the canonical at the clean listing (category hub pages stay indexable).
    noindex_page = any([query, location, source, seniority, min_salary, posted_within,
                        work, employment, company, *advanced_filters]) or bool(sort_param)
    canonical_path = reverse('job_list')
    if category:
        canonical_path += '?' + urlencode({'category': category})
    canonical_url = request.build_absolute_uri(canonical_path)

    context = {
        'page_obj': page_obj,
        'query': query,
        'location': location,
        'source': source,
        'seniority': seniority,
        'min_salary': min_salary,
        'posted_within': posted_within,
        'remote_only': remote_only,
        'work': work,
        'employment': employment,
        'language': language,
        'max_experience': max_experience,
        'visa_only': visa_only,
        'salary_only': salary_only,
        'company_filter': company,
        'exclude': exclude,
        'work_options': WORK_OPTIONS,
        'employment_options': EMPLOYMENT_OPTIONS,
        'experience_options': EXPERIENCE_OPTIONS,
        'language_options': [(code, name) for code, name in LANGUAGE_NAMES.items()],
        'advanced_open': any(advanced_filters),
        'active_filters': active_filters,
        'sort': sort,
        'sort_param': sort_param,
        'total_count': total_count,
        'saved_job_ids': saved_job_ids,
        'available_sources': available_sources,
        'available_seniorities': available_seniorities,
        'available_categories': available_categories,
        'category': category,
        'salary_options': SALARY_OPTIONS,
        'date_options': DATE_OPTIONS,
        'sort_options': SORT_OPTIONS,
        'qs': qs,
        'qs_no_category': qs_no_category,
        'has_filters': has_filters,
        'facet_counts': facet_counts,
        'noindex_page': noindex_page,
        'canonical_url': canonical_url,
        # Search transparency: corrections and fallbacks, for the notice bar
        'corrected_query': search_meta.corrected_query if search_meta else None,
        'search_suggestion': search_meta.suggestion if search_meta else None,
        'matched_with': search_meta.matched_with if search_meta else None,
    }

    if request.headers.get('HX-Request'):
        return render(request, 'core/partials/job_results.html', context)

    return render(request, 'core/job_list.html', context)


SUGGEST_CACHE_KEY = 'job_suggest_index_v1'


def _suggest_index():
    """
    [(term, kind, count)] for the search autocomplete: every skill, category
    and company in the dataset with its listing count. Cached; ~a few
    hundred entries, matched in Python per keystroke.
    """
    index = cache.get(SUGGEST_CACHE_KEY)
    if index is not None:
        return index

    skill_counter = Counter()
    for skills in Job.objects.exclude(skills=[]).values_list('skills', flat=True):
        skill_counter.update(s for s in skills if s)

    index = [(name, 'skill', count) for name, count in skill_counter.most_common()]
    index += [
        (row['category'], 'category', row['n'])
        for row in Job.objects.exclude(category='').exclude(category='Other')
        .values('category').annotate(n=Count('id')).order_by('-n')
    ]
    index += [
        (row['company'], 'company', row['n'])
        for row in Job.objects.exclude(company__in=['', 'Unknown Company'])
        .values('company').annotate(n=Count('id')).order_by('-n')[:400]
    ]
    cache.set(SUGGEST_CACHE_KEY, index, 60 * 15)
    return index


def job_suggest(request):
    """
    HTMX autocomplete for the search box: prefix matches first, then
    substring matches, across skills, categories and companies.
    """
    term = request.GET.get('q', '').strip().lower()
    suggestions = []
    if len(term) >= 2:
        prefix, contains = [], []
        for name, kind, count in _suggest_index():
            low = name.lower()
            if low.startswith(term):
                prefix.append((name, kind, count))
            elif term in low:
                contains.append((name, kind, count))
        suggestions = (prefix + contains)[:8]

    return render(request, 'core/partials/search_suggestions.html', {
        'suggestions': suggestions,
        'term': term,
    })


def job_detail(request, pk):
    """SEO landing page for a single job."""
    job = Job.objects.filter(pk=pk).first()
    if job is None:
        # Jobs are deleted 30 days after posting. 410 Gone (not 404) tells
        # Google the page is permanently gone, so it drops the URL faster
        # and stops spending crawl budget re-checking it. The 404 template
        # already renders a "this job is no longer available" page for /job/.
        return render(request, '404.html', status=410)

    # Similar jobs: same category first (freshest, highest-quality), padded
    # with same-source jobs if the category is thin. Cheap and effective.
    similar = []
    if job.category and job.category != 'Other':
        similar = list(
            Job.objects.filter(category=job.category)
            .exclude(pk=job.pk)
            .order_by('-quality_score', '-posted_at')[:4]
        )
    if len(similar) < 4:
        exclude_ids = [job.pk] + [j.pk for j in similar]
        filler = Job.objects.exclude(pk__in=exclude_ids) \
            .order_by('-quality_score', '-posted_at')[:4 - len(similar)]
        similar.extend(filler)

    # Listings with no description (or barely any data) are thin pages —
    # useful behind a click, but exactly what "low value content" reviews
    # flag when indexed by the thousand. Keep them crawlable but unindexed.
    is_thin = not (job.description or '').strip() or job.quality_score < 35

    from . import landing as _l
    links = _l.links_for_job(job)
    company_count = Job.objects.filter(company=job.company).count() if job.company else 0

    return render(request, 'core/job_detail.html', {
        'job': job,
        'similar_jobs': similar,
        'noindex_page': is_thin,
        'skill_urls': links['skill_urls'],
        'city_url': links['city_url'],
        'explore_links': links['explore'],
        'company_count': company_count,
        'company_search_url': reverse('job_list') + '?' + urlencode({'q': job.company}),
        'company_url': _company_url(job.company),
    })


# --- 4. User Dashboard & API Keys ---

@login_required
def dashboard(request):
    """
    The Money Page. Users manage their subscription and keys here.
    """
    try:
        sub = request.user.subscription
    except Exception:
        sub = None
    plan_type = sub.plan_type if sub else 'free'
    is_premium = plan_type in ['pro', 'business']

    # 2. Get Existing Key
    api_key = APIKey.objects.filter(name=request.user.email).first()

    # 3. Check for manually regenerated key
    new_api_key = request.session.pop('new_api_key', None)

    # 4. AUTO-GENERATE LOGIC (The Fix)
    # We add "and request.GET.get('success') != 'true'"
    # This prevents the key from being created during the "Syncing" reload.
    if is_premium and not api_key and request.GET.get('success') != 'true':
        api_key, key_string = APIKey.objects.create_key(name=request.user.email)
        new_api_key = key_string

    # 5. Get Saved Jobs
    saved_jobs = list(
        SavedJob.objects.filter(user=request.user).select_related('job').order_by('-created_at')
    )

    # Skills that recur across what they saved: one-click searches for more of the same.
    skill_counts = Counter(
        s for saved in saved_jobs for s in (saved.job.skills or []) if isinstance(s, str)
    )
    top_skills = [s for s, _ in skill_counts.most_common(8)]

    # Email alerts are keyed by address, not by account.
    alerts = []
    if request.user.email:
        alerts = [
            (a, _alerts.alert_label(a))
            for a in JobAlert.objects.filter(
                email__iexact=request.user.email, confirmed=True, is_active=True
            ).order_by('-created_at')[:6]
        ]

    plan = {
        'business': {'name': 'Business', 'limit': '10,000', 'blurb': '10,000 requests a day with priority support.'},
        'pro': {'name': 'Indie Hacker', 'limit': '1,000', 'blurb': 'Your own API key, 1,000 requests a day and a commercial licence.'},
    }.get(plan_type, {'name': 'Hobbyist', 'limit': '20', 'blurb': '20 API requests a day without a key. Upgrade for your own key and higher limits.'})

    context = {
        'api_key': api_key,
        'has_key': api_key is not None,
        'key_prefix': api_key.prefix if api_key else None,
        'is_premium': is_premium,
        'plan_type': plan_type,
        'plan': plan,
        'saved_jobs': saved_jobs,
        'top_skills': top_skills,
        'alerts': alerts,
        'new_api_key': new_api_key,
        'site_url': settings.SITE_URL,
    }
    return render(request, 'core/dashboard.html', context)


@login_required
@require_POST
def regenerate_api_key(request):
    """
    Allows a user to revoke their old key and get a new one.
    """
    # Delete old key
    APIKey.objects.filter(name=request.user.email).delete()

    api_key, key_string = APIKey.objects.create_key(name=request.user.email)

    # --- THE FIX ---
    # Store the key in the session so the dashboard view can 'pop' it and show it to the user.
    request.session['new_api_key'] = key_string

    messages.success(request, "New API Key generated successfully!")
    return redirect('dashboard')


# --- 5. Interactive Features (HTMX) ---

@login_required
@require_POST
def toggle_save_job(request, job_id):
    """
    Toggles the saved state of a job.
    Called via HTMX.
    """
    job = get_object_or_404(Job, pk=job_id)
    saved_item, created = SavedJob.objects.get_or_create(user=request.user, job=job)

    if not created:
        # If it existed, delete it (Unsave)
        saved_item.delete()
        is_saved = False
    else:
        # It was just created (Save)
        is_saved = True

    # Render the button component with the new state
    return render(request, 'core/partials/save_icon.html', {'job': job, 'is_saved': is_saved})


@require_POST
def subscribe_alert(request):
    """
    Creates a JobAlert. This fixes the 'AttributeError'.
    """
    email = request.POST.get('email')
    keyword = request.POST.get('keyword') or 'all jobs'
    location = request.POST.get('location') or ''

    if email:
        JobAlert.objects.get_or_create(
            email=email,
            keyword=keyword,
            location=location
        )

    # Return a beautiful success message to replace the form
    return HttpResponse(f"""
        <div class="p-4 bg-green-500/10 border border-green-500/20 rounded-xl flex items-center gap-3 animate-fade-in-up">
            <div class="p-1.5 bg-green-500/20 rounded-full text-green-400">
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg>
            </div>
            <div>
                <p class="text-sm font-bold text-green-400">Alert Active!</p>
                <p class="text-xs text-green-300/70">We'll email you when new {keyword} jobs appear.</p>
            </div>
        </div>
    """)

# --- Search landing pages (skill / city / remote) ---

from . import landing as _landing  # noqa: E402


def _landing_url(skill=None, city=None, remote=False):
    if skill and city:
        return reverse('jobs_skill_city', args=[skill, city])
    if skill and remote:
        return reverse('jobs_skill_remote', args=[skill])
    if skill:
        return reverse('jobs_skill', args=[skill])
    if city:
        return reverse('jobs_city', args=[city])
    return reverse('jobs_remote')


def _landing_link(skill=None, city=None, remote=False, counts=None):
    _, _, heading = _landing.describe(skill, city, remote)
    n = (counts or {}).get((skill, city, remote), 0)
    return {'url': _landing_url(skill, city, remote), 'label': heading, 'count': n}


def landing_page(request, skill=None, city=None, remote=False):
    if (skill and skill not in _landing.SKILLS) or (city and city not in _landing.CITIES):
        raise Http404
    data = _landing.build_page(skill, city, remote)
    if not data:
        raise Http404
    skill_label, city_label, heading = _landing.describe(skill, city, remote)
    counts = _landing.page_counts()
    ok = lambda k: counts.get(k, 0) >= _landing.MIN_JOBS  # noqa: E731

    related = []
    if skill:
        if not remote and ok((skill, None, True)):
            related.append(_landing_link(skill, None, True, counts))
        if city or remote:
            related.append(_landing_link(skill, None, False, counts))
        for c in _landing.CITIES:
            if c != city and ok((skill, c, False)):
                related.append(_landing_link(skill, c, False, counts))
    if city:
        if skill:
            related.append(_landing_link(None, city, False, counts))
        for s in _landing.SKILLS:
            if s != skill and ok((s, city, False)):
                related.append(_landing_link(s, city, False, counts))
    if not skill and not city:  # /jobs/remote/
        for s in _landing.SKILLS:
            if ok((s, None, True)):
                related.append(_landing_link(s, None, True, counts))
    related = [r for r in related if r['url'] != request.path][:24]

    search_params = {}
    if skill:
        search_params['q'] = skill_label
    if city:
        search_params['loc'] = city_label
    if remote:
        search_params['remote'] = '1'

    breadcrumbs = [('Jobs', reverse('job_list')), ('Browse by skill & city', reverse('jobs_hub'))]
    if skill and (city or remote):
        breadcrumbs.append((f'{skill_label} Jobs', reverse('jobs_skill', args=[skill])))
    breadcrumbs.append((heading, request.path))

    return render(request, 'core/landing.html', {
        'heading': heading,
        'skill_label': skill_label,
        'city_label': city_label,
        'remote': remote,
        'data': data,
        'related': related,
        'search_url': reverse('job_list') + '?' + urlencode(search_params),
        'breadcrumbs': breadcrumbs,
        'canonical_url': 'https://www.techjobsdata.com' + request.path,
    })


def jobs_hub(request):
    """Index of every live landing page — internal links for crawlers and people."""
    counts = _landing.page_counts()
    ok = lambda k: counts.get(k, 0) >= _landing.MIN_JOBS  # noqa: E731
    skills = sorted(
        (_landing_link(s, None, False, counts) for s in _landing.SKILLS if ok((s, None, False))),
        key=lambda r: -r['count'])
    cities = sorted(
        (_landing_link(None, c, False, counts) for c in _landing.CITIES if ok((None, c, False))),
        key=lambda r: -r['count'])
    remote = [_landing_link(None, None, True, counts)] + sorted(
        (_landing_link(s, None, True, counts) for s in _landing.SKILLS if ok((s, None, True))),
        key=lambda r: -r['count'])
    combos = sorted(
        (_landing_link(s, c, False, counts) for s in _landing.SKILLS for c in _landing.CITIES
         if ok((s, c, False))),
        key=lambda r: -r['count'])
    return render(request, 'core/jobs_hub.html', {
        'skills': skills, 'cities': cities, 'remote': remote, 'combos': combos,
    })


# --- Company pages ---

from . import companies as _companies  # noqa: E402


def companies_index(request):
    directory = _companies.directory()
    q = (request.GET.get('q') or '').strip().lower()
    rows = [(slug, name, n) for slug, (name, n) in directory.items()]
    if q:
        rows = [r for r in rows if q in r[1].lower()]
    return render(request, 'core/companies.html', {
        'top': rows[:24] if not q else [],
        'rows': rows[:200] if q else rows[24:400],
        'query': request.GET.get('q', ''),
        'company_total': len(directory),
    })


def company_detail(request, slug):
    data = _companies.build(slug)
    if not data:
        raise Http404
    return render(request, 'core/company_detail.html', {
        'c': data,
        'similar': _companies.similar(slug),
        'search_url': reverse('job_list') + '?' + urlencode({'q': data['name']}),
        'salary_url': None,
    })


# --- Salary explorer ---

from . import salaries as _salaries  # noqa: E402


def salaries_hub(request):
    return render(request, 'core/salaries_hub.html', _salaries.hub())


def salary_page(request, skill=None, city=None):
    if (skill and skill not in _landing.SKILLS) or (city and city not in _landing.CITIES):
        raise Http404
    data = _salaries.build(skill, city)
    if not data:
        raise Http404
    skill_label, city_label, heading = _salaries.describe(skill, city)
    counts = _salaries.counts()
    ok = lambda k: counts.get(k, 0) >= _salaries.MIN_SAMPLES  # noqa: E731
    related = []
    if skill:
        for c in _landing.CITIES:
            if c != city and ok((skill, c)):
                related.append((f'{skill_label} in {_landing.CITIES[c][0]}', reverse('salary_skill_city', args=[skill, c])))
        if city:
            related.insert(0, (f'{skill_label} worldwide', reverse('salary_skill', args=[skill])))
    if city:
        for s in _landing.SKILLS:
            if s != skill and ok((s, city)):
                related.append((f'{_landing.SKILLS[s][0]} in {city_label}', reverse('salary_skill_city', args=[s, city])))
        if skill:
            related.insert(0, (f'All tech in {city_label}', reverse('salary_city', args=[city])))
    jobs_counts = _landing.page_counts()
    jobs_key = (skill, city, False)
    jobs_url = None
    if jobs_counts.get(jobs_key, 0) >= _landing.MIN_JOBS:
        jobs_url = _landing_url(skill, city, False)
    return render(request, 'core/salary_page.html', {
        'd': data,
        'heading': heading,
        'skill': skill, 'city': city,
        'skill_label': skill_label, 'city_label': city_label,
        'related': related[:20],
        'jobs_url': jobs_url,
        'month': timezone.now().strftime('%B %Y'),
    })


# --- Resume match ---

from . import resume as _resume  # noqa: E402


def resume_match(request):
    ctx = {'text': '', 'profile': None, 'results': None}
    if request.method == 'POST':
        text = (request.POST.get('resume') or '')[:_resume.MAX_TEXT]
        location = (request.POST.get('location') or '').strip()[:60]
        remote_only = bool(request.POST.get('remote'))
        profile, results = _resume.match(text, location, remote_only)
        ctx = {'text': text, 'profile': profile, 'results': results,
               'location': location, 'remote_only': remote_only}
        if request.headers.get('HX-Request'):
            return render(request, 'core/partials/resume_results.html', ctx)
    return render(request, 'core/resume_match.html', ctx)


# --- Job alerts (double opt-in) ---

from django.views.decorators.csrf import csrf_exempt  # noqa: E402
from django.core.validators import validate_email  # noqa: E402
from django.core.exceptions import ValidationError  # noqa: E402
from . import alerts as _alerts  # noqa: E402


@require_POST
def alert_subscribe(request):
    if request.POST.get('website'):  # honeypot: bots fill every field
        return render(request, 'core/partials/alert_result.html', {'ok': True})
    email = (request.POST.get('email') or '').strip()[:254]
    keyword = (request.POST.get('keyword') or '').strip()[:100] or 'all jobs'
    location = (request.POST.get('location') or '').strip()[:100]
    remote_only = bool(request.POST.get('remote'))
    frequency = 'weekly' if request.POST.get('frequency') == 'weekly' else 'daily'
    try:
        validate_email(email)
    except ValidationError:
        return render(request, 'core/partials/alert_result.html', {'error': 'Please enter a valid email address.'})
    if JobAlert.objects.filter(email__iexact=email, is_active=True).count() >= 10:
        return render(request, 'core/partials/alert_result.html', {'error': 'You already have 10 alerts. Remove one first.'})
    alert, created = JobAlert.objects.get_or_create(
        email=email, keyword=keyword, location=location, remote_only=remote_only,
        defaults={'frequency': frequency},
    )
    if alert.confirmed and alert.is_active:
        return render(request, 'core/partials/alert_result.html', {'ok': True, 'already': True, 'label': _alerts.alert_label(alert)})
    alert.frequency, alert.is_active = frequency, True
    alert.save()
    try:
        _alerts.send_confirmation(alert)
    except Exception:
        return render(request, 'core/partials/alert_result.html', {'error': "We couldn't send the confirmation email. Please try again later."})
    return render(request, 'core/partials/alert_result.html', {'ok': True, 'email': email, 'label': _alerts.alert_label(alert)})


def alert_confirm(request, token):
    alert = get_object_or_404(JobAlert, token=token)
    alert.confirmed, alert.is_active = True, True
    alert.last_sent = timezone.now()
    alert.save(update_fields=['confirmed', 'is_active', 'last_sent'])
    return render(request, 'core/alert_status.html', {
        'state': 'confirmed', 'alert': alert, 'label': _alerts.alert_label(alert),
        'manage_url': reverse('alert_manage', args=[alert.token]),
    })


@csrf_exempt  # one-click unsubscribe from mail clients (RFC 8058) posts without a CSRF token
def alert_unsubscribe(request, token):
    alert = get_object_or_404(JobAlert, token=token)
    if request.method == 'POST':
        alert.is_active = False
        alert.save(update_fields=['is_active'])
        state = 'unsubscribed'
    else:
        state = 'confirm_unsubscribe'
    return render(request, 'core/alert_status.html', {
        'state': state, 'alert': alert, 'label': _alerts.alert_label(alert),
        'manage_url': reverse('alert_manage', args=[alert.token]),
    })


def alert_manage(request, token):
    owner = get_object_or_404(JobAlert, token=token)
    if request.method == 'POST':
        target = JobAlert.objects.filter(email__iexact=owner.email, token=request.POST.get('remove')).first()
        if target:
            target.is_active = False
            target.save(update_fields=['is_active'])
    alerts = JobAlert.objects.filter(email__iexact=owner.email, is_active=True).order_by('-created_at')
    return render(request, 'core/alert_manage.html', {
        'owner': owner,
        'alerts': [(a, _alerts.alert_label(a)) for a in alerts],
    })


def _company_url(name):
    """Company page URL when the company has one (enough open jobs)."""
    from . import companies as _co
    slug = _co.slug_for(name or '')
    return reverse('company_detail', args=[slug]) if slug and slug in _co.directory() else ''


# --- Installable app (PWA) ---

from django.views.decorators.cache import cache_control  # noqa: E402
from django.templatetags.static import static as _static  # noqa: E402
from django.http import JsonResponse  # noqa: E402


@cache_control(max_age=86400, public=True)
def web_manifest(request):
    return JsonResponse({
        'name': 'TechJobsData — Tech Jobs & Salaries',
        'short_name': 'TechJobs',
        'description': 'Search tech jobs with salaries, remote status and skills, updated daily.',
        'start_url': '/?source=pwa',
        'scope': '/',
        'display': 'standalone',
        'background_color': '#070b1a',
        'theme_color': '#070b1a',
        'icons': [
            {'src': _static('img/icon-192.png'), 'sizes': '192x192', 'type': 'image/png', 'purpose': 'any'},
            {'src': _static('img/icon-512.png'), 'sizes': '512x512', 'type': 'image/png', 'purpose': 'any'},
            {'src': _static('img/icon-maskable-512.png'), 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'},
        ],
        'shortcuts': [
            {'name': 'Remote jobs', 'url': '/jobs/remote/'},
            {'name': 'Salaries', 'url': '/salaries/'},
            {'name': 'Resume match', 'url': '/resume-match/'},
        ],
    }, content_type='application/manifest+json')


@cache_control(max_age=0, no_cache=True)
def service_worker(request):
    from django.template.loader import render_to_string
    body = render_to_string('pwa/sw.js', {'offline_url': reverse('offline'), 'css': _static('css/site.css')})
    response = HttpResponse(body, content_type='application/javascript')
    response['Service-Worker-Allowed'] = '/'
    return response


def offline(request):
    return render(request, 'pwa/offline.html')


def pricing(request):
    return render(request, 'core/pricing.html')
