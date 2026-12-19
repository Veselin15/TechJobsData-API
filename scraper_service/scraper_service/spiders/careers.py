import html
import json
from datetime import datetime, timedelta, timezone

import scrapy

from ..items import JobItem


# Tech companies whose careers pages run on Greenhouse, Lever or Ashby, all
# of which publish open roles through a public JSON job-board API meant for
# exactly this (embedding listings elsewhere). (platform, board id, name)
CAREER_BOARDS = [
    # Greenhouse
    ('greenhouse', 'stripe', 'Stripe'), ('greenhouse', 'airbnb', 'Airbnb'),
    ('greenhouse', 'gitlab', 'GitLab'), ('greenhouse', 'cloudflare', 'Cloudflare'),
    ('greenhouse', 'datadog', 'Datadog'), ('greenhouse', 'figma', 'Figma'),
    ('greenhouse', 'discord', 'Discord'), ('greenhouse', 'robinhood', 'Robinhood'),
    ('greenhouse', 'coinbase', 'Coinbase'), ('greenhouse', 'dropbox', 'Dropbox'),
    ('greenhouse', 'reddit', 'Reddit'), ('greenhouse', 'pinterest', 'Pinterest'),
    ('greenhouse', 'lyft', 'Lyft'), ('greenhouse', 'twilio', 'Twilio'),
    ('greenhouse', 'mongodb', 'MongoDB'), ('greenhouse', 'elastic', 'Elastic'),
    ('greenhouse', 'databricks', 'Databricks'), ('greenhouse', 'gusto', 'Gusto'),
    ('greenhouse', 'airtable', 'Airtable'), ('greenhouse', 'asana', 'Asana'),
    ('greenhouse', 'grafanalabs', 'Grafana Labs'), ('greenhouse', 'vercel', 'Vercel'),
    ('greenhouse', 'duolingo', 'Duolingo'), ('greenhouse', 'instacart', 'Instacart'),
    ('greenhouse', 'affirm', 'Affirm'), ('greenhouse', 'brex', 'Brex'),
    ('greenhouse', 'chime', 'Chime'), ('greenhouse', 'okta', 'Okta'),
    ('greenhouse', 'samsara', 'Samsara'), ('greenhouse', 'toast', 'Toast'),
    ('greenhouse', 'n26', 'N26'), ('greenhouse', 'contentful', 'Contentful'),
    ('greenhouse', 'celonis', 'Celonis'), ('greenhouse', 'hellofresh', 'HelloFresh'),
    ('greenhouse', 'wolt', 'Wolt'), ('greenhouse', 'squarespace', 'Squarespace'),
    ('greenhouse', 'intercom', 'Intercom'), ('greenhouse', 'monzo', 'Monzo'),
    ('greenhouse', 'wise', 'Wise'), ('greenhouse', 'sumup', 'SumUp'),
    ('greenhouse', 'trivago', 'trivago'), ('greenhouse', 'circleci', 'CircleCI'),
    ('greenhouse', 'launchdarkly', 'LaunchDarkly'), ('greenhouse', 'pagerduty', 'PagerDuty'),
    ('greenhouse', 'newrelic', 'New Relic'), ('greenhouse', 'fastly', 'Fastly'),
    ('greenhouse', 'algolia', 'Algolia'),
    # Lever
    ('lever', 'palantir', 'Palantir'), ('lever', 'outreach', 'Outreach'),
    ('lever', 'blablacar', 'BlaBlaCar'), ('lever', 'zopa', 'Zopa'), ('lever', 'nium', 'Nium'),
    # Ashby
    ('ashby', 'ramp', 'Ramp'), ('ashby', 'notion', 'Notion'), ('ashby', 'linear', 'Linear'),
    ('ashby', 'openai', 'OpenAI'), ('ashby', 'supabase', 'Supabase'), ('ashby', 'posthog', 'PostHog'),
    ('ashby', 'replit', 'Replit'), ('ashby', 'perplexity', 'Perplexity'), ('ashby', 'vanta', 'Vanta'),
    ('ashby', 'langchain', 'LangChain'), ('ashby', 'elevenlabs', 'ElevenLabs'),
    ('ashby', 'synthesia', 'Synthesia'), ('ashby', 'n8n', 'n8n'), ('ashby', 'cohere', 'Cohere'),
    ('ashby', 'modal', 'Modal'), ('ashby', 'clickhouse', 'ClickHouse'), ('ashby', 'render', 'Render'),
    ('ashby', 'railway', 'Railway'), ('ashby', 'resend', 'Resend'),
]

SOURCE = "Careers page"
MAX_AGE_DAYS = 30

EMPLOYMENT_MAP = {
    'fulltime': 'Full-time', 'full-time': 'Full-time', 'full time': 'Full-time', 'permanent': 'Full-time',
    'parttime': 'Part-time', 'part-time': 'Part-time', 'part time': 'Part-time',
    'contract': 'Contract', 'contractor': 'Contract', 'temporary': 'Contract', 'fixed term': 'Contract',
    'intern': 'Internship', 'internship': 'Internship', 'freelance': 'Freelance',
}
WORKPLACE_MAP = {'remote': 'Remote', 'hybrid': 'Hybrid', 'onsite': 'On-site', 'on-site': 'On-site'}


def _parse_iso(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except ValueError:
        return None


class CareersSpider(scrapy.Spider):
    """
    Open roles straight from tech companies' own careers pages (Greenhouse,
    Lever and Ashby job-board APIs). These listings carry the employer's
    own data: work model, employment type and often a salary range.
    Only roles published in the last MAX_AGE_DAYS are kept.
    """
    name = "careers"
    custom_settings = {'DOWNLOAD_DELAY': 0.5, 'CONCURRENT_REQUESTS': 4}

    async def start(self):
        self.cutoff = datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)
        for platform, board, company in CAREER_BOARDS:
            if platform == 'greenhouse':
                url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true"
            elif platform == 'lever':
                url = f"https://api.lever.co/v0/postings/{board}?mode=json"
            else:
                url = f"https://api.ashbyhq.com/posting-api/job-board/{board}?includeCompensation=true"
            yield scrapy.Request(url, callback=getattr(self, f"parse_{platform}"),
                                 cb_kwargs={'company': company})

    def _load(self, response):
        try:
            return json.loads(response.text)
        except json.JSONDecodeError:
            self.logger.error("Invalid JSON from %s", response.url)
            return None

    def _fresh(self, published):
        return published is None or published >= self.cutoff

    # --- Greenhouse -------------------------------------------------------
    def parse_greenhouse(self, response, company):
        data = self._load(response) or {}
        for job in data.get('jobs') or []:
            published = _parse_iso(job.get('first_published') or job.get('updated_at'))
            if not self._fresh(published):
                continue
            title = (job.get('title') or '').strip()
            url = job.get('absolute_url')
            if not title or not url:
                continue
            location = ((job.get('location') or {}).get('name') or '').strip()
            yield JobItem(
                title=title,
                company=job.get('company_name') or company,
                location=location or "Not Specified",
                url=url,
                posted_at=(published or datetime.now(timezone.utc)).date(),
                # Greenhouse HTML-escapes the description markup
                description=html.unescape(job.get('content') or ''),
                source=SOURCE,
                skills=[],
                salary_min=None, salary_max=None, currency=None,
                company_logo="",
            )

    # --- Lever ------------------------------------------------------------
    def parse_lever(self, response, company):
        data = self._load(response)
        if not isinstance(data, list):
            return
        for job in data:
            try:
                published = datetime.fromtimestamp(int(job.get('createdAt')) / 1000, tz=timezone.utc)
            except (TypeError, ValueError, OSError):
                published = None
            if not self._fresh(published):
                continue
            title = (job.get('text') or '').strip()
            url = job.get('hostedUrl')
            if not title or not url:
                continue
            categories = job.get('categories') or {}
            locations = categories.get('allLocations') or [categories.get('location')]
            location = ", ".join(l for l in locations if l)[:300]

            sections = [job.get('description') or '']
            for block in job.get('lists') or []:
                sections.append(f"<h3>{block.get('text') or ''}</h3><ul>{block.get('content') or ''}</ul>")
            sections.append(job.get('additional') or '')

            salary_min = salary_max = currency = None
            salary = job.get('salaryRange') or {}
            if salary and 'year' in str(salary.get('interval') or 'year'):
                salary_min, salary_max = salary.get('min'), salary.get('max')
                currency = salary.get('currency') or 'USD'

            yield JobItem(
                title=title,
                company=company,
                location=location or "Not Specified",
                url=url,
                posted_at=(published or datetime.now(timezone.utc)).date(),
                description="\n".join(sections),
                source=SOURCE,
                skills=[],
                salary_min=salary_min, salary_max=salary_max, currency=currency,
                company_logo="",
                employment_type=EMPLOYMENT_MAP.get(str(categories.get('commitment') or '').strip().lower()),
                remote_type=WORKPLACE_MAP.get(str(job.get('workplaceType') or '').lower()),
            )

    # --- Ashby ------------------------------------------------------------
    def parse_ashby(self, response, company):
        data = self._load(response) or {}
        for job in data.get('jobs') or []:
            if job.get('isListed') is False:
                continue
            published = _parse_iso(job.get('publishedAt'))
            if not self._fresh(published):
                continue
            title = (job.get('title') or '').strip()
            url = job.get('jobUrl')
            if not title or not url:
                continue
            locations = [job.get('location')] + [
                loc.get('location') for loc in job.get('secondaryLocations') or [] if isinstance(loc, dict)
            ]
            location = ", ".join(dict.fromkeys(l for l in locations if l))[:300]

            salary_min = salary_max = currency = None
            for tier in ((job.get('compensation') or {}).get('compensationTiers') or []):
                for comp in tier.get('components') or []:
                    if comp.get('compensationType') == 'Salary' and '1 YEAR' in str(comp.get('interval')):
                        salary_min, salary_max = comp.get('minValue'), comp.get('maxValue')
                        currency = comp.get('currencyCode') or 'USD'
                        break
                if salary_min or salary_max:
                    break

            remote_type = WORKPLACE_MAP.get(str(job.get('workplaceType') or '').lower())
            if not remote_type and job.get('isRemote'):
                remote_type = 'Remote'

            yield JobItem(
                title=title,
                company=company,
                location=location or "Not Specified",
                url=url,
                posted_at=(published or datetime.now(timezone.utc)).date(),
                description=job.get('descriptionHtml') or job.get('descriptionPlain') or '',
                source=SOURCE,
                skills=[],
                salary_min=salary_min, salary_max=salary_max, currency=currency,
                company_logo="",
                employment_type=EMPLOYMENT_MAP.get(str(job.get('employmentType') or '').strip().lower()),
                remote_type=remote_type,
            )
