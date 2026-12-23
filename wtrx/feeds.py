"""
RSS feed for a media index (`Blogs`) page, served at `<index URL>feed/`.

Mounted by `Blogs.feed()` (a `RoutablePageMixin` route), so every media index,
in every language tree, gets its own feed with no URL configuration: the feed
belongs to the page, and the page to its language (AGENTS.md pitfall #77).
"""

import datetime
import logging

from django.conf import settings
from django.contrib.syndication.views import Feed
from django.utils import timezone
from django.utils.feedgenerator import Rss201rev2Feed
from django.utils.html import strip_tags

logger = logging.getLogger(__name__)

# How many of the newest posts a feed carries. Feed readers poll and keep
# their own history, so only recent items are needed.
FEED_ITEM_COUNT = 20

# The share image's rendition: the same spec as base.html's og:image, so a
# post's feed image and its social card are one rendition, not two.
FEED_IMAGE_SPEC = "fill-1200x630|format-jpeg"

MEDIA_RSS_NAMESPACE = "http://search.yahoo.com/mrss/"


def feed_title_for(blogs):
    """
    The feed title for a media index: its site's title, plus " - <suffix>" if
    `WTRX_FEED_TITLE_SUFFIXES` has one for the page's slug, which is what
    tells a site's press releases ("350.org France - Press releases") from
    its blog ("350.org France").
    """
    title = _site_feed_title(blogs)
    suffix = getattr(settings, "WTRX_FEED_TITLE_SUFFIXES", {}).get(blogs.slug)
    return f"{title} - {suffix}" if suffix else title


def _site_feed_title(blogs):
    """
    `WTRX_FEED_TITLES[<language code>]`, else the site name for the default
    language, else the site name plus the language's label ("350.org
    Spanish"). Keyed by language because each language tree is one country
    site (pitfall #72).
    """
    language_code = blogs.locale.language_code
    title = getattr(settings, "WTRX_FEED_TITLES", {}).get(language_code)
    if title:
        return title
    site = blogs.get_site()
    site_name = (site.site_name if site else "") or settings.WAGTAIL_SITE_NAME
    if language_code == settings.LANGUAGE_CODE:
        return site_name
    label = dict(settings.WAGTAIL_CONTENT_LANGUAGES).get(language_code, language_code)
    return f"{site_name} {label}"


def feed_managing_editor(blogs):
    """The feed's `<managingEditor>` from `WTRX_FEED_MANAGING_EDITORS`, or None."""
    editors = getattr(settings, "WTRX_FEED_MANAGING_EDITORS", {})
    return editors.get((blogs.locale.language_code, blogs.slug))


def feed_start():
    """
    The earliest `published_at` a feed item may have, or None for no limit.

    `WTRX_FEED_PUBLISHED_AFTER` is a date; items must be published *after* it,
    so this is midnight at the start of the following day, in TIME_ZONE.
    """
    after = getattr(settings, "WTRX_FEED_PUBLISHED_AFTER", None)
    if after is None:
        return None
    return timezone.make_aware(datetime.datetime.combine(after + datetime.timedelta(days=1), datetime.time.min))


class MediaRssFeed(Rss201rev2Feed):
    """RSS 2.0 plus a Media RSS `<media:content>` per item, which Feedly and
    other readers show as the item's preview image, and an optional
    channel-level `<managingEditor>`, which Django's generator has no hook for."""

    def rss_attributes(self):
        attrs = super().rss_attributes()
        attrs["xmlns:media"] = MEDIA_RSS_NAMESPACE
        return attrs

    def add_root_elements(self, handler):
        super().add_root_elements(handler)
        managing_editor = self.feed.get("managing_editor")
        if managing_editor:
            handler.addQuickElement("managingEditor", managing_editor)

    def add_item_elements(self, handler, item):
        super().add_item_elements(handler, item)
        image = item.get("media_content")
        if image:
            handler.addQuickElement("media:content", "", image)


class BlogsFeed(Feed):
    """
    The newest posts under one `Blogs` page, in the order its listing uses
    (`Blogs.get_listing_queryset()`), so the feed never disagrees with the
    page about which posts exist or which came first.
    """

    feed_type = MediaRssFeed
    # No `language` here: Django's default, get_language(), is the language
    # LocaleMiddleware activated from the URL prefix (`/brasil/` -> pt-br),
    # which is this page's own language. (`language` is a plain attribute on
    # Feed, not a per-object hook like title/link.)

    def get_object(self, request, blogs):
        # A BlogsFeed is built per request (Blogs.feed()), so keeping the
        # request and page here is safe; item_extra_kwargs() needs both.
        self.request = request
        self.blogs = blogs
        branding = _branding_settings(blogs)
        self.default_image = branding.default_meta_image if branding else None
        return blogs

    def title(self, blogs):
        return feed_title_for(blogs)

    def link(self, blogs):
        return blogs.full_url

    def feed_url(self, blogs):
        return blogs.get_feed_url()

    def description(self, blogs):
        return blogs.search_description or strip_tags(blogs.hero_copy or "").strip()

    def feed_extra_kwargs(self, blogs):
        return {"managing_editor": feed_managing_editor(blogs)}

    def items(self, blogs):
        qs = blogs.get_listing_queryset().select_related(
            "author", "locale", "meta_image", "hero_image"
        ).prefetch_related("categories__labels")
        start = feed_start()
        if start is not None:
            qs = qs.filter(published_at__gte=start)
        return qs[:FEED_ITEM_COUNT]

    def item_title(self, post):
        return post.seo_title or post.title

    def item_description(self, post):
        return post.search_description

    def item_link(self, post):
        return post.full_url

    def item_guid(self, post):
        return post.full_url

    def item_pubdate(self, post):
        return post.published_at

    def item_updateddate(self, post):
        return post.last_published_at

    def item_author_name(self, post):
        return post.author_display

    def item_categories(self, post):
        return [category.label_for(post.locale) for category in post.categories.all()]

    def item_extra_kwargs(self, post):
        return {"media_content": self._media_content(post)}

    def _media_content(self, post):
        """
        `<media:content>` attributes for the post's image, or None.

        The post's own share image if an editor set one, else its card image
        (header, first body image, or the index's default card image), else
        the site's default share image. The card image comes before the site
        default because posts rarely set a share image of their own, and a
        feed showing one site-wide picture on every item previews nothing.
        """
        image = post.meta_image or post.get_card_image(parent=self.blogs) or self.default_image
        if image is None:
            return None
        try:
            rendition = image.get_rendition(FEED_IMAGE_SPEC)
        except OSError:  # includes Wagtail's SourceImageIOError (a missing source file)
            logger.warning("RSS feed: no rendition for image pk=%s (post pk=%s)", image.pk, post.pk)
            return None
        return {
            "url": self.request.build_absolute_uri(rendition.url),
            "medium": "image",
            "type": "image/jpeg",
            "width": str(rendition.width),
            "height": str(rendition.height),
        }


def _branding_settings(blogs):
    from wtrx.site_settings import BrandingSEOSettings

    site = blogs.get_site()
    return BrandingSEOSettings.for_site(site) if site else None
