"""
Admin form widgets.
"""

from django.forms import Media, Select
from django.utils.functional import cached_property

from wagtail.admin.rich_text import DraftailRichTextArea
from wagtail.admin.staticfiles import versioned_static


class HeadlineRichTextArea(DraftailRichTextArea):
    """
    Draftail for the hero headline, whose feature list is empty (no "ai").

    Every Wagtail webpack entry has its own runtime, so each one that loads
    React overwrites `window.React` with its own copy, and wagtail-ai's
    draftail.js reads that global once, when it loads. On a form whose
    first Draftail has no "ai" feature, Django's media merge put
    telepath/blocks.js between Wagtail's draftail.js and wagtail-ai's, so
    wagtail-ai grabbed blocks.js's React and every AI-enabled editor in the
    body crashed with React error #321. Listing wagtail-ai's script here
    keeps it directly after draftail.js. Loading it registers the plugin
    only; the toolbar button still appears only on fields with "ai".
    """

    @cached_property
    def media(self):
        return super().media + Media(js=[versioned_static("wagtail_ai/draftail.js")])


class PaletteSelect(Select):
    """
    A colour picker dropdown whose labels and visibility come from Settings >
    Brand colors (``ThemeSettings.picker_overrides()``), read when the select
    is rendered rather than when the block is defined.

    ``palette`` names the option set: ``"background"`` (the shared
    BACKGROUND_COLOR_CHOICES palette) or ``"button"`` (BUTTON_STYLE_CHOICES).

    A hidden option is left in the list with the ``hidden`` attribute rather
    than removed. The block editor builds one copy of this select per block
    type and then sets each block's value on it, so an option missing from
    the list would turn an existing block's colour into the first option
    without anyone choosing it. A hidden option can still be the selected
    value: an existing block keeps it, and it stays a valid choice on save.
    The editor just can't pick it again.

    Pass it as ``ChoiceBlock(widget=...)``: Wagtail leaves ``widget`` out of
    a block's migration state, so this changes no migration.
    """

    def __init__(self, palette, attrs=None, choices=()):
        super().__init__(attrs, choices)
        self.palette = palette

    def optgroups(self, name, value, attrs=None):
        groups = super().optgroups(name, value, attrs)
        overrides = _current_picker_overrides(self.palette)
        if not overrides:
            return groups
        for _group_name, options, _index in groups:
            for option in options:
                label, hidden = overrides.get(str(option["value"]), ("", False))
                if label:
                    option["label"] = label
                if hidden and not option["selected"]:
                    option["attrs"]["hidden"] = True
        return groups


def _current_picker_overrides(palette: str) -> dict[str, tuple[str, bool]]:
    """The current site's label/hidden overrides, or ``{}`` outside a request."""
    from wtrx.request_context import get_current_request
    from wtrx.site_settings import ThemeSettings

    request = get_current_request()
    if request is None:
        return {}
    return ThemeSettings.for_request(request).picker_overrides(palette)
