from celery import shared_task

from .alerts import send_digests


@shared_task
def send_job_alerts():
    sent, empty = send_digests()
    return f'sent {sent} digests, {empty} alerts had no new jobs'


@shared_task
def warm_caches(limit_companies=300):
    """Pre-build salary, company and landing caches (see warm_caches command)."""
    from django.core.cache import cache
    from . import companies, landing, salaries

    for key in ('salaries:v1:counts', 'salaries:v1:hub', 'companies:v1:dir', 'homepage_extras_v1'):
        cache.delete(key)
    salary_pages = salaries.live_pages()
    for skill, city in salary_pages:
        cache.delete(f"salaries:v1:{skill or '-'}:{city or '-'}")
        salaries.build(skill, city)
    salaries.hub()
    slugs = list(companies.directory().keys())[:limit_companies]
    for slug in slugs:
        cache.delete(f'companies:v1:page:{slug}')
        companies.build(slug)
    landing_pages = landing.live_pages()
    for skill, city, remote, _ in landing_pages[:400]:
        landing.build_page(skill, city, remote)
    return f'{len(salary_pages)} salary, {len(slugs)} company, {len(landing_pages)} landing pages'
