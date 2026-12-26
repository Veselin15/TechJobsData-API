from django.test import TestCase, override_settings

from jobs.models import Job
from jobs.sitemaps import SITEMAP_MIN_QUALITY, JobSitemap


@override_settings(
    ALLOWED_HOSTS=['techjobsdata.com', 'www.techjobsdata.com', 'testserver'],
    CANONICAL_HOST='www.techjobsdata.com',
    CANONICAL_REDIRECT_HOSTS=['techjobsdata.com'],
)
class CanonicalHostTests(TestCase):
    def test_bare_domain_redirects_to_www_keeping_path_and_query(self):
        r = self.client.get('/jobs/?q=python', HTTP_HOST='techjobsdata.com')
        self.assertEqual(r.status_code, 301)
        self.assertEqual(r['Location'], 'https://www.techjobsdata.com/jobs/?q=python')

    def test_www_is_served_directly(self):
        r = self.client.get('/robots.txt', HTTP_HOST='www.techjobsdata.com')
        self.assertEqual(r.status_code, 200)

    def test_post_is_not_redirected(self):
        r = self.client.post('/alerts/subscribe/', HTTP_HOST='techjobsdata.com')
        self.assertNotEqual(r.status_code, 301)

    def test_other_hosts_untouched(self):
        r = self.client.get('/robots.txt')
        self.assertEqual(r.status_code, 200)


class ExpiredJobTests(TestCase):
    def test_deleted_job_returns_410_with_expired_page(self):
        r = self.client.get('/job/999999999/')
        self.assertEqual(r.status_code, 410)
        self.assertContains(r, 'This job is no longer available', status_code=410)
        self.assertContains(r, 'noindex', status_code=410)


class JobSitemapTests(TestCase):
    def _job(self, n, quality):
        return Job.objects.create(
            title=f'Engineer {n}', company='Co', url=f'https://example.test/{n}',
            source='Test', description='A real description.', quality_score=quality,
        )

    def test_only_strong_listings_are_listed(self):
        strong = self._job(1, SITEMAP_MIN_QUALITY)
        weak = self._job(2, SITEMAP_MIN_QUALITY - 1)
        ids = {j.pk for j in JobSitemap().items()}
        self.assertIn(strong.pk, ids)
        self.assertNotIn(weak.pk, ids)
