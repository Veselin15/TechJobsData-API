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


class IndexNowTests(TestCase):
    def test_key_file_and_llms_txt_are_served(self):
        from django.conf import settings
        r = self.client.get(f'/{settings.INDEXNOW_KEY}.txt')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content.decode(), settings.INDEXNOW_KEY)
        r = self.client.get('/llms.txt')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, '# TechJobsData')

    def test_collect_urls_only_sends_new_jobs(self):
        from datetime import timedelta
        from django.utils import timezone
        from jobs import indexnow
        new = Job.objects.create(title='New', company='Co', url='https://example.test/n',
                                 source='Test', description='d', quality_score=90)
        old = Job.objects.create(title='Old', company='Co', url='https://example.test/o',
                                 source='Test', description='d', quality_score=90)
        Job.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=3))
        urls = indexnow.collect_urls()
        self.assertIn(f'https://www.techjobsdata.com/job/{new.pk}/', urls)
        self.assertNotIn(f'https://www.techjobsdata.com/job/{old.pk}/', urls)
        self.assertIn('https://www.techjobsdata.com/salaries/', urls)

    def test_submit_batches_and_survives_errors(self):
        from unittest import mock
        import requests
        from jobs import indexnow
        ok = mock.Mock(status_code=202)
        with mock.patch.object(indexnow.requests, 'post', return_value=ok) as post:
            self.assertEqual(indexnow.submit([f'https://x/{i}' for i in range(10_001)]), 10_001)
            self.assertEqual(post.call_count, 2)
            self.assertEqual(post.call_args.kwargs['json']['host'], 'www.techjobsdata.com')
        with mock.patch.object(indexnow.requests, 'post', side_effect=requests.ConnectionError):
            self.assertEqual(indexnow.submit(['https://x/1']), 0)

    def test_cleanup_reports_removed_urls(self):
        from datetime import date, timedelta
        from unittest import mock
        from jobs import tasks
        job = Job.objects.create(title='Old', company='Co', url='https://example.test/x',
                                 source='Test', posted_at=date.today() - timedelta(days=40))
        with mock.patch('jobs.indexnow.submit', return_value=1) as submit:
            tasks.cleanup_old_jobs()
        submit.assert_called_once_with([f'https://www.techjobsdata.com/job/{job.pk}/'])
        self.assertFalse(Job.objects.filter(pk=job.pk).exists())
