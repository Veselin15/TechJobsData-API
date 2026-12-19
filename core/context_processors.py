from django.conf import settings as django_settings
from rest_framework_api_key.models import APIKey


def global_premium_status(request):
    """
    Makes 'is_premium' available in ALL templates (Navbar, Modals, etc).
    """
    if request.user.is_authenticated:
        is_premium = APIKey.objects.filter(name=request.user.email).exists()
        return {'is_premium': is_premium}

    return {'is_premium': False}


def adsense_context(request):
    """Only load ads (Carbon, or AdSense if re-enabled) on public content pages."""
    resolver_match = getattr(request, 'resolver_match', None)
    content_pages = getattr(django_settings, 'ADSENSE_CONTENT_PAGES', set())
    show_ads = (
        resolver_match is not None
        and resolver_match.url_name in content_pages
        and request.method == 'GET'
    )
    carbon_serve = getattr(django_settings, 'CARBON_SERVE', '')
    adsterra = getattr(django_settings, 'ADSTERRA', {}) or {}
    url_name = resolver_match.url_name if resolver_match else None
    adsterra_on = (
        not carbon_serve
        and any(v for k, v in adsterra.items() if k != 'native_id')
        and request.method == 'GET'
        and url_name not in getattr(django_settings, 'ADSTERRA_EXCLUDED_PAGES', set())
        and not request.path.startswith(('/admin', '/accounts', '/api/'))
    )
    return {
        'adsterra': adsterra if adsterra_on else {},
        'adsterra_on': adsterra_on,
        'adsterra_banners': adsterra_on and bool(adsterra.get('script_base')) and bool(
            adsterra.get('banner_728') or adsterra.get('banner_320')),
        'show_ads': show_ads,
        'carbon_serve': getattr(django_settings, 'CARBON_SERVE', ''),
        'carbon_placement': getattr(django_settings, 'CARBON_PLACEMENT', ''),
        'adsense_enabled': getattr(django_settings, 'ADSENSE_ENABLED', False),
        'adsense_client': getattr(django_settings, 'ADSENSE_CLIENT_ID', ''),
        'adsense_slots': getattr(django_settings, 'ADSENSE_SLOTS', {}),
        'adsense_units_enabled': getattr(django_settings, 'ADSENSE_UNITS_ENABLED', False),
    }


def analytics_context(request):
    return {'ga_measurement_id': getattr(django_settings, 'GA_MEASUREMENT_ID', '')}


def social_login_status(request):
    google_available = False
    try:
        providers = getattr(django_settings, 'SOCIALACCOUNT_PROVIDERS', {})
        app_cfg = providers.get('google', {}).get('APP', {})
        if app_cfg.get('client_id'):
            google_available = True
        else:
            from allauth.socialaccount.models import SocialApp
            google_available = SocialApp.objects.filter(provider='google').exists()
    except Exception:
        pass
    return {'google_login_available': google_available}

_NAV = [
    ('/jobs/', 'Jobs', ('/jobs/', '/job/')),
    ('/jobs/remote/', 'Remote', ('/jobs/remote/',)),
    ('/salaries/', 'Salaries', ('/salaries/',)),
    ('/companies/', 'Companies', ('/companies/', '/company/')),
    ('/resume-match/', 'Resume match', ('/resume-match/',)),
    ('/insights/', 'Insights', ('/insights/',)),
]


def site_chrome(request):
    """Navigation links with the active one marked, and the asset version
    used to bust browser caches when site.css / site.js change."""
    path = request.path
    active = None
    for href, _, prefixes in _NAV:
        if any(path.startswith(p) for p in prefixes):
            # the longest matching prefix wins (/jobs/remote/ over /jobs/)
            if active is None or len(href) > len(active):
                active = href
    return {
        'nav_links': [(href, label, href == active) for href, label, _ in _NAV],
        'asset_version': _asset_version(),
    }


def _asset_version():
    global _ASSET_VERSION
    if _ASSET_VERSION is None:
        import os
        base = os.path.join(django_settings.BASE_DIR, 'core', 'static')
        stamps = []
        for rel in ('css/site.css', 'js/site.js'):
            try:
                stamps.append(int(os.path.getmtime(os.path.join(base, rel))))
            except OSError:
                pass
        _ASSET_VERSION = str(max(stamps)) if stamps else '1'
    return _ASSET_VERSION


_ASSET_VERSION = None
