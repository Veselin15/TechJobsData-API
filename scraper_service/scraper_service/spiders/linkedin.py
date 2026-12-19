import asyncio
from datetime import timedelta
from urllib.parse import urlencode

import scrapy
from django.utils import timezone

from ..items import JobItem
from ..utils import parse_relative_date, canonicalize_url


# LinkedIn's own job criteria, mapped onto our labels. "Mid-Senior level" is
# LinkedIn's default for most postings, so it says little: the title and the
# years of experience decide those.
SENIORITY_MAP = {
    'internship': 'Junior',
    'entry level': 'Junior',
    'associate': 'Junior',
    'director': 'Lead',
    'executive': 'Lead',
}
EMPLOYMENT_MAP = {
    'full-time': 'Full-time',
    'part-time': 'Part-time',
    'contract': 'Contract',
    'temporary': 'Contract',
    'internship': 'Internship',
}
# f_WT: LinkedIn's workplace-type filter
WORKPLACE_FILTER = {'Remote': '2', 'Hybrid': '3', 'On-site': '1'}
# f_TPR: only postings from the last N seconds
RECENT_WINDOW = {'day': 'r86400', 'week': 'r604800', 'month': 'r2592000'}


class LinkedInSpider(scrapy.Spider):
    """
    LinkedIn's public (guest) job search. Arguments:
      keyword   search terms (default Python)
      location  LinkedIn location text (default Europe)
      workplace Remote / Hybrid / On-site: filter, and label the results
      recent    day / week / month: only postings from that window (default week)
    Jobs already in the database are skipped before their detail page is
    fetched, so repeated runs only spend requests on new postings.
    """
    name = "linkedin"

    PAGE_SIZE = 25
    MAX_PAGES = 10

    async def start(self):
        self.keyword = getattr(self, 'keyword', 'Python')
        self.location = getattr(self, 'location', 'Europe')
        self.workplace = getattr(self, 'workplace', '') or ''
        self.recent = getattr(self, 'recent', 'week')
        # ORM calls are sync-only: run the lookup off the event loop
        self.known_urls = await asyncio.to_thread(self._load_known_urls)
        self.skipped_known = 0
        yield self._list_request(0)

    def _load_known_urls(self):
        from jobs.models import Job
        cutoff = timezone.now().date() - timedelta(days=45)
        return set(Job.objects.filter(source="LinkedIn", posted_at__gte=cutoff)
                   .values_list('url', flat=True))

    def _list_request(self, page_num):
        params = {'keywords': self.keyword, 'location': self.location,
                  'start': page_num * self.PAGE_SIZE}
        if self.recent in RECENT_WINDOW:
            params['f_TPR'] = RECENT_WINDOW[self.recent]
        if self.workplace in WORKPLACE_FILTER:
            params['f_WT'] = WORKPLACE_FILTER[self.workplace]
        url = ("https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?"
               + urlencode(params))
        return scrapy.Request(url, callback=self.parse_list,
                              meta={'impersonate': 'chrome110', 'page_num': page_num})

    def parse_list(self, response):
        cards = response.css("li")
        self.logger.info("Page %s: %s cards", response.meta['page_num'], len(cards))

        for card in cards:
            title = card.css("h3.base-search-card__title::text").get()
            raw_url = card.css("a.base-card__full-link::attr(href)").get()
            if not title or not raw_url:
                continue

            clean_url = raw_url.split('?')[0]
            if canonicalize_url(clean_url) in self.known_urls:
                self.skipped_known += 1
                continue

            company = (card.css("h4.base-search-card__subtitle a::text").get()
                       or card.css("h4.base-search-card__subtitle::text").get() or "")
            location = card.css("span.job-search-card__location::text").get()
            date_attr = card.css('time::attr(datetime)').get()
            date_text = card.css('time::text').get()
            logo = card.css("img.artdeco-entity-image::attr(data-delayed-url)").get() or ""
            salary_text = " ".join(card.css(".job-search-card__salary-info::text").getall()).strip()

            item = JobItem()
            item['title'] = title.strip()
            item['company'] = company.strip() or "Unknown"
            item['location'] = (location or "").strip() or "Not Specified"
            item['url'] = clean_url
            item['source'] = "LinkedIn"
            item['posted_at'] = self._posted_at(date_attr, date_text)
            item['skills'] = []
            item['salary_min'] = None
            item['salary_max'] = None
            item['currency'] = None
            item['company_logo'] = logo if logo.startswith('https://media.licdn.com/') else ""
            if self.workplace in WORKPLACE_FILTER:
                item['remote_type'] = self.workplace

            job_id = self._job_id(card, raw_url)
            if job_id:
                yield scrapy.Request(
                    f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}",
                    callback=self.parse_detail,
                    meta={'item': item, 'salary_text': salary_text, 'impersonate': 'chrome110'},
                )
            else:
                item['description'] = salary_text
                yield item

        page_num = response.meta['page_num']
        if len(cards) >= self.PAGE_SIZE - 5 and page_num + 1 < self.MAX_PAGES:
            yield self._list_request(page_num + 1)

    @staticmethod
    def _job_id(card, raw_url):
        urn = card.css("[data-entity-urn]::attr(data-entity-urn)").get() or ""
        if urn.rsplit(':', 1)[-1].isdigit():
            return urn.rsplit(':', 1)[-1]
        if "view/" in raw_url:
            slug = raw_url.split("view/")[1].split("/")[0].split("?")[0]
            tail = slug.split('-')[-1]
            if tail.isdigit():
                return tail
        return None

    @staticmethod
    def _posted_at(date_attr, date_text):
        if date_attr:
            try:
                from datetime import date
                return date.fromisoformat(date_attr[:10])
            except ValueError:
                pass
        return parse_relative_date(date_text)

    def parse_detail(self, response):
        item = response.meta['item']

        text_content = response.css("div.show-more-less-html__markup *::text").getall()
        description = " ".join(t.strip() for t in text_content if t.strip())
        salary_text = (" ".join(response.css(".salary.compensation__salary::text").getall()).strip()
                       or response.meta.get('salary_text') or "")
        # Salary shown above the description is the most reliable figure:
        # put it first so the salary parser sees it before prose numbers.
        item['description'] = f"Salary: {salary_text}\n\n{description}" if salary_text else description

        criteria = {}
        for row in response.css("li.description__job-criteria-item"):
            key = (row.css("h3::text").get() or "").strip().lower()
            value = (row.css("span::text").get() or "").strip()
            if key:
                criteria[key] = value
        item['seniority'] = SENIORITY_MAP.get(criteria.get('seniority level', '').lower())
        item['employment_type'] = EMPLOYMENT_MAP.get(criteria.get('employment type', '').lower())

        if not item.get('company_logo'):
            logo = response.css("img.artdeco-entity-image::attr(data-delayed-url)").get() or ""
            if logo.startswith('https://media.licdn.com/'):
                item['company_logo'] = logo

        yield item

    def closed(self, reason):
        self.logger.info("Skipped %s already-stored LinkedIn jobs", getattr(self, 'skipped_known', 0))
