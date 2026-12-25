"""
Django settings for wagtail_wtr project.

Requires Python 3.13+, Django 5.2 LTS, Wagtail 7.1+ (moved off the 7.0 LTS
line to satisfy wagtail-ai's Wagtail>=7.1 requirement).
"""

import datetime
import os

from django.utils.translation import gettext_lazy as _

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_DIR = os.path.dirname(PROJECT_DIR)

# Overridden by dev.py (a hardcoded insecure key) and production.py (os.environ["SECRET_KEY"]).
# base.py must never be used as DJANGO_SETTINGS_MODULE directly.
# If SECRET_KEY is not overridden, Django's --deploy check will warn,
# and production.py will crash with KeyError if SECRET_KEY env var is absent.
SECRET_KEY = "base-settings-placeholder-not-for-use"

DEBUG = False

ALLOWED_HOSTS = []

INSTALLED_APPS = [
    "wtrx",
    # Serves published pages to AI agents as Markdown. Configured by
    # WAGTAIL_MARKDOWN_AGENTS below.
    "wagtail_markdown_agents",
    "wagtail_ai",
    "wagtail_2fa",
    "django_otp",
    "django_otp.plugins.otp_totp",
    "django.contrib.sites",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "wagtail_storages",
    "wagtail.contrib.forms",
    "wagtail.contrib.redirects",
    "wagtail.contrib.routable_page",
    "wagtail.contrib.settings",
    "wagtail.contrib.frontend_cache",
    "wagtail.contrib.table_block",
    "wagtail.embeds",
    "wagtail.sites",
    "wagtail.users",
    "wagtail.snippets",
    "wagtail.documents",
    "wagtail.images",
    "wagtail.search",
    "wagtail.admin",
    # Wagtail's own Locale admin, not wagtail_localize.locales. That app is a
    # fork of this one whose only addition is the "Synchronise content from
    # another locale" panel, which mirrors one locale's whole tree into another
    # as alias pages. This project's language trees are independent sites, so
    # enabling it for one would spray the English tree into it. The fork also
    # carries pre-rework admin templates, which render a label-less button on
    # the locale form. LocaleSynchronization and its machinery live in
    # wagtail_localize core, so dropping the app removes the UI for that
    # setting and nothing else.
    "wagtail.locales",
    "wagtail",
    "wagtail_localize",
    "modelcluster",
    "taggit",
    "wagtailmedia",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Marks anonymous page views as cacheable by the CDN. Listed above the
    # session and CSRF middleware so it sees the cookies they set on the way
    # out -- see wtrx/edge_cache.py.
    "wtrx.edge_cache.EdgeCacheMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "wtrx.i18n.NamedPrefixLocaleMiddleware",
    # Answers agents' requests for a page with its Markdown export. Must sit
    # after the locale middleware, which activates the language a prefixed URL
    # (/brasil/...) resolves in, and before CommonMiddleware; its system checks
    # (E002/E003/E007) enforce both.
    "wagtail_markdown_agents.middleware.AgentMarkdownMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "wagtail_wtr.middleware.ScopedVerifyUserMiddleware",
    # Stashes the current request for wtrx.blocks — BodyStreamBlock/
    # SectionContentBlock need it to filter the "Add block" picker by
    # IntegrationSettings, and Wagtail's Telepath adapter that builds that
    # picker is called with no request argument (see wtrx/request_context.py).
    "wtrx.request_context.CurrentRequestMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Wagtail's RedirectMiddleware, but the query string survives the redirect
    # (gclid, UTMs, akid/source, Fundraise Up ?form=) -- see wtrx/redirects.py.
    "wtrx.redirects.QueryPreservingRedirectMiddleware",
]

ROOT_URLCONF = "wagtail_wtr.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [
            os.path.join(BASE_DIR, "templates"),
        ],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.i18n",
                "wagtail.contrib.settings.context_processors.settings",
                "wtrx.context_processors.usercentrics",
                "wtrx.context_processors.google_sso",
            ],
        },
    },
]

WSGI_APPLICATION = "wagtail_wtr.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.path.join(BASE_DIR, "db.sqlite3"),
    }
}

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Internationalization
USE_I18N = True
WAGTAIL_I18N_ENABLED = True
LANGUAGE_CODE = "en"
TIME_ZONE = "UTC"
USE_TZ = True

# Each language is its own page tree under Root, and its URL follows one rule:
#
#   a country site        -> the country slug              /brasil, /france
#   a country translation -> that slug, then the language   /brasil/en, /canada/fr
#   a global language     -> its own language code          /es, /fr
#   English (the default) -> unprefixed                     /
#
# A country slug serves that country's own language with no language segment of
# its own: /brasil is Portuguese, /france is French, /canada is English. A
# second language on the same country site is a translation of it and nests
# underneath, so the country keeps one address and one tree per language.
# WTRX_LANGUAGE_URL_PREFIXES below maps each code to its segment; a code with
# no entry serves under itself, which is what the global languages rely on.
#
# Adding a language here is a deploy; creating its Locale row is not (Settings
# > Locales, or `manage.py bootstrap_locales`). Every language any 350 site
# needs is listed so it can be chosen in the admin; only a handful have a
# Locale row, and only those exist as content. A language with no Locale does
# not resolve at its prefix, so an entry here is inert until someone creates it.
#
# An English-language country site (Aotearoa, Australia, US, Pacific) needs no
# locale at all: it is a section under the English Home with its own navigation
# and footer overrides. Canada is the exception, because it is the one country
# site with a second language: /canada is en-ca and /canada/fr is fr-ca.
#
# Codes are `language-country`, matching the segment order of the URL they
# serve (es-fr -> /france/es). A language with a single home keeps its plain
# code whatever its URL: German is `de` and serves at /germany/, and only needs
# a `de-de` if Germany ever gains a second language.
#
# `pt` is not offered -- Portuguese has only Brazil -- but `locale/pt/` must
# stay regardless. A country code falls back to its base language for UI
# chrome, so pt-br reads locale/pt/ and would otherwise lose every translated
# string. `locale/fr/` backs plain `fr`, fr-fr and fr-ca alike.
WAGTAIL_CONTENT_LANGUAGES = LANGUAGES = [
    ("en", _("English")),
    ("es", _("Spanish")),
    ("de", _("German")),
    ("fr", _("French")),
    ("id", _("Indonesian")),
    ("ja", _("Japanese")),
    ("tr", _("Turkish")),
    ("nl", _("Dutch")),
    ("fil", _("Filipino")),
    # Countries
    ("en-ca", _("English - Canada")),
    ("fr-ca", _("French - Canada")),
    ("pt-br", _("Portuguese - Brazil")),
    ("en-br", _("English - Brazil")),
    ("fr-fr", _("French - France")),
    ("es-fr", _("Spanish - France")),
]

# The segment each language serves under. A country site takes the country
# slug -- the URLs these sites already publish, kept as-is rather than moved to
# /pt-br/ and redirected -- and a translation of that site nests one level
# under it. A code with no entry here serves under itself, which is how the
# global languages get /es/ and /fr/. See wtrx/i18n.py; longest prefix wins, so
# `brasil/en` is matched before `brasil` and the two stay independent.
WTRX_LANGUAGE_URL_PREFIXES = {
    # Country sites, each at its own slug in that country's own language.
    "pt-br": "brasil",
    "fr-fr": "france",
    "en-ca": "canada",
    "de": "deutschland",
    "id": "indonesia",
    "ja": "japan",
    "tr": "turkiye",
    "nl": "nederland",
    "fil": "pilipinas",
    # Translations of a country site, nested under that site's slug.
    "fr-ca": "canada/fr",
    "en-br": "brasil/en",
    "es-fr": "france/es",
}

# RSS feed titles (wtrx/feeds.py), one per language tree. A language with no
# entry gets the site name, plus its label above unless it is the default
# language.
WTRX_FEED_TITLES = {
    "en": "350.org",
    "pt-br": "350.org Brasil",
    "en-br": "350.org Brasil (English)",
    "fr-fr": "350.org France",
    "es-fr": "350.org France (Español)",
    "en-ca": "350.org Canada",
    "fr-ca": "350.org Canada (Français)",
    "de": "350.org Deutschland",
    "id": "350.org Indonesia",
    "ja": "350.org Japan",
    "tr": "350.org Türkiye",
    "nl": "350.org Nederland",
    "fil": "350.org Pilipinas",
}

# Added to that title for a media index with one of these slugs, so a site's
# press releases feed ("350.org France - Press releases") is distinct from its
# blog feed. Each country site has its own slug for the section; renaming one,
# or adding a site with a new one, means updating this list.
WTRX_FEED_TITLE_SUFFIXES = {
    "press-release": "Press releases",
    "press-releases": "Press releases",
    "imprensa": "Press releases",  # /brasil/
    "media": "Press releases",  # /france/
    "siaran-pers": "Press releases",  # /indonesia/
}

# <managingEditor> for a feed, keyed by (language code, media index slug), in
# RSS's "email" or "email (Name)" format. The address is public. FeedBurner
# transfers a feed only to the address listed in it, and its source is
# /blog/feed/ (which the old /feed/ redirects to), so keep this entry while
# 350.org uses it.
WTRX_FEED_MANAGING_EDITORS = {
    ("en", "blog"): "350@350.org",
}

# RSS feeds list only posts published after this date (wtrx/feeds.py). Posts
# imported from WordPress keep their original dates and were already in the
# old site's feeds, so listing them again would show readers such as Feedly
# duplicates. None lifts the limit.
WTRX_FEED_PUBLISHED_AFTER = datetime.date(2026, 10, 8)

# Per-language DATE_FORMAT overrides (post dates); see wtrx/formats/.
FORMAT_MODULE_PATH = ["wtrx.formats"]

# Project-level catalogues for strings in templates/ and wagtail_wtr/; wtrx
# ships its own under wtrx/locale/, which Django discovers automatically.
LOCALE_PATHS = [os.path.join(BASE_DIR, "locale")]

# Static files
STATICFILES_FINDERS = [
    "django.contrib.staticfiles.finders.FileSystemFinder",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
]

STATICFILES_DIRS = [
    os.path.join(BASE_DIR, "static_compiled"),
]

STATIC_ROOT = os.path.join(BASE_DIR, "static")
STATIC_URL = "/static/"

MEDIA_ROOT = os.path.join(BASE_DIR, "media")
MEDIA_URL = "/media/"

# "markdown_export" holds wagtail_markdown_agents' exports. It is a local folder
# outside MEDIA_ROOT here, never served directly: exports reach agents only
# through the package's checked routes, which enforce restrictions and
# exclusions. production.py swaps it for a private bucket, since a container's
# disk doesn't survive a deploy. The other two entries are Django's defaults,
# restated because defining STORAGES replaces the whole dict.
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
    "markdown_export": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": os.path.join(BASE_DIR, "markdown_export")},
    },
}

# wagtail-markdown-for-agents. The 350.org profile ships with the package and
# sets the fields, frontmatter, image sizes and block renderers for wtrx's
# models; a key set here overrides the profile's value as a whole.
WAGTAIL_MARKDOWN_AGENTS = {
    "PROFILE": "wagtail_markdown_agents.profiles.wtrx",
    "STORAGE": "markdown_export",
    # The page types the profile has renderers for. FormPage stays HTML-only.
    "PAGE_TYPES": [
        "wtrx.HomePage",
        "wtrx.ContentPage",
        "wtrx.IndexPage",
        "wtrx.Post",
        "wtrx.Blogs",
    ],
    # Regenerate a page's export when it's published (the package default,
    # stated so it's a visible decision). Unpublish/delete always withdraw.
    "AUTO_GENERATE": True,
}

# Django's default (1000) is too low for a content-heavy StreamField page --
# each classic (non-Telepath-consolidated) sub-field of every block in a
# StreamField becomes its own POST field when the admin edit form is
# submitted (Save/Publish, and the live Preview panel's own background POST).
# A single large accordion of ~80 items (title/content/image/video fields
# each) alone accounts for several hundred fields; a page like this can
# exceed 1000 easily and every full-form POST -- including Preview -- then
# fails with django.core.exceptions.TooManyFieldsSent before the view even
# runs (raised while Django's CSRF middleware first parses request.POST).
# Confirmed directly against the imported "Our Impact" TimelineBlock page.
DATA_UPLOAD_MAX_NUMBER_FIELDS = 10000

# Wagtail settings
WAGTAIL_SITE_NAME = "350.org"
# Hosts whose links stay in the same tab; every other http(s) link opens in a
# new one (static_src/js/components/external-links.js). The current request
# host is always included, so staging and local dev need no entry here.
WTRX_INTERNAL_LINK_HOSTS = ["350.org", "www.350.org"]
# WAGTAILADMIN_BASE_URL is set in dev.py and production.py
WAGTAILIMAGES_IMAGE_MODEL = "wtrx.CustomImage"
WAGTAILIMAGES_EXTENSIONS = ["avif", "gif", "jpg", "jpeg", "png", "webp", "svg"]

# Without this, a PNG or JPEG source keeps generating PNG/JPEG renditions
# for any filter spec that doesn't explicitly request a format (e.g.
# "fill-640x360") -- Wagtail's own default_conversions dict
# (wagtail/images/models.py) already converts avif/bmp/webp/unanimated-gif
# sources to PNG, but has no entry for PNG or JPEG themselves, so both fall
# through unchanged. Confirmed live via a PageSpeed Insights "Improve image
# delivery" flag: an in-body screenshot's fill-640x360 rendition was a 168
# KiB PNG the same source now produces as ~40 KiB in WebP, and several
# JPEG-sourced images on the same report kept getting flagged for the same
# reason after the PNG-only version of this setting shipped.
#
# JPEG -> WebP is a second lossy re-encode of an already-lossy source, but
# WebP's better compression at an equivalent visual quality still nets a
# real size win for photographic content in practice, and this project has
# no case where a JPEG rendition's exact bytes need to survive untouched
# (unlike, say, a legal/archival document).
#
# WebP (not JPEG) as PNG's target so a PNG with real transparency still
# renders correctly rather than getting flattened onto a white background.
#
# Two call sites are deliberately pinned to an explicit format in their own
# template rather than left to this default, since their consumer isn't a
# browser rendering our own page: base.html's og:image/twitter:image (social
# link-preview crawlers have historically inconsistent WebP support -- a
# broken share preview is a highly visible regression) and its favicon
# (needs the broadest possible browser/OS support, not just modern
# browsers). Everything else -- cards, hero images, StreamField image
# blocks, logos -- has no such external-consumer constraint and benefits
# from the smaller output.
#
# Changing this does NOT retroactively affect already-generated renditions
# (Wagtail caches them per image+filter-spec in the Rendition table/storage
# regardless of this setting) -- run `python manage.py
# wagtail_update_image_renditions` after deploying this to regenerate
# existing ones.
WAGTAILIMAGES_FORMAT_CONVERSIONS = {"png": "webp", "jpeg": "webp"}

WAGTAILSEARCH_BACKENDS = {
    "default": {
        "BACKEND": "wagtail.search.backends.database",
    }
}

WAGTAIL_ENABLE_UPDATE_CHECK = False

# Wagtail 2FA — required for all staff/superusers accessing the admin.
# Disabled in dev.py so local development doesn't require TOTP enrollment.
WAGTAIL_2FA_REQUIRED = True
# Shown as the issuer name next to each account's label in an authenticator
# app during TOTP enrolment (django_otp reads this directly — see
# OTP_TOTP_ISSUER in its docs). wagtail_2fa would otherwise fall back to
# WAGTAIL_SITE_NAME above, which is still Wagtail's own unconfigured "My
# Site" placeholder, not a useful identifier. The per-account label itself
# is the user's email — see NoSignupAccountAdapter.populate_username in
# wtrx/allauth_adapter.py.
OTP_TOTP_ISSUER = "350 Wagtail CMS"

# Wagtail AI — content-assist tools (title/description suggestions, rich text
# actions, alt text, etc.) backed by Claude. Requires ANTHROPIC_API_KEY to be
# set in the environment; the Anthropic SDK reads it directly, so no key is
# stored here or in the DB.
#
# Two separate config blocks are both required — wagtail-ai routes different
# features through different subsystems, each with its own settings key:
# - BACKENDS: used by the rich-text Draftail "ai" feature (text_completion/
#   describe_image views — see wagtail_ai/views.py). TOKEN_LIMIT is required
#   explicitly here: wagtail-ai only ships default token limits for a
#   handful of OpenAI models (see wagtail_ai.tokens), so Claude models raise
#   ImproperlyConfigured without one.
# - PROVIDERS: used by the newer agents-based actions (AITitleFieldPanel,
#   AIDescriptionFieldPanel, ai_image_block()'s "generate alt text" — see
#   wagtail_ai/agents/basic_prompt.py). Without an explicit "default" entry
#   here, wagtail-ai falls back to a deprecated legacy path that hardcodes
#   the "openai" provider regardless of BACKENDS' MODEL_ID, raising
#   MissingApiKeyError since OPENAI_API_KEY isn't (and shouldn't be) set.
#
# Both use WTRX_AI_MODEL, so changing the model is one edit. It is deliberately
# not an env var: BACKENDS only accepts a model the pinned llm-anthropic
# release knows by name, and otherwise fails when an editor clicks an AI
# button, not at startup. Newer models may need a newer llm-anthropic in
# pyproject.toml (TestConfiguredModel in wtrx/tests/test_ai.py checks this).
WTRX_AI_MODEL = "claude-sonnet-5-5"

WAGTAIL_AI = {
    "BACKENDS": {
        "default": {
            "CLASS": "wagtail_ai.ai.llm.LLMBackend",
            "CONFIG": {
                "MODEL_ID": f"anthropic/{WTRX_AI_MODEL}",
                "TOKEN_LIMIT": 100000,
            },
        },
    },
    "PROVIDERS": {
        "default": {
            "provider": "anthropic",
            "model": WTRX_AI_MODEL,
        },
    },
}

# Google SSO (django-allauth) — "Sign in with Google" alongside the regular
# username/password form on the Wagtail admin login page (see the
# templates/wagtailadmin/login.html override). Client credentials come from
# GOOGLE_OAUTH_CLIENT_ID/SECRET env vars (no SocialApp DB row needed).
# WTRX_GOOGLE_SSO_DOMAIN restricts sign-in to a single Google Workspace
# domain, enforced server-side in wtrx.allauth_adapter — leaving it unset
# disables the domain check (any Google account could sign in), so it should
# always be set outside of local dev.
# WTRX_GOOGLE_SSO_ONLY hides the username/password fields and submit button
# on the login page (see wtrx.context_processors.google_sso and the
# templates/wagtailadmin/login.html override) when Google SSO is configured.
# This is a UI-only change — password authentication itself still works if
# posted directly to the login form — so a superuser always has a fallback
# if Google SSO is ever misconfigured or Google has an outage.
SITE_ID = 1

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

ACCOUNT_ADAPTER = "wtrx.allauth_adapter.NoSignupAccountAdapter"
SOCIALACCOUNT_ADAPTER = "wtrx.allauth_adapter.DomainRestrictedSocialAccountAdapter"

# New Google-authenticated users are created with is_staff=False — an
# existing superuser must still grant Wagtail admin access via the Users
# section before they can do anything.
SOCIALACCOUNT_AUTO_SIGNUP = True
ACCOUNT_EMAIL_VERIFICATION = "none"  # Google has already verified the email
# Skip allauth's unstyled intermediate "Continue" confirmation page — the
# login template's button already is the deliberate click that starts SSO.
SOCIALACCOUNT_LOGIN_ON_GET = True

# Without this pair, a user whose account a superuser pre-created in the
# Wagtail Users admin (matching email, no SocialAccount yet) cannot complete
# SSO at all: allauth sees the email is already taken by a local account and
# refuses auto-signup rather than logging into it, bouncing the user to the
# unstyled allauth "sign up" form, which then fails again on the same email
# collision — an unrecoverable loop that ends with the user trying to type a
# password into allauth's own login form for an account that (per
# NoSignupAccountAdapter/wtrx/forms.py) has none. EMAIL_AUTHENTICATION treats
# a Google-verified email match against an existing local account as a login
# to that account instead of a signup conflict — safe here because Google is
# the only configured provider and email verification is trustworthy.
# AUTO_CONNECT persists that match as a real SocialAccount so later logins
# take the fast lookup-by-provider-id path instead of re-matching by email
# every time.
SOCIALACCOUNT_EMAIL_AUTHENTICATION = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = True

# Self-service password resets are off, so nobody can send staff reset emails
# from a public form. Each setting covers one of the two forms, and also kills
# links already sent. A superuser sets a new password in Settings > Users, or
# with `manage.py changepassword <username>`.
# - Wagtail's /admin/password_reset/ (404s, and its login page link goes).
WAGTAIL_PASSWORD_RESET_ENABLED = False
# - allauth's /accounts/password/reset/. This removes every allauth page that
#   takes a password or email; only the Google sign-in routes stay. It requires
#   ACCOUNT_EMAIL_VERIFICATION = "none", set above.
SOCIALACCOUNT_ONLY = True

WTRX_GOOGLE_SSO_DOMAIN = os.environ.get("WTRX_GOOGLE_SSO_DOMAIN", "")
WTRX_GOOGLE_SSO_ONLY = os.environ.get("WTRX_GOOGLE_SSO_ONLY", "false").lower() in (
    "true",
    "1",
    "yes",
)

SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "SCOPE": ["profile", "email"],
        "AUTH_PARAMS": (
            {"hd": WTRX_GOOGLE_SSO_DOMAIN} if WTRX_GOOGLE_SSO_DOMAIN else {}
        ),
        "OAUTH_PKCE_ENABLED": True,
        "APP": {
            "client_id": os.environ.get("GOOGLE_OAUTH_CLIENT_ID", ""),
            "secret": os.environ.get("GOOGLE_OAUTH_CLIENT_SECRET", ""),
            "key": "",
        },
    }
}

# wtrx integration secret overrides — take precedence over the DB-stored
# value in the corresponding integration's config (Settings > Integrations)
# so secrets aren't required to live in the database in production.
# How long the CDN may serve an anonymous page view from its cache, in
# seconds. 0 turns edge caching off. Publishing purges the page itself (see
# wtrx/cache.py); anything else that shows its content (a card on the home
# page, a related-posts row) catches up when this runs out.
WTRX_EDGE_CACHE_SECONDS = int(os.environ.get("WTRX_EDGE_CACHE_SECONDS", "600"))

WTRX_ACTION_NETWORK_API_KEY = os.environ.get("WTRX_ACTION_NETWORK_API_KEY", "")
WTRX_ACTIONKIT_API_PASSWORD = os.environ.get("WTRX_ACTIONKIT_API_PASSWORD", "")

# Usercentrics consent management:
# Settings ID, service IDs, script version and country handling are all
# configured through Settings > Integrations (see
# wtrx.integrations.usercentrics) rather than env vars now. This is the one
# remaining env-driven piece: a hard kill switch so an imported production
# database dump (which may carry a real, enabled Usercentrics entry) never
# loads the external CDN script during local development — dev.py sets it.
# See usercentrics_head.html.
WTRX_USERCENTRICS_DISABLED = os.environ.get(
    "WTRX_USERCENTRICS_DISABLED", "false"
).lower() in ("true", "1", "yes")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

if os.environ.get("MARKDOWN_AGENTS_DISABLED", "").lower() in ("1", "true", "yes"):
    WAGTAIL_MARKDOWN_AGENTS = {**WAGTAIL_MARKDOWN_AGENTS, "SITES": []}  # noqa: F405
