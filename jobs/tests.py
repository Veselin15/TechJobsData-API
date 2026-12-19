"""
Tests for the layered search engine (jobs.search).

These run against a real Postgres test database: the tsvector trigger from
migration 0007 fires on insert, so what's tested here is the actual
production search path, not a mock.
"""
from django.test import SimpleTestCase, TestCase

from jobs.models import Job
from jobs.search import (
    complete_prefixes, correct_typos, expand_synonyms, search_jobs,
)


def make_job(title, *, company='TestCo', skills=None, description='',
             url=None, **extra):
    return Job.objects.create(
        title=title,
        company=company,
        url=url or f'https://example.test/{abs(hash(title + company))}',
        source='Test',
        skills=skills or [],
        description=description,
        **extra,
    )


class QueryRewritingTests(TestCase):
    """Pure-Python layers: no database needed."""

    def test_synonym_expansion(self):
        self.assertIn('javascript', expand_synonyms('js developer'))
        self.assertIn('kubernetes', expand_synonyms('k8s'))
        # Quoted phrases are left untouched
        self.assertEqual(expand_synonyms('"exact phrase"'), '"exact phrase"')

    def test_two_word_alias(self):
        self.assertIn('node.js', expand_synonyms('node js developer'))

    def test_typo_correction(self):
        self.assertEqual(correct_typos('pyton'), 'python')
        self.assertEqual(correct_typos('pyton develper'), 'python developer')
        self.assertIsNone(correct_typos('python'))  # nothing to fix

    def test_prefix_completion(self):
        self.assertEqual(complete_prefixes('javascr'), 'javascript')
        self.assertIsNone(complete_prefixes('python'))  # already complete


class SearchEngineTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.python_job = make_job(
            'Senior Python Developer', skills=['Python', 'Django'],
            description='Strong Python and Django experience required.')
        cls.python_mention = make_job(
            'DevOps Engineer', skills=['Docker'],
            description='Occasionally you will touch Python scripts.')
        cls.java_job = make_job(
            'Java Backend Engineer', skills=['Java'],
            description='Java and Spring Boot backend services.')
        cls.js_job = make_job(
            'JavaScript Frontend Developer', skills=['JavaScript', 'React'],
            description='Modern JavaScript with React.')
        cls.go_job = make_job(
            'Platform Engineer', skills=['Go', 'Kubernetes'],
            description='Microservices written in Go on Kubernetes.')
        cls.tax_job = make_job(
            'Tax Advisor', company='Steuerkanzlei Schmidt',
            description='We go far for our clients. Ready to go? No tech.')

    def search(self, q):
        return search_jobs(Job.objects.all(), q)

    def test_java_does_not_match_javascript(self):
        result = self.search('java')
        titles = {j.title for j in result.queryset}
        self.assertIn('Java Backend Engineer', titles)
        self.assertNotIn('JavaScript Frontend Developer', titles)

    def test_js_synonym_finds_javascript(self):
        result = self.search('js')
        titles = {j.title for j in result.queryset}
        self.assertIn('JavaScript Frontend Developer', titles)

    def test_title_match_outranks_description_mention(self):
        result = self.search('python')
        ranked = list(result.queryset.order_by('-rank'))
        self.assertEqual(ranked[0].title, 'Senior Python Developer')
        # The description-only mention still matches, just lower
        self.assertIn(self.python_mention, ranked)

    def test_typo_is_corrected_and_reported(self):
        result = self.search('pyton')
        self.assertEqual(result.corrected_query, 'python')
        self.assertIn(self.python_job, result.queryset)

    def test_prefix_search_as_you_type(self):
        result = self.search('javascr')
        self.assertIn(self.js_job, result.queryset)

    def test_ambiguous_go_matches_skill_not_prose(self):
        """'go' must find Go jobs, not every listing containing the verb."""
        result = self.search('go')
        jobs = set(result.queryset)
        self.assertIn(self.go_job, jobs)
        self.assertNotIn(self.tax_job, jobs)

    def test_golang_alias_hits_go_jobs(self):
        result = self.search('golang')
        self.assertIn(self.go_job, result.queryset)

    def test_fuzzy_fallback_for_misspelled_company(self):
        result = self.search('Steuerkanzlei Schmid')
        self.assertIn(self.tax_job, result.queryset)

    def test_empty_query_returns_everything(self):
        result = self.search('')
        self.assertEqual(result.matched_with, 'none')
        self.assertEqual(result.queryset.count(), Job.objects.count())

    def test_nonsense_query_returns_empty_not_error(self):
        result = self.search('xqzwvkj')
        self.assertEqual(result.queryset.count(), 0)

    def test_multiword_query_requires_all_terms(self):
        result = self.search('senior python developer')
        self.assertIn(self.python_job, result.queryset)
        self.assertNotIn(self.java_job, result.queryset)


class SalaryParserTests(SimpleTestCase):
    """parse_salary must find real pay and ignore look-alike numbers."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        import sys
        from pathlib import Path
        from django.conf import settings
        root = str(Path(settings.BASE_DIR) / 'scraper_service')
        if root not in sys.path:
            sys.path.insert(0, root)
        from scraper_service.utils import parse_salary
        cls.parse = staticmethod(parse_salary)

    def test_real_salaries(self):
        self.assertEqual(self.parse('Salary: $120k - $150k per year')[:2], (120000, 150000))
        self.assertEqual(self.parse('Compensation 80-100k EUR')[:3], (80000, 100000, 'EUR'))
        self.assertEqual(self.parse('£65,000 - £75,000')[:2], (65000, 75000))
        self.assertEqual(self.parse('Base salary of $140,000')[:2], (140000, 140000))
        self.assertEqual(self.parse('Pay: 5,000 per month')[:2], (60000, 60000))
        self.assertEqual(self.parse('Bruto maandsalaris tussen de €5.000,- en €7.000,-')[:3], (60000, 84000, 'EUR'))
        self.assertEqual(self.parse('Een salaris tussen de €3.000 en €5.000')[:2], (36000, 60000))
        self.assertEqual(self.parse('Retribuzione RAL: 30/45k')[:2], (30000, 45000))
        self.assertEqual(self.parse('salary between $100k and $130k')[:2], (100000, 130000))
        self.assertEqual(self.parse('Backend Java Engineer (salary up to GBP 250k+)')[:3], (250000, 250000, 'GBP'))

    def test_not_salaries(self):
        for text in (
            'Manage web architecture at scale (handling 20krpm and above).',
            'We partner with 40K+ companies of all sizes.',
            'Experience with r10k / Code Manager workflows.',
            'Scale our database to 50k writes on the codebase.',
            'We have 10,000-20,000 employees worldwide.',
            'Join a team serving 2M+ users and 300k customers.',
            'Matching 401k plan.',
            'Rated 4.7 on Trustpilot, based on 60,000 reviews.',
            'Information Security Management System (ISO/IEC 27001)',
            'One $500K customer becomes a $2M customer.',
            'Earned 190K+ GitHub stars.',
            'DevOps Engineer (GCP) - Remote Work | REF#311518',
            'Available 24/7 with 3 to 5 years of experience.',
        ):
            with self.subTest(text=text):
                self.assertEqual(self.parse(text), (None, None, None))


class ExtractorTests(SimpleTestCase):
    """Seniority, experience, employment type, category, language and visa."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        import sys
        from pathlib import Path
        from django.conf import settings
        root = str(Path(settings.BASE_DIR) / 'scraper_service')
        if root not in sys.path:
            sys.path.insert(0, root)
        from scraper_service import utils
        cls.u = utils

    def test_seniority_from_title_order(self):
        s = self.u.extract_seniority
        self.assertEqual(s('Senior Art Director', ''), 'Lead')
        self.assertEqual(s('Junior Marketing Manager - DACH', ''), 'Junior')
        self.assertEqual(s('Software Engineer II', ''), 'Mid-Level')
        self.assertEqual(s('Werkstudent Data Engineering', ''), 'Junior')
        self.assertEqual(s('Staff Software Engineer', ''), 'Lead')

    def test_plain_manager_is_not_lead(self):
        self.assertEqual(self.u.extract_seniority('Social Media Manager', ''), 'Not Specified')
        self.assertEqual(self.u.extract_seniority('Account Manager', 'We lead the market.'), 'Not Specified')

    def test_seniority_from_years_and_hint(self):
        s = self.u.extract_seniority
        self.assertEqual(s('Product Manager', 'You bring 5-7 years of product management experience.'), 'Senior')
        self.assertEqual(s('Backend Developer', 'mindestens 3 Jahre Berufserfahrung'), 'Mid-Level')
        self.assertEqual(s('Data Analyst', '', hint='Junior'), 'Junior')
        self.assertEqual(s('Senior Data Analyst', '', hint='Junior'), 'Senior')  # title wins

    def test_experience_years(self):
        e = self.u.extract_experience_years
        self.assertEqual(e('3+ years of Python and 5+ years of backend experience'), 5)
        self.assertEqual(e('2 ans d\'expérience minimum'), 2)
        self.assertIsNone(e('Founded 25 years ago, we have experience in...'))
        self.assertIsNone(e('A great team.'))

    def test_employment_type(self):
        d = self.u.detect_employment_type
        self.assertEqual(d('Engineer', 'Your employment contract includes 30 days off.'), '')
        self.assertEqual(d('Engineer', 'This is a permanent contract, full-time.'), 'Full-time')
        self.assertEqual(d('Engineer', 'Wir bieten einen unbefristeten Vertrag in Vollzeit.'), 'Full-time')
        self.assertEqual(d('Engineer', '12 month contract role, B2B.'), 'Contract')
        self.assertEqual(d('Marketing Manager in Teilzeit', ''), 'Part-time')
        self.assertEqual(d('Engineer', 'We have a great internship program for students.'), '')

    def test_categories(self):
        c = lambda t: self.u.classify_role(t, [])
        self.assertEqual(c('Développeur Java - CDI'), 'Backend')
        self.assertEqual(c('IT-Supporter im Gesundheitswesen'), 'IT & Support')
        self.assertEqual(c('Embedded Software Engineer - Robotics'), 'Embedded & Hardware')
        self.assertEqual(c('Account Executive Außendienst'), 'Sales & Marketing')
        self.assertEqual(c('HR Generalist'), 'Business & Operations')
        self.assertEqual(c('Head of Customer Services - Data center'), 'Customer Success')
        self.assertEqual(c('Franchisepartner für ein Küchenstudio'), 'Other')
        self.assertFalse(self.u.is_tech_job('Sales & Marketing', ['Excel']))
        self.assertTrue(self.u.is_tech_job('Backend', []))
        self.assertTrue(self.u.is_tech_job('Other', [], 'Staff Engineer - Telematics'))
        self.assertTrue(self.u.is_tech_job('Other', [], 'Ingénieur·e Automation'))
        self.assertFalse(self.u.is_tech_job('Other', [], 'Senior Transactional Lawyer'))
        self.assertEqual(c('Director of Engineering, Agentic Engineering'), 'Product & Management')
        self.assertEqual(c('Head of Architecture'), 'Product & Management')

    def test_language(self):
        self.assertEqual(self.u.detect_language(
            'Wir suchen ab sofort einen engagierten Mitarbeiter für unser Team. Du bist verantwortlich für die '
            'Entwicklung und Wartung unserer Software und arbeitest eng mit den Kollegen zusammen, die dich bei '
            'allen Aufgaben unterstützen werden und mit dir gemeinsam wachsen.'), 'de')
        self.assertEqual(self.u.detect_language('Short text'), '')

    def test_visa(self):
        v = self.u.detect_visa_sponsorship
        self.assertTrue(v('We offer visa sponsorship and relocation support.'))
        self.assertTrue(v('We will sponsor your work visa.'))
        self.assertFalse(v('Unfortunately we cannot offer visa sponsorship.'))
        self.assertFalse(v('Visa sponsorship is not available for this role.'))
        self.assertFalse(v('We do not sponsor visas.'))

    def test_hybrid_from_home_office(self):
        self.assertEqual(self.u.detect_remote_type('Dev', 'Berlin', '2 Tage Homeoffice pro Woche'), 'Hybrid')
