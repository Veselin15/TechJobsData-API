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