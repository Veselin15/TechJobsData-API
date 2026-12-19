"""
Email job alerts: double opt-in subscribe, daily/weekly digests, one-click
unsubscribe. Emails go out through whatever SMTP server EMAIL_HOST points
at; with no EMAIL_HOST configured Django prints them to the log instead.
"""
import logging
from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db.models import Q
from django.template.loader import render_to_string
from django.utils import timezone

from jobs.models import Job
from jobs.search import search_jobs
from .models import JobAlert

logger = logging.getLogger(__name__)
SITE = 'https://www.techjobsdata.com'
MAX_PER_EMAIL = 12
MAX_ALERTS_PER_EMAIL = 5


def alert_label(alert):
    label = alert.keyword if alert.keyword and alert.keyword != 'all jobs' else 'Tech'
    parts = [f'{label} jobs']
    if alert.remote_only:
        parts.insert(0, 'Remote')
    if alert.location:
        parts.append(f'in {alert.location}')
    return ' '.join(parts)


def _send(to, subject, template, context, unsubscribe_url=None):
    context = {**context, 'site': SITE}
    html = render_to_string(f'emails/{template}.html', context)
    text = render_to_string(f'emails/{template}.txt', context)
    msg = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [to])
    msg.attach_alternative(html, 'text/html')
    if unsubscribe_url:
        msg.extra_headers = {
            'List-Unsubscribe': f'<{unsubscribe_url}>',
            'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click',
        }
    msg.send(fail_silently=False)


def send_confirmation(alert):
    _send(
        alert.email,
        f'Confirm your job alert: {alert_label(alert)}',
        'alert_confirm',
        {'alert': alert, 'label': alert_label(alert),
         'confirm_url': f'{SITE}/alerts/confirm/{alert.token}/'},
    )


def matching_jobs(alert, since):
    qs = Job.objects.filter(created_at__gt=since)
    if alert.keyword and alert.keyword != 'all jobs':
        qs = search_jobs(qs, alert.keyword).queryset
    if alert.location:
        qs = qs.filter(location__icontains=alert.location)
    if alert.remote_only:
        qs = qs.filter(Q(remote_type='Remote') | Q(location__icontains='remote'))
    return qs.order_by('-quality_score', '-posted_at')


def send_digests(now=None):
    """Send every due digest. Returns (emails sent, alerts with no new jobs)."""
    now = now or timezone.now()
    due = JobAlert.objects.filter(is_active=True, confirmed=True).filter(
        Q(frequency='daily', last_sent__lte=now - timedelta(hours=20))
        | Q(frequency='weekly', last_sent__lte=now - timedelta(days=6, hours=20))
    )
    sent = empty = 0
    by_email = {}
    for alert in due:
        by_email.setdefault(alert.email.lower(), []).append(alert)
    for email, alerts in by_email.items():
        sections = []
        for alert in alerts[:MAX_ALERTS_PER_EMAIL]:
            qs = matching_jobs(alert, alert.last_sent)
            total = qs.count()
            if total:
                sections.append({
                    'alert': alert,
                    'label': alert_label(alert),
                    'total': total,
                    'jobs': list(qs[:MAX_PER_EMAIL]),
                    'more_url': f'{SITE}/jobs/?' + urlencode({'q': alert.keyword, **({'loc': alert.location} if alert.location else {})}),
                    'unsubscribe_url': f'{SITE}/alerts/unsubscribe/{alert.token}/',
                })
        if not sections:
            empty += len(alerts)
            JobAlert.objects.filter(pk__in=[a.pk for a in alerts]).update(last_sent=now)
            continue
        total = sum(s['total'] for s in sections)
        subject = (f"{total} new {sections[0]['label']}" if len(sections) == 1
                   else f'{total} new jobs for your {len(sections)} alerts')
        try:
            _send(email, subject, 'alert_digest',
                  {'sections': sections, 'total': total,
                   'manage_url': f"{SITE}/alerts/manage/{sections[0]['alert'].token}/"},
                  unsubscribe_url=sections[0]['unsubscribe_url'])
        except Exception:
            logger.exception('Job alert email to %s failed', email)
            continue
        JobAlert.objects.filter(pk__in=[a.pk for a in alerts]).update(last_sent=now)
        sent += 1
    return sent, empty
