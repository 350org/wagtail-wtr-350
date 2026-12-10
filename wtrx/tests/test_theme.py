"""
Tests for Settings > Brand colors (ThemeSettings, wtrx/theme.py).

- TestColorHelpers: hex normalisation, the derived 50..950 ramp, and WCAG
  contrast, independent of the model.
- TestHexValidator: validate_hex_color accepts the spellings an editor is
  likely to type and rejects anything else.
- TestThemeSettingsClean: normalisation on save, and the contrast rules that
  stop a color crossing the light/dark line LIGHT_BACKGROUND_COLORS assumes.
- TestThemeDeclarations: which tokens each setting drives, and that nothing
  but a validated #rrggbb ever reaches the rendered CSS.
- TestBrandColorsRender: the <style> override on a real page and in a block
  picker preview, and its absence when every field is blank.
- TestPickerOptions: every background and button-style choice has its
  label/hide fields, and at least one option per dropdown must stay.
- TestPaletteSelect: the dropdowns render editor labels and hide options,
  without dropping a hidden option an existing block still uses.
- TestAlternateLight: the "alt-light" fill is a light one (dark text).
"""

from django.contrib.auth.models import User
from django.test import RequestFactory
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import Client, SimpleTestCase, TestCase
from wagtail.models import Page, Site

from wtrx.blocks import (
    BACKGROUND_COLOR_CHOICES,
    BUTTON_STYLE_CHOICES,
    LIGHT_BACKGROUND_COLORS,
    BodyStreamBlock,
    SectionBlock,
    SignupActionKitBlock,
)
from wtrx.request_context import _current_request
from wtrx.models import HomePage
from wtrx.site_settings import PICKER_OPTIONS, ThemeSettings
from wtrx.theme import (
    DEFAULT_PRIMARY,
    contrast_ratio,
    mix,
    normalize_hex,
    ramp,
    root_css,
    theme_declarations,
)
from wtrx.validators import validate_hex_color


class TestColorHelpers(SimpleTestCase):
    def test_normalize_hex_accepts_short_long_bare_and_upper(self):
        self.assertEqual(normalize_hex("#ABC"), "#aabbcc")
        self.assertEqual(normalize_hex("0F81E8"), "#0f81e8")
        self.assertEqual(normalize_hex("  #0f81e8 "), "#0f81e8")

    def test_normalize_hex_rejects_non_hex(self):
        for value in ["", "#12", "#12345", "#gggggg", "red", "#0f81e8;}", "rgb(0,0,0)"]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    normalize_hex(value)

    def test_mix(self):
        self.assertEqual(mix("#000000", "#ffffff", 100), "#000000")
        self.assertEqual(mix("#000000", "#ffffff", 0), "#ffffff")
        self.assertEqual(mix("#000000", "#ffffff", 50), "#808080")

    def test_ramp_puts_base_at_600_and_orders_light_to_dark(self):
        steps = ramp(DEFAULT_PRIMARY)
        self.assertEqual(list(steps), [50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950])
        self.assertEqual(steps[600], DEFAULT_PRIMARY)
        luminance = [contrast_ratio(value, "#000000") for value in steps.values()]
        self.assertEqual(luminance, sorted(luminance, reverse=True))

    def test_ramp_tracks_the_hand_tuned_default_ramp(self):
        # theme.css's own --color-primary-* values; the derived ramp is meant
        # to land close enough that re-saving the default changes nothing
        # anyone would notice.
        hand_tuned = {
            50: "#ebf5ff", 100: "#d2e9fe", 200: "#a6d3fc", 300: "#6fb6f6",
            400: "#3699f2", 500: "#198af0", 700: "#0c6bc0", 800: "#0e589a",
            900: "#10487a", 950: "#0d304f",
        }
        derived = ramp(DEFAULT_PRIMARY)
        for step, expected in hand_tuned.items():
            with self.subTest(step=step):
                self.assertLess(contrast_ratio(derived[step], expected), 1.15)

    def test_contrast_ratio(self):
        self.assertAlmostEqual(contrast_ratio("#000000", "#ffffff"), 21.0)
        self.assertAlmostEqual(contrast_ratio("#777777", "#777777"), 1.0)


class TestHexValidator(SimpleTestCase):
    def test_valid(self):
        for value in ["#0f81e8", "#0F81E8", "0f81e8", "#abc"]:
            with self.subTest(value=value):
                validate_hex_color(value)

    def test_invalid(self):
        for value in ["blue", "#0f81e", "#0f81e8}body{display:none", "</style>"]:
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validate_hex_color(value)


class TestThemeSettingsClean(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.site = Site.objects.get(is_default_site=True)

    def _clean(self, **colors):
        settings = ThemeSettings(site=self.site, **colors)
        settings.full_clean()
        return settings

    def test_all_blank_is_valid(self):
        self._clean()

    def test_values_are_normalised(self):
        settings = self._clean(primary_color="0B5FBF", light_color="#EEE")
        self.assertEqual(settings.primary_color, "#0b5fbf")
        self.assertEqual(settings.light_color, "#eeeeee")

    def test_the_shipped_defaults_pass(self):
        self._clean(
            primary_color="#0f81e8",
            secondary_color="#024582",
            urgent_color="#ed4b0c",
            dark_color="#17292e",
            light_color="#f5f5f5",
            alt_light_color="#f5f5f5",
        )

    def test_invalid_hex_is_rejected(self):
        with self.assertRaises(ValidationError) as ctx:
            self._clean(urgent_color="crimson")
        self.assertIn("urgent_color", ctx.exception.message_dict)

    def test_light_color_in_a_white_text_slot_is_rejected(self):
        # Every fill but white and light grey carries white text, decided by
        # the fill's key (LIGHT_BACKGROUND_COLORS), never its value.
        for field in ["primary_color", "secondary_color", "urgent_color", "dark_color"]:
            with self.subTest(field=field):
                with self.assertRaises(ValidationError) as ctx:
                    self._clean(**{field: "#ffd84d"})
                self.assertIn(field, ctx.exception.message_dict)

    def test_dark_color_needs_body_text_contrast(self):
        # A mid grey clears 3:1 but not the 4.5:1 body text needs on white.
        with self.assertRaises(ValidationError) as ctx:
            self._clean(dark_color="#808080")
        self.assertIn("dark_color", ctx.exception.message_dict)

    def test_dark_light_color_is_rejected(self):
        for field in ["light_color", "alt_light_color"]:
            with self.subTest(field=field):
                with self.assertRaises(ValidationError) as ctx:
                    self._clean(**{field: "#333333"})
                self.assertIn(field, ctx.exception.message_dict)

    def test_light_color_is_measured_against_the_configured_dark(self):
        # #b0b0b0 is fine under the default near-black, not under a lighter
        # dark that still passes its own check.
        self._clean(light_color="#b0b0b0")
        with self.assertRaises(ValidationError) as ctx:
            self._clean(dark_color="#4a4a4a", light_color="#b0b0b0")
        self.assertEqual(list(ctx.exception.message_dict), ["light_color"])


class TestThemeDeclarations(SimpleTestCase):
    def test_blank_emits_nothing(self):
        self.assertEqual(theme_declarations(), [])
        self.assertEqual(root_css([]), "")

    def test_each_setting_drives_its_tokens(self):
        props = dict(theme_declarations(
            primary="#123456", navy="#0a1b2c", red="#c00000", dark="#111111", light_grey="#eeeeee",
            alt_light="#fff4e0",
        ))
        self.assertEqual(props["--color-alt-light"], "#fff4e0")
        self.assertEqual(props["--color-primary"], "#123456")
        self.assertEqual(props["--color-primary-600"], "#123456")
        self.assertIn("--color-primary-50", props)
        self.assertIn("--color-primary-950", props)
        self.assertEqual(props["--color-navy"], "#0a1b2c")
        self.assertIn("--color-secondary-700", props)
        # Left as theme.css's var(--color-navy) alias.
        self.assertNotIn("--color-secondary-600", props)
        self.assertEqual(props["--color-callout-red"], "#c00000")
        self.assertEqual(props["--color-dark"], "#111111")
        self.assertEqual(props["--color-light-grey"], "#eeeeee")

    def test_only_the_set_colors_are_emitted(self):
        props = dict(theme_declarations(red="#c00000"))
        self.assertEqual(props, {"--color-callout-red": "#c00000"})

    def test_unvalidated_values_never_reach_css(self):
        # A row written around the model's validation (shell, fixture, raw
        # SQL) must not be able to break out of the <style> element.
        declarations = theme_declarations(
            primary="#0f81e8;}</style><script>alert(1)</script>",
            red="#C00000",
            dark="red",
        )
        self.assertEqual(declarations, [])


class TestBrandColorsRender(TestCase):
    @classmethod
    def setUpTestData(cls):
        root = Page.objects.filter(depth=1).first()
        cls.home = HomePage(title="Home", slug="brand-colors-home")
        root.add_child(instance=cls.home)
        cls.site = Site.objects.create(
            hostname="brand-colors-test.localhost",
            port=80,
            root_page=cls.home,
            site_name="Brand Colors Test",
        )

    def setUp(self):
        self.client = Client(HTTP_HOST="brand-colors-test.localhost")

    def _page(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def test_no_override_when_blank(self):
        ThemeSettings.objects.create(site=self.site)
        self.assertNotIn("wtr-brand-colors", self._page())

    def test_override_renders_after_main_css(self):
        ThemeSettings.objects.create(site=self.site, primary_color="#7a1fa2", dark_color="#1a1a1a")
        html = self._page()
        self.assertIn(
            '<style id="wtr-brand-colors">:root{--color-primary:#7a1fa2;', html
        )
        self.assertIn("--color-dark:#1a1a1a;", html)
        self.assertLess(html.index("css/main.css"), html.index("wtr-brand-colors"))

    def test_override_is_per_site(self):
        ThemeSettings.objects.create(site=self.site, urgent_color="#c00000")
        default_site = Site.objects.get(is_default_site=True)
        ThemeSettings.objects.update_or_create(site=default_site, defaults={"urgent_color": ""})
        self.assertIn("--color-callout-red:#c00000;", self._page())

    def test_block_preview_carries_the_override(self):
        cache.clear()
        user = User.objects.create_superuser("brand", "b@example.com", "pw")
        default_site = Site.objects.get(is_default_site=True)
        ThemeSettings.objects.update_or_create(site=default_site, defaults={"urgent_color": "#c00000"})
        block = next(b for b in BodyStreamBlock().child_blocks.values() if b.is_previewable)
        admin = Client()
        admin.force_login(user)
        response = admin.get("/admin/block-preview/", {"id": block.definition_prefix})
        self.assertEqual(response.status_code, 200)
        self.assertIn("--color-callout-red:#c00000;", response.content.decode())


class TestPickerOptions(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.site = Site.objects.get(is_default_site=True)

    def test_every_choice_has_label_and_hide_fields(self):
        for palette, choices in (("background", BACKGROUND_COLOR_CHOICES), ("button", BUTTON_STYLE_CHOICES)):
            with self.subTest(palette=palette):
                options = PICKER_OPTIONS[palette]
                self.assertEqual([key for key, *_rest in options], [key for key, _label in choices])
                for _key, prefix, _default, _color in options:
                    ThemeSettings._meta.get_field(f"{prefix}_label")
                    ThemeSettings._meta.get_field(f"{prefix}_hidden")

    def test_picker_overrides(self):
        settings = ThemeSettings(site=self.site, bg_navy_label="Brand teal", bg_red_hidden=True)
        overrides = settings.picker_overrides("background")
        self.assertEqual(overrides["navy"], ("Brand teal", False))
        self.assertEqual(overrides["red"], ("", True))
        self.assertEqual(overrides["white"], ("", False))

    def test_cannot_hide_every_option_in_a_dropdown(self):
        hide_all_buttons = {f"{prefix}_hidden": True for _k, prefix, _l, _c in PICKER_OPTIONS["button"]}
        with self.assertRaises(ValidationError) as ctx:
            ThemeSettings(site=self.site, **hide_all_buttons).full_clean()
        self.assertEqual(list(ctx.exception.message_dict), ["button_primary_hidden"])

    def test_hiding_some_options_is_fine(self):
        ThemeSettings(site=self.site, bg_red_hidden=True, button_urgent_hidden=True).full_clean()


class TestPaletteSelect(TestCase):
    """The block and page-field dropdowns, rendered as the editor gets them."""

    @classmethod
    def setUpTestData(cls):
        cls.site = Site.objects.get(is_default_site=True)
        ThemeSettings.objects.update_or_create(
            site=cls.site,
            defaults={"bg_navy_label": "Brand teal", "bg_red_hidden": True, "button_urgent_label": "Donate red"},
        )

    def setUp(self):
        token = _current_request.set(RequestFactory().get("/admin/"))
        self.addCleanup(_current_request.reset, token)

    def _render(self, block, value):
        return block.child_blocks["background"].field.widget.render("bg", value)

    def test_labels_are_replaced(self):
        html = self._render(SectionBlock(), "white")
        self.assertIn(">Brand teal</option>", html)
        self.assertNotIn(">Navy</option>", html)
        self.assertIn(">Light grey</option>", html)

    def test_hidden_option_stays_in_the_list_but_hidden(self):
        html = self._render(SectionBlock(), "white")
        self.assertIn('<option value="red" hidden>Red</option>', html)

    def test_a_hidden_option_already_in_use_stays_selectable(self):
        html = self._render(SectionBlock(), "red")
        self.assertIn('<option value="red" selected>Red</option>', html)

    def test_hidden_option_still_validates(self):
        # An existing block using a hidden colour must save unchanged.
        self.assertEqual(SectionBlock().child_blocks["background"].clean("red"), "red")

    def test_button_style_labels(self):
        from wtrx.blocks import ButtonBlock

        html = ButtonBlock().child_blocks["style"].field.widget.render("style", "primary")
        self.assertIn(">Donate red</option>", html)

    def test_page_banner_colour_field_uses_it(self):
        from wtrx.models import ContentPage

        form_class = ContentPage.get_edit_handler().get_form_class()
        html = str(form_class()["hero_banner_color"])
        self.assertIn(">Brand teal</option>", html)
        self.assertIn('value="red" hidden', html)

    def test_no_request_means_default_labels(self):
        _current_request.set(None)
        html = self._render(SectionBlock(), "white")
        self.assertIn(">Navy</option>", html)


class TestAlternateLight(SimpleTestCase):
    def test_is_a_light_fill(self):
        self.assertIn("alt-light", LIGHT_BACKGROUND_COLORS)
        self.assertIn("alt-light", dict(BACKGROUND_COLOR_CHOICES))

    def test_actionkit_panel_treats_it_like_light_grey(self):
        tones = SignupActionKitBlock.PANEL_TONES
        self.assertEqual(tones["alt-light"], tones["light-grey"])
