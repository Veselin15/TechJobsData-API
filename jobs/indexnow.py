"""IndexNow: push new, changed and removed URLs to Bing (and Yandex, Seznam...).

Google ignores IndexNow, but Bing's index is what ChatGPT search and Copilot
answer from, and AI assistants are a growing traffic source for the site.
The key file is served at /<INDEXNOW_KEY>.txt (config/urls.py).
"""
import logging
from datetime import timedelta

import requests
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

ENDPOINT = 'https://api.indexnow.org/indexnow'
BATCH = 10_000  # protocol maximum per request


def _base():
    return f'https://{settings.CANONICAL_HOST}'


def collect_urls(since=None):
    """Every sitemap URL, with the jobs section limited to listings created
    after `since` (default: the last 24 hours) so a daily run only sends new
    jobs plus the evergreen pages whose content changes with each scrape."""
    from config.urls import sitemaps  # late import: urls imports views

    since = since or timezone.now() - timedelta(days=1)
    urls = []
    for name, cls in sitemaps.items():
        sm = cls()
        items = sm.items()
        if name == 'jobs':
            items = items.filter(created_at__gte=since)
        urls.extend(_base() + sm.location(item) for item in items)
    return urls


def submit(urls):
    """POST urls in protocol-sized batches. Returns the number accepted.
    Never raises: a failed ping must not break the task that called it."""
    key = getattr(settings, 'INDEXNOW_KEY', '')
    if not key or not settings.CANONICAL_HOST or not urls:
        return 0
    sent = 0
    for i in range(0, len(urls), BATCH):
        chunk = urls[i:i + BATCH]
        try:
            r = requests.post(ENDPOINT, timeout=30, json={
                'host': settings.CANONICAL_HOST,
                'key': key,
                'keyLocation': f'{_base()}/{key}.txt',
                'urlList': chunk,
            })
        except requests.RequestException as e:
            logger.warning('IndexNow request failed: %s', e)
            continue
        if r.status_code in (200, 202):
            sent += len(chunk)
        else:
            logger.warning('IndexNow rejected %d URLs: HTTP %s %s',
                           len(chunk), r.status_code, r.text[:200])
    return sent
