import json
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import scrapy

from ..items import JobItem


class HimalayasSpider(scrapy.Spider):
    """
    Himalayas (https://himalayas.app/api): remote jobs with structured salary,
    seniority, employment type and company logos. The full feed is ~100k
    listings of every kind, so we page through its keyword search (newest
    first) for tech roles only and stop once results get older than
    MAX_AGE_DAYS. Every listing links back to its Himalayas page.
    """
    name = "himalayas"
    allowed_domains = ["himalayas.app"]

    SEARCH_URL = "https://himalayas.app/jobs/api/search"
    QUERIES = [
        "software engineer", "developer", "frontend", "backend", "full stack",
        "data engineer", "data scientist", "machine learning", "devops", "cloud engineer",
        "security engineer", "qa engineer", "mobile developer", "product manager",
        "product designer", "python", "javascript", "java", "golang", "site reliability",
    ]
    MAX_PAGES = 5            # 20 jobs a page
    MAX_AGE_DAYS = 30

    SENIORITY_MAP = {
        'entry-level': 'Junior', 'junior': 'Junior', 'intern': 'Junior',
        'mid-level': 'Mid-Level', 'senior': 'Senior', 'manager': 'Lead',
        'director': 'Lead', 'executive': 'Lead', 'lead': 'Lead',
    }
    EMPLOYMENT_MAP = {
        'full time': 'Full-time', 'part time': 'Part-time', 'contractor': 'Contract',
        'contract': 'Contract', 'temporary': 'Contract', 'intern': 'Internship',
        'internship': 'Internship', 'freelance': 'Freelance',
    }
    PERIOD_MULTIPLIER = {'annual': 1, 'year': 1, 'month': 12, 'week': 52, 'hour': 2080, 'day': 260}

    async def start(self):
        for query in self.QUERIES:
            yield self._request(query, 1)

    def _request(self, query, page):
        params = {'q': query, 'sort': 'recent', 'page': page}
        return scrapy.Request(f"{self.SEARCH_URL}?{urlencode(params)}", callback=self.parse,
                              cb_kwargs={'query': query, 'page': page})

    def parse(self, response, query, page):
        try:
            jobs = json.loads(response.text).get('jobs') or []
        except json.JSONDecodeError:
            self.logger.error("Himalayas returned invalid JSON for %r", query)
            return

        cutoff = datetime.now(timezone.utc) - timedelta(days=self.MAX_AGE_DAYS)
        fresh = 0
        for job in jobs:
            try:
                published = datetime.fromtimestamp(int(job.get('pubDate')), tz=timezone.utc)
            except (TypeError, ValueError, OSError):
                published = datetime.now(timezone.utc)
            if published < cutoff:
                continue
            fresh += 1
            item = self._item(job, published)
            if item:
                yield item

        if fresh and len(jobs) >= 20 and page < self.MAX_PAGES:
            yield self._request(query, page + 1)

    def _item(self, job, published):
        url = job.get('guid') or job.get('applicationLink')
        title = (job.get('title') or "").strip()
        if not url or not title:
            return None

        restrictions = [r for r in (job.get('locationRestrictions') or []) if isinstance(r, str)]
        location = "Remote — " + ", ".join(restrictions[:4]) if restrictions else "Remote — Worldwide"

        seniority = None
        for level in job.get('seniority') or []:
            seniority = self.SENIORITY_MAP.get(str(level).strip().lower())
            if seniority:
                break

        salary_min = salary_max = None
        currency = None
        multiplier = self.PERIOD_MULTIPLIER.get(str(job.get('salaryPeriod') or 'annual').lower(), 1)
        try:
            if job.get('minSalary'):
                salary_min = int(float(job['minSalary'])) * multiplier
            if job.get('maxSalary'):
                salary_max = int(float(job['maxSalary'])) * multiplier
        except (TypeError, ValueError):
            salary_min = salary_max = None
        if salary_min or salary_max:
            currency = (job.get('currency') or 'USD').upper()

        return JobItem(
            title=title,
            company=job.get('companyName') or "Unknown",
            location=location,
            url=url,
            posted_at=published.date(),
            description=job.get('description') or job.get('excerpt') or "",
            source="Himalayas",
            skills=[],
            seniority=seniority,
            salary_min=salary_min,
            salary_max=salary_max,
            currency=currency,
            company_logo=job.get('companyLogo') or "",
            employment_type=self.EMPLOYMENT_MAP.get(str(job.get('employmentType') or '').strip().lower()),
            remote_type="Remote",  # Himalayas lists remote jobs only
        )
