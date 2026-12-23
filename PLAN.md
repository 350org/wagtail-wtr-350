# wagtail-wtr: Implementation Plan

## Overview

wagtail-wtr is the Wagtail CMS platform used at With the Ranks for campaign,
nonprofit, and organizer websites. New client sites fork or clone this repo.

**Target users (MVP)**: Developers at With the Ranks who spin up new campaign/nonprofit
sites. They want to get 80% done fast, then theme and add site-specific functionality.

**Eventual goal**: Extract `wtrx/` to a standalone pip package (`wagtail-wtrx`),
following the CodeRed CMS pattern. The package will provide base classes; site apps
provide thin concrete subclasses.

---

## Architecture

This is a standard Django project. `wagtail_wtr/` is the project config package
(settings, urls, wsgi only). `wtrx/` is the core reusable app — client sites don't
edit it, they extend/override. New sites fork this repo; the `wagtail_wtr` package
name stays as-is but `wtrx/` is a top-level sibling, not nested inside it.

```
wagtail-wtr/
├── wtrx/                               # Core reusable app (DON'T EDIT on client sites)
│   ├── __init__.py
│   ├── apps.py
│   ├── blocks/
│   │   ├── __init__.py                 # Exports BodyStreamBlock, SectionContentBlock
│   │   ├── content.py                  # TextBlock, ImageBlock, VideoBlock, ButtonBlock,
│   │   │                               #   QuoteBlock, RawHTMLBlock, TableBlock,
│   │   │                               #   HeadingBlock
│   │   ├── layout.py                   # SectionBlock, CardGridBlock, AccordionBlock
│   │   ├── composite.py                # CalloutBlock
│   │   ├── cards.py                    # CardBlock, PersonCardBlock
│   │   └── actions.py                  # DonateBlock, SignupBlock variants
│   ├── models.py                       # BasePage, HeroMixin, HomePage, ContentPage,
│   │                                   #   IndexPage, FormField, FormPage
│   ├── views.py                        # search() view
│   ├── site_settings.py                # BrandingSEOSettings, ThemeSettings, NavigationSettings,
│   │                                   #   FooterSettings, IntegrationSettings
│   ├── theme.py                        # Brand-color ramp/contrast helpers for ThemeSettings
│   ├── images.py                       # CustomImage, Rendition
│   ├── templatetags/
│   │   ├── __init__.py
│   │   └── wtrx_tags.py
│   ├── wagtail_hooks.py
│   ├── migrations/
│   └── management/
│       └── commands/
│           └── setup_site.py           # Interactive setup command
├── wagtail_wtr/                        # Django project package (settings, urls, wsgi only)
│   ├── settings/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── dev.py
│   │   └── production.py
│   ├── __init__.py
│   ├── urls.py
│   └── wsgi.py
├── templates/
│   ├── base.html
│   ├── base_page.html
│   ├── 404.html
│   ├── 500.html
│   ├── navigation/
│   │   ├── header.html
│   │   └── footer.html
│   ├── components/
│   │   ├── hero.html
│   │   ├── button.html
│   │   ├── card.html
│   │   ├── person_card.html
│   │   ├── pagination.html
│   │   ├── language_switcher.html
│   │   └── streamfield/
│   │       └── blocks/
│   │           ├── text_block.html
│   │           ├── image_block.html
│   │           ├── video_block.html
│   │           ├── button_block.html
│   │           ├── quote_block.html
│   │           ├── raw_html_block.html
│   │           ├── table_block.html
│   │           ├── section_block.html
│   │           ├── card_grid_block.html
│   │           ├── accordion_block.html
│   │           ├── callout_block.html
│   │           ├── hero_block.html
│   │           ├── card_block.html
│   │           ├── person_card_block.html
│   │           ├── donate_block.html
│   │           └── signup_block.html
│   └── pages/
│       ├── home_page.html
│       ├── content_page.html
│       ├── index_page.html
│       └── form_page.html
├── static_src/
│   ├── javascript/
│   │   ├── main.js
│   │   └── components/
│   │       ├── mobile-menu.js
│   │       ├── accordion.js         # Accordion toggle with aria-expanded
│   │       └── form-ajax.js        # AJAX form submission for FormPage/SignupBlock
│   ├── css/
│   │   ├── main.css                # Tailwind entry point — imports theme.css + tailwindcss
│   │   └── theme.css               # Client-editable: @theme {} tokens + [data-theme] presets
│   ├── fonts/                      # Font source files (forks add their own; upstream has none)
│   └── images/                     # Static UI images (textures, icons; copied to static_compiled/)
├── static_compiled/                # Tailwind CLI output (gitignored; built at deploy time)
├── fixtures/
│   └── demo.json
├── package.json
├── pyproject.toml                  # Python dependencies and project metadata
├── manage.py
├── Dockerfile
├── render.yaml                     # Render Blueprint (Docker runtime + PostgreSQL)
├── bin/
│   ├── start.sh                    # Container entrypoint: migrate + collectstatic + gunicorn
│   └── provision.sh                # AWS S3 + IAM provisioning script
├── .env.example                    # All env vars documented with descriptions
├── Makefile
├── .gitignore
├── .dockerignore
├── .nvmrc
└── LICENSE
```

**Total files**: ~75-80 files

---

## Key Design Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Project structure | Working Django project, not a `wagtail start --template` | Developers can run `manage.py` directly; no token round-tripping for migrations |
| New client sites | Fork/clone this repo | Sites keep `wagtail_wtr` package name; site-specific code lives in new apps outside `wtrx/` |
| Reusable app | `wtrx/` at repo root (sibling to `wagtail_wtr/`) | Clean separation: `wagtail_wtr/` is project config only; `wtrx/` is the pip-extractable app |
| Concrete page models | All page models (`HomePage`, `ContentPage`, `IndexPage`, `FormPage`) live in `wtrx/` | Simplifies the fork model — no thin proxy apps needed. Forks add new page types in new apps. |
| Future pip package | `wagtail-wtrx` (CodeRed pattern) | Package ships concrete models; forks extend with new page types in separate apps. Extraction happens when wtrx is stable. |
| CSS framework | Tailwind CSS v4 with semantic design tokens | `bg-primary`, `font-heading`, etc. Sites customize via `@theme {}` block in `static_src/css/theme.css`. No raw color values in templates. |
| Dark mode | No (post-MVP) | Reduces CSS complexity |
| Multi-lingual | Yes, via `wagtail-localize` | One page tree per language under Root, each served at `/<code>/`; English unprefixed. Sites default to English, add languages as needed. |
| Layout philosophy | Opinionated composite blocks, no raw columns | Editors can't break layouts |
| Hero | HeroMixin on pages only (no hero block in the StreamField) | One dedicated hero at the top of each page |
| Page title / h1 | Page title is the h1. `hero_headline` overrides if set. | Every page gets an h1 automatically |
| Form submission | AJAX | Form stays on page, thank-you text replaces form on success |
| Platform integrations | Pluggable registry (`wtrx/integrations/`); any number independently enabled via `IntegrationSettings.integrations` | Add a new integration without touching a shared god-object |
| Block field visibility | All SignupBlock/DonateBlock variants always registered; ones for disabled integrations hidden via `wagtail_hooks.py`, driven by the registry | Avoids DB access at import time |
| Frontend build | Tailwind CLI (no webpack, no PostCSS config, no Sass) | Simpler pipeline, fewer deps, same semantic token output |
| Settings panels | 5 clear panels under Settings | Each panel has a clear purpose, no grab-bags |
| Python deps | `pyproject.toml` | Modern Python packaging standard |

---

## Block Inventory (15 blocks)

### Content Blocks (7)

**1. TextBlock**
- Type: RichTextBlock (no StructBlock wrapper)
- Features: bold, italic, link, ol, ul, h2, h3, h4
- (value) **required**

**1b. HeadingBlock** (StructBlock)

| Field | Type | Required |
|---|---|---|
| heading | CharBlock | **Yes** |

A standalone centered H2, rendering the same markup as `CardGridBlock`'s own
optional heading so the two line up when both appear on a page.

**2. ImageBlock** (StructBlock)

| Field | Type | Required |
|---|---|---|
| image | ImageChooserBlock | **Yes** |
| alt_text | CharBlock | No |
| caption | CharBlock | No |

**3. VideoBlock** (StructBlock)

| Field | Type | Required |
|---|---|---|
| embed_url | URLBlock | **At least one of embed_url or media_file** |
| media_file | VideoChooserBlock (from `wagtailmedia.blocks`) | **At least one of embed_url or media_file** |
| caption | CharBlock | No |

Custom `clean()` enforces exactly one of `embed_url` or `media_file`.
`VideoChooserBlock` returns a `wagtailmedia.Media` instance. The template uses
`<video>` tags with `value.sources` for file-based video, and an `<iframe>` /
embed for `embed_url`.

**4. ButtonBlock** (StructBlock)

| Field | Type | Required |
|---|---|---|
| text | CharBlock | **Yes** |
| link_page | PageChooserBlock | **Exactly one of link_page or link_url** |
| link_url | URLBlock | **Exactly one of link_page or link_url** |
| style | ChoiceBlock (primary/secondary/outline) | No, default: primary |

Custom `clean()` enforces exactly one link field.

**5. QuoteBlock** (StructBlock)

| Field | Type | Required |
|---|---|---|
| quote | TextBlock (plain) | **Yes** |
| attribution | CharBlock | No |
| title | CharBlock | No |

**6. RawHTMLBlock** — labelled "Custom embed" in the editor
- Type: RawHTMLBlock (no wrapper)
- (value) **required**
- Picker description leads with "Please talk to Tech & Security before using."


**7. TableBlock**
- Type: wagtail.contrib.table_block.TableBlock (no wrapper)
- (value) **required**

### Layout Blocks (3)

**8. SectionBlock** (StructBlock)

| Field | Type | Required |
|---|---|---|
| content | StreamBlock (all blocks except SectionBlock) | **Yes** |
| background | ChoiceBlock (BACKGROUND_COLOR_CHOICES) | No, default: white |
| padding | ChoiceBlock (sm/md/lg) | No, default: md |
| anchor_id | CharBlock | No |

No heading field — editors use h2 in a TextBlock inside the content.

**9. CardGridBlock** (StructBlock)

| Field | Type | Required |
|---|---|---|
| cards | ListBlock(CardBlock), min 2, max 12 | **Yes** |

Auto-responsive columns. No heading, no column selection.

**10. AccordionBlock** (StructBlock)

| Field | Type | Required |
|---|---|---|
| items | ListBlock(AccordionItemBlock), min 1 | **Yes** |
| -- title | CharBlock | **Yes** |
| -- content | RichTextBlock | **Yes** |

`AccordionItemBlock` is an explicitly named `StructBlock` subclass (not anonymous).

No heading.

### Composite Blocks (2)

**11. CalloutBlock** (StructBlock)

| Field | Type | Required |
|---|---|---|
| content | RichTextBlock | **Yes** |
| image | ImageChooserBlock | **Yes** |
| link_text | CharBlock | No |
| link_page | PageChooserBlock | No |
| link_url | URLBlock | No |
| alignment | ChoiceBlock (image-left/image-right) | No, default: image-left |

Image + rich text side by side. Stacks on mobile.

Custom `clean()` validates at most one of `link_page` or `link_url` is set.

**12. HeroBlock** — removed. A hero only comes from the page's own hero
fields (`HeroMixin`/`BannerHeroMixin`); migrations `0101`/`0102` took it out
of the body streams and deleted stored instances.

### Card Blocks (2)

**13. CardBlock** (StructBlock)

| Field | Type | Required |
|---|---|---|
| icon | ImageChooserBlock | No |
| heading | CharBlock | **Yes** |
| description | TextBlock (plain) | No |
| image | ImageChooserBlock | No |
| link_page | PageChooserBlock | No |
| link_url | URLBlock | No |

Optional icon image displayed beside the heading. Rendered at 24x24px with
`alt=""` (decorative). When omitted, the heading renders without any icon.

**14. PersonCardBlock** (StructBlock)

| Field | Type | Required |
|---|---|---|
| name | CharBlock | **Yes** |
| role | CharBlock | No |
| image | ImageChooserBlock | No |
| bio | TextBlock (plain) | No |
| email | EmailBlock | No |
| phone | CharBlock | No |
| website | URLBlock | No |

### Action Blocks (dynamically registered)

**15a. DonateBlock** (StructBlock) — ActBlue variant, behavior from the "actblue" integration config (`IntegrationSettings.get_integration_config("actblue")`)

| Field | Type | Required |
|---|---|---|
| heading | CharBlock | **Yes** |
| description | RichTextBlock | No |
| button_text | CharBlock | No, default: "Donate" |
| override_amounts | ListBlock(IntegerBlock) | No |
| override_url | URLBlock | No |

**15b. SignupBlock -- wagtail_forms variant** (StructBlock)

| Field | Type | Required |
|---|---|---|
| heading | CharBlock | **Yes** |
| description | RichTextBlock | No |
| button_text | CharBlock | No, default: "Sign Up" |
| form_page | PageChooserBlock | **Yes** |
| success_message | CharBlock | No |

Renders the FormPage's form inline. AJAX submission. The block template fetches
the form instance via a template tag: call `form_page_value.get_form_class()()`
to instantiate an unbound form, and pass it to the template context.
AJAX handler submits to `form_page.url`.

**15c. SignupBlock -- action_network variant** (StructBlock)

| Field | Type | Required |
|---|---|---|
| heading | CharBlock | **Yes** |
| description | RichTextBlock | No |
| action_url | URLBlock | **Yes** |
| success_message | RichTextBlock | No |

Editor pastes a full Action Network URL (e.g.
`https://actionnetwork.org/forms/join-30?source=direct_link&`). The block
auto-extracts the action type and slug via `parse_action_network_url()`, then
renders the v6 JS embed widget with fully custom CSS styling (no AN CSS loaded).
All form styles are scoped under `.wtr-action-network-embed` using the project's
design tokens. When `success_message` is provided, a MutationObserver detects
AN's `.can_thank_you_wrap` element and replaces it with the custom message.
Only `/forms/` URLs are supported initially; other AN action types can be added
by extending the `ACTION_NETWORK_URL_TYPES` dict.

**15d. SignupBlock -- none/link variant** (StructBlock)

| Field | Type | Required |
|---|---|---|
| heading | CharBlock | **Yes** |
| description | RichTextBlock | No |
| button_text | CharBlock | No, default: "Sign Up" |
| external_url | URLBlock | **Yes** |

Simple link-out CTA.

The SignupBlock variants shown to editors are controlled via `wagtail_hooks.py`,
which reads `IntegrationSettings` at request time (not at import/class-definition
time) and hides block types whose integration isn't enabled. All variants are
always registered in `BodyStreamBlock` — hiding is purely a UI concern. Since
integrations are independently enabled (see "Settings > Integrations" below),
more than one signup variant can be available to editors at once.

---

## Page Types (4)

### HomePage
- **Inherits**: BasePage + HeroMixin
- **Fields**: body (BodyStreamBlock)
- **Template**: `pages/home_page.html`
- **Parent**: Root (Site root page) or another HomePage (country/region
  sub-home, e.g. `/canada`). Not allowed under ContentPage or IndexPage.
- **Notes**: Hero at top (from HeroMixin), StreamField body below.

### ContentPage
- **Inherits**: BasePage + HeroMixin
- **Fields**: body (BodyStreamBlock)
- **Template**: `pages/content_page.html`
- **Parent**: Any page
- **Notes**: General purpose content page

### IndexPage
- **Inherits**: BasePage + HeroMixin
- **Fields**: intro (RichTextField, optional), body (BodyStreamBlock, optional)
- **Template**: `pages/index_page.html`
- **Parent**: Any page
- **Notes**: Auto-lists child pages in a card grid with pagination. Child page
  query: `get_children().live().public().specific().order_by('title')`.
  Draft and private pages are excluded. All child page types are shown (no
  type filter). Optional StreamField body below the listing.

### FormPage
- **Inherits**: `class FormPage(BasePage, AbstractEmailForm)` — BasePage first for correct MRO
- **Panels**: Must explicitly define `content_panels` starting from
  `AbstractEmailForm.content_panels` (which equals `Page.content_panels`) and
  adding all form-specific panels. Do NOT rely on MRO inheritance alone, as
  Python's MRO would resolve to `BasePage.content_panels` and drop the email fields:
  ```python
  content_panels = AbstractEmailForm.content_panels + [
      FieldPanel("intro"),
      InlinePanel("form_fields", label="Form fields"),
      FieldPanel("thank_you_text"),
      MultiFieldPanel([
          FieldPanel("to_address"),
          FieldPanel("from_address"),
          FieldPanel("subject"),
      ], heading="Email notifications"),
  ]
  # promote_panels: BasePage.promote_panels (meta_image, hide_from_search)
  # is inherited correctly via MRO — no explicit merge needed there.
  ```
- **Required companion model** in `forms/models.py`:
  ```python
  class FormField(AbstractFormField):
      page = ParentalKey(
          "FormPage",
          on_delete=models.CASCADE,
          related_name="form_fields",
      )
  ```
  `AbstractFormField` is from `wagtail.contrib.forms.models`. The
  `related_name="form_fields"` must match what `get_form_fields()` expects.
- **Fields**: intro (RichTextField), form fields (Wagtail form builder),
  thank_you_text (RichTextField), email subject/from/to
- **Template**: `pages/form_page.html`
- **Parent**: Any page
- **Notes**: AJAX submission. Form replaced with thank_you_text on success. Also
  used by SignupBlock (wagtail_forms variant) for inline form rendering.
- **Platform forwarding** — `process_form_submission()` already forwards to
  ActionKit when that integration is enabled (`IntegrationSettings.is_integration_enabled("actionkit")`)
  and the page has `actionkit_page` set (see `wtrx/models.py`). Forwarding to
  Action Network the same way (when that integration is enabled, using
  `IntegrationSettings.get_action_network_api_key()`) is the same pattern,
  not yet implemented. Field mapping (email → email, first_name, last_name,
  zip, etc.) and an optional `action_network_action_id` field on `FormPage`
  would be needed. Error handling: log API failures and continue (don't block
  the user's submission) — same as the existing ActionKit forwarding.

---

## Core Models & Mixins

### BasePage (abstract)

`BasePage` must NOT include `TranslatableMixin` explicitly. In Wagtail 7,
`TranslatableMixin` is already in `Page.__mro__` via `AbstractPage`. Adding it
again causes `TypeError: Cannot create a consistent MRO`. Use:

```python
class BasePage(Page):
    ...
```

`wagtail-localize` correctly detects `BasePage` as translatable because
`TranslatableMixin in BasePage.__mro__` is `True` through the inherited chain.

| Field | Type | Notes |
|---|---|---|
| meta_image | ForeignKey to CustomImage | On promote_panels. Fallback to BrandingSEOSettings.default_meta_image |
| hide_from_search | BooleanField | Toggle visibility in search results (used in `BasePage.get_sitemap_urls()`) |

### HeroMixin (abstract)

| Field | Type | Notes |
|---|---|---|
| hero_headline | CharField | Optional. Overrides page title as displayed h1. |
| hero_copy | RichTextField | Optional. Subtext below headline. |
| hero_image | ForeignKey to CustomImage | Optional. Hero background/feature image. Also used as video poster fallback. |
| hero_video | ForeignKey to wagtailmedia.Media | Optional. When set, hero switches to two-column layout (text left, video right). |
| hero_link_text | CharField | Optional. CTA button text. |
| hero_link_page | ForeignKey to Page | Optional. CTA internal link. |
| hero_link_url | URLField | Optional. CTA external link. |

### CustomImage
- Extends `AbstractImage`
- Custom `Rendition` extending `AbstractRendition`
- `object_position_style` property for focal point CSS

---

## Site Settings (5 panels)

### Settings > Branding & SEO (`BrandingSEOSettings`)

| Field | Type | Required |
|---|---|---|
| logo | ForeignKey to CustomImage | No |
| dark_logo | ForeignKey to CustomImage | No |
| favicon | ForeignKey to CustomImage | No |
| default_meta_image | ForeignKey to CustomImage | No |
| site_description | TextField | No |

### Settings > Brand colors (`ThemeSettings`)

Five optional hex colors that override `theme.css`'s tokens per site, with no
rebuild or deploy. Blank keeps the shipped value; with all five blank nothing
is rendered. Helpers in `wtrx/theme.py`.

| Field | Default | Drives |
|---|---|---|
| primary_color — Primary CTA | `#0f81e8` | `--color-primary` + derived `--color-primary-50`…`950` |
| secondary_color — Secondary CTA / Dark accent colour | `#024582` | `--color-navy` (aliased by `secondary-600`, `callout-navy`) + derived `--color-secondary-*` |
| urgent_color — Urgent CTA / Highlight accent colour | `#ed4b0c` | `--color-callout-red` |
| dark_color — Default dark background | `#17292e` | `--color-dark` (also the dark *text* color) |
| light_color — Default light background | `#f5f5f5` | `--color-light-grey` (new alias of `--color-neutral-100`) |
| alt_light_color — Alternate light background | `#f5f5f5` | `--color-alt-light` (also aliases `--color-neutral-100`), the `alt-light` fill |

`clean()` normalizes to `#rrggbb` and refuses a color that would cross the
light/dark line the templates assume (≥3:1 against white for the three CTA
colors, ≥4.5:1 for dark against white and for both light fills against dark).

The **Background options** and **Button styles** tabs give every option of
`BACKGROUND_COLOR_CHOICES`/`BUTTON_STYLE_CHOICES` an optional editor-facing
label and a "Hide from editors" checkbox (`bg_<key>_label`/`_hidden`,
`button_<key>_label`/`_hidden`). `PaletteSelect` (`wtrx/widgets.py`) applies
them when the dropdown renders; hidden options stay in the list with the
`hidden` attribute so blocks already using them keep their value. At least
one option per dropdown must stay visible.

### Settings > Navigation (`NavigationSettings`)

| Field | Type | Required |
|---|---|---|
| primary_navigation | StreamField (InternalLinkBlock, ExternalLinkBlock, AnchorLinkBlock) | No |
| cta_text | CharField | No |
| cta_page | ForeignKey to Page | No |
| cta_url | CharField (`validate_url_or_query_string`) | No — full URL, or `?form=FUNXXXXXXX` to open a Fundraise Up checkout in place |
| cta_anchor | CharField | No — anchor ID (no #) for same-page CTA link |
| cta_country_links | StreamField (CTACountryLinkBlock: country codes + URL or `?form=` query) | No — per-country CTA destination, swapped client-side; needs cta_text |
| collapse_desktop_menu | BooleanField | No, default False — always show hamburger icon |

### Settings > Footer (`FooterSettings`)

| Field | Type | Required |
|---|---|---|
| layout | CharField (choices: columns, minimal) | No, default: columns |
| footer_navigation | StreamField (FooterColumnBlock: heading + links) | No — used by columns layout |
| minimal_links | StreamField (InternalLinkBlock, ExternalLinkBlock, AnchorLinkBlock, CookieSettingsLinkBlock) | No — used by minimal layout (renders in both layouts' bottom bar) |
| copyright_text | CharField | No, falls back to "(c) {year} {site name}" |

**Columns layout**: multi-column navigation grid, logo at top, social links + copyright in bottom bar.
**Minimal layout**: single row — `[logo + copyright] [social icons] [inline links]`, stacking on mobile.

### Social links (on Settings > Footer, `FooterSettings`)

| Field | Type | Required |
|---|---|---|
| social_links | StreamField of SocialLinkBlock (platform: ChoiceBlock, url: URLBlock) | No |
| show_social_in_header | BooleanField | No, default False — show social icons in header menu panel |
| show_social_in_footer | BooleanField | No, default True — show social icons in footer |

Each footer override (`FooterOverrideBlock.social_links`) can replace the
links for a country site; an override with none uses the site default.
Resolved per page by `{% resolved_social %}`.

`SocialLinkBlock` is an explicitly named `StructBlock` subclass. Use a `StreamField`,
not a `ListBlock`, so each item is independently typed and editable in the admin.

Platform choices: Facebook, Twitter/X, Instagram, TikTok, LinkedIn, YouTube, Threads,
Bluesky, Mastodon

### Settings > Integrations (`IntegrationSettings`) — pluggable framework

`IntegrationSettings` has a single field, `integrations` (a `StreamField`),
instead of the flat `donation_platform`/`signup_platform` choice fields this
section originally specified. Editors click "Add" and pick a pre-set
integration type (ActionKit, Fundraise Up, ActBlue, Action Network today; more
can be added later); each entry is independently enabled/disabled and
configured — there is no single "active platform" per category, so e.g.
ActionKit and Action Network can both be enabled for signups at once.

Architecture (see `wtrx/integrations/`):
- `registry.py` — an `IntegrationType` dataclass (slug, label, category,
  `content_block_names`, optional `head_html_field`) registered by each
  integration module at import time. Pure metadata, no DB access.
- One module per integration (`actionkit.py`, `fundraiseup.py`, `actblue.py`,
  `action_network.py`) defines that integration's config `StructBlock` and
  calls `register_integration(...)`.
- `IntegrationsStreamBlock` in `site_settings.py` is the named `StreamBlock`
  that assembles the "Add integration" UI (one attribute per integration —
  same fork-override pattern as `SectionContentBlock`).
- `IntegrationSettings.get_integration_config(slug)` returns the enabled
  entry's config (a `StructValue`) or `None`. `is_integration_enabled(slug)`
  and `enabled_slugs_by_category(category)` build on top of it.
- `IntegrationSettings.head_html()` concatenates markup for every enabled
  integration with a `head_html_field` (currently only Fundraise Up's
  installation script), rendered in `base.html`'s `<head>`.

Block-chooser visibility (`wagtail_hooks.py`) now derives hidden blocks
directly from the registry's `content_block_names` and which integrations are
enabled, rather than a hand-maintained mapping — adding a new integration type
never requires editing `wagtail_hooks.py`.

Note: `DonateBlock.override_amounts` uses `ListBlock(DecimalBlock)` (already a
Python list). The ActBlue integration's `suggested_amounts` field is a
`CharBlock` (comma-separated string) for simpler admin UI; `DonateBlock.get_context()`
parses it into `donation_suggested_amounts_list` for the template.

---

## Django Settings

```python
# settings/base.py
# Internationalization
USE_I18N = True
WAGTAIL_I18N_ENABLED = True
LANGUAGE_CODE = "en"

# Every language a site might need, so one can be picked in the admin without
# a deploy. A language becomes real only when it gets a Locale row.
WAGTAIL_CONTENT_LANGUAGES = LANGUAGES = [
    ("en", _("English")),
    ("es", _("Spanish")),
    ("fr", _("French")),
    # Countries
    ("pt-br", _("Portuguese - Brazil")),
    ("fr-fr", _("French - France")),
    # ...
]

# The path segment a language serves under, where it should not be the
# language code. A language with no entry serves under its own code.
WTRX_LANGUAGE_URL_PREFIXES = {
    "pt-br": "brasil",
    "fr-fr": "france",
}
```

Per-integration secrets (ActionKit API password, Action Network API key) can
be overridden via `WTRX_ACTIONKIT_API_PASSWORD` / `WTRX_ACTION_NETWORK_API_KEY`
environment variables, which take precedence over the DB-stored value in
`IntegrationSettings.integrations` so secrets aren't required to live in the
database in production. There is no longer a `WTRX_DONATION_PLATFORM` /
`WTRX_SIGNUP_PLATFORM` env-var fallback — each integration's enabled state
lives only in `IntegrationSettings.integrations`.
Language configuration is in `settings/base.py`: a language is *offered* by
`WAGTAIL_CONTENT_LANGUAGES` and *created* separately with
`manage.py bootstrap_locales`. Its URL comes from
`WTRX_LANGUAGE_URL_PREFIXES` via `wtrx/i18n.py`. See Phase 18.

### Required INSTALLED_APPS entries (non-obvious ones)

```python
INSTALLED_APPS = [
    # ... standard Django + Wagtail apps ...
    "wagtail.contrib.forms",        # Required for FormPage / AbstractEmailForm
    "wagtail.contrib.table_block",  # Required for TableBlock
    "wagtail.contrib.redirects",
    "wagtail.contrib.settings",     # Required for site settings models
    "wagtail.contrib.frontend_cache",  # Required for CDN cache invalidation
    "wagtail.locales",              # Locale management UI (NOT wagtail_localize.locales)
    "wagtail_localize",             # Required for i18n support
    "wagtailmedia",                 # Required for VideoBlock (VideoChooserBlock)
    # ... project apps ...
]
```

---

## Template Hierarchy

```
base.html
  -- <html>, <head>, <body>, loads CSS/JS
  -- Blocks: title, meta_description, extra_head, header, content, footer, extra_js
  -- Loads BrandingSEOSettings for favicon, meta defaults

  base_page.html (extends base.html)
    -- Includes navigation/header.html (reads NavigationSettings)
    -- Includes navigation/footer.html (reads FooterSettings, incl. its social links)
    -- Blocks: hero, above_content, content, below_content

    pages/home_page.html (extends base_page.html)
      -- Renders hero (from HeroMixin via components/hero.html)
      -- Renders body StreamField

    pages/content_page.html (extends base_page.html)
      -- Renders hero (from HeroMixin via components/hero.html)
      -- Renders body StreamField

    pages/index_page.html (extends base_page.html)
      -- Renders hero (from HeroMixin via components/hero.html)
      -- Renders intro
      -- Auto-lists child pages as cards with pagination
      -- Renders optional body StreamField

    pages/form_page.html (extends base_page.html)
      -- Renders hero (page title as h1)
      -- Renders intro
      -- Renders form (AJAX submission)
      -- Thank-you text replaces form on success
```

### Header (`navigation/header.html`)
- Logo left (from BrandingSEOSettings.logo)
- Nav links right (from NavigationSettings.primary_navigation — InternalLink, ExternalLink, AnchorLink)
- CTA button right (from NavigationSettings.cta_text/cta_page/cta_url/cta_anchor)
- Social icons in menu panel (from FooterSettings when show_social_in_header=True)
- Collapsed desktop menu option (NavigationSettings.collapse_desktop_menu) — hides desktop nav, shows hamburger at all breakpoints
- Mobile: logo left, hamburger right. Hamburger opens nav panel (same JS, breakpoint-agnostic).

### Footer (`navigation/footer.html`)
- **Columns layout** (default): logo at top, multi-column navigation grid (FooterSettings.footer_navigation), social links + copyright in bottom bar
- **Minimal layout**: single row — `[logo + copyright] [social icons] [inline links]`
- Social icons guarded by FooterSettings.show_social_in_footer (default True)
- Copyright line (from FooterSettings.copyright_text, fallback: "(c) {year} {site name}")

### Hero (`components/hero.html`)
- h1: `hero.headline` — always set by `get_context()` (falls back to `page.title` there, not in template)
- Subtext: `hero.copy` (rendered via `|richtext` filter when `hero.copy_is_block=False`)
- Image: `hero.image`
- Video: `hero.video` (wagtailmedia Media instance) — when set, switches to two-column layout
- CTA button: `hero.link_text` + `hero.link_page`/`hero.link_url`
- Same template used by all page types (there is no body hero block)

**Context contract**: the template consumes a `hero` dict with keys:
`headline`, `copy`, `copy_is_block`, `image`, `video`, `link_text`, `link_page`, `link_url`.
`HeroMixin` page `get_context()` MUST build this dict. `copy_is_block=False`
because `copy` is a `RichTextField` string, rendered with `|richtext`.

**Video layout**: when `hero.video` is present, the template renders a two-column
responsive grid (text left/right-aligned on md+, video right). On mobile both
columns are full-width, video below text. Background image overlay is suppressed.
Poster fallback chain: wagtailmedia thumbnail → `hero.image` at `fill-1280x720` → no poster.

HTML templates use standard Django template syntax. No special wrappers needed.

---

## Frontend Build

### Stack
- **Tailwind CSS v4** via `@tailwindcss/cli`
- **Vanilla JS** served directly (no bundler)

### Theming — `static_src/css/theme.css`

In Tailwind v4 there is no `tailwind.config.js`. All theme customisation lives
in `static_src/css/theme.css`, which is imported by `main.css` before Tailwind
processes utilities:

```css
/* main.css */
@import './theme.css';
@import 'tailwindcss';

@plugin '@tailwindcss/typography';
@plugin '@tailwindcss/forms';
```

```css
/* theme.css */
@theme {
  /* Semantic color tokens — replace these to re-theme the site */
  --color-primary-50:  #f0f9ff;
  --color-primary-500: #0ea5e9;
  --color-primary-600: #0284c7;
  /* ... full scale 50–950 ... */

  --color-secondary-600: var(--color-navy);
  /* ... */

  --color-accent-500: #f97316;
  /* ... */

  --color-neutral-50:  #fafafa;
  /* ... */

  /* Status tokens — used for error, success, warning UI */
  --color-error-600:   #dc2626;
  --color-success-600: #16a34a;
  --color-warning-600: #d97706;

  /* Font stacks */
  --font-heading: system-ui, sans-serif;
  --font-body:    system-ui, sans-serif;
}

/* Named preset — overrides at runtime via <html data-theme="grassroots"> */
[data-theme="grassroots"] {
  --color-primary-500: #22c55e;
  /* ... */
}
```

All templates use only semantic tokens (`bg-primary-600`, `font-heading`, etc.),
so changing the `@theme {}` values and running `make build` re-themes the entire site.
Named `[data-theme]` presets override tokens at runtime — no rebuild needed.

### npm scripts

```json
{
  "build":      "tailwindcss -i ./static_src/css/main.css -o ./static_compiled/css/main.css",
  "build:prod": "tailwindcss -i ./static_src/css/main.css -o ./static_compiled/css/main.css --minify",
  "start":      "tailwindcss -i ./static_src/css/main.css -o ./static_compiled/css/main.css --watch"
}
```

### Output
`static_src/css/main.css` → Tailwind CLI → `static_compiled/css/main.css` (gitignored; built at deploy time)
`static_src/javascript/` → copied to `static_compiled/js/` via `make build-js` (gitignored; built at deploy time)
`static_src/fonts/` → copied to `static_compiled/fonts/` via `make build-fonts` (gitignored; built at deploy time)
`static_src/images/` → copied to `static_compiled/images/` via `make build-images` (gitignored; built at deploy time)

---

## Python Dependencies (pyproject.toml)

```
django>=5.2,<5.3           # Django 5.2 LTS
wagtail>=7.4,<7.5          # Wagtail 7.4
wagtail-localize
wagtailmedia
modelsearch                # Required by Wagtail 7.3 (extracted from wagtail.search)
dj-database-url
psycopg[binary]
whitenoise
gunicorn
django-storages[s3]
wagtail-storages
```

Dev extras:

```
[project.optional-dependencies]
dev = [
    "coverage",
    "django-debug-toolbar",
    "factory-boy",
    "wagtail-factories",
]
```

## Node Dependencies

```
tailwindcss              # v4 CSS framework
@tailwindcss/cli         # v4 CLI binary (installs the `tailwindcss` command)
@tailwindcss/typography  # prose classes for richtext
@tailwindcss/forms       # base form element styling
```

---

## Management Commands

### `setup_site`

Interactive command run after cloning/forking the repo:

```
$ make setup
Site name: My Campaign
Site language (default: en) [en]:
Donation platform (none/actblue) [none]: actblue
ActBlue donation URL: https://secure.actblue.com/donate/mycampaign
Suggested donation amounts [10,25,50,100]:
Signup platform (wagtail_forms/action_network/none) [wagtail_forms]:
```

Creates initial Site object, `HomePage` instance (placed at the Wagtail page tree
root), SiteSettings records, and optionally loads demo fixtures. Creating the
`HomePage` requires inserting it into the Wagtail page tree programmatically
(not just `HomePage.objects.create()`), using `root_page.add_child(instance=home)`.

---

## Implementation Phases

### ✅ Phase 0: Project Scaffolding — COMPLETE (commits 78333b5, 7112e0f, 91e730c)
- Directory structure, `manage.py`, `settings/`, `urls.py`, `wsgi.py`
- `pyproject.toml` (Python 3.13, Django 5.2 LTS, Wagtail 7.0 LTS)
- `package.json`, `tailwind.config.js`, `Dockerfile`, `Makefile`, `.gitignore`
- `wtrx/` app skeleton, `users/` app with custom User model + migration (later removed — see Phase 9)
- `search/` app with search view (Query/add_hit removed — dropped in Wagtail 7.0)
- Base templates (`base.html`, `base_page.html`, `404.html`, `500.html`)
- `WAGTAILADMIN_BASE_URL` in `dev.py`/`production.py` (not `base.py`)
- Originally scaffolded as `wagtail start --template`; 15/15 tests passed

### ✅ Phase 1: Core Models & Settings — COMPLETE (commit 0db0df6)
- [x] `wtrx/images.py` -- CustomImage + CustomRendition models, `credit` field
- [x] `wtrx/models.py` -- BasePage (`class BasePage(Page)` — no TranslatableMixin), HeroMixin
- [x] `wtrx/site_settings.py` -- all 5 settings panels + InternalLinkBlock,
  ExternalLinkBlock, FooterColumnBlock, SocialLinkBlock
- [x] `wtrx/templatetags/wtrx_tags.py` -- tag library stub (settings accessed via context processor)
- [x] `WAGTAILIMAGES_IMAGE_MODEL` uncommented in `settings/base.py`
- [x] Migrations generated and verified
- [x] Agent code review (issues addressed)
- [x] Human code review
- [x] Commit

### ✅ Refactor: Template → Working Project — COMPLETE
- [x] Renamed `project_name/` → `wagtail_wtr/`
- [x] Replaced all `{{ project_name }}` tokens with `wagtail_wtr`
- [x] Removed `{% verbatim %}` wrappers from all HTML templates
- [x] Regenerated migrations directly (no test site round-trip needed)
- [x] Updated AGENTS.md, PLAN.md, README.md, .gitignore, pyproject.toml

### ✅ Phase 2: StreamField Blocks — COMPLETE (commit 28e0d1c)
- [x] All 18 blocks consolidated in `wtrx/blocks/__init__.py` (single file)
- [x] `ACTION_NETWORK_ACTION_TYPE_CHOICES` + `action_type` field on `SignupActionNetworkBlock`
- [x] `HeroBlock.get_context()` normalises fields into `hero` dict (`copy_is_block=False`) — HeroBlock since removed (migrations 0101/0102)
- [x] `hero.html` branch-free component; `hero_block.html` simplified to `{% include %}`
- [x] `table_block.html` fixed to use Wagtail's structured context variables
- [x] Semantic color tokens (`bg-light/dark`, `text-light/dark`) applied across all templates
- [x] Block label strings in Title Case throughout
- [x] `components/hero.html` context contract documented in AGENTS.md and PLAN.md
- [x] Agent code review (all blocking issues addressed)
- [x] Human code review + commit

### ✅ Phase 3: Page Types — COMPLETE
- [x] `home/models.py` -- HomePage(BasePage, HeroMixin) with body StreamField
- [x] `pages/models.py` -- ContentPage(BasePage, HeroMixin), IndexPage(BasePage, HeroMixin)
- [x] `forms/models.py` -- FormField(AbstractFormField) + FormPage(BasePage, AbstractEmailForm)
- [x] `templates/base_page.html` -- add `{% block hero %}` between header and content
- [x] Page templates (4 files in `templates/pages/`)
- [x] `templates/components/pagination.html`
- [x] Migrations for `home`, `pages`, `forms`
- [x] `wtrx_tags.page_as_card` template tag for IndexPage child card rendering
- [x] Tests for all 4 page types (home, pages, forms)
- [x] Agent code review
- [x] Human review + commit

Note: page models were later consolidated into `wtrx/` — see Phase 9 below.

### ✅ Phase 4: Navigation & Footer — COMPLETE

- [x] `navigation/header.html` -- logo, nav links, CTA button, mobile hamburger,
  language switcher (`components/language_switcher.html`)
- [x] `navigation/footer.html` -- nav sections, social links, copyright
- [x] `static_src/javascript/components/mobile-menu.js`
- [x] Wire up settings in templates
- [x] `{% trans %}` on all nav/footer UI strings
- [x] `wtrx_tags.py` -- `social_icon` tag + `social_platform_label` filter
- [x] `template` attribute added to all concrete page models
- [x] Fix `{# ... #}` multi-line comment in `hero.html` → `{% comment %}...{% endcomment %}`
- [x] Per-section navigation overrides (`NavigationOverrideBlock`,
  `NavigationSettings.resolved_for_page()`, `{% resolved_navigation %}`)
- [x] Regional label badge beside the logo for sub-regional sections
  (`regional_label`; Figma "Regional Nav" node 83:1815)
- [x] Nav interaction states (Figma nav node 1:965): navy hover, blue active
  underline via `nav_item_is_active`, `cursor-pointer` on nav buttons,
  logo brightness-filter hover matching the regional badge

### ✅ Phase 5: Frontend Build & Styling — COMPLETE (commit f56c74d)
- [x] `tailwind.config.js` (TW3) with full semantic token system (primary, secondary,
  accent, neutral + error, success, warning status tokens)
- [x] `@tailwindcss/typography` and `@tailwindcss/forms` plugins installed and registered
- [x] `static_src/css/main.css` with Tailwind directives and base layer customizations
  (heading font family, form focus ring)
- [x] JS delivery: `make build-js` copies `static_src/javascript/` to `static_compiled/js/`;
  `make build` and `make build-prod` run JS copy + CSS build; `base.html` loads
  JS via `<script type="module">`
- [x] `static_src/javascript/components/accordion.js` — accordion toggle with
  `data-accordion-toggle` / `data-accordion-content` / `aria-expanded`
- [x] `static_src/javascript/components/form-ajax.js` — AJAX form submission for
  FormPage (`[data-form-page]`) and SignupBlock wagtail_forms variant
  (`[data-signup-block]`); fetches form HTML, handles submit, shows thank-you on success
- [x] `main.js` updated to import and init Accordion + FormAjax components
- [x] Templates updated: `text-red-600` → `text-error-600`; Phase 5 comments removed;
  `signup_wagtail_forms_block.html` restructured with `<noscript>` fallback,
  `[data-form-container]`, and `[data-thank-you]` for form-ajax.js
- [x] `static_compiled/` rebuilt (CSS with typography/forms plugins + JS copied)
- [x] Responsive testing (deferred — templates already use responsive Tailwind utilities)
- [x] Style all block templates with semantic Tailwind utilities (done in Phase 4)
- [x] Style page templates, header, footer, hero (done in Phase 4)

### 🔄 Phase 6: Polish & Setup — IN PROGRESS
- [x] `wtrx/constants.py` -- shared constants (`RICHTEXT_FEATURES_FULL`,
  `RICHTEXT_FEATURES_INLINE`, `RICHTEXT_FEATURES_HERO`, `CHARFIELD_MAX_LENGTH`)
- [x] `wtrx/blocks/__init__.py` -- imports from `constants.py` instead of local defs
- [x] `wtrx/models.py` -- `HeroMixin.hero_copy` uses `RICHTEXT_FEATURES_HERO`
- [x] `pages/models.py`, `forms/models.py` -- use `RICHTEXT_FEATURES_INLINE`
- [x] `wtrx/wagtail_hooks.py` -- block visibility hooks (admin URL endpoint +
  `insert_global_admin_js`) that hide irrelevant block types based on
  IntegrationSettings at request time
- [x] `management/commands/setup_site.py` -- interactive setup command: prompts for
  site name, language, donation platform, signup platform; creates Site, HomePage,
  IntegrationSettings
- [x] `donate_block.html` -- fallback to `IntegrationSettings.donation_suggested_amounts`
  when block-level `override_amounts` is empty
- [x] `IntegrationSettings.donation_suggested_amounts_list` property for template iteration
- [x] Tests for constants, wagtail_hooks, setup_site command, site_settings
- [x] `management/commands/create_test_page.py` -- creates a `ContentPage`
  exercising every block type registered in `BodyStreamBlock`, in every
  meaningful configuration: both `ImageBlock` variants, `CardBlock` full and
  minimal, `CardGridBlock` at 3 and 4 cards (the 2x2 special case),
  `PersonCardBlock` full and minimal, `ButtonBlock` in all 3 styles plus an
  anchor link, `QuoteBlock` in both alignments, `FeaturePanelBlock` in both
  alignments across 3 fills, `CalloutBlock` / `SignupActionKitBlock`
  once per colour in `BACKGROUND_COLOR_CHOICES`, `DonateBlock` with and without
  overrides, the Action Network and ActionKit signups with and without a custom
  success message, and `SectionBlock` across every background, every padding and
  every content width. Opens with a typography reference (h1-h6 heading ramp,
  the full `--text-*` size ramp, and a rich text sample covering every
  `RICHTEXT_FEATURES_FULL` feature). Generates its own `IndexPage` (3 children)
  and `FormPage` (2 fields) as children so `PageCardsBlock` and
  `SignupWagtailFormsBlock` have real targets. Loads a real image from
  `fixtures/placeholder.png` for all image-bearing blocks
- [x] `fixtures/placeholder.png` -- committed placeholder image used by
  `create_test_page` for visual QA
- [x] `wtrx/tests/test_create_test_page.py` -- automated tests: command
  behaviour (slug, `--force`, DEBUG guard, missing site), block-coverage
  enforcement (every registered block and every palette colour is exercised;
  supporting pages created; `first_published_at` set on index children), and
  rendering (HTTP GET returns 200, the typography reference covers h1-h6, and
  each block type and variant produces expected output) -- 57 tests total
- [x] `video_block.html` -- fixed missing `{% load wagtailembeds_tags %}` (caused
  `TemplateSyntaxError: Invalid block tag 'embed'`)
- [x] `video_block.html` -- fixed YouTube iframe size: added Tailwind arbitrary
  variant `[&>iframe]:absolute [&>iframe]:inset-0 [&>iframe]:w-full [&>iframe]:h-full`
  to wrapper so the oEmbed-generated iframe fills the `aspect-video` container
- [x] Social icon display toggles: `FooterSettings.show_social_in_header` (default False),
  `FooterSettings.show_social_in_footer` (default True) — social icons rendered in header
  menu panel and/or footer based on these flags
- [x] Footer layout modes: `FooterSettings.layout` choice (columns/minimal) +
  `FooterSettings.minimal_links` StreamField — minimal layout is a single-row bar
  with logo, copyright, social icons, and inline links
- [x] Footer logo: `BrandingSEOSettings.logo` shown at top of columns-layout footer
  and left of minimal-layout footer when set
- [x] Anchor links in nav: `AnchorLinkBlock` added to NavigationSettings.primary_navigation,
  FooterColumnBlock.links, and FooterSettings.minimal_links; renders as `<a href="#anchor">`
- [x] Cookie settings footer link: `CookieSettingsLinkBlock` (text + fallback
  `policy_url`), added to `FooterSettings.minimal_links` and
  `FooterOverrideBlock.minimal_links` only. Renders with the `uc-cookie-link`
  marker class that the Usercentrics wrapper script
  (`usercentrics-consent.js`, see `wtrx/integrations/usercentrics.py`) already
  looks for: it intercepts the click and opens the Usercentrics preferences
  panel for a GDPR-applicable visitor, and otherwise leaves the link alone to
  follow `policy_url` normally
- [x] Collapsed desktop menu: `NavigationSettings.collapse_desktop_menu` (BooleanField,
  default False) — when True, desktop nav is hidden and hamburger is shown at all
  breakpoints; uses existing mobile-menu.js (no JS changes needed)
- [x] CTA anchor link: `NavigationSettings.cta_anchor` — CTA button can link to an
  anchor instead of a page or URL
- [x] ~~Transparent header on HomePage~~ — removed; the header is always solid
- [x] `wtr-*` CSS class hooks on all critical elements: `wtr-header`, `wtr-footer`,
  `wtr-hero`, `wtr-section`, `wtr-card`, `wtr-card-grid`, `wtr-callout`, `wtr-accordion`,
  `wtr-quote`, `wtr-donate`, `wtr-signup`, `wtr-social-links` — no default styles,
  pure theme override hooks
- [x] Block/settings label capitalization normalized to sentence case throughout
  `site_settings.py`
- [x] `SectionContentBlock` — extracted the inline tuple-list `StreamBlock` inside
  `SectionBlock` into a named declarative `StreamBlock` subclass. Fork sites can now
  subclass `SectionContentBlock` and override individual child blocks (e.g. swap
  `CardBlock` for a site-specific subclass) without duplicating the entire 17-entry
  block list. Migration-neutral: Wagtail's `deconstruct()` serializes both forms
  identically as `wagtail.blocks.StreamBlock`.
- [x] `CardBlock.icon` — optional `ImageChooserBlock` displayed beside the card
  heading. Rendered at 24x24px with `alt=""` (decorative). `card.html` template
  updated with conditional icon rendering. `create_test_page` and tests updated.
- [x] README `Customizing Blocks` section — documents the subclass-and-override
  pattern for fork sites, with a concrete example of adding a field to `CardBlock`
- [x] Block picker previews: `templates/wagtailcore/shared/block_preview.html`
  (global override that loads the compiled Tailwind bundle, and whose existence
  is what enables previews at all), `Meta.description` + `Meta.preview_value` on
  the blocks, `ContentPreviewMixin` sourcing previews from real site content, and
  `manage.py harvest_block_previews` to regenerate `wtrx/previews/block_previews.json`
- [x] `first_published_at` set by the WordPress importers, plus
  `manage.py backfill_first_published` for content imported before that
  (NULLs sort first under `DESC` in PostgreSQL, which broke `PageCardsBlock`)
- [x] Home hero donate banner: `HeroDonateFundraiseUpBlock`, HeroCTABlock's
  `donate_fundraiseup` choice (HomePage only). A band across the bottom of the
  hero panel with heading/copy beside an embedded Fundraise Up form, sharing
  `DonateFundraiseUpBlock`'s region geolocation and Advanced settings via
  `_fundraiseup_embed_context()` and `_fundraiseup_embed.html`; hidden from the
  picker while Fundraise Up is disabled
- [ ] `fixtures/demo.json` -- demo content (deferred)
- [ ] Verify settings panels work
- [ ] Verify AJAX form submission
- [ ] Verify ActBlue donation link generation
- [x] Verify Action Network widget embedding
- [ ] Verify IndexPage child page listing with pagination
- [x] Verify i18n: add a second language, translate a page, confirm language switcher works

---

### Phase 7: Tailwind CSS v4 Upgrade — COMPLETE (branch feature/tailwind-4)
- [x] Ran `npx @tailwindcss/upgrade` to migrate TW3 → TW4
- [x] `tailwind.config.js` deleted; all theme config migrated to `@theme {}` block in
  `static_src/css/theme.css` (split from `main.css` for cleaner client fork merges)
- [x] `@tailwind` directives replaced with `@import "tailwindcss"`
- [x] `@plugin` directives added for `@tailwindcss/typography` and `@tailwindcss/forms`
- [x] All color scales and font tokens migrated to CSS custom properties under `@theme {}`
  in `static_src/css/theme.css`; named `[data-theme]` presets (grassroots, solidarity)
  included for future CMS theme switcher
- [x] Compatibility `@layer base` block added for default border color
- [x] Utility renames applied in templates: `shadow-sm`→`shadow-xs`, `rounded`→`rounded-sm`,
  `outline-none`→`outline-hidden`, arbitrary variant syntax updated for TW4
- [x] Added `@tailwindcss/cli: ^4.2.2` to `package.json` devDependencies (separate CLI
  package required in TW4; `tailwindcss` alone no longer provides the binary)
- [x] Reverted all bad changes from the upgrade tool:
  - `'outline'` choice value in `BUTTON_STYLE_CHOICES` (tool confused it with CSS rename)
  - All migration files (tool corrupted frozen `block_lookup` dicts)
  - Docstring in `test_images.py` ("rounded to the nearest integer" mangled)
- [x] `npm run build` succeeds: `≈ tailwindcss v4.2.2 / Done in 132ms`
- [x] 189 Django tests pass
- [x] PLAN.md, AGENTS.md, README.md updated for TW4

### ✅ Phase 9: App Consolidation — COMPLETE (branch feature/consolidate-apps)

Consolidated the four thin Django apps (`home`, `pages`, `forms`, `search`) into `wtrx/`
so the entire reusable platform lives in one self-contained app, making it easier to
rebase forks and eventually extract `wtrx/` to a pip package.

- [x] `wtrx/models.py` -- added `HomePage`, `ContentPage`, `IndexPage`, `FormField`,
  `FormPage`, `ITEMS_PER_PAGE` constant; updated all `parent_page_types`/`subpage_types`
  strings to `"wagtail_wtr_wtrx.*"` (later updated to `"wtrx.*"` in Phase 10)
- [x] `wtrx/views.py` -- new file; `search()` view moved from `search/views.py`
- [x] `wtrx/blocks/__init__.py` -- updated `page_type` reference to `"wagtail_wtr_wtrx.FormPage"`
- [x] `urls.py` -- search view imported from `wtrx` instead of `search`
- [x] `settings/base.py` -- removed `wagtail_wtr.home`, `.pages`, `.forms`, `.search`
  from `INSTALLED_APPS`; only `wagtail_wtr.wtrx` remains (later updated to `wtrx` in Phase 10)
- [x] Management commands updated: deferred `HomePage`/`ContentPage` imports now point to `wtrx.models`
- [x] Test files: `test_pages.py`, `test_forms.py`, `test_search.py` consolidated into
  `wtrx/tests/`; stale imports in `test_create_test_page.py` and `test_setup_site.py` fixed
- [x] Deleted `wagtail_wtr/home/`, `wagtail_wtr/pages/`, `wagtail_wtr/forms/`, `wagtail_wtr/search/`
- [x] Deleted `wagtail_wtr/users/`; removed `AUTH_USER_MODEL` override; Django's built-in
  `auth.User` is now used directly (same approach as CodeRed CMS)
- [x] Migrations reset: deleted old `0001`–`0003`, regenerated fresh `0001_initial.py`
  covering all 12 models (including page models previously split across 3 migration lineages)
- [x] 234 tests pass on fresh DB
- [x] `AGENTS.md` updated: repo structure tree, Architecture Rules 1 and 8
- [x] `README.md` updated: what-to-customize table, don't-edit table
- [x] `PLAN.md` updated: directory tree, Key Design Decisions table, Phase 3 note, this entry
- [x] Agent code review
- [x] Human review + commit

### ✅ Phase 10: Move wtrx/ to Repo Root — COMPLETE

Moved `wagtail_wtr/wtrx/` to `wtrx/` at the repo root (sibling to `wagtail_wtr/`),
matching the CodeRed CMS pattern where the reusable app is a top-level package
separate from the project config package.

- [x] `git mv wagtail_wtr/wtrx wtrx` — move the directory
- [x] `wtrx/apps.py` -- `name = "wtrx"`, `label = "wtrx"` (was `wagtail_wtr.wtrx` / `wagtail_wtr_wtrx`)
- [x] `wagtail_wtr/settings/base.py` -- `INSTALLED_APPS`: `"wtrx"` (was `"wagtail_wtr.wtrx"`)
- [x] `wagtail_wtr/settings/base.py` -- `WAGTAILIMAGES_IMAGE_MODEL`: `"wtrx.CustomImage"`
- [x] `wagtail_wtr/urls.py` -- import from `wtrx` (was `wagtail_wtr.wtrx`)
- [x] `wtrx/blocks/__init__.py` -- absolute import from `wtrx.constants`
- [x] `wtrx/blocks/__init__.py` -- `page_type="wtrx.FormPage"` (was `"wagtail_wtr_wtrx.FormPage"`)
- [x] `wtrx/wagtail_hooks.py` -- deferred import from `wtrx.site_settings`
- [x] `wtrx/templatetags/wtrx_tags.py` -- import from `wtrx.site_settings`
- [x] `wtrx/management/commands/setup_site.py` -- deferred imports from `wtrx.models` / `wtrx.site_settings`
- [x] `wtrx/management/commands/create_test_page.py` -- deferred imports from `wtrx.images` / `wtrx.models`
- [x] `wtrx/models.py` -- all `parent_page_types`/`subpage_types` strings updated to `"wtrx.*"`
- [x] Templates (5 files) -- `settings.wagtail_wtr_wtrx.X` → `settings.wtrx.X`
- [x] Test files (10 files) -- imports updated from `wagtail_wtr.wtrx.*` → `wtrx.*`
- [x] Migrations reset: deleted `0001_initial.py`, regenerated fresh `0001_initial.py`
- [x] `Makefile` -- `test` target: `python manage.py test wtrx wagtail_wtr`
- [x] `AGENTS.md`, `README.md`, `PLAN.md` updated
- [x] 235 tests pass

### ✅ Phase 11: CDN Cache Invalidation — COMPLETE

Provider-agnostic cache invalidation built into `wtrx/`. Designed around the
"support but don't depend on" principle — everything works normally when no CDN
is configured.

- [x] `wagtail.contrib.frontend_cache` added to `INSTALLED_APPS` in `base.py`
  (handles per-URL purge on page publish/unpublish automatically)
- [x] `production.py` — conditional `WAGTAILFRONTENDCACHE` block: if
  `CLOUDFLARE_BEARER_TOKEN` and `CLOUDFLARE_ZONE_ID` env vars are both present,
  configures the Cloudflare backend; otherwise leaves `WAGTAILFRONTENDCACHE` unset
  (no-op for all cache code)
- [x] `wtrx/cache.py` — provider-agnostic `purge_all()` and `purge_page_with_related()`:
  - `PURGE_ALL_HANDLERS` dict maps backend class paths to handler functions (adding a
    new CDN = add one entry)
  - `_purge_all_cloudflare()` calls `POST /zones/{zone_id}/purge_cache` with
    `{"purge_everything": true}`; supports both Bearer-token and legacy Email+API-key auth
  - `_purge_all_fallback()` purges all live page URLs via `PurgeBatch` for backends
    that have no single-call purge-all API
  - `purge_all()` reads `WAGTAILFRONTENDCACHE`, dispatches per backend, silent no-op
    when unconfigured
  - `purge_page_with_related(page)` purges a page and its parent if the parent is an
    `IndexPage`; silent no-op when unconfigured
- [x] `wtrx/signals.py` — signal handlers and `connect_signals()`:
  - `on_settings_saved` connected to `post_save` for every `BaseSiteSetting` model in
    wtrx (discovered from the app registry, so new settings models are covered
    automatically); calls `purge_all()` because header/footer affects every page
  - Every purge is deferred with `transaction.on_commit()` so the CDN can't re-cache
    pre-commit content
  - `on_page_published` connected to Wagtail's `page_published` signal; calls
    `purge_page_with_related()` to also refresh parent index listings
  - Signal connection deferred inside `connect_signals()` to avoid
    `AppRegistryNotReady` errors
- [x] `wtrx/apps.py` — `WtrxConfig.ready()` calls `connect_signals()` from
  `wtrx.signals`
- [x] `wtrx/edge_cache.py` — `EdgeCacheMiddleware` marks anonymous page views cacheable by the CDN
  (`s-maxage` from `WTRX_EDGE_CACHE_SECONDS`); `/actionkit-signup/` is CSRF-exempt so pages set no cookie
- [x] `wtrx/tests/test_cache.py` — 21 tests:
  - `purge_all()` no-ops silently when not configured
  - Cloudflare API called with correct payload + auth when configured
  - Bearer-token and legacy Email+API-key auth paths tested
  - Graceful handling of missing ZONEID, missing credentials, HTTP errors, network exceptions
  - Registry dispatch routes correctly to CF handler and fallback handler
  - `on_settings_saved` fires `purge_all` for each of the 5 settings models
  - `purge_page_with_related` purges parent IndexPage when applicable
  - `purge_page_with_related` is a no-op when not configured
  - Does not raise when page has no parent
- [x] `README.md` — Cloudflare configuration section under Deployment: zone ID
  location, how to create an API token, how the two purge modes work, rate limits,
  silent no-op behavior
- [x] `AGENTS.md` — pitfall added for `WAGTAILFRONTENDCACHE` env vars and
  `cached_property` vs method call (`.specific` not `.specific()`)
- [x] 256 tests pass

---

### Phase 12: Hosting Strategy — ✅ COMPLETE

Deployed wagtail-wtr sites to Render via Docker runtime with PostgreSQL.

- [x] Render as primary hosting target (Docker runtime)
- [x] AWS S3 storage: `django-storages[s3]` + `wagtail-storages` wired up in
  `production.py` — both media (`media/` prefix) and static files (`static/`
  prefix) served from S3 when `AWS_STORAGE_BUCKET_NAME` is set;
  `wtrx.storage_backends.S3ManifestStaticStorage` provides content-hash
  cache-busting for static assets
- [x] WhiteNoise fallback: when S3 is not configured, static files served from
  the container via WhiteNoise (middleware inserted conditionally in production.py)
- [x] `render.yaml` Blueprint — auto-provisions PostgreSQL, generates `SECRET_KEY`,
  declares all optional env vars (`sync: false`) for S3, SMTP, Cloudflare;
  `preDeployCommand` runs `collectstatic` before the container takes traffic;
  `port: 8000` and `PORT` env var align Render's router with gunicorn
- [x] `bin/start.sh` container entrypoint: runs `migrate --noinput`; runs
  `collectstatic` on WhiteNoise path (skips on S3 path, already done by
  preDeployCommand); starts gunicorn bound to `$PORT`
- [x] `/_health/` endpoint for zero-downtime deploy health checks
- [x] Dockerfile: two-stage build (Node → CSS/JS/fonts/images, Python → app);
  `--chown=app:app` on COPY layers; gunicorn user gets `--home /tmp` to avoid
  permission errors; collectstatic removed from build time (runs at deploy/startup
  instead so real AWS credentials are available)
- [x] `static_compiled/` removed from git — built fresh at deploy time in Docker
  Stage 1; `static_src/fonts/` is the canonical home for font source files;
  `static_src/images/` is the canonical home for static UI images
- [x] `make build-images` target — copies `static_src/images/` to
  `static_compiled/images/`; called automatically by `make build` and `make build-prod`
- [x] `make build-fonts` fixed — now uses `cp -r fonts/*` (not `fonts/`) to
  prevent double-nesting (`static_compiled/fonts/fonts/`)
- [x] `bin/provision.sh` + `make provision` — creates S3 bucket and scoped IAM
  user for a new environment; outputs credentials ready to paste into Render
- [x] `.env.example` documenting all required and optional env vars

### Phase 13: ADR Documentation — NOT STARTED

Create an Architecture Decision Record (ADR) log documenting the key decisions
made in the platform. This helps onboard new developers and provides rationale
for future maintainers.

- [ ] Choose ADR format (Nygard-style `docs/adr/NNNN-title.md` is conventional)
- [ ] Document the upstream/fork strategy (why fork over subpackage)
- [ ] Document the `wtrx/` extraction roadmap (CodeRed CMS pattern)
- [ ] Document the Tailwind v4 token system and why no `tailwind.config.js`
- [ ] Document the "no custom User model" decision
- [ ] Document the "no DB access at import time" constraint and how it's enforced

### Phase 14: SMTP & Provisioning Automation — ✅ COMPLETE

- [x] SMTP: env-var-driven config in `production.py` — compatible with Mailgun,
  AWS SES, Postmark, or any SMTP provider; falls back to console backend when
  `EMAIL_HOST` is unset
- [x] `.env.example` with all required and optional production env vars
- [x] `bin/provision.sh` — profile-based script: uses a configured AWS CLI profile
  (`--profile` flag, defaults to `default`), verifies the profile exists and
  credentials are valid before proceeding, displays the AWS account ID and
  authenticated identity in the confirmation prompt so the user can verify the
  right account is targeted. Creates S3 bucket (`<site>-wagtail-wtr-<env>`), IAM
  user (`<site>-wagtail-wtr-<env>`) with an inline policy scoped to that bucket
  only, and prints the four env vars to paste into the Render dashboard. Idempotent
  (skips already-created resources). Validates bucket name ≤ 63 chars and SITE
  against S3 naming rules. Handles the `us-east-1` `create-bucket` quirk. Required
  admin IAM permissions documented in script header and README.
- [x] `make provision SITE=mysite ENV=production` target in `Makefile`
- [x] README.md updated: automated provisioning instructions, required IAM policy
  JSON, manual setup fallback
- [ ] `make env-template` target (superseded by `.env.example` — removed from plan)

---

The goal is to catch regressions in block rendering automatically — both at the
HTML level (existing) and at the pixel level (visual regression).

#### 7a: Keep the test page in sync with blocks

- `create_test_page.py` is the single source of truth for test content. Every
  time a block is added, removed, or has fields changed, the command must be
  updated to include realistic sample data for that block.
- `make test-page` always runs with `--force` so it reflects the latest block
  definitions.
- Convention: when a new block is added to `BodyStreamBlock`, a corresponding
  `_<block_name>_block()` factory function must be added to `create_test_page.py`
  and referenced from `_content_blocks()` (or `_section_blocks()` for anything
  worth exercising inside a `SectionBlock`). A test in `test_create_test_page.py`
  must assert that the block's key content string appears in the rendered response.
- Enforcement, not just convention: `TestCreateTestPageCoverage` asserts that
  every block name registered in `BodyStreamBlock` appears in the generated
  page, and that every colour in `BACKGROUND_COLOR_CHOICES` is exercised as a
  section background, a callout colour, a hero banner colour and an ActionKit
  signup background. Adding a block or a palette entry without updating the
  command fails the suite. The command itself also raises a `CommandError` if
  `BACKGROUND_COLOR_CHOICES` no longer matches its own `_BACKGROUND_KEYS`, and
  prints a coverage line (`25/25 block types covered`) on every run.
- The page opens with a typography reference before any block: the full heading
  ramp (h1-h6) rendered inside the real `.wtr-text-block prose` container, the
  complete `--text-*` size ramp labelled with the utility and pixel size that
  produces each step, and a rich text sample using every feature
  `RICHTEXT_FEATURES_FULL` offers. h1/h5/h6 are not reachable from the editor
  and are shown for comparison only.
- Blocks needing a real page to point at (`PageCardsBlock` needs an index page,
  `SignupWagtailFormsBlock` needs a `FormPage`) get one generated as a child of
  the test page, so the fixture is self-contained and `--force` cleans up the
  whole tree in one delete.
- CI gate: `make test` already covers `test_create_test_page.py`. This ensures
  the test page renders without errors on every push.

#### 7b: Visual regression testing with Playwright

Planned tooling: **Playwright** (`playwright` Python package) with
**pytest-playwright**.

Workflow:
1. `make visual-baseline` — start dev server, run `create_test_page --force`,
   capture full-page screenshots of `/test-blocks/` at three viewports
   (mobile 390 px, tablet 768 px, desktop 1280 px). Store PNGs in
   `tests/visual/baselines/`.
2. `make visual-test` — same capture, then pixel-diff each screenshot against
   the stored baseline using Playwright's `expect(page).to_have_screenshot()`.
   Fail if any diff exceeds a configurable threshold (e.g., 0.1 % of pixels).
3. `make visual-update` — overwrite baselines after an intentional design change.

Key decisions to make when implementing:
- **Baseline storage**: commit baseline PNGs to the repo (small, deterministic)
  or store them in CI artifacts only. Committing is simpler for a small project.
- **Font rendering**: use a fixed font stack in the test environment or disable
  web fonts to avoid cross-platform pixel drift.
- **Flaky areas**: mask dynamic content (timestamps, Action Network widget,
  YouTube embeds) using Playwright's `mask` option.
- **CI integration**: run `visual-test` on pull requests; fail the PR if diffs
  exceed threshold. The `visual-update` target is only run manually.

Implementation steps (when ready):
- [ ] Add `playwright`, `pytest-playwright` to `[dev]` extras in `pyproject.toml`
- [ ] `playwright install chromium` (add to `make venv` or a separate `make playwright-install`)
- [ ] `tests/visual/conftest.py` -- shared fixtures (base URL, viewport sizes, page setup)
- [ ] `tests/visual/test_block_test_page.py` -- screenshot + diff tests per viewport
- [ ] `tests/visual/baselines/` -- initial baseline PNGs (generated by `make visual-baseline`)
- [ ] `Makefile` targets: `visual-baseline`, `visual-test`, `visual-update`
- [ ] CI step (GitHub Actions): run `make visual-test` after `make test`

---

### Phase 15: CI, Automated Testing & Linting — NOT STARTED

Ensure contributors (and forks) cannot silently break conventions, upstream
compatibility, or code quality. The goal is a green-CI gate on every PR.

#### 15a: GitHub Actions workflow

- [ ] `.github/workflows/ci.yml` — triggered on `push` and `pull_request` to
  `main`. Jobs:
  - **lint** — `ruff check .` + `ruff format --check .` (or `flake8` + `black`)
  - **test** — `python manage.py test wtrx wagtail_wtr` against a matrix of
    supported Python versions (3.11, 3.12)
  - **migrations check** — `python manage.py migrate --check` + `python manage.py
    makemigrations --check --dry-run` to catch missing or unapplied migrations
  - **build** — `make build-prod` to verify CSS/JS compiles cleanly
- [ ] Add `pyproject.toml` config for `ruff` (line-length 119, import ordering
  matching AGENTS.md conventions, Django/Wagtail-aware rules)
- [ ] Add `pyproject.toml` config for `mypy` or skip for now (models/blocks don't
  require type hints per AGENTS.md; revisit when extracting `wtrx/` as a package)

#### 15b: Pre-commit hooks

- [ ] `.pre-commit-config.yaml` with:
  - `ruff` (lint + format)
  - `check-merge-conflict`, `end-of-file-fixer`, `trailing-whitespace`
  - `python manage.py makemigrations --check` (fail if model changes have no migration)
- [ ] Document `pre-commit install` in `README.md` and `Makefile` (`make install-hooks`)

#### 15c: Fork compatibility test

A lightweight smoke test to verify that a fork that subclasses `wtrx/` models
does not break silently when upstream changes are merged.

- [ ] `wtrx/tests/test_fork_compat.py` — asserts that all concrete page models
  have a `template` attribute, all `BodyStreamBlock` children have `icon` and
  `template` in their `Meta`, and all settings models are registered with
  `@register_setting`
- [ ] Run as part of the normal `make test` suite (no separate step needed)

#### 15d: Linting conventions enforcement

- [ ] Add `ruff` rules to enforce AGENTS.md conventions automatically:
  - `I` (isort) — import ordering (stdlib → django → wagtail → third-party → local)
  - `UP` (pyupgrade) — modern Python syntax
  - `DJ` (flake8-django) — Django-specific gotchas
  - `TID252` — ban relative imports from `wtrx/` (enforce `from wtrx.x import y`)
- [ ] `make lint` target in `Makefile` that runs `ruff check . && ruff format --check .`
- [ ] `make lint-fix` target that runs `ruff check --fix . && ruff format .`

---

## Future (Documented, Not Built)

- **Donation platforms**: Action Network, Action Kit, PayPal, Stripe
- **Signup platforms**: Action Kit
- **Inline Action Network forms via API** (currently uses their JS widget)
- **Dark mode**
- **Multi-site / multi-tenancy**
- **pip extraction of wtrx/ package** (`wagtail-wtrx` on PyPI, following CodeRed CMS pattern)
- **Theme switching** (multiple built-in themes)
- **Additional blocks**: Stats, Events, Logo showcase, Countdown, Social links block
- **Additional pages**: event listing

---

## Reference Repos

These were analyzed during planning:

- **[wagtail/bakerydemo](https://github.com/wagtail/bakerydemo)** -- Official Wagtail
  patterns: multi-app structure, split settings, Docker, snippets.
- **[coderedcorp/coderedcms](https://github.com/coderedcorp/coderedcms)** -- Primary
  reference for the eventual `wagtail-wtrx` pip extraction pattern. Concrete base
  page models, project template embedded in package, CodeRed CMS architecture.
- **[torchbox/torchbox.com](https://github.com/torchbox/torchbox.com)** -- Production
   Wagtail site with Tailwind, poetry, Docker.
- **websites-for-all** (With the Ranks' previous project, cloned in `websites-for-all/`
  for reference) -- Carried forward feature set, redesigned architecture.

---

### Phase 16: Static Image Optimization — NOT STARTED

Static UI images (textures, icons, illustrations) live in `static_src/images/` and are
copied verbatim to `static_compiled/images/` by `make build-images` (called by `make build`
and Docker Stage 1). Currently there is no optimization step — files are copied as-is.

#### Goal

Automatically compress and convert static images at build time so that browsers receive
the smallest possible file without manual effort.

#### Implementation plan

- [ ] **Add `sharp-cli` (or similar) as a dev dependency** — Node-based, runs in the same
  environment as the Tailwind build. Alternatives: `imagemin-cli`, `squoosh-cli`.
  Prefer `sharp` because it is actively maintained and handles PNG → WebP/AVIF conversion.

- [ ] **Update `build-images` Make target** to run optimization after the copy:
  ```makefile
  build-images:
      mkdir -p static_compiled/images
      rm -rf static_compiled/images/*
      cp -r static_src/images/* static_compiled/images/
      npx sharp-cli --input "static_compiled/images/**/*.png" \
          --output static_compiled/images/ \
          --format webp --quality 80
  ```
  Keep the original PNGs as fallbacks. Emit companion `.webp` files alongside them.

- [ ] **Template usage** — where `noise.png` is referenced in CSS via
  `url("../images/noise.png")`, the PNG remains the reference (universal browser support
  for PNG is guaranteed). The `.webp` output is intended for `<picture>` / `<img>`
  elements in templates, not CSS `background-image`.

- [ ] **Dockerfile Stage 1** — no change needed; `cp -r static_src/images/. static_compiled/images`
  already runs before collectstatic. The optimization step runs as part of `npm run build:prod`,
  or add a separate `RUN npx sharp-cli ...` step in Stage 1 after the copy.

- [ ] **`.gitignore`** — `static_compiled/images/` is already gitignored. No change needed.

- [ ] **AGENTS.md** — update build commands section to document the optimization step
  and note that `.webp` outputs are generated automatically at build time.

#### Notes

- `noise.png` is a small tiled texture (~a few KB) — optimization saves little here, but
  the infrastructure is worth having for larger illustrations added in future.
- PNG → WebP conversion at quality 80 typically saves 25-40% on photographic images and
  50%+ on large PNGs without perceptible quality loss.
- AVIF offers better compression but browser support is slightly lower; add as a future
  enhancement once `sharp-cli` WebP output is proven out.

---

### Phase 17: Fix collectstatic Pipeline (S3 path) — NOT STARTED

When `AWS_STORAGE_BUCKET_NAME` is set, `bin/start.sh` intentionally skips
`collectstatic`, relying entirely on `render.yaml`'s `preDeployCommand`. However,
`preDeployCommand` output does not appear in Render's runtime deploy logs and has
not been confirmed to run reliably. As a result, CSS and other static asset changes
do not reach S3 on deploy, and the old files continue to be served.

**Current workaround**: manually run `python manage.py collectstatic --noinput`
via Render's Shell tab after any deploy that changes static assets.

**Investigation / fix tasks**:

- [ ] Confirm whether `preDeployCommand` is running: check Render's event/audit
  logs (separate from the runtime log stream) or add a sentinel file to S3 to
  verify the command executed
- [ ] Evaluate whether to always run `collectstatic` in `bin/start.sh` regardless
  of `AWS_STORAGE_BUCKET_NAME` — this was attempted in a previous commit and
  reverted; assess the health-check timing impact (does gunicorn start before
  collectstatic finishes? does Render's health check fail?)
- [ ] If `preDeployCommand` is confirmed working but slow, evaluate running
  `collectstatic` in both places (idempotent, harmless duplicate)
- [ ] Update `bin/start.sh`, `render.yaml`, `README.md`, and `AGENTS.md` once
  the correct approach is determined; remove the TODO comment and workaround note
- [ ] Document the resolution in this phase entry

---

### Phase 18: Multilingual Language Sites — ✅ COMPLETE (branch feature/multilingual-language-sites)

350.org's country sites (`/brasil/`, `/france/`, `/germany/`, `/indonesia/`)
become real Wagtail language trees — one page tree per language under Root —
rather than English subtrees under Home. Wagtail's own model throughout:
`WAGTAIL_I18N_ENABLED = True`, `LocaleMiddleware`, and a single `Site` serving
every language — `Site.get_site_root_paths()` emits one root path per
translation of the site root, so a language needs no extra `Site` row and no
extra domain. (A `Site` is matched by hostname and port only, never by path,
which is why an extra domain remains the only way to give a region its own
root URL and its own per-Site settings rows.)

- [x] **Language is the only axis that changes the URL.** An English-language
  *region* (`/canada/`, `/australia/`) stays an ordinary section under the
  English Home with its own navigation/footer overrides — it is not a locale.
- [x] **Country-addressed URLs** (`wtrx/i18n.py`): Django ties a tree's prefix
  to its language code, so the French site would serve at `/fr-fr/`.
  `WTRX_LANGUAGE_URL_PREFIXES` maps each code to a path segment instead,
  giving one rule — a country site takes the country slug (`pt-br` →
  `/brasil`), a translation of that site nests under it (`en-br` →
  `/brasil/en`), a global language with no country site keeps its own code
  (`es` → `/es`), and English stays unprefixed. The country sites therefore
  keep the URLs they already publish instead of moving behind redirects.
  Both halves are required and both subclass Django rather than reimplement
  it: `NamedLocalePrefixPattern` (what `reverse()` writes and the resolver
  strips — `is_language_prefix_patterns_used()` finds i18n URLs by
  `isinstance`) and `NamedPrefixLocaleMiddleware` (Django's
  `get_language_from_path()` matches the first segment against language
  *codes*, so `/france/` would otherwise mean nothing to it).
  Multi-segment prefixes are load-bearing, not decorative: a country slug
  carries no language segment of its own, so `brasil` and `brasil/en` are both
  mapped and `language_from_url_prefix()` sorts longest-first to keep the two
  trees apart. A mapped language is reachable *only* at its prefix, so each
  tree has one canonical URL, and a prefix whose language has no `Locale` row
  does not resolve — so a mapping can be added ahead of the conversion.
- [x] **Offering a language and creating it are separate steps.**
  `WAGTAIL_CONTENT_LANGUAGES` lists every language any 350 site might need so
  it can be picked in the admin without a deploy;
  `manage.py bootstrap_locales` names the ones to actually create (`--all`
  exists but is not the default). A stray `Locale` is not free: it appears in
  every "translate into" menu and its FKs are `on_delete=PROTECT`.
- [x] **A country translation needs its own language code**, because one
  locale maps to exactly one URL prefix: `/brasil/en` cannot be served by the
  global `en` locale, which already owns `/`. Brazilian English is `en-br`, a
  separate code and a separate tree. Codes read `language-country`, matching
  the order of the URL segments (`es-fr` → `/france/es`), and labels follow
  (`Spanish - France`) below the settings list's `# Countries` comment.
  A language with one home keeps its plain code whatever its URL: `de` serves
  at `/germany/` and would only need a `de-de` if Germany gained a second
  language. Portuguese has only Brazil, so `pt` is not offered — but
  `locale/pt/` stays, because a country code falls back to its base language's
  catalogue for UI chrome.
- [x] **`manage.py convert_section_to_locale`** turns an existing English
  section into a language tree: moves the section root to Root level, retags
  every descendant to the target locale, and makes the root a translation of
  the site root (without which the tree has no URL at all). None of it is
  doable in the admin — `Page.locale` is `editable=False` and
  `Page.can_move_to()` refuses a parent in another locale. Per-page permanent
  redirects are built afterwards from URLs captured before the first write,
  and skipped where the URL is unchanged (a section whose slug already matches
  its mapped prefix, e.g. `/brasil/` for `pt-br`, moves invisibly).
  Deliberately *not* wagtail-localize's "Translate this page": nothing is
  duplicated and no `TranslationSource` is created.
- [x] **`wagtail.locales`, not `wagtail_localize.locales`** — the fork's only
  addition is a "Synchronise content from another locale" panel that mirrors
  one tree into another as alias pages, which would spray the English tree
  into an independent country site. It also ships pre-rework admin templates.
- [x] **`IdentifierBlock`** (`wtrx/blocks/__init__.py`): wagtail-localize
  extracts every `CharBlock`/`TextBlock`/`RichTextBlock` as translatable, which
  would hand an ActionKit `short_form_id`, an `anchor_id` or a Fundraise Up
  `element_id_*` to a translator and get back a form that no longer resolves.
  Opts out via wagtail-localize's own `get_translatable_segments()` /
  `restore_translated_segments()` pair. `slug` stays translatable — that is
  what produces `/brasil/sobre-nos/`.
- [x] **Preview renders in the page's language**: preview is requested from an
  admin URL outside `i18n_patterns`, and `Page.serve_preview()` never touches
  the active translation, so `BasePage.serve_preview()` wraps it in
  `translation.override()` and forces the `TemplateResponse` to render inside
  that block (it renders lazily otherwise).
- [x] **Language switcher built, then deliberately left unrendered** — both
  includes removed from `header.html`; the template and tag stay, so it is one
  line to restore. `hreflang` alternates in `<head>` are separate and still
  emitted. It is links, not `set_language` — `language_links`
  (`wtrx_tags.py`) resolves each language through the page's real translations
  and falls back to that language's home page, omitting a language with
  neither. `page_translation_alternates` is the stricter `<head>` sibling:
  hreflang alternates only for genuinely linked pages, plus `x-default`.
- [x] **UI catalogues** for pt, es, fr, de and id (`make messages`,
  `make compile-messages`). Two catalogue roots: `locale/` for `templates/`
  and `wagtail_wtr/`, `wtrx/locale/` for the app. Built for the languages in
  use rather than the languages on offer (`--locale=` derived from the
  directories under `locale/`), or each offered language would gain ~600 empty
  strings. `.po` committed, `.mo` gitignored and compiled in the Dockerfile
  (which pins `DJANGO_SETTINGS_MODULE=wagtail_wtr.settings.base` so the build
  never needs runtime secrets).
- [x] `wtrx/tests/test_i18n.py` asserts resolving *and* reversing in both
  directions, so a Django upgrade that changes the non-public
  `LocalePrefixPattern` fails the suite rather than the site; it also asserts
  the identifier-field exclusions against the real wagtail-localize extractor.
- [x] **Production migration rehearsed against a restored prod database.**
  Five English country subtrees become language trees: `canada` → `en-ca` (43
  pages), `brasil` → `pt-br` (885), `france` → `fr-fr` (362), `indonesia` →
  `id` (1423), `germany` → `de` (234). Every slug already matches its mapped
  prefix, so all 2,947 pages change locale with **no URL change and no
  redirects**. Rehearsal confirmed no search reindex is needed (database
  backend filters `locale_id`/`path` on live columns), navigation and footer
  overrides follow their `root_page` reference from depth 3 to depth 2
  untouched, and page IDs are stable so internal links survive. Runbook in
  `README.md` ("Migrating the country sites"). Deploy order is load-bearing:
  the prefix map must be live *before* conversion, or the trees land at
  `/pt-br/`, `/de/` and need real redirects to undo.
  The rehearsal also caught a reporting bug — `convert_section_to_locale`
  printed the destination as `/{language_code}/` rather than the mapped
  prefix, which would have told an operator that 2,947 URLs were about to move
  when none were. Fixed, plus a `URLs:` line stating which case the run is in,
  both covered by tests.
- [x] `AGENTS.md` pitfalls #65–#76, `README.md` "Languages", this entry

### Phase 19: Per-site brand colors — ✅ COMPLETE

- [x] `ThemeSettings` (Settings > Brand colors): five optional hex fields,
  migration `0105_theme_settings`.
- [x] `wtrx/theme.py`: normalization, a 50–950 ramp derived from one base
  color (calibrated against the hand-tuned 350 Blue ramp), WCAG contrast.
- [x] `:root` override rendered after `main.css` in `wtrx/base.html` and the
  block-preview template; only validated `#rrggbb` ever reaches it.
- [x] `--color-light-grey` token so the Light grey fill can change without
  moving the neutral ramp.
- [x] Cache purge on save comes free from `connect_signals()`' discovery of
  every `BaseSiteSetting`.
- [x] `wtrx/tests/test_theme.py`; `AGENTS.md` pitfall #101.
- [x] "Alternate light" background (`alt-light`, `--color-alt-light`), a
  second light fill with dark text, configurable alongside the others.
- [x] Per-site dropdown labels and hiding for background colours and button
  styles (`PaletteSelect`), migration `0106`.
- [x] Settings fields renamed to role names (Primary CTA, Secondary CTA /
  Dark accent colour, ...) with no brand colour names.

### Phase 20: RSS feeds — ✅ COMPLETE

- [x] `Blogs` (media index) gains `RoutablePageMixin` and a `feed/` route;
  `wtrx/feeds.py`'s `BlogsFeed` lists `get_listing_queryset()`'s newest 20
  posts. `wagtail.contrib.routable_page` added to `INSTALLED_APPS`; no
  migration.
- [x] RSS autodiscovery `<link>` in `base.html` on media index pages and posts.
- [x] Publishing a post purges its index listing and feed
  (`purge_page_with_related()`, `Blogs.get_cached_paths()`).
- [x] `<media:content>` preview image per item (share image, else card image,
  else the site default share image).
- [x] " - Press releases" added to press release feeds' titles, by page slug
  (`WTRX_FEED_TITLE_SUFFIXES`).
- [x] Per-language feed titles (`WTRX_FEED_TITLES`) and a published-after cut-off
  (`WTRX_FEED_PUBLISHED_AFTER`, 8 Oct 2026) so posts from the WordPress feeds
  don't reappear as duplicates.
- [x] `<managingEditor>` on the English blog feed (`WTRX_FEED_MANAGING_EDITORS`),
  so FeedBurner will transfer the feed's ownership.
- [x] `wtrx/tests/test_feeds.py`; `AGENTS.md` pitfall #102.
