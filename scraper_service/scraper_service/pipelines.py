import logging

from django.db import close_old_connections
from twisted.internet import threads
from scrapy.exceptions import DropItem
from jobs.models import Job

from .utils import (
    parse_salary, extract_skills, extract_seniority, clean_html_text,
    clean_title, canonicalize_url, normalize_skills, detect_remote_type,
    detect_employment_type, classify_role, to_usd, make_summary,
    compute_quality_score, extract_experience_years, detect_language,
    detect_visa_sponsorship, is_tech_job,
)

# General-purpose job boards list every kind of job (franchise partners,
# warehouse staff...): only tech roles are kept from them. Tech-focused
# boards and tech-company career pages are kept whole.
GENERAL_BOARDS = {"Arbeitnow", "Himalayas"}

# How far back a listing with the same title + company counts as the same
# job posted on another board
DUPLICATE_WINDOW_DAYS = 30
CAREERS_SOURCE = "Careers page"

logger = logging.getLogger(__name__)


class ScraperServicePipeline:
    def process_item(self, item, spider=None):
        return threads.deferToThread(self._process_in_thread, item, spider)

    def _process_in_thread(self, item, spider):
        close_old_connections()
        try:
            result = self.save_job(item)
            if result is None:
                raise DropItem(f"Missing URL: {item.get('title')}")
            return item
        except DropItem:
            raise
        except Exception:
            spider_name = spider.name if spider else "unknown"
            logger.exception("Failed to save job from %s: %s", spider_name, item.get("url"))
            raise

    def save_job(self, item):
        url = canonicalize_url(item.get('url'))
        if not url:
            return None

        title = clean_title(item.get('title')) or "Unknown Title"
        company = (item.get('company') or "Unknown Company").strip()
        location = (item.get('location') or "Remote").strip()
        source = item.get('source') or "Unknown"

        # Normalize HTML descriptions to plain text (RemoteOK/Remotive/
        # Glassdoor/Indeed hand us raw HTML fragments)
        description = item.get('description') or ""
        if '<' in description and '>' in description:
            description = clean_html_text(description)

        text_to_scan = f"{title} {company} {description}"

        # Salary: trust structured data from the source; parse text otherwise
        min_sal = item.get('salary_min')
        max_sal = item.get('salary_max')
        curr = item.get('currency')
        if min_sal is None and max_sal is None:
            min_sal, max_sal, curr = parse_salary(text_to_scan)
        elif not curr:
            curr = "USD"
        if min_sal is not None and max_sal is not None and min_sal > max_sal:
            min_sal, max_sal = max_sal, min_sal

        # Skills: source tags + our own extraction, aliased to canonical
        # names, noise-filtered and deduplicated
        skills_found = normalize_skills(
            item.get('skills') or [],
            extract_skills(text_to_scan),
        )

        # Experience + seniority: an explicit title beats the source's level,
        # which beats description heuristics
        experience_years = extract_experience_years(description)
        seniority_level = extract_seniority(title, description, experience_years,
                                            hint=item.get('seniority'))

        # --- Enrichment: structure the source usually doesn't provide ---
        remote_type = item.get('remote_type') or detect_remote_type(title, location, description)
        employment_type = item.get('employment_type') or detect_employment_type(title, description)
        category = classify_role(title, skills_found)
        if source in GENERAL_BOARDS and not is_tech_job(category, skills_found, title):
            raise DropItem(f"Not a tech role: {title}")
        language = detect_language(f"{title}. {description}")
        visa_sponsorship = detect_visa_sponsorship(description)
        summary = make_summary(description)
        company_logo = (item.get('company_logo') or "").strip()

        posted_at = item.get('posted_at')
        quality_score = compute_quality_score(
            description=description,
            skills=skills_found,
            salary_min=min_sal,
            salary_max=max_sal,
            seniority=seniority_level,
            remote_type=remote_type,
            employment_type=employment_type,
            company_logo=company_logo,
            posted_at=posted_at,
        )

        fields = {
            'title': title[:500],
            'company': company[:500],
            'location': location[:500],
            'source': source[:50],
            'posted_at': posted_at,
            'description': description,
            'skills': skills_found,
            'seniority': seniority_level[:50],
            'salary_min': int(min_sal) if min_sal is not None else None,
            'salary_max': int(max_sal) if max_sal is not None else None,
            'currency': curr,
            'company_logo': company_logo[:2000],
            'remote_type': remote_type[:20],
            'employment_type': employment_type[:20],
            'category': category[:40],
            'summary': summary[:300],
            'quality_score': quality_score,
            'salary_min_usd': to_usd(min_sal, curr),
            'salary_max_usd': to_usd(max_sal, curr),
            'language': language,
            'experience_years': experience_years,
            'visa_sponsorship': visa_sponsorship,
        }
        url = url[:2000]

        if not Job.objects.filter(url=url).exists():
            # The same job is often on several boards (LinkedIn + the
            # company's own careers page). Keep one row: the more complete
            # listing wins and takes over the existing row.
            duplicate = self._find_duplicate(title, company, url, source)
            if duplicate is not None:
                # The employer's own careers page is the canonical copy
                if duplicate.source == CAREERS_SOURCE or quality_score <= duplicate.quality_score:
                    raise DropItem(f"Duplicate of job {duplicate.pk}: {title} @ {company}")
                # Fill gaps from the listing being replaced
                if not fields['company_logo'] and duplicate.company_logo:
                    fields['company_logo'] = duplicate.company_logo
                if fields['salary_min'] is None and duplicate.salary_min is not None:
                    for key in ('salary_min', 'salary_max', 'currency', 'salary_min_usd', 'salary_max_usd'):
                        fields[key] = getattr(duplicate, key)
                Job.objects.filter(pk=duplicate.pk).update(url=url, **fields)
                return duplicate

        job, created = Job.objects.update_or_create(url=url, defaults=fields)
        return job

    @staticmethod
    def _find_duplicate(title, company, url, source):
        # Only across boards: one company can post the same title in
        # several cities on its own board, and those are different jobs.
        if not company or company.lower() in ('unknown', 'unknown company'):
            return None
        from datetime import timedelta
        from django.utils import timezone
        cutoff = timezone.now().date() - timedelta(days=DUPLICATE_WINDOW_DAYS)
        return (Job.objects
                .filter(title__iexact=title, company__iexact=company, posted_at__gte=cutoff)
                .exclude(url=url)
                .exclude(source=source)
                .only('pk', 'source', 'quality_score', 'company_logo', 'salary_min', 'salary_max',
                      'currency', 'salary_min_usd', 'salary_max_usd')
                .order_by('-quality_score')
                .first())
