"""
Brand colours an editor can set per site (Settings > Brand colours).

``ThemeSettings`` (site_settings.py) stores up to five hex colours. This module
turns them into the CSS custom properties that override theme.css's ``@theme``
defaults, and holds the contrast rules that keep a picked colour from breaking
the light/dark text pairing every block assumes.

Each setting drives these tokens (see static_src/css/theme.css):

=====================  ==========================================================
Setting                Tokens
=====================  ==========================================================
Primary CTA            ``--color-primary`` and the ``--color-primary-50``..``950``
                       ramp, derived from the colour as step 600
Secondary CTA          ``--color-navy`` (``--color-secondary-600`` and
                       ``--color-callout-navy`` alias it) and the
                       ``--color-secondary-*`` ramp
Urgent CTA             ``--color-callout-red`` (no ramp; hover is opacity)
Dark background        ``--color-dark`` -- also the site's dark *text* colour
Light background       ``--color-light-grey``
Alternate light        ``--color-alt-light``
=====================  ==========================================================

Everything that reads those tokens follows, including the ``.wtr-bg-*`` fills
and the hero's ``.wtr-bg-fade-*`` gradients, so nothing here has to know about
individual components.

Nothing in this module touches the database.
"""

import re

# The values theme.css ships with. A blank setting keeps these (by emitting
# nothing), and the contrast checks measure a blank setting at this value.
DEFAULT_PRIMARY = "#0f81e8"
DEFAULT_NAVY = "#024582"
DEFAULT_RED = "#ed4b0c"
DEFAULT_DARK = "#17292e"
DEFAULT_LIGHT_GREY = "#f5f5f5"
DEFAULT_ALT_LIGHT = "#f5f5f5"

# --color-light. Not configurable: it is the text colour on every dark fill.
WHITE = "#ffffff"
BLACK = "#000000"

# A stored value must match this exactly before it goes anywhere near CSS.
HEX_COLOR_RE = re.compile(r"^#[0-9a-f]{6}$")
_INPUT_HEX_RE = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

# How a ramp is built from one base colour, which becomes step 600: the steps
# above 600 mix it with white, the steps below with black, at these
# percentages of the base. Calibrated against theme.css's hand-tuned 350 Blue
# ramp (each step lands within a few RGB units of it), and close to the navy
# ramp's dark end too, so one table serves both.
RAMP_TINTS = {50: 8, 100: 18, 200: 36, 300: 60, 400: 83, 500: 95}
RAMP_SHADES = {700: 83, 800: 67, 900: 54, 950: 35}

# WCAG contrast floors. 3:1 is the minimum for UI components and large text,
# and is what the shipped CTA colours meet against white (350 Blue 3.9:1,
# red 3.7:1) -- so it's the floor for fills that carry white button text.
# Dark is body text on white as well as a fill, so it gets the 4.5:1 text
# floor, and so does light grey, which carries dark body text.
MIN_CONTRAST_UI = 3.0
MIN_CONTRAST_TEXT = 4.5


def normalize_hex(value: str) -> str:
    """
    Return ``value`` as lowercase ``#rrggbb``.

    Accepts ``#abc``/``#aabbcc``, with or without the ``#``, in either case.
    Raises ``ValueError`` for anything else.
    """
    match = _INPUT_HEX_RE.match(value.strip())
    if not match:
        raise ValueError(f"Not a hex colour: {value!r}")
    digits = match.group(1).lower()
    if len(digits) == 3:
        digits = "".join(char * 2 for char in digits)
    return f"#{digits}"


def _rgb(hex_color: str) -> tuple[int, int, int]:
    return tuple(int(hex_color[i:i + 2], 16) for i in (1, 3, 5))


def mix(base: str, other: str, base_percent: int) -> str:
    """``color-mix(in srgb, base base_percent%, other)``, as a hex string."""
    weight = base_percent / 100
    channels = (
        round(b * weight + o * (1 - weight))
        for b, o in zip(_rgb(base), _rgb(other))
    )
    return "#" + "".join(f"{c:02x}" for c in channels)


def ramp(base: str) -> dict[int, str]:
    """The 50..950 ramp for ``base``, with ``base`` itself at 600."""
    steps = {step: mix(base, WHITE, pct) for step, pct in RAMP_TINTS.items()}
    steps[600] = base
    steps.update({step: mix(base, BLACK, pct) for step, pct in RAMP_SHADES.items()})
    return dict(sorted(steps.items()))


def relative_luminance(hex_color: str) -> float:
    """WCAG 2 relative luminance of an sRGB colour."""
    def linear(channel: int) -> float:
        c = channel / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (linear(c) for c in _rgb(hex_color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: str, b: str) -> float:
    """WCAG 2 contrast ratio between two colours (1.0 to 21.0)."""
    la, lb = relative_luminance(a), relative_luminance(b)
    lighter, darker = max(la, lb), min(la, lb)
    return (lighter + 0.05) / (darker + 0.05)


def theme_declarations(
    *,
    primary: str = "",
    navy: str = "",
    red: str = "",
    dark: str = "",
    light_grey: str = "",
    alt_light: str = "",
) -> list[tuple[str, str]]:
    """
    The ``(property, value)`` pairs to override, for the colours that are set.

    A blank colour contributes nothing, so the theme.css default stands. A
    value that isn't already normalised ``#rrggbb`` is dropped rather than
    passed through: these end up inside a ``<style>`` element, and the model's
    own validation is not the only way a row can be written.
    """
    def valid(value: str) -> str:
        return value if value and HEX_COLOR_RE.match(value) else ""

    primary, navy, red, dark, light_grey, alt_light = (
        valid(v) for v in (primary, navy, red, dark, light_grey, alt_light)
    )
    declarations = []
    if primary:
        declarations.append(("--color-primary", primary))
        declarations += [(f"--color-primary-{step}", value) for step, value in ramp(primary).items()]
    if navy:
        declarations.append(("--color-navy", navy))
        # 600 is left as theme.css's own var(--color-navy) alias.
        declarations += [
            (f"--color-secondary-{step}", value) for step, value in ramp(navy).items() if step != 600
        ]
    if red:
        declarations.append(("--color-callout-red", red))
    if dark:
        declarations.append(("--color-dark", dark))
    if light_grey:
        declarations.append(("--color-light-grey", light_grey))
    if alt_light:
        declarations.append(("--color-alt-light", alt_light))
    return declarations


def root_css(declarations: list[tuple[str, str]]) -> str:
    """Render declarations as one ``:root{...}`` rule, or ``""`` if there are none."""
    if not declarations:
        return ""
    return ":root{" + "".join(f"{prop}:{value};" for prop, value in declarations) + "}"
