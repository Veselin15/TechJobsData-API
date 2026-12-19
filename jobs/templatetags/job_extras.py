"""Presentation helpers for job listings (salary formatting, avatars, freshness)."""
from datetime import date, timedelta

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

from jobs.search import HL_START, HL_STOP

register = template.Library()

CURRENCY_SYMBOLS = {
    'USD': '$', 'EUR': '€', 'GBP': '£', 'CAD': 'CA$', 'AUD': 'A$',
    'CHF': 'CHF ', 'PLN': 'zł', 'BGN': 'лв', 'SEK': 'kr', 'NOK': 'kr',
    'DKK': 'kr', 'INR': '₹', 'JPY': '¥',
}

# Deterministic avatar palette for companies without a logo
AVATAR_CLASSES = [
    'bg-indigo-500/20 text-indigo-300 border-indigo-500/30',
    'bg-cyan-500/20 text-cyan-300 border-cyan-500/30',
    'bg-emerald-500/20 text-emerald-300 border-emerald-500/30',
    'bg-amber-500/20 text-amber-300 border-amber-500/30',
    'bg-pink-500/20 text-pink-300 border-pink-500/30',
    'bg-purple-500/20 text-purple-300 border-purple-500/30',
    'bg-sky-500/20 text-sky-300 border-sky-500/30',
    'bg-rose-500/20 text-rose-300 border-rose-500/30',
]


def _get(job, attr):
    """Field access that works for Job instances AND serialized dicts
    (the API renders the same partial with serializer data)."""
    if isinstance(job, dict):
        return job.get(attr)
    return getattr(job, attr, None)


def _as_date(value):
    if isinstance(value, str):
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return value


def _compact_amount(value):
    """94000 -> '94k'; 1200000 -> '1.2M'; keeps small numbers as-is."""
    if value >= 1_000_000:
        text = f"{value / 1_000_000:.1f}".rstrip('0').rstrip('.')
        return f"{text}M"
    if value >= 1000:
        return f"{round(value / 1000)}k"
    return str(value)


@register.filter
def salary_compact(job):
    """Card-sized salary: '$80k – $120k', '€65k+', 'Up to $90k' or ''."""
    salary_min = _get(job, 'salary_min')
    salary_max = _get(job, 'salary_max')
    if not (salary_min or salary_max):
        return ""
    currency = _get(job, 'currency') or 'USD'
    symbol = CURRENCY_SYMBOLS.get(currency.upper(), f"{currency} ")
    if salary_min and salary_max and salary_min != salary_max:
        return f"{symbol}{_compact_amount(salary_min)} – {symbol}{_compact_amount(salary_max)}"
    if salary_min:
        return f"{symbol}{_compact_amount(salary_min)}+"
    return f"Up to {symbol}{_compact_amount(salary_max)}"


@register.filter
def get_item(mapping, key):
    """Dict lookup with a variable key: {{ facet_counts.source|get_item:s }}."""
    if not mapping:
        return None
    return mapping.get(key)


_MARK_OPEN = '<mark class="bg-indigo-500/25 text-indigo-100 rounded px-0.5">'
_MARK_CLOSE = '</mark>'


@register.filter
def highlight(text):
    """
    Renders ts_headline output safely: the text is HTML-escaped FIRST
    (titles/descriptions are scraped, i.e. untrusted), then the private-use
    sentinel characters inserted by the search engine become <mark> tags.
    """
    if not text:
        return ''
    escaped = escape(text)
    return mark_safe(
        escaped.replace(HL_START, _MARK_OPEN).replace(HL_STOP, _MARK_CLOSE)
    )


@register.filter
def company_initials(name):
    """'Acme Corp' -> 'AC'; 'stripe' -> 'ST'."""
    if not name:
        return '?'
    words = [w for w in name.split() if w and w[0].isalnum()]
    if len(words) >= 2:
        return (words[0][0] + words[1][0]).upper()
    return name[:2].upper()


@register.filter
def avatar_class(name):
    """Stable color classes for a company-name avatar."""
    return AVATAR_CLASSES[sum(ord(c) for c in (name or '?')) % len(AVATAR_CLASSES)]


@register.filter
def freshness(posted_at):
    """'Today', 'Yesterday', '3d ago', then 'Jun 12'."""
    posted_at = _as_date(posted_at)
    if not posted_at:
        return ""
    days = (date.today() - posted_at).days
    if days <= 0:
        return "Today"
    if days == 1:
        return "Yesterday"
    if days <= 13:
        return f"{days}d ago"
    return posted_at.strftime("%b %d")


@register.filter
def is_new(posted_at):
    """True for jobs posted within the last 2 days."""
    posted_at = _as_date(posted_at)
    return bool(posted_at) and (date.today() - posted_at).days <= 2


# schema.org employmentType enum values for Google Jobs rich results
SCHEMA_EMPLOYMENT_TYPES = {
    'Full-time': 'FULL_TIME',
    'Part-time': 'PART_TIME',
    'Contract': 'CONTRACTOR',
    'Freelance': 'CONTRACTOR',
    'Internship': 'INTERN',
}


@register.filter
def schema_employment_type(employment_type):
    """'Full-time' -> 'FULL_TIME' (schema.org enum); '' for unknown."""
    return SCHEMA_EMPLOYMENT_TYPES.get(employment_type or '', '')


@register.filter
def valid_through(posted_at):
    """ISO expiry date for JobPosting.validThrough — matches the 30-day
    cleanup task, so Google never gets told a deleted job is still open."""
    posted_at = _as_date(posted_at)
    if not posted_at:
        return ""
    return (posted_at + timedelta(days=30)).isoformat()


# Section headings job ads use. Listings scraped as plain text usually arrive
# as one wall of text; starting a new block at these headings makes them
# scannable without touching the stored description.
_SECTION_HEADINGS = [
    "about the role", "about the job", "about the position", "about the team",
    "about us", "about you", "who we are", "who you are", "company overview",
    "job overview", "job description", "role overview", "the role", "overview",
    "what you'll do", "what you will do", "what you’ll do", "your role",
    "responsibilities", "key responsibilities", "your responsibilities",
    "duties", "what you'll bring", "what you will bring", "what you’ll bring",
    "requirements", "minimum qualifications", "basic qualifications",
    "preferred qualifications", "qualifications", "required skills",
    "skills and experience", "must have", "must-have", "nice to have",
    "nice-to-have", "preferences", "bonus points", "what we're looking for",
    "what we are looking for", "what are we looking for",
    "what we offer", "what we offer you", "benefits", "perks", "why join us",
    "compensation", "pay range", "salary range", "salary", "location",
    "how to apply", "equal opportunity", "eeo statement",
]
_HEADING_RE = None


def _heading_re():
    global _HEADING_RE
    if _HEADING_RE is None:
        import re
        alts = sorted({re.escape(h) for h in _SECTION_HEADINGS}, key=len, reverse=True)
        # A heading followed by ':' or '?' — mid-sentence mentions don't count.
        _HEADING_RE = re.compile(r'(?<![\w-])(' + '|'.join(alts) + r')\s*([:?])\s*', re.IGNORECASE)
    return _HEADING_RE


@register.filter
def format_description(text):
    """Plain-text job description -> paragraphs with bold section headings."""
    import re
    if not text:
        return ''
    text = str(text).strip()
    html = escape(text)

    # Mark headings, then split into blocks on them and on blank lines.
    marker = '\u0000'
    html = _heading_re().sub(lambda m: f'{marker}{m.group(1)}{m.group(2)}{marker}', html)
    parts = html.split(marker)

    blocks = []
    pending_heading = None
    for i, part in enumerate(parts):
        if i % 2 == 1:  # heading
            pending_heading = part.strip()
            continue
        body = part.strip()
        if not body and not pending_heading:
            continue
        # Keep existing line structure; turn "• x" / "- x" lines into line breaks
        body = re.sub(r'\s*(?:•|·|▪|●)\s*', '<br>• ', body)
        body = re.sub(r'\n{2,}', '</p><p class="mt-3">', body)
        body = body.replace('\n', '<br>')
        body = re.sub(r'^(<br>)+', '', body)
        if pending_heading:
            blocks.append(f'<h3 class="text-white font-semibold mt-6 mb-2">{pending_heading.rstrip(":?")}</h3>')
            pending_heading = None
        if body:
            blocks.append(f'<p class="mt-3">{body}</p>')
    return mark_safe(''.join(blocks))
