from django.conf import settings
from django.contrib import admin
from django.http import HttpResponse
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from django.contrib.sitemaps.views import index as sitemap_index, sitemap
from django.views.decorators.cache import cache_page
from jobs.sitemaps import (CompanySitemap, GuideSitemap, JobSitemap, LandingSitemap,
                           SalarySitemap, StaticPagesSitemap)
from django.views.generic import RedirectView, TemplateView

sitemaps = {
    'static': StaticPagesSitemap,
    'guides': GuideSitemap,
    'landing': LandingSitemap,
    'salaries': SalarySitemap,
    'companies': CompanySitemap,
    'jobs': JobSitemap,
}

urlpatterns = [
    path('admin/', admin.site.urls),

    # 1. The Core Frontend (Home & Dashboard)
    path('', include('core.urls')),

    # 2. Authentication (Login/Logout)
    # allauth's own sign-in/sign-up forms duplicate /login/ and /register/ (which
    # carry the Google button), so send anyone who lands there to ours.
    path('accounts/login/', RedirectView.as_view(pattern_name='login', query_string=True)),
    path('accounts/signup/', RedirectView.as_view(pattern_name='register', query_string=True)),
    path('accounts/', include('allauth.urls')),

    # 3. The Jobs API
    # /api/v1/ is the documented prefix (README, developer guide, schema);
    # bare /api/ stays for backwards compatibility.
    path('api/v1/', include('jobs.urls')),
    path('api/', include('jobs.urls')),

    # 4. Payments API
    path('api/payments/', include('payments.urls')),

    # 5. Documentation
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    # Sitemap index pointing at one file per section (jobs paginate at 10k
    # URLs), each cached for an hour so crawlers don't rebuild it per hit.
    path('sitemap.xml', cache_page(3600)(sitemap_index),
         {'sitemaps': sitemaps, 'sitemap_url_name': 'sitemap_section'}),
    path('sitemap-<section>.xml', cache_page(3600)(sitemap), {'sitemaps': sitemaps},
         name='sitemap_section'),
    path('robots.txt', TemplateView.as_view(template_name="robots.txt", content_type="text/plain")),
    path('ads.txt', TemplateView.as_view(template_name="ads.txt", content_type="text/plain")),
    # Plain-language map of the site for AI assistants and LLM crawlers
    path('llms.txt', TemplateView.as_view(template_name="llms.txt", content_type="text/plain; charset=utf-8")),
    # IndexNow ownership proof: the file must contain exactly the key
    path(f'{settings.INDEXNOW_KEY}.txt',
         lambda request: HttpResponse(settings.INDEXNOW_KEY, content_type='text/plain')),

]
