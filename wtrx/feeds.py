"""
RSS feed for a media index (`Blogs`) page, served at `<index URL>feed/`.

Mounted by `Blogs.feed()` (a `RoutablePageMixin` route), so every media index,
in every language tree, gets its own feed with no URL configuration: the feed
belongs to the page, and the page to its language (AGENTS.md pitfall #77).
"""

from django.contrib.syndication.views import Feed
from django.utils.feedgenerator import Rss201rev2Feed
from django.utils.html import strip_tags

# How many of the newest posts a feed carries. Feed readers poll and keep
# their own history, so only recent items are needed.
FEED_ITEM_COUNT = 20


class BlogsFeed(Feed):
    """
    The newest posts under one `Blogs` page, in the order its listing uses
    (`Blogs.get_listing_queryset()`), so the feed never disagrees with the
    page about which posts exist or which came first.
    """

    feed_type = Rss201rev2Feed
    # No `language` here: Django's default, get_language(), is the language
    # LocaleMiddleware activated from the URL prefix (`/brasil/` -> pt-br),
    # which is this page's own language. (`language` is a plain attribute on
    # Feed, not a per-object hook like title/link.)

    def get_object(self, request, blogs):
        return blogs

    def title(self, blogs):
        return blogs.seo_title or blogs.title

    def link(self, blogs):
        return blogs.full_url

    def feed_url(self, blogs):
        return blogs.get_feed_url()

    def description(self, blogs):
        return blogs.search_description or strip_tags(blogs.hero_copy or "").strip()

    def items(self, blogs):
        return (
            blogs.get_listing_queryset()
            .select_related("author", "locale")
            .prefetch_related("categories__labels")[:FEED_ITEM_COUNT]
        )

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
