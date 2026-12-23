"""
Redirect middleware that carries the request's query string to the destination,
and sends a mis-capitalised URL to its lowercase form.
"""

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from django.http import HttpResponsePermanentRedirect, HttpResponseRedirect
from django.utils.encoding import escape_uri_path
from django.utils.http import escape_leading_slashes
from wagtail.contrib.redirects import models
from wagtail.contrib.redirects.middleware import RedirectMiddleware, get_redirect

REDIRECT_STATUS_CODES = (301, 302)

# Paths where capitals can be significant (filenames, login tokens), so a 404
# there is never retried in lowercase.
CASE_SENSITIVE_PREFIXES = (
    '/admin/',
    '/django-admin/',
    '/accounts/',
    '/documents/',
    '/static/',
    '/media/',
)


def merge_query_string(destination: str, query_string: str) -> str:
    """
    Append ``query_string``'s parameters to ``destination``.

    A parameter the destination already sets is left alone, so a redirect an
    editor pointed at ``/donate/?form=FUNABC`` keeps its own ``form`` whatever
    the visitor arrived with. The destination's fragment is preserved.
    """
    incoming = parse_qsl(query_string, keep_blank_values=True)
    if not incoming:
        return destination

    parts = urlsplit(destination)
    existing = parse_qsl(parts.query, keep_blank_values=True)
    existing_keys = {key for key, _ in existing}
    carried = [(key, value) for key, value in incoming if key not in existing_keys]
    if not carried:
        return destination

    return urlunsplit(parts._replace(query=urlencode(existing + carried)))


def lowercase_path(path: str) -> str | None:
    """
    The lowercase URL to try for a decoded ``path`` that 404ed, or None.

    None when the path has no capitals, or is under a prefix where they matter.
    A trailing slash is added, saving a second redirect, unless the last segment
    looks like a filename.
    """
    lowered = path.lower()
    if lowered == path or lowered.startswith(CASE_SENSITIVE_PREFIXES):
        return None
    if not lowered.endswith('/') and '.' not in lowered.rsplit('/', 1)[-1]:
        lowered += '/'
    # Without the second escape, //Evil.com/ would redirect off the site.
    return escape_leading_slashes(escape_uri_path(lowered))


class QueryPreservingRedirectMiddleware(RedirectMiddleware):
    """
    Wagtail's ``RedirectMiddleware``, except the visitor's query string survives.

    Stock Wagtail matches ``/about/?gclid=x`` against a redirect stored for
    ``/about`` and then sends the visitor to the bare destination, dropping
    ad click IDs, UTM parameters, ActionKit's ``akid``/``source`` and Fundraise
    Up's ``?form=`` on the way.

    A redirect whose stored "from" path itself includes that query string is a
    deliberate mapping of one specific URL, and is left exactly as Wagtail
    serves it.

    A path with capitals that still 404s is then retried in lowercase, since
    page slugs, language prefixes and stored redirects all match case-sensitively:
    ``/Canada/`` goes to ``/canada/``, and ``/About/`` straight to wherever
    ``/about`` redirects. Only 404s get here, so a working URL is never touched.
    """

    def process_response(self, request, response):
        was_not_found = response.status_code == 404
        response = super().process_response(request, response)

        if response.status_code == 404 and request.method in ('GET', 'HEAD'):
            return self.redirect_to_lowercase(request) or response

        query_string = request.META.get('QUERY_STRING', '')
        if not was_not_found or not query_string or response.status_code not in REDIRECT_STATUS_CODES:
            return response

        full_path = models.Redirect.normalise_path(request.get_full_path(), decode_unicode=False)
        if get_redirect(request, full_path) is not None:
            return response

        response['Location'] = merge_query_string(response['Location'], query_string)
        return response

    @staticmethod
    def redirect_to_lowercase(request):
        """A redirect for the lowercase form of the request's path, or None if it has none."""
        path = lowercase_path(request.path)
        if path is None:
            return None

        query_string = request.META.get('QUERY_STRING', '')
        if query_string:
            full_path = models.Redirect.normalise_path(f'{path}?{query_string}', decode_unicode=False)
            redirect = get_redirect(request, full_path)
            if redirect is not None and redirect.link is not None:
                return _redirect_response(redirect.link, redirect.is_permanent)

        redirect = get_redirect(request, models.Redirect.normalise_path(path, decode_unicode=False))
        if redirect is not None and redirect.link is not None:
            return _redirect_response(merge_query_string(redirect.link, query_string), redirect.is_permanent)

        return _redirect_response(f'{path}?{query_string}' if query_string else path, True)


def _redirect_response(url: str, is_permanent: bool):
    response_class = HttpResponsePermanentRedirect if is_permanent else HttpResponseRedirect
    return response_class(url)
