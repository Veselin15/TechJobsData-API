from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from core.guides import GUIDES
from core import companies, landing, salaries
from .models import Job

SITEMAP_MIN_QUALITY = 70


class StaticPagesSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.6
    protocol = 'https'

    def items(self):
        return ['index', 'job_list', 'insights', 'developer_guide', 'resume_match',
                'pricing', 'guide_list', 'about', 'contact', 'privacy', 'terms']

    def location(self, item):
        return reverse(item)


class GuideSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.7
    protocol = 'https'

    def items(self):
        return GUIDES

    def lastmod(self, obj):
        return obj['published']

    def location(self, obj):
        return reverse('guide_detail', args=[obj['slug']])


class JobSitemap(Sitemap):
    limit = 10000
    changefreq = "daily"
    priority = 0.8
    protocol = 'https'

    def items(self):
        # Only substantial listings: pages with a real description and
        # enough structure to stand alone. Thin listings stay reachable
        # through the job board but are not pushed to Google — thousands
        # of near-empty pages in the sitemap is what "low value content"
        # reviews punish.
        return (
            Job.objects.exclude(description__isnull=True)
            .exclude(description='')
            # Listings expire after 30 days, so tens of thousands of short-lived
            # job URLs crowded out the evergreen landing / salary / company
            # pages (Search Console: 30K "discovered, not indexed"). Only the
            # strongest listings go in; the rest stay reachable by links.
            .filter(quality_score__gte=SITEMAP_MIN_QUALITY)
            .order_by('-posted_at')
            .only('id', 'posted_at')  # never load descriptions just to list URLs
        )

    def lastmod(self, obj):
        # Tells Google when the page was last updated
        return obj.posted_at

    def location(self, obj):
        # Returns the URL for each specific job
        return reverse('job_detail', args=[obj.pk])

class LandingSitemap(Sitemap):
    """Skill / city / remote landing pages that clear the thin-page threshold."""
    changefreq = "daily"
    priority = 0.85
    protocol = 'https'

    def items(self):
        return ['hub'] + [(s, c, r) for s, c, r, _ in landing.live_pages()]

    def location(self, item):
        if item == 'hub':
            return reverse('jobs_hub')
        skill, city, remote = item
        if skill and city:
            return reverse('jobs_skill_city', args=[skill, city])
        if skill and remote:
            return reverse('jobs_skill_remote', args=[skill])
        if skill:
            return reverse('jobs_skill', args=[skill])
        if city:
            return reverse('jobs_city', args=[city])
        return reverse('jobs_remote')


class CompanySitemap(Sitemap):
    changefreq = "daily"
    priority = 0.7
    protocol = 'https'

    def items(self):
        return ['index'] + list(companies.directory().keys())

    def location(self, item):
        return reverse('companies') if item == 'index' else reverse('company_detail', args=[item])


class SalarySitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.8
    protocol = 'https'

    def items(self):
        return ['hub'] + salaries.live_pages()

    def location(self, item):
        if item == 'hub':
            return reverse('salaries')
        skill, city = item
        if skill and city:
            return reverse('salary_skill_city', args=[skill, city])
        if skill:
            return reverse('salary_skill', args=[skill])
        return reverse('salary_city', args=[city])
