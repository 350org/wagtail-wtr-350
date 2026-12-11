from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.safestring import mark_safe
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _
from wagtail.admin.panels import FieldPanel, FieldRowPanel, MultiFieldPanel, ObjectList, TabbedInterface
from wagtail.blocks import (
    BooleanBlock,
    CharBlock,
    ChoiceBlock,
    PageChooserBlock,
    StreamBlock,
    StructBlock,
    StructBlockValidationError,
    URLBlock,
)
from wagtail.contrib.settings.models import BaseSiteSetting, register_setting
from wagtail.fields import StreamField
from wagtail_ai.panels import AIDescriptionFieldPanel, AIFieldPanel

from .constants import BACKGROUND_COLOR_CHOICES, BUTTON_STYLE_CHOICES
from .images import CustomImage
from .integrations.actblue import (
    ActBlueConfigBlock,
    validate_comma_separated_amounts,  # noqa: F401 -- referenced by historical migration 0001_initial
)
from .integrations.action_network import ActionNetworkConfigBlock
from .integrations.actionkit import ActionKitConfigBlock
from .integrations.fundraiseup import FundraiseUpConfigBlock
from .integrations.gtm import GoogleTagManagerConfigBlock
from .integrations.registry import all_integrations, get_integration
from .integrations.usercentrics import UsercentricsConfigBlock
from .integrations.wagtail_forms import WagtailFormsConfigBlock
from .theme import (
    DEFAULT_ALT_LIGHT,
    DEFAULT_DARK,
    DEFAULT_LIGHT_GREY,
    DEFAULT_NAVY,
    DEFAULT_PRIMARY,
    DEFAULT_RED,
    MIN_CONTRAST_TEXT,
    MIN_CONTRAST_UI,
    WHITE,
    contrast_ratio,
    normalize_hex,
    root_css,
    theme_declarations,
)
from .validators import validate_balanced_html, validate_hex_color, validate_url_or_query_string


# ---------------------------------------------------------------------------
# Navigation link blocks (used by NavigationSettings and FooterSettings)
# ---------------------------------------------------------------------------


class InternalLinkBlock(StructBlock):
    """A navigation link to an internal Wagtail page."""

    text = CharBlock(label=_("Link text"))
    page = PageChooserBlock(label=_("Page"))

    class Meta:
        icon = "link"
        label = _("Internal link")


class ExternalLinkBlock(StructBlock):
    """A navigation link to an external URL."""

    text = CharBlock(label=_("Link text"))
    url = URLBlock(label=_("URL"))

    class Meta:
        icon = "link"
        label = _("External link")


class AnchorLinkBlock(StructBlock):
    """A navigation link to an anchor on the current page (e.g. #about)."""

    text = CharBlock(label=_("Link text"))
    anchor = CharBlock(
        label=_("Anchor"),
        help_text=_("Anchor ID without the # symbol, e.g. 'about'."),
    )

    class Meta:
        icon = "link"
        label = _("Anchor link")


class CookieSettingsLinkBlock(StructBlock):
    """
    A footer link carrying the ``uc-cookie-link`` marker class that
    wtrx/integrations/usercentrics.py's third-party consent script
    (usercentrics-consent.js) already looks for: for a visitor in a
    GDPR-applicable country it intercepts the click and opens the
    Usercentrics preferences panel (``UC_UI.showSecondLayer()``); everywhere
    else -- or if Usercentrics isn't configured at all -- the script never
    wires the click, so the link falls through to ``policy_url`` like a
    plain external link.
    """

    text = CharBlock(label=_("Link text"))
    policy_url = URLBlock(
        label=_("Cookie policy URL"),
        help_text=_(
            "Where this link goes for visitors outside the EU/UK, or when "
            "Usercentrics isn't configured. EU/UK visitors get the "
            "Usercentrics preferences panel instead of this URL."
        ),
    )

    class Meta:
        icon = "link"
        label = _("Cookie settings link")


class SubmenuBlock(StructBlock):
    """A top-level navigation item that expands into a dropdown of child links."""

    text = CharBlock(label=_("Menu label"))
    links = StreamBlock(
        [
            ("internal", InternalLinkBlock()),
            ("external", ExternalLinkBlock()),
            ("anchor", AnchorLinkBlock()),
        ],
        label=_("Dropdown links"),
    )

    class Meta:
        icon = "list-ul"
        label = _("Dropdown menu")


def _primary_navigation_blocks():
    """
    Link block choices shared between the default primary navigation
    (NavigationSettings.primary_navigation) and each per-root-page override's
    own navigation (NavigationOverrideBlock.primary_navigation). Returns a
    fresh list of block instances each call since block instances aren't
    safe to reuse across separate parent block definitions.
    """
    return [
        ("internal", InternalLinkBlock()),
        ("external", ExternalLinkBlock()),
        ("anchor", AnchorLinkBlock()),
        ("submenu", SubmenuBlock()),
    ]


COUNTRY_CODE_LENGTH = 2
# URLField's own default, kept when cta_url became a CharField.
CTA_URL_MAX_LENGTH = 200
CTA_URL_HELP_TEXT = _(
    "Link for the CTA button: a full URL, or \"?form=\" and a Fundraise Up "
    "campaign code (e.g. \"?form=FUNXXXXXXX\") to open that campaign's "
    "checkout on the page itself. Set only one of CTA page, CTA URL, or CTA "
    "anchor."
)


def parse_country_codes(value: str) -> list[str]:
    """Split a comma-separated list of country codes, uppercased, blanks dropped."""
    return [code.strip().upper() for code in (value or "").split(",") if code.strip()]


class CTACountryLinkBlock(StructBlock):
    """
    A country-specific destination for the header CTA button: visitors
    geolocated to one of ``country_codes`` are sent to ``url`` instead of the
    CTA's own link. Resolved in the browser by nav-cta.js, never
    server-side, since pages are edge-cached (pitfall #90).

    A plain CharBlock rather than wtrx.blocks.IdentifierBlock (which imports
    this module): navigation settings are not run through wagtail-localize,
    so there is no translator to keep the codes away from.
    """

    country_codes = CharBlock(
        label=_("Country codes"),
        help_text=_(
            "Two-letter ISO country codes, comma-separated, e.g. \"US\" or "
            "\"AT, BE, DE, FR\". If a country is listed in more than one "
            "entry, the first entry wins."
        ),
    )
    url = CharBlock(
        max_length=CTA_URL_MAX_LENGTH,
        validators=[validate_url_or_query_string],
        label=_("URL"),
        help_text=_(
            "Where the CTA button goes for visitors in these countries: a "
            "full URL, or \"?form=\" and a Fundraise Up campaign code (e.g. "
            "\"?form=FUNXXXXXXX\") to open that campaign's checkout on the "
            "page itself."
        ),
    )

    def clean(self, value):
        cleaned = super().clean(value)
        codes = parse_country_codes(cleaned.get("country_codes"))
        invalid = [code for code in codes if len(code) != COUNTRY_CODE_LENGTH or not code.isalpha()]
        if not codes or invalid:
            raise StructBlockValidationError(
                block_errors={
                    "country_codes": ValidationError(
                        _("Enter two-letter country codes separated by commas, e.g. \"US, CA\".")
                    )
                }
            )
        cleaned["country_codes"] = ", ".join(codes)
        return cleaned

    class Meta:
        icon = "site"
        label = _("Country link")


def _cta_country_links_block():
    """
    The CTA's per-country links, shared by NavigationSettings and
    NavigationOverrideBlock. A fresh instance each call, as with
    _primary_navigation_blocks().
    """
    return [("link", CTACountryLinkBlock())]


CTA_COUNTRY_LINKS_HELP_TEXT = _(
    "Optional. Send visitors in particular countries somewhere other than "
    "the CTA's own link, e.g. a country-specific donation form. Everyone "
    "else, and anyone whose country can't be determined, gets the CTA's own "
    "link."
)
CTA_COUNTRY_LINKS_NEED_CTA_MESSAGE = _(
    "Set the CTA button text and its link before adding country links."
)


def cta_country_links_map(country_links) -> dict[str, str]:
    """
    Flatten a CTA's country links into ``{country_code: url}`` for the
    browser. The first entry naming a country wins.
    """
    urls = {}
    for link in country_links or []:
        for code in parse_country_codes(link.value.get("country_codes")):
            urls.setdefault(code, link.value.get("url"))
    return urls


class NavigationOverrideBlock(StructBlock):
    """
    An alternate navigation (links, CTA button, layout) scoped to a root page
    and everything beneath it. See NavigationSettings.resolved_for_page().
    """

    root_page = PageChooserBlock(
        label=_("Root page"),
        help_text=_(
            "This page and every page beneath it will use this navigation "
            "instead of the default. If a page falls under more than one "
            "override, the override with the most specific (closest) root "
            "page wins."
        ),
    )
    regional_label = CharBlock(
        required=False,
        max_length=50,
        label=_("Regional label"),
        help_text=_(
            "Region name shown as a badge beside the logo for this section, "
            "e.g. \"Canada\". Leave blank for no badge."
        ),
    )
    primary_navigation = StreamBlock(
        _primary_navigation_blocks(),
        blank=True,
        label=_("Primary navigation"),
        help_text=_("Links shown in the main navigation bar for this section."),
    )
    cta_text = CharBlock(required=False, label=_("CTA button text"))
    cta_page = PageChooserBlock(
        required=False,
        label=_("CTA page"),
        help_text=_(
            "Internal link for the CTA button. Set either this, CTA URL, or "
            "CTA anchor, not more than one."
        ),
    )
    cta_url = CharBlock(
        required=False,
        max_length=CTA_URL_MAX_LENGTH,
        validators=[validate_url_or_query_string],
        label=_("CTA URL"),
        help_text=CTA_URL_HELP_TEXT,
    )
    cta_anchor = CharBlock(
        required=False,
        label=_("CTA anchor"),
        help_text=_(
            "Anchor link for the CTA button (without the # symbol, e.g. "
            "'donate'). Set this instead of CTA page or CTA URL to link to an "
            "anchor on the current page."
        ),
    )
    cta_country_links = StreamBlock(
        _cta_country_links_block(),
        required=False,
        label=_("CTA country links"),
        help_text=CTA_COUNTRY_LINKS_HELP_TEXT,
    )
    collapse_desktop_menu = BooleanBlock(
        required=False,
        label=_("Collapse desktop menu"),
        help_text=_(
            "Always show the hamburger menu icon, even on desktop, for this "
            "section."
        ),
    )

    def clean(self, value):
        cleaned = super().clean(value)
        errors = {}
        cta_page = cleaned.get("cta_page")
        cta_url = cleaned.get("cta_url")
        cta_anchor = cleaned.get("cta_anchor")
        cta_targets_set = sum([bool(cta_page), bool(cta_url), bool(cta_anchor)])
        if cleaned.get("cta_text") and cta_targets_set == 0:
            msg = ValidationError(
                _(
                    "Set either a CTA page, CTA URL, or CTA anchor when CTA "
                    "button text is provided."
                )
            )
            errors["cta_page"] = msg
            errors["cta_url"] = msg
            errors["cta_anchor"] = msg
        if cta_targets_set > 1:
            msg = ValidationError(
                _("Set only one of CTA page, CTA URL, or CTA anchor — not multiple.")
            )
            errors["cta_url"] = msg
            errors["cta_anchor"] = msg
        if cta_targets_set > 0 and not cleaned.get("cta_text"):
            errors["cta_text"] = ValidationError(
                _("CTA button text is required when a CTA page, URL, or anchor is set.")
            )
        if cleaned.get("cta_country_links") and not cleaned.get("cta_text"):
            errors["cta_country_links"] = ValidationError(CTA_COUNTRY_LINKS_NEED_CTA_MESSAGE)
        if errors:
            raise StructBlockValidationError(block_errors=errors)
        return cleaned

    class Meta:
        icon = "site"
        label = _("Navigation override")


class FooterColumnBlock(StructBlock):
    """A column of links in the footer."""

    heading = CharBlock(label=_("Column heading"), required=False)
    links = StreamBlock(
        [
            ("internal", InternalLinkBlock()),
            ("external", ExternalLinkBlock()),
            ("anchor", AnchorLinkBlock()),
        ],
        label=_("Links"),
    )

    class Meta:
        icon = "list-ul"
        label = _("Footer column")


# Module-level per AGENTS.md pitfall #10 — gettext_lazy in choices requires
# module-level definition to avoid migration serialization failures.
FOOTER_LAYOUT_CHOICES = [
    ("columns", _("Columns")),
    ("minimal", _("Minimal")),
]


# Module-level so it can be reused in templates/filters if needed.
SOCIAL_PLATFORM_CHOICES = [
    ("facebook", "Facebook"),
    ("twitter", "Twitter / X"),
    ("instagram", "Instagram"),
    ("tiktok", "TikTok"),
    ("linkedin", "LinkedIn"),
    ("youtube", "YouTube"),
    ("threads", "Threads"),
    ("bluesky", "Bluesky"),
    ("mastodon", "Mastodon"),
    ("whatsapp", "WhatsApp"),
]


class SocialLinkBlock(StructBlock):
    """
    A single social media link.

    Explicitly named StructBlock subclass (not anonymous) so Django's migration
    serialization can reference it by dotted path.
    """

    platform = ChoiceBlock(choices=SOCIAL_PLATFORM_CHOICES, label=_("Platform"))
    url = URLBlock(label=_("URL"))

    class Meta:
        icon = "site"
        label = _("Social link")


def twitter_handle_from_links(social_links):
    """
    Derive an "@handle" for the twitter:site meta tag (base.html) from the
    "twitter" entry in a social links stream, if any — e.g.
    "https://twitter.com/350" or "https://x.com/350" both yield "@350".
    Returns "" when there is no usable entry.
    """
    from urllib.parse import urlparse

    for block in social_links or []:
        if block.value.get("platform") != "twitter":
            continue
        path = urlparse(block.value.get("url", "")).path.strip("/")
        handle = path.split("/")[0] if path else ""
        if handle:
            return f"@{handle}"
    return ""


class FooterOverrideBlock(StructBlock):
    """
    An alternate footer (layout, columns/links, copyright, social links)
    scoped to a root page and everything beneath it. See FooterSettings.resolved_for_page().
    """

    root_page = PageChooserBlock(
        label=_("Root page"),
        help_text=_(
            "This page and every page beneath it will use this footer "
            "instead of the default. If a page falls under more than one "
            "override, the override with the most specific (closest) root "
            "page wins."
        ),
    )
    regional_label = CharBlock(
        required=False,
        max_length=50,
        label=_("Regional label"),
        help_text=_(
            "Region name shown as a badge beside the logo for this section, "
            "e.g. \"Canada\". Leave blank for no badge."
        ),
    )
    layout = ChoiceBlock(
        choices=FOOTER_LAYOUT_CHOICES,
        required=False,
        label=_("Footer layout"),
        help_text=_("Leave blank to use the columns layout."),
    )
    footer_navigation = StreamBlock(
        [("column", FooterColumnBlock())],
        blank=True,
        label=_("Footer navigation"),
        help_text=_(
            "Footer link columns for this section. Each column has a "
            "heading and a list of links."
        ),
    )
    minimal_links = StreamBlock(
        [
            ("internal", InternalLinkBlock()),
            ("external", ExternalLinkBlock()),
            ("anchor", AnchorLinkBlock()),
            ("cookie_settings", CookieSettingsLinkBlock()),
        ],
        blank=True,
        label=_("Minimal footer links"),
        help_text=_(
            "Flat list of links displayed inline in the minimal footer "
            "layout for this section."
        ),
    )
    copyright_text = CharBlock(
        required=False,
        max_length=255,
        label=_("Copyright text"),
        help_text=_(
            'Optional. Overrides the default "© {year} {site name}" '
            "copyright line for this section."
        ),
    )
    social_links = StreamBlock(
        [("link", SocialLinkBlock())],
        required=False,
        label=_("Social links"),
        help_text=_(
            "Social media links for this section, shown in its footer (and "
            "its header, when social icons are switched on there). Leave "
            "empty to use the site default's social links (unlike the "
            "other fields on this override, which show nothing rather "
            "than fall back)."
        ),
    )
    newsletter_actionkit_shortname = CharBlock(
        required=False,
        label=_("Newsletter signup — ActionKit page shortname"),
        help_text=_(
            "The ActionKit page's short name (e.g. 'newsletter-canada') "
            "powering this section's footer signup box. Leave blank to show "
            "no signup box for this section, even if the site default has "
            "one set."
        ),
    )
    newsletter_success_message = CharBlock(
        required=False,
        label=_("Newsletter signup — success message"),
        help_text=_(
            "Shown in place of the form after a successful signup for this "
            "section. Falls back to the site default's message when left "
            "blank (unlike the other fields on this override, which show "
            "nothing rather than fall back)."
        ),
    )

    class Meta:
        icon = "bars"
        label = _("Footer override")


class RegionalSiteLinkBlock(StructBlock):
    """
    A single entry in the "Around the World" region switcher — a link out to
    another regional 350.org site. Explicitly named (not anonymous) per the
    same migration-serialization rule as SocialLinkBlock.
    """

    text = CharBlock(label=_("Region name"), help_text=_('e.g. "Canada".'))
    description = CharBlock(
        required=False,
        max_length=255,
        label=_("Description"),
        help_text=_(
            "Optional. Shown as a subheading below the region name — for a "
            "linked site that isn't a regional site itself and needs a "
            "line of context (e.g. \"350 Action\", \"350 Global\"). Entries "
            "with a description render in their own two-column row below "
            "the plain region links, since the extra text needs more room."
        ),
    )
    url = URLBlock(label=_("URL"), help_text=_("Link to that region's site."))

    class Meta:
        icon = "site"
        label = _("Regional site link")


# ---------------------------------------------------------------------------
# Settings panels
# ---------------------------------------------------------------------------


@register_setting(icon="image", order=10)
class BrandingSEOSettings(BaseSiteSetting):
    """Settings > Branding & SEO — logo, favicon, default meta image, site description."""

    logo = models.ForeignKey(
        CustomImage,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name=_("logo"),
        help_text=_("Primary site logo. Displayed in the header."),
    )
    dark_logo = models.ForeignKey(
        CustomImage,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name=_("dark logo"),
        help_text=_(
            "Logo variant for dark backgrounds, used in the footer."
        ),
    )
    favicon = models.ForeignKey(
        CustomImage,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name=_("favicon"),
        help_text=_("Browser favicon (square image, 32×32 px or SVG)."),
    )
    default_meta_image = models.ForeignKey(
        CustomImage,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name=_("default meta image"),
        help_text=_(
            "Fallback OG / Twitter card image used when a page has no meta image set."
        ),
    )
    site_description = models.TextField(
        blank=True,
        verbose_name=_("site description"),
        help_text=_("Default meta description for the site."),
    )
    panels = [
        MultiFieldPanel(
            [FieldPanel("logo"), FieldPanel("dark_logo"), FieldPanel("favicon")],
            heading=_("Logos"),
        ),
        MultiFieldPanel(
            [
                FieldPanel("default_meta_image"),
                AIDescriptionFieldPanel("site_description"),
            ],
            heading=_("SEO defaults"),
        ),
    ]

    class Meta:
        verbose_name = _("Branding & SEO")


# "#rrggbb" is 7 characters; "#rgb" and a bare "rrggbb" are shorter.
HEX_COLOR_MAX_LENGTH = 7

# An editor's own name for a colour picker option, e.g. "Brand teal".
PICKER_LABEL_MAX_LENGTH = 40


def _hex_color_field(verbose_name, default, help_text):
    return models.CharField(
        max_length=HEX_COLOR_MAX_LENGTH,
        blank=True,
        validators=[validate_hex_color],
        verbose_name=verbose_name,
        help_text=format_lazy(help_text, default=default),
    )


def _hex_color_panel(field_name, default):
    return FieldPanel(field_name, widget=forms.TextInput(attrs={"placeholder": default}))


def _picker_label_field(default_label):
    return models.CharField(
        max_length=PICKER_LABEL_MAX_LENGTH,
        blank=True,
        verbose_name=_("label"),
        help_text=format_lazy(_("Leave blank to show the global default, \"{label}\"."), label=default_label),
    )


def _picker_hidden_field():
    return models.BooleanField(
        default=False,
        verbose_name=_("hide from editors"),
        help_text=_(
            "Removes it from the dropdown. Anything already using it keeps "
            "it and still renders."
        ),
    )


# The options each picker offers, in dropdown order: (option key, field name
# prefix, default label, the Colours field that fills it or None). Default
# labels are the choice lists' own, so the two can't drift apart.
_BACKGROUND_LABELS = dict(BACKGROUND_COLOR_CHOICES)
_BUTTON_LABELS = dict(BUTTON_STYLE_CHOICES)
BACKGROUND_PICKER_OPTIONS = [
    (key, prefix, _BACKGROUND_LABELS[key], color_field)
    for key, prefix, color_field in [
        ("white", "bg_white", None),
        ("light-grey", "bg_light_grey", "light_color"),
        ("alt-light", "bg_alt_light", "alt_light_color"),
        ("dark-grey", "bg_dark_grey", "dark_color"),
        ("navy", "bg_navy", "secondary_color"),
        ("red", "bg_red", "urgent_color"),
        ("blue-gradient", "bg_blue", "primary_color"),
    ]
]
BUTTON_PICKER_OPTIONS = [
    (key, prefix, _BUTTON_LABELS[key], color_field)
    for key, prefix, color_field in [
        ("primary", "button_primary", "primary_color"),
        ("secondary", "button_secondary", "secondary_color"),
        ("outline", "button_outline", "dark_color"),
        ("urgent", "button_urgent", "urgent_color"),
    ]
]
PICKER_OPTIONS = {"background": BACKGROUND_PICKER_OPTIONS, "button": BUTTON_PICKER_OPTIONS}


def _picker_panels(options, color_labels, *, name_by_color=False):
    # Background options are headed by the Colours field that fills them
    # ("Default dark background"), not their default label ("Dark grey"),
    # because that colour can be changed and the old name would mislead.
    # Button styles keep their style name, with the colour alongside.
    panels = []
    for _key, prefix, default_label, color_field in options:
        heading = default_label
        if color_field and name_by_color:
            heading = color_labels[color_field]
        elif color_field:
            heading = format_lazy("{label} ({color})", label=default_label, color=color_labels[color_field])
        panels.append(
            MultiFieldPanel(
                [
                    FieldRowPanel(
                        [
                            FieldPanel(
                                f"{prefix}_label",
                                widget=forms.TextInput(attrs={"placeholder": default_label}),
                            ),
                            FieldPanel(f"{prefix}_hidden"),
                        ]
                    )
                ],
                heading=heading,
            )
        )
    return panels


# The Brand colors field labels, also used to name each picker option's
# source colour on the other two tabs.
COLOR_FIELD_LABELS = {
    "primary_color": _("Primary CTA"),
    "secondary_color": _("Secondary CTA / Dark accent colour"),
    "urgent_color": _("Urgent CTA / Highlight accent colour"),
    "dark_color": _("Default dark background"),
    "light_color": _("Default light background"),
    "alt_light_color": _("Alternate light background"),
}


@register_setting(icon="sliders", order=15)
class ThemeSettings(BaseSiteSetting):
    """
    Settings > Brand colors — the site's core colours, and what editors see
    in the colour dropdowns, so a site can be re-coloured without a code
    change or deploy.

    Colours tab: six optional hex colours. Blank keeps the colour theme.css
    ships with, and with all of them blank the site renders exactly as it
    would without this model. ``css_overrides`` renders whatever is set as a
    ``:root`` rule in ``<head>`` (wtrx/base.html and the block-preview
    template), overriding the ``@theme`` tokens listed in wtrx/theme.py's
    docstring.

    Background options / Button styles tabs: a label and a "hide" checkbox
    for each option of the shared background palette
    (BACKGROUND_COLOR_CHOICES) and of the button styles
    (BUTTON_STYLE_CHOICES). ``PaletteSelect`` (wtrx/widgets.py) applies them
    when the dropdown renders; stored values and templates never see them.

    ``clean()`` rejects a colour that would break the light/dark text pairing
    the templates assume (see ``contrast_rules()``) — templates pick text
    colour from the fill's *key* (``LIGHT_BACKGROUND_COLORS``), never from its
    value, so a light "dark" colour would otherwise put white text on a light
    panel.
    """

    primary_color = _hex_color_field(
        COLOR_FIELD_LABELS["primary_color"],
        DEFAULT_PRIMARY,
        _(
            "Primary buttons, links on hover, the active nav underline and "
            "a background option. Lighter and darker shades (hover states, "
            "tints) are worked out from it. Leave blank for the default, "
            "{default}."
        ),
    )
    secondary_color = _hex_color_field(
        COLOR_FIELD_LABELS["secondary_color"],
        DEFAULT_NAVY,
        _(
            "Secondary buttons, nav hover and a background option. Leave "
            "blank for the default, {default}."
        ),
    )
    urgent_color = _hex_color_field(
        COLOR_FIELD_LABELS["urgent_color"],
        DEFAULT_RED,
        _(
            "The header's donate button, urgent buttons and a background "
            "option. Leave blank for the default, {default}."
        ),
    )
    dark_color = _hex_color_field(
        COLOR_FIELD_LABELS["dark_color"],
        DEFAULT_DARK,
        _(
            "A background option, the footer and other dark panels. This is "
            "also the site's dark text colour, so it must stay dark. Leave "
            "blank for the default, {default}."
        ),
    )
    light_color = _hex_color_field(
        COLOR_FIELD_LABELS["light_color"],
        DEFAULT_LIGHT_GREY,
        _(
            "A light background option, with dark text. Leave blank for the "
            "default, {default}."
        ),
    )
    alt_light_color = _hex_color_field(
        COLOR_FIELD_LABELS["alt_light_color"],
        DEFAULT_ALT_LIGHT,
        _(
            "A second light background option, with dark text, for when the "
            "default light background is changed but a grey is still wanted. "
            "Leave blank for the default, {default}."
        ),
    )

    bg_white_label = _picker_label_field(_BACKGROUND_LABELS["white"])
    bg_white_hidden = _picker_hidden_field()
    bg_light_grey_label = _picker_label_field(_BACKGROUND_LABELS["light-grey"])
    bg_light_grey_hidden = _picker_hidden_field()
    bg_alt_light_label = _picker_label_field(_BACKGROUND_LABELS["alt-light"])
    bg_alt_light_hidden = _picker_hidden_field()
    bg_dark_grey_label = _picker_label_field(_BACKGROUND_LABELS["dark-grey"])
    bg_dark_grey_hidden = _picker_hidden_field()
    bg_navy_label = _picker_label_field(_BACKGROUND_LABELS["navy"])
    bg_navy_hidden = _picker_hidden_field()
    bg_red_label = _picker_label_field(_BACKGROUND_LABELS["red"])
    bg_red_hidden = _picker_hidden_field()
    bg_blue_label = _picker_label_field(_BACKGROUND_LABELS["blue-gradient"])
    bg_blue_hidden = _picker_hidden_field()

    button_primary_label = _picker_label_field(_BUTTON_LABELS["primary"])
    button_primary_hidden = _picker_hidden_field()
    button_secondary_label = _picker_label_field(_BUTTON_LABELS["secondary"])
    button_secondary_hidden = _picker_hidden_field()
    button_outline_label = _picker_label_field(_BUTTON_LABELS["outline"])
    button_outline_hidden = _picker_hidden_field()
    button_urgent_label = _picker_label_field(_BUTTON_LABELS["urgent"])
    button_urgent_hidden = _picker_hidden_field()

    edit_handler = TabbedInterface(
        [
            ObjectList(
                [
                    MultiFieldPanel(
                        [
                            _hex_color_panel("primary_color", DEFAULT_PRIMARY),
                            _hex_color_panel("secondary_color", DEFAULT_NAVY),
                            _hex_color_panel("urgent_color", DEFAULT_RED),
                        ],
                        heading=_("Buttons and accents"),
                    ),
                    MultiFieldPanel(
                        [
                            _hex_color_panel("dark_color", DEFAULT_DARK),
                            _hex_color_panel("light_color", DEFAULT_LIGHT_GREY),
                            _hex_color_panel("alt_light_color", DEFAULT_ALT_LIGHT),
                        ],
                        heading=_("Backgrounds"),
                    ),
                ],
                heading=_("Colours"),
            ),
            ObjectList(
                _picker_panels(BACKGROUND_PICKER_OPTIONS, COLOR_FIELD_LABELS, name_by_color=True),
                heading=_("Background options"),
            ),
            ObjectList(
                _picker_panels(BUTTON_PICKER_OPTIONS, COLOR_FIELD_LABELS),
                heading=_("Button styles"),
            ),
        ]
    )

    COLOR_FIELDS = tuple(COLOR_FIELD_LABELS)

    class Meta:
        verbose_name = _("Brand colors")

    def effective(self, field_name, default):
        """The colour this field will render as: its own value, or ``default``."""
        return getattr(self, field_name) or default

    def contrast_rules(self):
        """
        ``(field, text colour it carries, minimum ratio)`` per field.

        White is the text on every fill except the light ones
        (``LIGHT_BACKGROUND_COLORS``), which carry the dark colour.
        """
        dark = self.effective("dark_color", DEFAULT_DARK)
        return [
            ("primary_color", WHITE, MIN_CONTRAST_UI),
            ("secondary_color", WHITE, MIN_CONTRAST_UI),
            ("urgent_color", WHITE, MIN_CONTRAST_UI),
            ("dark_color", WHITE, MIN_CONTRAST_TEXT),
            ("light_color", dark, MIN_CONTRAST_TEXT),
            ("alt_light_color", dark, MIN_CONTRAST_TEXT),
        ]

    def picker_overrides(self, palette):
        """``{option key: (label or "", hidden)}`` for one picker's options."""
        return {
            key: (getattr(self, f"{prefix}_label"), getattr(self, f"{prefix}_hidden"))
            for key, prefix, _label, _color in PICKER_OPTIONS[palette]
        }

    def clean(self):
        super().clean()
        # Field validators have already run, so anything left is valid hex
        # in some spelling; store it one way.
        for name in self.COLOR_FIELDS:
            value = getattr(self, name)
            if value:
                try:
                    setattr(self, name, normalize_hex(value))
                except ValueError:
                    pass  # already reported by validate_hex_color

        errors = {}
        for name, text_color, minimum in self.contrast_rules():
            value = getattr(self, name)
            if not value or not value.startswith("#") or len(value) != 7:
                continue
            ratio = contrast_ratio(value, text_color)
            if ratio < minimum:
                errors[name] = ValidationError(
                    _(
                        "%(color)s is too close to the %(text)s text that sits on it "
                        "(contrast %(ratio)s:1, needs at least %(minimum)s:1)."
                    ),
                    code="low_contrast",
                    params={
                        "color": value,
                        "text": _("white") if text_color == WHITE else _("dark"),
                        "ratio": f"{ratio:.1f}",
                        "minimum": f"{minimum:g}",
                    },
                )

        # A dropdown with every option hidden would still have to show one,
        # so at least one has to stay.
        for options in PICKER_OPTIONS.values():
            hidden_fields = [f"{prefix}_hidden" for _key, prefix, _label, _color in options]
            if all(getattr(self, field) for field in hidden_fields):
                errors[hidden_fields[0]] = ValidationError(
                    _("Leave at least one option in this dropdown."), code="all_hidden"
                )
        if errors:
            raise ValidationError(errors)

    @property
    def css_overrides(self):
        """
        A ``:root{...}`` rule for the colours that are set, or ``""``.

        Safe to render unescaped: property names are fixed, and
        ``theme_declarations()`` drops any value that isn't exactly
        ``#rrggbb``.
        """
        return mark_safe(root_css(theme_declarations(
            primary=self.primary_color,
            navy=self.secondary_color,
            red=self.urgent_color,
            dark=self.dark_color,
            light_grey=self.light_color,
            alt_light=self.alt_light_color,
        )))


@register_setting(icon="list-ul", order=20)
class NavigationSettings(BaseSiteSetting):
    """Settings > Navigation — primary nav links, CTA button, layout options."""

    primary_navigation = StreamField(
        _primary_navigation_blocks(),
        blank=True,
        verbose_name=_("Primary navigation"),
        help_text=_("Links shown in the main navigation bar."),
        use_json_field=True,
    )
    regional_label = models.CharField(
        max_length=50,
        blank=True,
        verbose_name=_("regional label"),
        help_text=_(
            "Region name shown as a badge beside the logo across the whole "
            "site, e.g. \"Canada\". Leave blank for no badge. Sections with "
            "their own navigation override set this on the override instead."
        ),
    )
    cta_text = models.CharField(
        max_length=100,
        blank=True,
        verbose_name=_("CTA button text"),
        help_text=_("Text for the header call-to-action button."),
    )
    cta_page = models.ForeignKey(
        "wagtailcore.Page",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name=_("CTA page"),
        help_text=_(
            "Internal link for the CTA button. Set either this or CTA URL, not both."
        ),
    )
    cta_url = models.CharField(
        max_length=CTA_URL_MAX_LENGTH,
        blank=True,
        validators=[validate_url_or_query_string],
        verbose_name=_("CTA URL"),
        help_text=CTA_URL_HELP_TEXT,
    )
    cta_anchor = models.CharField(
        max_length=255,
        blank=True,
        verbose_name=_("CTA anchor"),
        help_text=_(
            "Anchor link for the CTA button (without the # symbol, e.g. 'donate'). "
            "Set this instead of CTA page or CTA URL to link to an anchor on the current page."
        ),
    )
    cta_country_links = StreamField(
        _cta_country_links_block(),
        blank=True,
        verbose_name=_("CTA country links"),
        help_text=CTA_COUNTRY_LINKS_HELP_TEXT,
        use_json_field=True,
    )
    collapse_desktop_menu = models.BooleanField(
        default=False,
        verbose_name=_("Collapse desktop menu"),
        help_text=_(
            "Always show the hamburger menu icon, even on desktop. "
            "Navigation links are hidden behind the menu toggle at all screen sizes."
        ),
    )
    navigation_overrides = StreamField(
        [("override", NavigationOverrideBlock())],
        blank=True,
        verbose_name=_("navigation overrides"),
        help_text=_(
            "Alternate navigations for specific sections of the site. Each "
            "override applies to a chosen root page and every page beneath "
            "it; pages outside any override use the default navigation "
            "above."
        ),
        use_json_field=True,
    )

    main_panels = [
        FieldPanel("primary_navigation"),
        FieldPanel("regional_label"),
        MultiFieldPanel(
            [
                AIFieldPanel("cta_text"),
                FieldPanel("cta_page"),
                FieldPanel("cta_url"),
                FieldPanel("cta_anchor"),
                FieldPanel("cta_country_links"),
            ],
            heading=_("CTA button"),
        ),
        MultiFieldPanel(
            [FieldPanel("collapse_desktop_menu")],
            heading=_("Layout"),
        ),
    ]
    advanced_panels = [
        FieldPanel("navigation_overrides"),
    ]
    # Wagtail's settings edit view checks for an `edit_handler` attribute
    # before falling back to auto-building one from `panels` (see
    # wagtail.contrib.settings.views.get_setting_edit_handler) — same
    # TabbedInterface([ObjectList(...), ...]) pattern every page model in
    # wtrx/models.py already uses for its own edit_handler. `panels` is
    # kept as the flat main_panels + advanced_panels list too, matching
    # every other settings model in this file, even though edit_handler is
    # what actually renders the form now.
    panels = main_panels + advanced_panels
    edit_handler = TabbedInterface(
        [
            ObjectList(main_panels, heading=_("Main")),
            ObjectList(advanced_panels, heading=_("Overrides")),
        ]
    )

    def clean(self):
        errors = {}
        if (
            self.cta_text
            and not self.cta_page
            and not self.cta_url
            and not self.cta_anchor
        ):
            msg = _(
                "Set either a CTA page, CTA URL, or CTA anchor when CTA button text is provided."
            )
            errors["cta_page"] = msg
            errors["cta_url"] = msg
            errors["cta_anchor"] = msg
        cta_targets_set = sum(
            [
                bool(self.cta_page),
                bool(self.cta_url),
                bool(self.cta_anchor),
            ]
        )
        if cta_targets_set > 1:
            msg = _("Set only one of CTA page, CTA URL, or CTA anchor — not multiple.")
            errors["cta_url"] = msg
            errors["cta_anchor"] = msg
        if cta_targets_set > 0 and not self.cta_text:
            errors["cta_text"] = _(
                "CTA button text is required when a CTA page, URL, or anchor is set."
            )
        if self.cta_country_links and not self.cta_text:
            errors["cta_country_links"] = CTA_COUNTRY_LINKS_NEED_CTA_MESSAGE
        if errors:
            raise ValidationError(errors)

    @property
    def root_page(self):
        """
        Always ``None`` for the site default. Present so templates can read
        ``nav.root_page`` off whatever ``resolved_for_page()`` handed them —
        a NavigationOverrideBlock StructValue has a real root page, the site
        default has none (its logo lockup links to ``/``).
        """
        return None

    def resolved_for_page(self, page):
        """
        Return the navigation to render for ``page``: either this settings
        instance itself (the site default) or the value of the most specific
        matching entry in ``navigation_overrides`` — whichever's ``root_page``
        is an ancestor of (or is) ``page``, breaking ties by depth so a more
        specific/nested override wins over a broader one.

        The returned object exposes the same attribute names either way
        (``primary_navigation``, ``regional_label``, ``root_page``,
        ``cta_text``, ``cta_page``, ``cta_url``, ``cta_anchor``,
        ``cta_country_links``, ``collapse_desktop_menu``), so templates don't need to care which one
        they got. ``root_page`` only exists on an override — the ``root_page``
        property below supplies the ``None`` the site default would otherwise
        be missing.
        """
        if page is None:
            return self
        best_override = None
        best_depth = -1
        for stream_child in self.navigation_overrides:
            override = stream_child.value
            root_page = override.get("root_page")
            if root_page is None:
                continue
            if page.path.startswith(root_page.path) and root_page.depth > best_depth:
                best_override = override
                best_depth = root_page.depth
        return best_override if best_override is not None else self

    class Meta:
        verbose_name = _("Navigation")


@register_setting(icon="bars", order=30)
class FooterSettings(BaseSiteSetting):
    """Settings > Footer — layout mode, footer nav columns, minimal links, copyright text, social links."""

    layout = models.CharField(
        max_length=20,
        choices=FOOTER_LAYOUT_CHOICES,
        default="columns",
        verbose_name=_("footer layout"),
        help_text=_(
            "Columns: multi-column navigation grid. "
            "Minimal: single-row bar with logo, copyright, social icons, and inline links."
        ),
    )
    footer_navigation = StreamField(
        [("column", FooterColumnBlock())],
        blank=True,
        verbose_name=_("footer navigation"),
        help_text=_(
            "Footer link columns. Each column has a heading and a list of links."
        ),
        use_json_field=True,
    )
    minimal_links = StreamField(
        [
            ("internal", InternalLinkBlock()),
            ("external", ExternalLinkBlock()),
            ("anchor", AnchorLinkBlock()),
            ("cookie_settings", CookieSettingsLinkBlock()),
        ],
        blank=True,
        verbose_name=_("minimal footer links"),
        help_text=_(
            "Flat list of links displayed inline in the minimal footer layout."
        ),
        use_json_field=True,
    )
    copyright_text = models.CharField(
        max_length=255,
        blank=True,
        verbose_name=_("copyright text"),
        help_text=_(
            'Optional. Overrides the default "© {year} {site name}" copyright line.'
        ),
    )
    regional_label = models.CharField(
        max_length=50,
        blank=True,
        verbose_name=_("regional label"),
        help_text=_(
            "Region name shown as a badge beside the logo across the whole "
            "site, e.g. \"Canada\". Leave blank for no badge. Sections with "
            "their own footer override set this on the override instead."
        ),
    )
    social_links = StreamField(
        [("link", SocialLinkBlock())],
        blank=True,
        verbose_name=_("social links"),
        help_text=_(
            "Sections with their own footer override can set their own "
            "social links on the override; an override with none uses "
            "these."
        ),
        use_json_field=True,
    )
    show_social_in_header = models.BooleanField(
        default=False,
        verbose_name=_("show in header"),
        help_text=_("Display social media icons in the site header."),
    )
    show_social_in_footer = models.BooleanField(
        default=True,
        verbose_name=_("show in footer"),
        help_text=_("Display social media icons in the site footer."),
    )
    footer_overrides = StreamField(
        [("override", FooterOverrideBlock())],
        blank=True,
        verbose_name=_("footer overrides"),
        help_text=_(
            "Alternate footers for specific sections of the site. Each "
            "override applies to a chosen root page and every page beneath "
            "it; pages outside any override use the default footer above."
        ),
        use_json_field=True,
    )
    regional_sites = StreamField(
        [("site", RegionalSiteLinkBlock())],
        blank=True,
        verbose_name=_("regional sites"),
        help_text=_(
            'Links to other regional 350.org sites, shown in an "Around the '
            "World\" dropdown beside the footer logo on every page — the "
            "same list regardless of any footer override, since it isn't "
            "region-specific content itself."
        ),
        use_json_field=True,
    )
    newsletter_actionkit_shortname = models.CharField(
        max_length=255,
        blank=True,
        verbose_name=_("newsletter signup — ActionKit page shortname"),
        help_text=_(
            "The ActionKit page's short name (e.g. 'newsletter') powering "
            "the site-wide footer signup box. Its form is fetched from "
            "ActionKit and rendered automatically, the same as the "
            "Sign Up (ActionKit) block. Leave blank to show no signup box. "
            "Sections with their own footer override set this on the "
            "override instead."
        ),
    )
    newsletter_success_message = models.CharField(
        max_length=255,
        blank=True,
        default=_("Thanks for signing up!"),
        verbose_name=_("newsletter signup — success message"),
        help_text=_(
            "Shown in place of the form after a successful newsletter "
            "signup. Sections with their own footer override set this on "
            "the override instead."
        ),
    )

    main_panels = [
        FieldPanel("layout"),
        MultiFieldPanel(
            [FieldPanel("footer_navigation")],
            heading=_("Columns layout"),
        ),
        MultiFieldPanel(
            [FieldPanel("minimal_links")],
            heading=_("Minimal layout"),
        ),
        AIFieldPanel("copyright_text"),
        FieldPanel("regional_label"),
        FieldPanel("newsletter_actionkit_shortname"),
        FieldPanel("newsletter_success_message"),
        MultiFieldPanel(
            [
                FieldPanel("social_links"),
                FieldPanel("show_social_in_header"),
                FieldPanel("show_social_in_footer"),
            ],
            heading=_("Social"),
        ),
    ]
    advanced_panels = [
        FieldPanel("footer_overrides"),
        FieldPanel("regional_sites"),
    ]
    # See NavigationSettings for why both a flat `panels` and a
    # TabbedInterface `edit_handler` are defined here.
    panels = main_panels + advanced_panels
    edit_handler = TabbedInterface(
        [
            ObjectList(main_panels, heading=_("Main")),
            ObjectList(advanced_panels, heading=_("Overrides")),
        ]
    )

    @property
    def root_page(self):
        """
        Always ``None`` for the site default. Present so templates can read
        ``footer.root_page`` off whatever ``resolved_for_page()`` handed
        them — see NavigationSettings.root_page, same trick.
        """
        return None

    def resolved_for_page(self, page):
        """
        Return the footer to render for ``page``: either this settings
        instance itself (the site default) or the value of the most
        specific matching entry in ``footer_overrides`` — whichever's
        ``root_page`` is an ancestor of (or is) ``page``, breaking ties by
        depth so a more specific/nested override wins over a broader one.

        See NavigationSettings.resolved_for_page() — identical algorithm.
        The returned object exposes the same attribute names either way
        (``layout``, ``footer_navigation``, ``minimal_links``,
        ``copyright_text``, ``regional_label``, ``root_page``).
        """
        if page is None:
            return self
        best_override = None
        best_depth = -1
        for stream_child in self.footer_overrides:
            override = stream_child.value
            root_page = override.get("root_page")
            if root_page is None:
                continue
            if page.path.startswith(root_page.path) and root_page.depth > best_depth:
                best_override = override
                best_depth = root_page.depth
        return best_override if best_override is not None else self

    @property
    def twitter_handle(self):
        """The site default's "@handle" — see twitter_handle_from_links()."""
        return twitter_handle_from_links(self.social_links)

    def social_for_page(self, page):
        """
        Return the social links to render for ``page``, as a dict with
        ``social_links``, ``show_in_header``, ``show_in_footer`` and
        ``twitter_handle``.

        The links come from the footer override covering ``page`` when it
        has any, and from the site default otherwise — an override with no
        links falls back rather than showing nothing, so a section only
        has to fill them in when its accounts differ. The two display
        toggles are site-wide and never overridden. The header reads this
        too, so a section's header icons match its footer's.
        """
        social_links = self.social_links
        footer = self.resolved_for_page(page)
        if footer is not self:
            social_links = footer.get("social_links") or social_links
        return {
            "social_links": social_links,
            "show_in_header": self.show_social_in_header,
            "show_in_footer": self.show_social_in_footer,
            "twitter_handle": twitter_handle_from_links(social_links),
        }

    class Meta:
        verbose_name = _("Footer")


class IntegrationsStreamBlock(StreamBlock):
    """
    The "Add new integration" list on Settings > Integrations.

    Named declarative StreamBlock subclass (rather than an inline tuple list)
    so fork sites can override individual integration config blocks the same
    way SectionContentBlock/BodyStreamBlock allow overriding individual
    content blocks (see AGENTS.md architecture rule #9). Each attribute name
    here must match the corresponding IntegrationType.slug registered in
    wtrx/integrations/registry.py.
    """

    actionkit = ActionKitConfigBlock()
    fundraiseup = FundraiseUpConfigBlock()
    actblue = ActBlueConfigBlock()
    action_network = ActionNetworkConfigBlock()
    wagtail_forms = WagtailFormsConfigBlock()
    google_tag_manager = GoogleTagManagerConfigBlock()
    usercentrics = UsercentricsConfigBlock()

    class Meta:
        label = _("Integrations")


@register_setting(icon="cogs", order=50)
class IntegrationSettings(BaseSiteSetting):
    """
    Settings > Integrations — add and configure any number of pre-set integrations.

    Each entry in `integrations` is one enabled-or-disabled instance of a
    pre-set integration type (ActionKit, Fundraise Up, ActBlue, Action
    Network, ...). Multiple integrations — even multiple in the same
    category — can be enabled simultaneously; there is no single "active
    platform" choice. Block visibility in the page editor is driven by which
    integrations are enabled here (see wagtail_hooks.py).
    """

    integrations = StreamField(
        IntegrationsStreamBlock,
        blank=True,
        verbose_name=_("integrations"),
        help_text=_("Add and configure the platforms this site integrates with."),
        use_json_field=True,
    )
    custom_head_html = models.TextField(
        blank=True,
        validators=[validate_balanced_html],
        verbose_name=_("custom head code"),
        help_text=_(
            "Optional. Raw HTML/script markup inserted verbatim near the top "
            "of every page's <head> — for one-off scripts that don't warrant "
            "their own integration above. Rendered exactly as given, after "
            "every enabled integration's own head markup; only use this for "
            "code you trust."
        ),
    )
    custom_body_html = models.TextField(
        blank=True,
        validators=[validate_balanced_html],
        verbose_name=_("custom body code"),
        help_text=_(
            "Optional. Raw HTML/script markup inserted verbatim on every "
            "page, right before </body> closes — for a one-off script that "
            "doesn't need to run early in the page (if it does, e.g. a "
            "<noscript> fallback, it needs its own integration module using "
            "body_html_field instead). Rendered exactly as given; only use "
            "this for code you trust."
        ),
    )

    panels = [
        FieldPanel("integrations"),
        MultiFieldPanel(
            [
                FieldPanel("custom_head_html"),
                FieldPanel("custom_body_html"),
            ],
            heading=_("Custom code"),
        ),
    ]

    def get_integration_config(self, slug):
        """
        Return the StructValue of the first *enabled* entry of this integration
        type, or None if it isn't configured or is disabled.
        """
        for block in self.integrations:
            if block.block_type == slug and block.value.get("enabled", True):
                return block.value
        return None

    def _explicit_entry_enabled(self, slug):
        """
        Return the `enabled` value of this slug's own entry in
        `integrations`, or None if no entry exists at all.

        Split out of is_integration_enabled() so the category-yielding check
        below can ask "did an editor explicitly turn this sibling on"
        without going through that sibling's own default_enabled fallback —
        calling is_integration_enabled() recursively there would be fine
        today (only one slug has default_enabled=True) but would risk
        infinite recursion the day a second one does, since each would ask
        the other to resolve its own default first.
        """
        for block in self.integrations:
            if block.block_type == slug:
                return bool(block.value.get("enabled", True))
        return None

    def is_integration_enabled(self, slug):
        """
        Return whether this integration/feature should be treated as active.

        An explicit entry in `integrations` always wins, in either direction:
        if one exists for this slug, its own `enabled` value is the answer,
        regardless of the registry default or the category-yielding rule
        below. Only when there's no entry at all do we fall back to
        IntegrationType.default_enabled — True for a built-in,
        zero-configuration feature like Wagtail Forms (which should read as
        "on" until a site explicitly disables it), False for every genuine
        third-party integration (which should stay hidden until a site
        explicitly configures and enables it). See
        IntegrationType.default_enabled for the full rationale.

        A default_enabled=True slug (a built-in, zero-configuration option
        like Wagtail Forms) with no entry of its own additionally yields to
        any *genuine third-party* integration in the same category that has
        been explicitly enabled: turning on ActionKit or Action Network
        (both category="signup") hides Wagtail Forms by default, on the
        assumption a site that has wired up a real signup integration
        doesn't also want the built-in option cluttering the "Add block"
        picker. Add an explicit entry for the built-in block itself
        (enabled or not) to override this either way.

        Only a sibling with its own default_enabled=False can trigger this
        — two built-in, default_enabled=True options in the same category
        would never yield to each other, even given a redundant explicit
        "enabled=True" entry on one of them (there's only one such slug
        today, Wagtail Forms, but this guards against the surprising
        side effect a second one would otherwise create: an editor
        re-confirming one built-in as enabled — which changes nothing under
        its own default — silently hiding the other).
        """
        explicit = self._explicit_entry_enabled(slug)
        if explicit is not None:
            return explicit

        integration_type = get_integration(slug)
        if not integration_type or not integration_type.default_enabled:
            return False

        for other in all_integrations():
            if other.slug == slug or other.category != integration_type.category:
                continue
            if other.default_enabled:
                continue
            if self._explicit_entry_enabled(other.slug):
                return False

        return True

    def enabled_slugs_by_category(self, category):
        """Return the slugs of all enabled integrations in the given category."""
        return [
            integration_type.slug
            for integration_type in all_integrations()
            if integration_type.category == category
            and self.is_integration_enabled(integration_type.slug)
        ]

    def get_action_network_api_key(self):
        """
        Return the effective Action Network API key.

        The env/Django setting wins over the DB value because API keys should
        not be stored in the database in production. Set
        WTRX_ACTION_NETWORK_API_KEY as an environment variable to override the
        DB-stored value.
        """
        env_key = getattr(settings, "WTRX_ACTION_NETWORK_API_KEY", "")
        if env_key:
            return env_key
        config = self.get_integration_config("action_network")
        return config.get("api_key", "") if config else ""

    def get_actionkit_api_password(self):
        """
        Return the effective ActionKit API password.

        Like get_action_network_api_key, the env/Django setting wins over the
        DB value because API secrets should not live in the database in
        production. Set WTRX_ACTIONKIT_API_PASSWORD as an environment variable
        to override.
        """
        env_password = getattr(settings, "WTRX_ACTIONKIT_API_PASSWORD", "")
        if env_password:
            return env_password
        config = self.get_integration_config("actionkit")
        return config.get("api_password", "") if config else ""

    def head_html(self):
        """
        Concatenate the head-injection markup for every enabled integration
        that declares a `head_html_field` (e.g. Fundraise Up's installation
        script, Google Tag Manager's own head snippet), followed by
        `custom_head_html` — the site-wide fallback for a one-off script
        that doesn't warrant its own integration module. Rendered as-is in
        base.html's <head> — same trust level as editor-pasted vendor
        scripts elsewhere in this settings model.
        """
        fragments = []
        for integration_type in all_integrations():
            if not integration_type.head_html_field:
                continue
            config = self.get_integration_config(integration_type.slug)
            if config:
                fragments.append(config.get(integration_type.head_html_field, ""))
        if self.custom_head_html:
            fragments.append(self.custom_head_html)
        return mark_safe("".join(fragments))

    def body_html(self):
        """
        Same as head_html() but for `body_html_field` — markup rendered
        verbatim immediately after <body> opens (base.html) instead of in
        <head>. Google Tag Manager's <noscript> fallback iframe
        (wtrx/integrations/gtm.py) is the integration this exists for —
        Google's own docs require it as early in <body> as possible.

        Deliberately does NOT include custom_body_html: that field is
        free-form editor-pasted markup with no such early-body requirement,
        so base.html renders it separately, right before </body>, instead
        of concatenating it in here.
        """
        fragments = []
        for integration_type in all_integrations():
            if not integration_type.body_html_field:
                continue
            config = self.get_integration_config(integration_type.slug)
            if config:
                fragments.append(config.get(integration_type.body_html_field, ""))
        return mark_safe("".join(fragments))

    def get_usercentrics_config(self):
        """
        Return the enabled Usercentrics integration's StructValue, or None.

        Usercentrics gets its own accessor rather than going through
        head_html() above: its Consent Mode v2 defaults must be the very
        first scripts in <head>, while head_html() concatenates fragments at
        the END of <head> (correct for a vendor script like Fundraise Up's,
        wrong here). See wtrx/templates/wtrx/includes/usercentrics_head.html.
        """
        return self.get_integration_config("usercentrics")

    class Meta:
        verbose_name = _("Integrations")


class AdminSidebarShortcutBlock(StructBlock):
    """
    A single shortcut link in the Wagtail admin sidebar, opening the given
    page's page-explorer view. Generalizes what used to be two hardcoded
    fields (blog_index_page, press_releases_index_page) on AdminMenuSettings,
    each with its own hand-written MenuItem subclass and hook in
    wagtail_hooks.py — see add_admin_menu_shortcuts() there, which now
    builds one MenuItem per entry in this list instead.
    """

    label = CharBlock(
        required=False,
        label=_("Label"),
        help_text=_("Shown in the sidebar. Leave blank to use the page's own title."),
    )
    page = PageChooserBlock(
        label=_("Page"),
        help_text=_(
            "The shortcut opens this page's listing in the page explorer. "
            "Hidden automatically if the page is unpublished."
        ),
    )
    icon = CharBlock(
        required=False,
        max_length=50,
        label=_("Icon"),
        help_text=_(
            "Optional. A Wagtail admin icon name, e.g. 'doc-empty' or "
            "'clipboard-list' — see Wagtail's icon reference "
            "(https://docs.wagtail.org/en/stable/advanced_topics/icons.html). "
            "Leave blank for a generic document icon."
        ),
    )

    class Meta:
        icon = "link"
        label = _("Sidebar shortcut")


@register_setting(icon="link", order=60)
class AdminMenuSettings(BaseSiteSetting):
    """Settings > Admin menu — configures shortcut links in the Wagtail admin sidebar."""

    sidebar_shortcuts = StreamField(
        [("shortcut", AdminSidebarShortcutBlock())],
        blank=True,
        verbose_name=_("sidebar shortcuts"),
        help_text=_(
            "Shortcut links shown in the Wagtail admin sidebar, each opening "
            "a chosen page's listing in the page explorer — e.g. quick "
            "access to your blog or press releases index. Add as many as "
            "you like."
        ),
        use_json_field=True,
    )

    panels = [
        FieldPanel("sidebar_shortcuts"),
    ]

    class Meta:
        verbose_name = _("Admin menu")


@register_setting(icon="warning", order=70)
class NotFoundPageSettings(BaseSiteSetting):
    """
    Settings > 404 page — hero photo and quick-link buttons for the "page
    not found" page. Reuses InternalLinkBlock/ExternalLinkBlock (the same
    link choices NavigationSettings/FooterSettings already use) rather than
    a bespoke block, so editors get the familiar "internal page or external
    URL" choice and this list can hold as many or as few links as a fork
    wants (e.g. About/Blog/Press Releases/Take Action/Contact) instead of a
    fixed set of named fields.
    """

    hero_image = models.ForeignKey(
        CustomImage,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name=_("hero image"),
        help_text=_(
            "Photo shown beside the headline on the 404 page. Leave blank "
            "for a plain color panel with no image."
        ),
    )
    quick_links = StreamField(
        [
            ("internal", InternalLinkBlock()),
            ("external", ExternalLinkBlock()),
        ],
        blank=True,
        verbose_name=_("quick links"),
        help_text=_(
            "Buttons shown on the 404 page below the search box, e.g. "
            "links to your About, Blog, Press Releases, Take Action and "
            "Contact pages. Leave empty to hide this row entirely."
        ),
        use_json_field=True,
    )

    panels = [
        FieldPanel("hero_image"),
        FieldPanel("quick_links"),
    ]

    class Meta:
        verbose_name = _("404 page")
