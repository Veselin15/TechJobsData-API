from django.conf import settings
from django.http import HttpResponsePermanentRedirect


class CanonicalHostMiddleware:
    """301 the bare domain to the canonical host (www).

    Both hosts used to serve the full site with self-referencing canonicals,
    so Google saw two copies of every page and split them between hosts.
    Only GET/HEAD are redirected; a POST would lose its body on a redirect.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.canonical = getattr(settings, 'CANONICAL_HOST', '')
        self.redirect_hosts = set(getattr(settings, 'CANONICAL_REDIRECT_HOSTS', ()))

    def __call__(self, request):
        if self.canonical and request.method in ('GET', 'HEAD'):
            host = request.META.get('HTTP_HOST', '').split(':')[0].lower()
            if host in self.redirect_hosts:
                return HttpResponsePermanentRedirect(
                    f'https://{self.canonical}{request.get_full_path()}'
                )
        return self.get_response(request)
