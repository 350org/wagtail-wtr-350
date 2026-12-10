"""
Shared constants for the wtrx app.

These are importable from any app without pulling in the full blocks module,
which avoids circular import issues and keeps the dependency graph clean.
"""

from django.utils.translation import gettext_lazy as _

# ---------------------------------------------------------------------------
# Field length constants
# ---------------------------------------------------------------------------

CHARFIELD_MAX_LENGTH = 255

# ---------------------------------------------------------------------------
# Rich text feature sets
#
# RICHTEXT_FEATURES_FULL:   headings, inline formatting, links, lists, blockquote.
#                           Used for body-level rich text (TextBlock, QuoteBlock, etc.).
#
# RICHTEXT_FEATURES_INLINE: bold, italic, link only.
#                           Used for short rich text (descriptions, intro fields).
#
# RICHTEXT_FEATURES_HERO:   inline formatting + lists (no headings, no blockquote).
#                           Used for HeroMixin.hero_copy and LeadTextBlock, where
#                           lists are useful but headings would conflict with the
#                           surrounding heading.
#
# RICHTEXT_FEATURES_HEADING_H2: inline formatting + h2 only. Used by blocks whose
#                           separate heading + text fields were condensed into one
#                           richtext field — the editor types the heading as an H2
#                           at the top (ImageTextBlock, FeaturePanelBlock,
#                           CardCarouselBlock).
#
# RICHTEXT_FEATURES_HEADINGS_H2_H3: the same, plus h3 and list support (ol/ul) —
#                           for a block that also had a separate subheading field
#                           (CalloutBlock), whose paragraph content can also need
#                           a bulleted/numbered list. Also used by DonateBlock and
#                           DonateFundraiseUpBlock, which only ever had a single
#                           heading field but gained the h3 option so editors can
#                           add an optional subheading too — the list support that
#                           comes along with it is a reasonable extra (e.g. "your
#                           gift helps: X, Y, Z"), not unwanted scope creep.
#
# "ai" is included in all of these: it's a Draftail toolbar control (wagtail-ai)
# that doesn't add any markup/content-state of its own, so it's safe to offer
# everywhere rich text is edited. wagtail-ai only adds it to fields whose
# `features` list is explicit — like all of these — if it's listed here.
# ---------------------------------------------------------------------------

RICHTEXT_FEATURES_FULL = [
    "h2",
    "h3",
    "h4",
    "bold",
    "italic",
    "link",
    "ol",
    "ul",
    "blockquote",
    "ai",
]

RICHTEXT_FEATURES_INLINE = ["bold", "italic", "link", "ai"]

# RICHTEXT_FEATURES_HEADLINE: nothing but line breaks (Enter/Shift+Enter). For the
# hero headline, which always renders inside one <h1> -- see headline_html().
RICHTEXT_FEATURES_HEADLINE = []

RICHTEXT_FEATURES_HERO = ["bold", "italic", "link", "ol", "ul", "ai"]

RICHTEXT_FEATURES_HEADING_H2 = ["h2", "bold", "italic", "link", "ai"]

RICHTEXT_FEATURES_HEADINGS_H2_H3 = ["h2", "h3", "bold", "italic", "link", "ol", "ul", "ai"]

# RICHTEXT_FEATURES_HEADING_H3: inline formatting + h3 only. For a card-shaped
# block whose heading rendered as an H3, not an H2 (CardBlock,
# ImageCardListItemBlock).
RICHTEXT_FEATURES_HEADING_H3 = ["h3", "bold", "italic", "link", "ai"]


# Colour pickers. Defined here rather than in wtrx/blocks/__init__.py (which
# re-exports both, and documents the palette) so that Settings > Brand colors
# in site_settings.py can name their options: blocks/__init__.py imports
# site_settings.py, so the reverse import would be circular. Option labels
# can be renamed per site there; these are the defaults.
BACKGROUND_COLOR_CHOICES = [
    ("white", _("White")),
    ("light-grey", _("Light grey")),
    ("alt-light", _("Alternate light")),
    ("dark-grey", _("Dark grey")),
    ("navy", _("Navy")),
    ("red", _("Red")),
    ("blue-gradient", _("350 Blue")),
]

BUTTON_STYLE_CHOICES = [
    ("primary", _("Primary")),
    ("secondary", _("Secondary")),
    ("outline", _("Outline")),
    ("urgent", _("Urgent")),
]
