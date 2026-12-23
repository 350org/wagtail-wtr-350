from django.test import SimpleTestCase, TestCase
from wagtail.contrib.redirects.models import Redirect
from wagtail.models import Locale, Page, Site

from wtrx.models import ContentPage, HomePage
from wtrx.redirects import lowercase_path, merge_query_string


class MergeQueryStringTests(SimpleTestCase):
    def test_appends_to_a_bare_destination(self):
        self.assertEqual(
            merge_query_string("/about/who-we-are/", "form=FUNLBGSMNDU&gclid=test123"),
            "/about/who-we-are/?form=FUNLBGSMNDU&gclid=test123",
        )

    def test_no_query_string_leaves_destination_untouched(self):
        self.assertEqual(merge_query_string("/about/who-we-are/", ""), "/about/who-we-are/")

    def test_destination_parameter_wins_over_incoming(self):
        self.assertEqual(
            merge_query_string("/donate/?form=FUNABC", "form=FUNXYZ&utm_source=email"),
            "/donate/?form=FUNABC&utm_source=email",
        )

    def test_fragment_stays_after_the_query(self):
        self.assertEqual(merge_query_string("/about/#team", "gclid=1"), "/about/?gclid=1#team")

    def test_absolute_destination(self):
        self.assertEqual(
            merge_query_string("https://act.350.org/sign/x/", "akid=1.2.3&source=email"),
            "https://act.350.org/sign/x/?akid=1.2.3&source=email",
        )

    def test_blank_and_repeated_values_survive(self):
        self.assertEqual(merge_query_string("/a/", "x=&y=1&y=2"), "/a/?x=&y=1&y=2")


class QueryPreservingRedirectMiddlewareTests(TestCase):
    def test_query_string_is_carried_to_the_destination(self):
        Redirect.add_redirect("/old-about", "/about/who-we-are/")
        response = self.client.get("/old-about/?form=FUNLBGSMNDU&gclid=test123")
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], "/about/who-we-are/?form=FUNLBGSMNDU&gclid=test123")

    def test_redirect_without_a_query_string_is_unchanged(self):
        Redirect.add_redirect("/old-about", "/about/who-we-are/")
        response = self.client.get("/old-about/")
        self.assertEqual(response["Location"], "/about/who-we-are/")

    def test_temporary_redirect_keeps_its_status(self):
        Redirect.add_redirect("/old-about", "/about/who-we-are/", is_permanent=False)
        response = self.client.get("/old-about/?utm_source=email")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/about/who-we-are/?utm_source=email")

    def test_query_specific_redirect_is_served_as_stored(self):
        """A redirect stored *with* a query string maps that one URL; nothing is carried over."""
        Redirect.add_redirect("/old-about?campaign=spring", "/spring/")
        response = self.client.get("/old-about/?campaign=spring")
        self.assertEqual(response["Location"], "/spring/")

    def test_unmatched_path_still_404s(self):
        response = self.client.get("/no-such-page/?gclid=test123")
        self.assertEqual(response.status_code, 404)


class LowercasePathTests(SimpleTestCase):
    def test_lowercases_and_adds_the_trailing_slash(self):
        self.assertEqual(lowercase_path("/Canada"), "/canada/")
        self.assertEqual(lowercase_path("/CANADA/Blog/"), "/canada/blog/")

    def test_filename_gets_no_trailing_slash(self):
        self.assertEqual(lowercase_path("/Sitemap.XML"), "/sitemap.xml")

    def test_lowercase_path_is_left_alone(self):
        self.assertIsNone(lowercase_path("/canada/"))
        self.assertIsNone(lowercase_path("/café/"))

    def test_non_ascii_path_is_encoded(self):
        self.assertEqual(lowercase_path("/CAFÉ/"), "/caf%C3%A9/")

    def test_case_sensitive_prefixes_are_skipped(self):
        for path in (
            "/admin/Foo/",
            "/django-admin/Foo/",
            "/accounts/reset/AbC/",
            "/documents/3/Report.pdf",
            "/static/Logo.svg",
            "/media/Photo.JPG",
        ):
            with self.subTest(path=path):
                self.assertIsNone(lowercase_path(path))

    def test_cannot_redirect_to_another_host(self):
        self.assertEqual(lowercase_path("//Evil.com/"), "/%2Fevil.com/")


class LowercaseRedirectTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        english = Locale.objects.get(language_code="en")
        root = Page.objects.filter(depth=1).first()
        home = HomePage(title="Home", slug="home-case", locale=english)
        root.add_child(instance=home)
        Site.objects.filter(is_default_site=True).update(root_page=home)
        Site.clear_site_root_paths_cache()
        home.add_child(instance=ContentPage(title="Blog", slug="blog", locale=english))
        home.add_child(instance=ContentPage(title="Mixed", slug="Mixed-Case", locale=english))

        french, _ = Locale.objects.get_or_create(language_code="fr-fr")
        home.copy_for_translation(french).save_revision().publish()

    def test_page_slug(self):
        self.assertRedirects(self.client.get("/Blog/"), "/blog/", status_code=301)

    def test_country_prefix(self):
        for path in ("/France/", "/FRANCE/", "/France"):
            with self.subTest(path=path):
                self.assertRedirects(self.client.get(path), "/france/", status_code=301)

    def test_query_string_is_kept_as_sent(self):
        response = self.client.get("/Blog/?gclid=AbC&form=FUNXYZ")
        self.assertEqual(response["Location"], "/blog/?gclid=AbC&form=FUNXYZ")

    def test_goes_straight_to_a_stored_redirects_destination(self):
        Redirect.add_redirect("/about", "/about/who-we-are/", is_permanent=False)
        response = self.client.get("/About/?gclid=AbC")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/about/who-we-are/?gclid=AbC")

    def test_query_specific_redirect_is_served_as_stored(self):
        Redirect.add_redirect("/about?campaign=spring", "/spring/")
        response = self.client.get("/About/?campaign=spring")
        self.assertEqual(response["Location"], "/spring/")

    def test_redirect_stored_with_capitals_wins(self):
        Redirect.add_redirect("/About", "/exact/")
        Redirect.add_redirect("/about", "/lowercase/")
        self.assertEqual(self.client.get("/About/")["Location"], "/exact/")

    def test_page_with_capitals_in_its_slug_still_serves(self):
        self.assertEqual(self.client.get("/Mixed-Case/").status_code, 200)

    def test_unknown_page_404s_after_one_redirect(self):
        response = self.client.get("/Nonsense/", follow=True)
        self.assertEqual(response.redirect_chain, [("/nonsense/", 301)])
        self.assertEqual(response.status_code, 404)

    def test_post_is_not_redirected(self):
        self.assertEqual(self.client.post("/Nonsense/").status_code, 404)
