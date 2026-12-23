"""
Tests for the per-media-index RSS feed (wtrx/feeds.py, Blogs.feed()).
"""

import datetime
import xml.etree.ElementTree as ET
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from wagtail.images.tests.utils import get_test_image_file
from wagtail.models import Locale, Page, Site

from wtrx.cache import purge_page_with_related
from wtrx.feeds import FEED_IMAGE_SPEC, MEDIA_RSS_NAMESPACE, feed_title_for
from wtrx.images import CustomImage
from wtrx.models import BlogCategory, BlogCategoryLabel, Blogs, HomePage, Post
from wtrx.site_settings import BrandingSEOSettings

MEDIA_CONTENT = f"{{{MEDIA_RSS_NAMESPACE}}}content"


def _items(response):
    """The feed's <item>s as dicts of their child elements' text."""
    channel = ET.fromstring(response.content).find("channel")
    return [
        {
            "title": item.findtext("title"),
            "link": item.findtext("link"),
            "guid": item.findtext("guid"),
            "description": item.findtext("description"),
            "author": item.findtext("{http://purl.org/dc/elements/1.1/}creator"),
            "categories": [c.text for c in item.findall("category")],
            "media": item.find(MEDIA_CONTENT),
        }
        for item in channel.findall("item")
    ]


class FeedTestCase(TestCase):
    """An English home with a Blog, plus a Brazilian tree with its own Blog."""

    @classmethod
    def setUpTestData(cls):
        cls.en = Locale.objects.get(language_code="en")
        cls.pt_br, _created = Locale.objects.get_or_create(language_code="pt-br")

        root = Page.objects.filter(depth=1).first()
        cls.home = HomePage(title="Home", slug="home-feed", locale=cls.en)
        root.add_child(instance=cls.home)
        site = Site.objects.get(is_default_site=True)
        site.root_page = cls.home
        site.save()

        cls.blogs = Blogs(
            title="Blog",
            slug="blog",
            search_description="News from the movement.",
            locale=cls.en,
        )
        cls.home.add_child(instance=cls.blogs)

        cls.category = BlogCategory.objects.create(name="Climate", slug="climate")
        BlogCategoryLabel.objects.create(category=cls.category, locale=cls.pt_br, name="Clima")

        cls.author = User.objects.create_user(username="feed-author", first_name="Jane", last_name="Doe")
        now = timezone.now()
        cls.newer = Post(
            title="Newer post",
            slug="newer-post",
            search_description="The newer one.",
            author=cls.author,
            published_at=now,
            locale=cls.en,
        )
        cls.blogs.add_child(instance=cls.newer)
        cls.newer.categories.add(cls.category)
        cls.newer.save_revision().publish()

        cls.older = Post(title="Older post", slug="older-post", published_at=now - timedelta(days=3), locale=cls.en)
        cls.blogs.add_child(instance=cls.older)

        cls.hidden = Post(
            title="Hidden post", slug="hidden-post", hide_from_blogroll=True, published_at=now, locale=cls.en
        )
        cls.blogs.add_child(instance=cls.hidden)

        cls.draft = Post(title="Draft post", slug="draft-post", live=False, published_at=now, locale=cls.en)
        cls.blogs.add_child(instance=cls.draft)

        cls.press = Blogs(title="Press Releases", slug="press-releases", locale=cls.en)
        cls.home.add_child(instance=cls.press)
        cls.press.add_child(instance=Post(title="A statement", slug="a-statement", published_at=now, locale=cls.en))

        cls.home_pt = cls.home.copy_for_translation(cls.pt_br)
        cls.home_pt.save_revision().publish()
        cls.blogs_pt = Blogs(title="Blog", slug="blog", locale=cls.pt_br)
        cls.home_pt.add_child(instance=cls.blogs_pt)
        cls.post_pt = Post(title="Um post", slug="um-post", published_at=now, locale=cls.pt_br)
        cls.blogs_pt.add_child(instance=cls.post_pt)
        cls.post_pt.categories.add(cls.category)
        cls.post_pt.save_revision().publish()


class TestBlogsFeed(FeedTestCase):
    def test_feed_is_served_beneath_the_index(self):
        response = Client().get("/blog/feed/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("application/rss+xml"))

    def test_listing_still_serves_at_the_index_url(self):
        self.assertEqual(Client().get("/blog/").status_code, 200)

    def test_items_match_the_listing(self):
        """Live posts of this index only, newest first; no hidden, draft or other-index posts."""
        titles = [item["title"] for item in _items(Client().get("/blog/feed/"))]
        self.assertEqual(titles, ["Newer post", "Older post"])

    def test_item_fields(self):
        item = _items(Client().get("/blog/feed/"))[0]
        self.assertEqual(item["link"], self.newer.full_url)
        self.assertEqual(item["guid"], self.newer.full_url)
        self.assertEqual(item["description"], "The newer one.")
        self.assertEqual(item["author"], "Jane Doe")
        self.assertEqual(item["categories"], ["Climate"])

    def test_channel_fields(self):
        channel = ET.fromstring(Client().get("/blog/feed/").content).find("channel")
        self.assertEqual(channel.findtext("title"), "350.org")
        self.assertEqual(channel.findtext("link"), self.blogs.full_url)
        self.assertEqual(channel.findtext("description"), "News from the movement.")
        self.assertEqual(channel.findtext("language"), "en")

    def test_managing_editor_is_on_the_english_blog_feed_only(self):
        """FeedBurner checks this address before transferring the feed's ownership."""
        self.assertContains(
            Client().get("/blog/feed/"),
            "<managingEditor>350@350.org</managingEditor>",
            count=1,
        )
        for path in ("/press-releases/feed/", "/brasil/blog/feed/"):
            with self.subTest(path=path):
                self.assertNotContains(Client().get(path), "managingEditor")

    def test_item_count_is_capped(self):
        with patch("wtrx.feeds.FEED_ITEM_COUNT", 1):
            self.assertEqual(len(_items(Client().get("/blog/feed/"))), 1)

    def test_each_index_has_its_own_feed(self):
        titles = [item["title"] for item in _items(Client().get("/press-releases/feed/"))]
        self.assertEqual(titles, ["A statement"])

    def test_language_tree_feed(self):
        """A country site's index has its own feed, in its own language, at its own prefix."""
        response = Client().get("/brasil/blog/feed/")
        self.assertEqual(response.status_code, 200)
        channel = ET.fromstring(response.content).find("channel")
        self.assertEqual(channel.findtext("language"), "pt-br")
        self.assertEqual(channel.findtext("title"), "350.org Brasil")
        items = _items(response)
        self.assertEqual([item["title"] for item in items], ["Um post"])
        self.assertEqual(items[0]["categories"], ["Clima"])


def _image(title):
    return CustomImage.objects.create(title=title, description=title, file=get_test_image_file(size=(1600, 1000)))


def _feed_image_url(image):
    return "http://testserver" + image.get_rendition(FEED_IMAGE_SPEC).url


class TestFeedImages(FeedTestCase):
    """Each item's <media:content>: share image, else card image, else the site default."""

    def _media(self, slug):
        items = {item["link"]: item for item in _items(Client().get("/blog/feed/"))}
        post = Post.objects.get(slug=slug, locale=self.en)
        return items[post.full_url]["media"]

    def test_no_image_anywhere_means_no_media_content(self):
        self.assertIsNone(self._media("older-post"))

    def test_card_image_is_used_when_no_share_image_is_set(self):
        hero = _image("hero")
        Post.objects.filter(pk=self.older.pk).update(hero_image=hero)
        media = self._media("older-post")
        self.assertEqual(media.get("url"), _feed_image_url(hero))
        self.assertEqual(media.get("medium"), "image")
        self.assertEqual(media.get("type"), "image/jpeg")
        self.assertEqual((media.get("width"), media.get("height")), ("1200", "630"))

    def test_share_image_wins_over_card_image(self):
        share = _image("share")
        Post.objects.filter(pk=self.older.pk).update(hero_image=_image("hero"), meta_image=share)
        self.assertEqual(self._media("older-post").get("url"), _feed_image_url(share))

    def test_site_default_share_image_is_the_last_resort(self):
        branding = BrandingSEOSettings.for_site(Site.objects.get(is_default_site=True))
        branding.default_meta_image = _image("sitedefault")
        branding.save()
        self.assertEqual(self._media("older-post").get("url"), _feed_image_url(branding.default_meta_image))

    def test_rss_declares_the_media_namespace(self):
        self.assertIn(f'xmlns:media="{MEDIA_RSS_NAMESPACE}"', Client().get("/blog/feed/").content.decode())


class TestFeedTitles(FeedTestCase):
    def test_titles_come_from_the_language(self):
        self.assertEqual(feed_title_for(self.blogs), "350.org")
        self.assertEqual(feed_title_for(self.blogs_pt), "350.org Brasil")

    def test_press_release_indexes_are_named_as_such(self):
        """Including in a country site, whose section has its own slug."""
        self.assertEqual(feed_title_for(self.press), "350.org - Press releases")
        press_pt = Blogs(title="Imprensa", slug="imprensa", locale=self.pt_br)
        self.home_pt.add_child(instance=press_pt)
        self.assertEqual(feed_title_for(press_pt), "350.org Brasil - Press releases")

    def test_press_release_title_is_used_in_the_feed_and_its_link(self):
        channel = ET.fromstring(Client().get("/press-releases/feed/").content).find("channel")
        self.assertEqual(channel.findtext("title"), "350.org - Press releases")
        self.assertContains(Client().get("/press-releases/"), 'title="350.org - Press releases"')

    @override_settings(WTRX_FEED_TITLES={})
    def test_fallback_is_the_site_name_and_language_label(self):
        Site.objects.filter(is_default_site=True).update(site_name="Example")
        self.assertEqual(feed_title_for(Blogs.objects.get(pk=self.blogs.pk)), "Example")
        self.assertEqual(feed_title_for(Blogs.objects.get(pk=self.blogs_pt.pk)), "Example Portuguese - Brazil")


class TestFeedStartDate(FeedTestCase):
    def _titles(self):
        return [item["title"] for item in _items(Client().get("/blog/feed/"))]

    def _dated(self, slug, day):
        post = Post(
            title=slug,
            slug=slug,
            published_at=timezone.make_aware(datetime.datetime(2026, 10, day, 12)),
            locale=self.en,
        )
        self.blogs.add_child(instance=post)

    def test_only_posts_published_after_the_configured_date(self):
        self._dated("on-the-day", 8)
        self._dated("day-after", 9)
        titles = self._titles()
        self.assertIn("day-after", titles)
        self.assertNotIn("on-the-day", titles)

    @override_settings(WTRX_FEED_PUBLISHED_AFTER=None)
    def test_none_lifts_the_limit(self):
        self._dated("on-the-day", 6)
        self.assertIn("on-the-day", self._titles())


class TestFeedDiscovery(FeedTestCase):
    def _alternate_link(self):
        return (
            f'<link rel="alternate" type="application/rss+xml" title="350.org" href="{self.blogs.get_feed_url()}" />'
        )

    def test_feed_url(self):
        self.assertEqual(self.blogs.get_feed_url(), self.blogs.full_url + "feed/")

    def test_index_page_advertises_its_feed(self):
        self.assertContains(Client().get("/blog/"), self._alternate_link(), html=True)

    def test_post_advertises_its_index_feed(self):
        self.assertContains(Client().get(self.newer.url), self._alternate_link(), html=True)

    def test_other_pages_do_not_advertise_a_feed(self):
        self.assertNotContains(Client().get("/"), "application/rss+xml")


@override_settings(
    WAGTAILFRONTENDCACHE={
        "default": {
            "BACKEND": "wagtail.contrib.frontend_cache.backends.HTTPBackend",
            "LOCATION": "http://cache.invalid",
        }
    }
)
class TestFeedCachePurge(FeedTestCase):
    def test_cached_paths_include_the_feed(self):
        self.assertEqual(self.blogs.get_cached_paths(), ["/", "/feed/"])

    def test_publishing_a_post_purges_its_index_and_feed(self):
        with patch("wagtail.contrib.frontend_cache.utils.PurgeBatch.purge", autospec=True) as purge:
            purge_page_with_related(self.newer)
        purge.assert_called_once()
        urls = purge.call_args.args[0].urls
        self.assertIn(self.newer.full_url, urls)
        self.assertIn(self.blogs.full_url, urls)
        self.assertIn(self.blogs.get_feed_url(), urls)
