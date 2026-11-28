# Changelog

All notable changes to **Pulse** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Versioning note: the GUI and the PowerShell core share ONE version, read
from the `VERSION` file at the repo root. `APP_VERSION` in
`src/frontend/main.py` is `version.VERSION` (which reads that file), and
`$Script:ScriptVersion` in `src/backend/core.ps1` is a fallback literal the
same file overrides at startup; the installer and the PyInstaller spec quote
it too. They were genuinely independent once, and this note still said so
long after `VERSION` had become the single source.

---

## [Unreleased]

### Fixed
- **Module titles were cut off on narrow windows.** At common widths the page
  header trimmed titles such as "Maintenance & Security". The search box,
  filter and counters now move to their own row when they do not fit beside
  the title.
- **Crash while shutting down on PySide6 6.12.0.** After a fully green test
  run the process sometimes aborted (exit code `0xC0000409`) inside
  `PySide::destroyQCoreApplication`. CI and release builds installed 6.12.0
  because the requirement allowed any 6.x, so it is now capped below 6.12.

## [10.18.1] — 2026-10-10

### Fixed — a full repository audit, triggered by a direct question
A pass over every tracked file (byte-identical duplicates, case
collisions, orphaned modules, unused imports, requirements duplicates,
backend function-name uniqueness) came back clean except for the
following, all real and all fixed here:

- **Thirty dead translation entries in `i18n_catalog.py`.** `TITLES` and
  `DESCRIPTIONS` are flat `dict[str, str]` literals keyed on the English
  source text, built up incrementally across many feature passes. Python
  dict literals silently keep only the *last* value for a repeated key,
  so wherever a later pass reused an English phrase an earlier pass had
  already translated, the earlier entry became dead code — syntactically
  present, visually plausible, and never once reached at runtime. One
  concrete example: *"Dead folders, duplicates, malformed entries and
  shadowed toolchains — reported, nothing changed."* had two different
  Arabic translations on file, 700 lines apart; editing the first one —
  the one a reader finds first — would have changed nothing the app ever
  shows. Removed the shadowed earlier occurrence in each of the 30 pairs,
  keeping whichever entry is actually live today, so this is a pure
  dead-code deletion with zero effect on any string the app renders.
- **Three unused imports**, pre-existing: `theme.py`'s `import math` (no
  call anywhere in the module) and one of `nativeicons.py`'s two
  `ctypes.POINTER`/`ctypes.c_void_p` imports (the other call site
  genuinely uses both; this one uses neither), plus one redundant
  f-string prefix with no interpolation inside it.
- **`core.ps1`'s own module-map comment was four modules stale.** The
  loader itself is a wildcard dot-source, so `14-Inspectors`/
  `15-Network`/`16-ContextMenu`/`17-Leftovers` have always loaded
  correctly — only the hand-maintained doc comment above it never
  listed them, and still said "13 single-responsibility modules" where
  the real count is 20.

Verified: pyflakes clean across `src/` and `tools/` (was 44 findings
across 4 files); PSScriptAnalyzer 0 findings; 1,776 pytest collected,
0 failed.

---

## [10.18.0] — 2026-10-10

### Highlights
- **A new logo** — a heartbeat trace, drawn from one source for the app,
  the icon, and the installer.
- **Fourteen new System & Tweaks toggles** across three new bands: Start
  Menu, File Explorer and Taskbar. All per-user (no Administrator needed),
  each probed live and revertible to the value it overwrote.
- **Arabic, finished across every inspector and action dialog**, and the
  shell now mirrors properly in right-to-left.
- **Instant search inside a module page** — press `/`.

### Added — Start Menu, File Explorer and Taskbar bands
Built on the same data-driven tweak engine as Dark Mode and Game Mode
(`Invoke-Tweak` / `Test-TweakInState`), not bespoke code. Every toggle
writes only HKCU values, shows its live state from the read-only probe,
and reverts to **your** previous value rather than a canned default.
- **Start Menu** — remove Recommended/suggested content, disable web
  search, disable recent-item tracking, disable promotional tiles.
- **File Explorer** — open to This PC, always show file extensions, show
  hidden files, show protected system files (confirm-gated, with the same
  warning Windows' own Folder Options shows), remove the Recommended
  section from Explorer's Home.
- **Taskbar** — compact search box, End Task on the taskbar (Windows 11
  23H2+), hide the Copilot button, hide the Task View button, disable
  transparency effects (Windows' own system-wide switch). None of them
  touches a value the existing Minimalist Taskbar bundle owns; a Pester
  test asserts that no two entries share a registry value.

### Added — Arabic and right-to-left, completed
- Storage Analyzer, DNS Switcher, Context Menu manager, the close and
  elevation prompts, the keyboard-shortcut sheet and the self-updater now
  translate in full, joining Data Hygiene, notices, revert choices,
  playbooks, activation status and power health.
- **True RTL mirroring**: in Arabic the sidebar moves to the right, card
  grids fill right-to-left and directional chevrons flip. The title bar's
  window controls stay where Windows puts them, as in every native app.

### Changed
- The sidebar's standalone elevation shield is gone; session state and
  **Relaunch as Administrator** (shown only when it would change
  something) live in a new *Session* group in Settings.

### Changed — a brand mark that says the product's name
- **New logo.** The four-pointed sparkle — the same shape a dozen AI
  products use — is replaced by a heartbeat trace ending in a lit "live"
  point, on a dark squircle tile, in the cyan-to-indigo brand sweep.
- **One drawing everywhere.** The geometry lives once, in
  `src/frontend/brand.py`. The title bar and dashboard paint it live in the
  theme's colours (`BrandMark`); `tools/make_brand.py` renders the fixed-
  colour artwork from it: `assets/pulse.ico` (9 layers, 16–256px, each drawn
  natively at its own size with a heavier stroke at ≤32px rather than
  downscaled), and SVG + 512px PNG masters under `assets/brand/`.
- The Setup wizard art (`tools/make_installer_art.py`) now composes from the
  brand mark instead of luminance-matting a glyph out of the old `.ico`.
- README header uses the vector icon; the repository tree and test counts
  are brought up to date.

### Added
- **Instant search inside a module page** (`/`): narrows the card grid in
  place, with the same matcher as the Ctrl+K palette (`widgets.match_entry`),
  plus matching against the Arabic text actually on screen. Escape clears it.

### Fixed
- The search fields' built-in clear (×) button had no accessible name, so a
  screen reader announced nothing for it (`widgets.name_clear_button`).
- A session that had ever chosen Arabic crashed on launch: the language
  was applied before the activity drawer and status bar existed.

### Known issues
- One layout test (`test_home_and_a_module_share_one_content_column`) is
  skipped: widening the window past the grid's column cap and resizing back
  can crash inside Qt's own `QGridLayout` height-for-width solver. It
  predates this release and is documented in full at the skip.

---

## [10.17.0] — 2026-09-20

### Added — the three "primary interactive dialogs" translate in full

Update Center, Bloatware Purge and Startup Manager were the last
high-traffic surfaces still all-English after v16's translation pass —
named explicitly as a "noticeable disconnect" for anyone running Pulse
in Arabic. All three now translate completely: headers, subtitles,
loading/error/empty/clean states, every button and tooltip, filter
chips, section headers, and every badge (RUNNING, INSTALLED/STAGED/
PINNED/NOT PRESENT, OPTIONAL, MISSING, System Critical, the
impact/recommendation tags).

- **Two backend-authored data tables translate too**, on the same
  "this is Pulse's own copy, not a live system's" reasoning that
  already covered the Software Catalog's `WhyYouNeedIt` field:
  `BloatRow`'s `Note` (01-Catalogs.ps1's `$Script:BloatCatalog`, 48
  entries) and `StartupRow`'s `Reason` (05-Startup.ps1's rule tables,
  43 entries), both routed through `frontend.i18n_catalog`'s existing
  lookup-by-English-text mechanism. Every package/app/program NAME
  stays English throughout, matching how a tool's DisplayName already
  did — brand names are not translated anywhere in the app.
- **The Update Center's "some apps are running" confirmation gets two
  full sentences, not one parametrised template** — English branches
  on count via inline conditionals ("is"/"are", "it"/"them"), which
  Arabic grammar does not map onto at the same points, so singular and
  plural each read as a sentence a person actually wrote.
- **All three dialogs are built fresh on every open** (their own class
  docstrings already said so), so `lang` is read once at construction,
  the same shape `CommandPalette`/`SoftwareCatalogDialog` already use —
  no `retranslate()` needed.
- **What still stays English, and says so**: the live PowerShell
  console — including any `TaskResult` message reported at runtime, a
  scan's own caveat text, and a Task Scheduler entry's `Trigger` value
  when the backend supplies one — the Restore Point Browser, the
  Health Report, the Office setup wizard, and
  `ToolInstallWizardDialog`'s per-app install-option picker.

---

## [10.16.0] — 2026-09-20

### Added — a collapsible compact sidebar

- **A chevron toggle, pinned above search** (the Notion / VS Code activity-
  bar placement), switches the rail between the existing 250px expanded
  layout and an 84px compact one — icons alone, centred. Persisted the
  same way theme/language already are
  (`utils.prefs.sidebar_collapsed`/`set_sidebar_collapsed`).
- **Compact is a third painted state on `NavButton`**, alongside theme and
  RTL, not a width-driven text clip — at 84px there is barely room for the
  icon plaque itself, so clipped text would read as a bug rather than a
  design. `set_compact` blanks the label outright and moves it into the
  tooltip, the same trade every icon-only Windows toolbar makes, and
  `_paint_plaque` centres the icon well when compact regardless of
  direction, since there is no label left to clear space for on either
  side — compact deliberately overrides RTL's own left/right anchoring.

### Removed — the sidebar footer's synced shortcuts

- **The theme toggle, update badge and version/identity line are gone from
  the footer entirely**, rather than kept as shortcuts synced to Settings.
  Revisiting v10.15.0's own "keep chrome shortcuts in sync" decision: a
  control for something touched once a session, if ever, does not earn a
  permanent seat in the busiest real estate in the window. What remains in
  the footer is `StatusRail`'s elevation indicator alone — the one thing
  that is genuinely session state a technician glances at repeatedly
  rather than a choice made once, all three now living exclusively in
  Settings.
- **`UpdateBadge` (the class) is deleted outright**, not left unused —
  nothing else instantiated it. Its state vocabulary survives as a bare
  module-level constant, `UPDATE_STATE_TEXTS`, since `SettingsView` is now
  its only reader.

### Added — Arabic translation extended past the v10.15.0 foundation

v10.15.0 shipped a foundation scoped to "the surfaces a user reaches
before choosing what to do" and named everything else as deliberate,
tracked follow-up. This release closes most of that follow-up — the
sidebar's four module labels, every category page and task card, status
badges, meta-footer pills, run-history timestamps, the Settings
restore-point summary, the Ctrl+K command palette, and the Software
Catalog dialog's 46 tool entries all translate now, reversing two of
v10.15.0's own scope boundaries along the way.

- **`frontend.i18n_catalog`, a second table apart from `frontend.i18n`.**
  The catalog is an order of magnitude larger than the UI-chrome string
  table and looked up differently — by the card's own English text, not
  a stable key — because `menu_structure.py`'s `task` field is already
  the real identifier prefs/history key against, and a second i18n-only
  key per card would be one more place for the two to drift. A missing
  entry degrades to the English text, the same "never crash, never block"
  contract `i18n.tr()` already holds the app to.
- **The four sidebar module buttons now translate**, reversing v10.15.0's
  explicit "keep them English until their destination page does too"
  call — the destination pages translate now, so the button no longer has
  to lag behind them.
- **The dashboard, every category page, and every task card** — titles,
  descriptions, status badges (`APPLIED`/`MIXED`/`DEFAULT`/`ACTION DUE`),
  meta-footer pills ("2 options", "Live scan", "Guided setup"), filter
  labels, count chips — all translate live, including a language switch
  mid-session: `WelcomePage`/`CategoryPage`/`GlassCard` are built once and
  kept alive for the app's lifetime, so each gained a `retranslate(lang)`
  that walks its own already-built children, the same shape
  `NavButton.set_rtl`/`StatusRail.retranslate` already used.
- **Run-history captions and the restore-point summary — the two strings
  the request named explicitly** ("3d ago · ~2m", "Newest checkpoint...",
  "0.2 day(s) ago") — now translate. `format_relative_age`/
  `format_duration`/`format_history_caption` take a `lang` parameter and
  route every unit through `i18n.tr()`;
  `SettingsView._sync_restore_summary` does the same for its four states,
  while the checkpoint's own date and description — Windows' values, not
  Pulse's copy — stay exactly as Windows reported them.
- **The Ctrl+K command palette translates its chrome and every result
  row** — the search field placeholder, the empty state, the footer
  hints, group headers (category names) and each row's title/hint all
  route through `i18n`/`i18n_catalog`. Matching itself stays keyed to the
  English source text regardless of display language, so one search
  index serves both languages and a translation edit can never quietly
  break search; only the rendered row changes.
- **The Software Catalog dialog — pillar title/blurb, all 10 group
  names, the tab strip, Select All/Deselect All, the live counter, the
  runtimes pillar's bulk-install button and footnote, and all 46 tools'
  "why you need it" line.** A tool's own DisplayName ("Google Chrome",
  "Docker Desktop") is deliberately never translated, matching how
  Arabic Windows itself keeps trademarked product names in Latin script;
  technical terms inside a translated description (file names, API
  names, version numbers) stay in Latin script for the same reason —
  translating "MSVCR100.dll" would make the sentence less precise, not
  more accessible.

### Fixed — two real bugs the translation pass surfaced

- **A tab label could lose its first word under Arabic.**
  `_plain_tab_label` decided "does this label start with an emoji?" by
  checking `not head.isascii()` — which is also true of the first WORD
  of an Arabic sentence. A pillar tab with no emoji prefix in the
  Software Catalog's combined view ("البرامج الأساسية اليومية") would
  have its first word silently stripped, worse than staying English.
  Fixed to test `isalpha()` instead: an emoji is never alphabetic in
  either script, which is the one test both languages agree on. Caught
  by `test_the_combined_view_arabic_tab_keeps_its_first_word` before it
  shipped, not after.
- **The dashboard's storage tile said "394 GB free free on the system
  drive."** `utils.helpers.SystemPulseSampler` pre-formatted the free-
  space figure as an English string below the i18n layer entirely, so it
  stayed "394 GB free" under Arabic regardless of language — and the
  tooltip template then appended its *own* "free" after that already-
  English text. Caught visually in the v10.16.0 Arabic smoke test, not
  by any of the tests above it. Fixed by having the sampler return the
  raw `disk_free_gb` float and formatting it at the call site through
  `i18n.tr()`, the same shape every other dashboard figure already uses.

### Not translated yet, and said so rather than left to be discovered

Toast notifications, the bottom status bar, the live PowerShell console
log, playbooks, the Health Report, and dialogs reached FROM a card
rather than shown directly — the Restore Point Browser, Startup
Manager, Bloatware Purge internals, Update Center, the Office setup
wizard, and `ToolInstallWizardDialog`'s own per-app install-option
picker. See `frontend/i18n.py`'s and `frontend/i18n_catalog.py`'s own
module docstrings for the exact, current boundary.

---

## [10.15.0] — 2026-09-20

### Added — Updates, one source of truth in two places

- **Settings gained a fourth group, "Updates".** The update-check pipeline
  was already fully centralised in `main.py` (`_on_footer_clicked` ->
  `_check_for_updates` -> `_on_update_checked`); the sidebar's `UpdateBadge`
  was its only on-screen answer. Settings now shows the same answer beside
  it — `SettingsView.set_update_state` is called at the exact three points
  `update_badge.set_state` already is, and reuses `UpdateBadge.TEXTS`
  rather than declaring its own vocabulary, so the two surfaces cannot
  drift into different words for the same state. The "Check for Updates"
  button only *asks*, through the same `update_check_requested` ->
  `_on_footer_clicked` wiring every other entry point already shares — the
  page still owns no worker thread.
- **A structural consistency test locks in the new group's card padding
  and elevation** against the three that came before it, so a future
  group cannot quietly drift from `_group()`'s shared surface.

### Fixed — a Settings nav entry that never re-skinned

- **The Settings button was themed once at construction and never
  again.** `_apply_theme`'s live-switch sweep re-skinned every
  `_nav_buttons` row, the footer and the titlebar, but the Settings
  button — deliberately excluded from `_nav_buttons` so it doesn't shift
  module indices — was accidentally excluded from the sweep too. A
  session that changed theme after launch would see every other row
  repaint while "Settings" kept rendering the palette it was built with,
  which on a dark-to-light switch reads as illegibly faint text on the
  new background. Fixed by adding it to the sweep explicitly, with a
  reskin-on-switch test and a measured AA contrast floor on the resting
  label so a literal colour regression here fails the build too. The
  button is also now pinned past the module list's stretch, immediately
  above the session footer — the Fluent/Windows-11 placement for a
  Settings destination, rather than sitting directly under the modules.

### Added — an English/Arabic display language, and RTL where it applies

- **A manual choice, not "follow Windows".** `frontend.i18n` is a flat
  `{key: {"en", "ar"}}` string table plus `tr()`/`is_rtl()`, reading no OS
  locale API — unlike theme's System Sync, there is nothing here for the
  frontend's exclusive-OS-read guard to cover. `utils.prefs` gained
  `language()`/`set_language()`, the same shape as `theme_mode()`/
  `set_theme_mode()`.
- **Scoped to what a user reaches before choosing what to do**, not a
  full-app translation: the whole Settings page (including a new language
  row in General, English / العربية), the sidebar's own chrome (the
  search doorway, the "MODULES" label, the Settings entry, the footer's
  theme-toggle and version tooltips), and `ConfirmDialog`'s fixed chrome
  (Cancel / Proceed / the danger sentence). `item['title']`/`item['desc']`
  stay English, same boundary as the rest of `menu_structure.py`'s card
  catalog; the restore-point summary line stays English too, since it is
  Windows' own checkpoint dates and descriptions rather than static copy.
- **The four module nav buttons deliberately keep their English labels.**
  Each one is also its destination page's own header, and that page's
  tagline, filter and every card are still English — translating only the
  sidebar button would read as broken, not as a foundation. The four
  names travel together with the rest of their page's content as one
  future unit (see Roadmap).
- **RTL is a layout direction, not a translation detail**, and the two
  are handled as different questions: choosing Arabic mirrors the
  sidebar's layout — including the four still-English module buttons,
  because a half-mirrored rail reads as more broken than a fully-mirrored
  one still carrying some English labels. Qt's automatic mirroring covers
  QSS `text-align`/padding and standard layouts, but not
  `NavButton._paint_plaque`'s raw `QPainter` box, which is why
  `NavButton.set_rtl` exists — it moves both the QSS and the painted
  anchor from one flag, verified by a pixel test that proves the plaque
  actually moves rather than merely that the method runs without raising.
- **Not translated yet, and said so rather than left to be discovered:**
  every per-module task-card title and description, the live PowerShell
  console log, playbooks, the Health Report, and `UpdateBadge`'s own
  state words (which stay in lockstep with Settings' Updates section by
  staying English in both places at once). Tracked as follow-up work
  rather than attempted here.

---

## [10.14.0] — 2026-09-12

### Added — a Settings surface

- **The one page in Pulse that is not an operation.** Everything else is a
  grid of cards that dispatch a named task; this holds preferences, which
  belong to the app rather than to the machine, plus the two operations
  that genuinely belong beside them. Its nav entry is pinned past the
  module list's stretch, immediately above the session footer — the
  Fluent/Windows-11 placement for a Settings destination — and deliberately
  stays out of `_nav_buttons`: that list's index *is* the module index
  everywhere else in the shell, and a fifth entry that is not a module
  would have shifted all of it.
- **Caught before it shipped: the nav entry's own theming.** `_apply_theme`'s
  live-switch sweep re-skins every `_nav_buttons` row, the footer and the
  titlebar — and because the Settings button is deliberately excluded from
  `_nav_buttons`, it was accidentally excluded from the sweep too. A
  session that changed theme after launch would see every other row
  repaint while "Settings" kept rendering the palette it was built with,
  which on a dark→light switch reads as illegibly faint text on the new
  background — the exact symptom a light-mode contrast bug would produce,
  from a different cause. Fixed by adding it to the sweep explicitly, with
  a reskin-on-switch test and a measured contrast floor on the resting
  label so a literal colour regression here fails the build too.
- **It asks; the shell runs.** The page owns no worker thread and spawns
  nothing: it emits what the user chose and `main.py` answers, so the live
  console, the single-task queue and the elevation pre-check stay in one
  place. *Create Restore Point* is dispatched through the ordinary
  pipeline, card and all, rather than getting a private quieter copy of an
  operation the rest of the app runs loudly.
- **System Protection** reports the newest checkpoint — when it was taken,
  what it was called, and how many exist — and distinguishes four states
  that are genuinely different: unread ("checking…", because claiming
  there are none before the probe answers is reporting a measurement
  nobody took), none yet, protection switched off, and a real list. An
  unelevated session is told a checkpoint needs Administrator *before* it
  clicks.
- **Configuration Management** writes this PC's applied tweaks and
  catalogued apps to a `.pulse.json` profile, and applies one on another
  machine.

### Added — setup profiles, which are playbooks

- **No second format, validator or runner.** An exported profile is a
  playbook document over the live task catalog: `parse_playbook` checks it
  and `PlaybookRunner` applies it with the admin gate, the step-by-step
  reporting and the stop button every playbook already has. The suffix is
  a naming convention, not a format — drop one into a `playbooks` folder
  and it loads like any other. It also means a profile can never name an
  operation the GUI could not already run, and a hand-edited file cannot
  smuggle in a GUI-local `@` action.
- **Only "applied" travels.** A tweak reported *mixed* is half-formed on
  the machine it came from, and re-applying that elsewhere would export a
  mess as though it were a decision; *default* is the absence of a choice,
  and carrying it would mean un-applying things on the target. Every step
  except the opening restore point is `optional`, because a profile runs
  unattended on a machine nobody is watching and one unavailable app must
  not halt the rest.
- **Validated before it is written.** A file this app's own loader would
  reject is one the user discovers on the machine they were setting up,
  which is the worst possible moment.
- **New read-only engine task, `CatalogInventory`.** Answers "which
  catalogued apps are on this PC" from one `winget list` against the local
  source cache (~0.9s) rather than the update scan's authoritative network
  pass (~14s): the export needs identity, not versions. A machine without
  winget reports that it could not look, rather than reporting an empty
  machine.

### Added — Dark / Light / System Sync

- **A third theme mode that follows Windows**, and re-resolves when
  Windows changes rather than going stale until restart. What is read from
  the OS is a *preference* — light or dark — never a colour: every token
  still comes from Pulse's own two palettes, so the single-accent decision
  v10.7 settled on is untouched.
- **The choice is persisted, not what it resolved to.** Storing the
  palette on screen was the same thing as storing the choice while there
  were only two modes; with "system" it is not, and the first light
  Windows to resolve it would have written back "light" and quietly
  stopped following anything.
- **An explicit choice is still absolute.** Someone who picked light is
  never moved because Windows was, and the rail's toggle now pins an
  explicit mode when pressed from System — a toggle Windows could undo at
  any moment is not a toggle.
- `tests/test_system_theme_events.py` previously pinned that the frontend
  read *no* system colour at all, and named what taking the other road
  would cost. It now pins the new contract instead: the OS preference is
  read in exactly one function in `theme.py`, no system colour is sampled
  anywhere, and system mode re-emits on change.

### Added — batch actions and a filter in the Bloatware purge

- **Three pills instead of one.** "Select All Bloatware" was a single
  control over two different decisions — an app *registered* on this
  machine, and a Start-menu tile Windows has not downloaded yet. *Select
  All Installed* and *Select All Stubs* say which they mean; *Deselect
  All* stays global, because turning everything off is never the dangerous
  direction. Neither pill can touch the optional Xbox tier, which is the
  safety rule the old control already carried.
- **A live, debounced filter by name or package ID** — both, because they
  are not substrings of each other (`KLiteCodec` versus "K-Lite Codec
  Pack"). Two surfaces in this app removed text filters on the rule that a
  field earns its row by the size of what it narrows; 48 entries across
  four sections earn one, and the question this list is asked ("does Pulse
  remove *this*?") is a lookup rather than a browse. The other half of
  that removal is honoured too: the field never takes focus on open, so
  the dialog still opens with the keyboard on the list.
- **The counter reports both numbers while filtering** — the selection is
  global and the list is not, so "12 selected" above four visible rows
  reads as a bug until the badge says how many are shown. An empty
  filtered list says whether the matches exist but are folded away behind
  the absent-packages toggle, rather than just "no results".

### Added — an applied ratio on every module header

- `12 OF 24 APPLIED`, beside the operation count it qualifies. The cards
  have carried per-card APPLIED / MODIFIED / DEFAULT chips since v1.0, but
  nothing answered the question a technician opens a module with: how much
  of this is already done? Counted over the module's cards rather than the
  visible ones — a ratio that moved when you filtered would be reporting
  the filter — and fed by the same reconciliation the badges use, so the
  header and the chips cannot disagree. Routines report timing rather than
  state and are excluded, so a module of reports shows no chip instead of
  "0 OF 0".

---

## [10.13.0] — 2026-09-11

### Added — the Leftovers Cleaner

- **What uninstalled software leaves behind, found on evidence rather than
  resemblance.** A new hub in *Manage Installed* — *Scan & Purge Leftovers*,
  *Restore Last Purge*, *Leftovers Backup Folder*, in the same remove ·
  restore · open-what-was-saved order as the Edge and OneDrive hubs. It looks
  for four kinds of leftover:
  - **startup entries** (Run values and Startup-folder shortcuts) whose
    program is gone — including records Pulse itself had *disabled*;
  - **scheduled tasks** outside `\Microsoft\Windows\` whose every action
    runs a program that is gone (a task with a COM action is never flagged);
  - **app folders** in `%LOCALAPPDATA%`, `%APPDATA%` and `%PROGRAMDATA%`
    that their own uninstaller marked dead (a Squirrel package's `.dead`
    marker beside its `Update.exe`), sized, and skipped while any file in
    them is open;
  - **right-click entries** — shell-extension handlers whose DLL is gone,
    and verbs whose command is.

- **"Provably absent" is a predicate, not a `Test-Path`.** A target counts
  as missing only when its path is drive-rooted, not UNC, on a fixed volume
  that is mounted, `Test-Path` says it is not there, **and** its nearest
  existing parent folder can be listed. That last clause is what keeps a
  folder Pulse is not allowed to read — `WindowsApps` is the standing
  example — from ever passing for one that is gone. The Windows directory,
  `WindowsApps`, `WindowsPowerShell`, the `Microsoft` and
  `Common Files\Microsoft Shared` trees under both Program Files roots, and
  `ProgramData\Microsoft` are refused outright.

- **Name-matching AppData folders was measured and declined.** "A folder
  whose name matches no installed program" sounds like a leftover and
  mostly is not: on the machine this was built on, 12 of the 13 folders
  under `%LOCALAPPDATA%\Packages` that no installed app claimed by name were
  live AppContainer profiles — Chrome's sandbox (`cr.sb.*`) among them.
  Deleting those breaks running software, so only folders carrying their
  own uninstaller's verdict are offered.

- **Disabled records count, and that was a diagnosis before it was a
  feature.** The six orphaned startup entries v10.12.1 badged `MISSING` do
  not live in the Run keys any more — they had been disabled into
  `HKCU\Software\Pulse\DisabledStartup`, so a scan of the live Run keys
  found none of them. On that same machine the scan now finds all six, the
  two ghost Adobe tasks, and a 454.2 MB dead VortxEngine package.

- **Nothing is removed without a way back.** *Safe Purge* re-scans and acts
  only on selected items that are **still** leftovers, so software
  reinstalled between the scan and the click keeps its entries. It then
  takes a restore point and opens a backup set indexed under
  `HKCU\Software\Pulse\Backups\Leftovers`, and backs each item up before
  touching it — an item whose backup fails is left in place. Run values
  are recorded with their exact registry type (`REG_EXPAND_SZ` stays
  expandable), tasks are exported as XML **before** they are unregistered,
  class keys are exported with `reg.exe`, and shortcuts and folders are
  **moved** into `%LOCALAPPDATA%\PULSE\Backups\Leftovers` rather than
  deleted. *Restore Last Purge* puts items back in reverse order, will not
  overwrite a path something new now occupies, and marks the set restored
  only when every item came back.

- **The review sheet shows its evidence.** Findings are grouped by kind and
  pre-ticked, each row carries the reason it is there **and** the path it
  pointed at (elided in the middle, never wrapped — a path has nowhere to
  break), and the button counts what is ticked: `Safe Purge (7)`. The scan
  runs unelevated; the purge and the restore are admin-gated.

### Added — scheduled tasks in the Startup Manager

- **Sign-in and boot tasks are startup items too**, and were invisible.
  Third-party tasks with a logon or boot trigger now appear beside the Run
  keys and Startup folder as `Scheduled task (at sign-in)`. Anything under
  `\Microsoft\Windows\`, or running a program from the Windows directory, is
  not listed. The toggle is `Disable-ScheduledTask` / `Enable-ScheduledTask`
  — nothing is moved or deleted — and a task pointing at a missing program
  gets the same `MISSING` badge as a Run key.
- **Office's own updaters read "Safe to Keep".** `\Microsoft\Office\` is
  outside the protected Windows tree, so its two sign-in tasks were showing
  as *Worth Reviewing* — an invitation to switch off Office security fixes.

### Changed — boot impact is a measurement where Windows took one

- **"HIGH IMPACT" was an estimate that read like a number.** It came from a
  rules table — Steam is heavy because Steam is usually heavy. The Startup
  Manager now reads the `Microsoft-Windows-Diagnostics-Performance`
  operational log — event 100 for each boot's duration, 101–103 for the
  programs that slowed it — over the last 60 days, and a row Windows
  measured says so: `DELAYS BOOT 3.8s`, with the sample count and the worst
  case in its tooltip. Programs are matched by full path with the volume
  prefix normalised away; a bare file name is used only when it is unique
  and is not a generic host such as `update.exe` or `rundll32.exe`.
- **The fallback says it is one.** Estimated badges carry a tooltip saying
  so, and the subtitle states why nothing was measured. Reading that log
  needs administrator, and an unelevated query returns *"No events were
  found"* — indistinguishable from an empty log — so access is checked
  first and reported as `needs-admin` rather than as a clean boot. The
  event fields used were verified against the provider's manifest on
  Windows 11 26200; this release was developed unelevated, so no live
  degradation event was read during development.
- `StartupReport` now returns `{items, boot}`. The dialog still accepts the
  bare array an older engine sends.

### Engineering

- `reg import` reports success on **stderr**, which under the engine's
  `$ErrorActionPreference = "Stop"` became a terminating error — a restore
  that worked and then reported failure. Every `reg.exe` call now goes
  through `Invoke-RegExe`, which scopes the preference and judges by exit
  code. Caught by the Pester suite before it shipped.
- The Leftovers Pester suite runs entirely in fixtures — a private
  `HKCU:\Software\PulsePesterLeftovers` hive, a temp directory, and mocked
  task cmdlets — and never reads or writes the real Run keys, Startup
  folders or Task Scheduler.
- `tests/test_backend_function_uniqueness.py`: two modules defining the same
  function is silent in a dot-sourced engine (the later one wins), so it is
  now a failing test. It caught three helpers duplicated during this work.
- README and ROADMAP figures were re-measured rather than carried forward:
  20 engine modules, 53 UI task identifiers (43 engine, 10 local — the task
  table had been missing seven engine tasks), and 1,503 pytest + 352 Pester
  tests.

---

## [10.12.1] — 2026-09-08

### Fixed — the Startup Manager was showing identifiers, not names

- **Three of fifteen rows read as internal plumbing.** A startup entry's
  name is whatever an installer wrote into a Run key, and installers write
  what is convenient for them: Electron's builder writes
  `electron.app.Notion`, Edge writes `MicrosoftEdgeAutoLaunch_` plus a
  32-character machine hash, and a Startup-folder entry is named by its
  file, `.lnk` and all. That matters more here than it would elsewhere,
  because the name is the only part of a startup row a person can match
  against something they recognise — the command is a path and the type is
  a category.

  A new `DisplayName` travels **beside** the raw name rather than
  replacing it: `Id` is `Type|||RegPath|||Name` and the toggle re-locates
  each item by that exact triple, so rewriting `Name` in place would break
  every switch in the dialog. The raw identifier is the row's tooltip — it
  is what somebody would paste into a search, and the only thing that
  tells two entries from the same publisher apart.

- **Three mechanical rules and one small map**, and the split is
  deliberate. Dropping a shortcut extension, a packaging namespace and a
  trailing hash is safe; separating words in a CamelCase identifier is
  not. On this machine's own list a blanket case-split would have fixed
  three names and mangled twelve — `RtkAudUService` into "Rtk Aud U
  Service", `SignalRgb` into "Signal Rgb", `iTunesHelper` into "i Tunes
  Helper" — so the handful of well-known machine-generated names get a
  curated entry instead.

### Fixed — six grey boxes that were not a rendering bug

- **The blank icons were pointing at software that no longer exists.**
  Measured on one ordinary machine, SIX of fifteen startup entries named
  binaries that are not on the disk: Adobe, iTunes, BlueStacks, Riot,
  Sideloadly, and a Squirrel package carrying its own `.dead` uninstall
  marker. Five of the six parent *directories* were gone too. Uninstalling
  software on Windows does not reliably remove its Run key, and Windows
  tries to launch all six at every boot.

  Pulse drew the neutral executable mark for them, which is the correct
  picture and reads as a **broken icon**. The rows now carry a `MISSING`
  badge and say what happened in a sentence: six unexplained grey squares
  look like a defect in the tool, and six captioned rows are six entries
  worth turning off.

- **Squirrel / Electron stubs resolve to the application.** An Electron
  app's Run key often names its updater — `Update.exe --processStart
  Discord.exe` beside `app-1.0.9256\Discord.exe` — so the row was
  extracting the icon of an updater. Version directories are compared
  **numerically**, because `app-1.0.10` is newer than `app-1.0.9` and sorts
  before it as a string, which is how a resolver pins itself to whichever
  old build an update left behind.

  Worth stating plainly: this buys **correctness rather than pixels**.
  Squirrel stamps the app's icon onto the stub, so extraction already
  produced the right artwork; what changes is that the row now names the
  application. A package whose inner executable is gone keeps the stub
  rather than dropping to the generic mark.

### Changed — Shadowed Tools is one card per toolchain, not per command

- **`python`, `pip` and `pip3` were three cards asking one question.** The
  scan is command-shaped, which is right for a report and wrong as the
  unit of a choice: a Python installation ships `python.exe` in its root
  and `pip.exe` in its `Scripts` subdirectory, so one installed Python
  produced three findings.

  Worse, they were three **independent** questions. Nothing stopped a user
  promoting 3.14's python and 3.12's pip — a machine where `pip install`
  puts packages somewhere `python` cannot import them, which is the exact
  failure the feature exists to prevent, reachable in two clicks through
  the tool meant to fix it.

  The unit is now an **installation**: a cluster of PATH directories found
  by containment, needing no per-product knowledge, and promoted together
  in one write. On this machine it turns nine findings into four honest
  options across two cards. The fourth option is genuinely separate — a
  `pip --user` install under `Roaming\Python\Python314\Scripts` whose
  parent is not on the PATH, so it provides pip and no python. Grouping it
  with the `C:\Python314` that shares its version *number* would be a
  guess, and a wrong one.

- **A family with one installation is no longer a finding at all.**
  `C:\Python314` and `C:\Python314\Scripts` are not two Pythons
  competing; they are one Python spread over two directories the way every
  Python is.

- **The verdict moved onto the button and the identity onto the row.**
  Buttons used to carry elided paths — `…\Python\Python312\Scripts` — so
  the control the user clicks was a truncated string and the reason it was
  disabled was a paragraph of PATH-composition theory underneath it. Each
  installation is now a row stating its version, scope and commands, with
  one button reading `In use`, `Use this one` or `Needs administrator`.
  The long form is the tooltip.

- **A label that is unique is not necessarily informative.** The
  `pip --user` installation was the only option ending in `Scripts`, so the
  shortest *unique* label was `…\Scripts` — which says nothing about which
  Python it belongs to. A bare container name (`Scripts`, `bin`, `cmd`) is
  now qualified by the directory above it.

- **A "Restart as administrator" button appears only when rights are
  actually the blocker** — never merely because the session is unelevated,
  which would teach the user that the button means nothing. It goes
  through `PulseApp._relaunch_as_admin`, so there is still exactly one UAC
  path in the app.

### Fixed — a guard that was correct in production and inert in tests

- **`Test-StartupTargetPresent` relied on the ambient
  `$ErrorActionPreference`.** `Test-Path` does not return `$false` for a
  string containing `|`, `<` or `>` — it throws — and whether that reached
  the `catch` depended on a preference that is `Stop` inside `core.ps1` and
  `Continue` under Pester. `-ErrorAction Stop` is now explicit.

---

## [10.12.0] — 2026-09-07

### Added — every row in the purge list looks like the app it names

- **Twenty-nine of the forty-nine catalogued apps had no artwork.** They
  rendered a per-app Fluent *pictogram* in one colour — which was itself a
  fix, and a real one: before it, the twenty-five rows in "Pre-installed
  stubs and promotions" were twenty-five identical trash cans. What one
  colour could not buy is recognition. A pictogram is a shape the reader
  **decodes**, and on a clean Windows install — where nearly every row is a
  Start-menu stub and the dialog is most used — the list was a column of
  single-tone outlines to be told apart by reading each label.

  It was also a visible seam. Twenty-one rows already carried real vendor
  artwork, so the dialog rendered two tiers side by side: a full-colour
  Skype logo two rows above a flat periwinkle cloud. A reader does not see
  "vendor mark, then our pictogram" — they see one icon that loaded and one
  that did not.

  **Every catalogued row now carries a full-colour mark.** Twenty-eight are
  drawn here, each from several paths in that product's own palette:
  Weather is a golden sun behind a two-tone blue cloud, Maps a folded route
  card with green land, blue water and a red pin, Solitaire a fanned deck
  with a red heart and a black spade on green baize. The twenty-ninth is
  the Office launcher tile, which turned out to have genuine vendor artwork
  (`thesvg-color:microsoft-office`) that the first pass had simply missed
  because the catalog id carries no "hub".

- **The drawn marks say they are ours, in the manifest, in two fields.**
  `drawn: true` and `source: "pulse-drawn"` — the same labelling the twelve
  hardware-tool marks have carried since v16, so a reader diffing
  `assets/appicons/` can tell a vendor's mark from ours without knowing any
  of this history. They are pictograms in a product's real colours; they do
  not claim to be logos and nothing downstream treats them as such.

- **The gap was re-measured before it was filled.** Iconify's two
  full-colour brand collections were listed in full — `thesvg-color` (4,855
  marks) and `logos` (1,880) — and every Microsoft-published mark in them
  that the purge catalog names was already bundled. Disney+ and Prime Video
  remain **wordmark-only** upstream, measured again at 1.84:1 and 3.25:1,
  which is an illegible smear in the 20px square every mark here is drawn
  into; they are drawn rather than taken. No lookalike is used.

- **`BloatRow._APP_MARKS` is gone rather than emptied**, with the reasoning
  that produced it recorded where it stood. `_GLYPHS` survives as the floor
  for a catalog entry added before its artwork lands, and a test fails if
  any *catalogued* row reaches it.

### Added — the Startup Manager can see the two things it could not

- **Every entry in the Startup *folder* is a `.lnk`, and a shortcut is a
  file** — so `executable_from_command` returned it happily and the
  extractor obliged, with the shell's rendering of a *shortcut*: the
  target's artwork carrying the little arrow overlay. A column of those
  says "these are links" in a list where that is never the interesting
  fact, and for a link to uninstalled software it says it over a blank
  page.

  Shortcuts are now resolved to their targets through `IShellLinkW` +
  `IPersistFile::Load`, with a `.lnk` binary reader as the fallback for a
  machine where the shell is the thing that is unwell. `Resolve()` is
  deliberately *not* called: it walks the volume and waits on the network
  for a moved target, which in a list that resolves thirty rows while the
  user watches is a UI freeze bought to improve the icon on a broken
  shortcut. Measured on this machine: 38 of 40 Start-menu shortcuts
  resolved, and both that did not point at binaries that have been
  uninstalled — which is exactly when the generic mark is the correct
  answer.

- **A Store app has no binary to point at, and its artwork is not in its
  `.exe`.** A packaged app declares PNG files in `AppxManifest.xml`, so
  every rung of the extraction ladder succeeded and returned Windows'
  generic application placeholder. Pulse now reads the manifest and takes
  the largest **plated** variant of `Square44x44Logo` — the artwork Windows
  itself shows in Start, typically at 256px.

  The package folder is found through the registry
  (`…\AppModel\Repository\Packages`), which is readable **without
  elevation**; `%ProgramFiles%\WindowsApps` refuses a directory listing to
  everything but TrustedInstaller, so globbing for a package folder fails
  on exactly the machines this is for. Traversing *into* a known package is
  allowed, so once the registry names one its manifest and assets read
  normally.

- **`shell:AppsFolder\<family>!<app>`** — how Windows addresses a packaged
  app that has no path — now resolves to that package's logo.

- **The generic executable mark is now reached only when the target is
  genuinely missing from disk**, which is what it always meant and what it
  did not previously say.

### Added — PATH Doctor can fix the conflict it finds

- **The scan reported shadowed toolchains and stopped there.**
  `[SHADOWED]` lines have said "you have two Pythons and this is the one
  that answers" since v10.11, and the only fix on offer was for the user to
  go and reorder an environment variable by hand — which is where they were
  before they opened the tool. A new **Fix Shadowed Tools** card in the
  PATH Doctor hub lists every contested command with each copy, its scope
  and the version stamped in the binary, and promotes the one the user
  picks.

- **It reorders and removes nothing**, which is the whole safety argument
  and why the card is neither red nor confirmed beside the prune. Every
  copy that answered a command before still answers it; one of them answers
  first. The written value is checked against the live PATH as a sorted
  **multiset** before anything is stored, so a plan that has dropped an
  entry is refused rather than applied — "removes nothing" is asserted, not
  intended. Restore point, then a readable per-scope backup, then the
  write, in that order.

- **The case it refuses is the interesting one.** Windows composes the
  search path as machine-then-user, so a user-scope folder can never
  overtake a machine-scope one however the user list is sorted. Rather than
  offering a button that would write a change, report success and leave
  `python --version` answering exactly as before, that option is marked
  blocked and the reason is printed on the card. The two ways to actually
  do it are both out of bounds: removing the system entry is the
  destructive act the card promises not to perform, and copying a per-user
  folder into the machine PATH publishes one account's tools to every
  account on the box.

- **The conflict scan learned the modern toolchains** — `pwsh`, `docker`,
  `docker-compose`, `bun`, `bunx`, `uv`, `uvx`, `deno`, `rustup`, `gofmt`,
  `poetry`, `kubectl`. Adding a name here is cheap in a way that adding one
  to the dev-tool *catalogue* is not: the catalogue prints a `[MISSING]`
  line for every tool it does not find, which is why Ollama was removed
  from it, while this list prints nothing unless a name is found **twice**.

- **Versions are read, never run.** The obvious way to tell two Pythons
  apart is `--version`, and that is the one thing a PATH diagnostic must
  not do: the binaries it is looking at are, by definition, ones the user
  did not choose and may not know about. The label comes from the file's
  own version resource.

### Fixed

- **`Movies & TV` drew as "Movies TV".** Qt reads `&` in a control's label
  as a mnemonic marker, and the purge row's checkbox was handed the catalog
  name raw — so one row in a list of fifty carried a name that did not match
  the app it names, on the surface where the name *is* the decision. Found
  by looking at the rendered dialog, which is the only way this class of bug
  is ever found; pinned against the catalog rather than against a literal,
  so a second entry with an ampersand cannot arrive unnoticed.

- **Three chips on the `pip` card all read "Scripts".** The promotion
  buttons were labelled with the leaf folder, and three Python
  installations put `pip` in three directories of that name — the same
  sameness the purge icons were fixed for, in a new place. A card now
  labels by **version** when every option has a distinct one (`java` reads
  21.0.12.1 against 26.0.2.0, which is the fact being chosen between) and
  otherwise by the shortest trailing path fragment that is unique within
  that card.

### Changed

- `nativeicons` is now two halves — resolve, then extract — and its module
  docstring says which is which.
- `appicons`' module docstring had drifted twice before this release
  ("nine marks" after DRAWN_MAP grew to twelve; "two catalog apps still
  have no bundled mark" after both were drawn). Both are corrected against
  the tree: all 46 catalog apps and all 49 purge rows have a mark.

---

## [10.11.0] — 2026-09-06

### Fixed — the focus ring belonged to whoever touched the app first

- **A clicked card kept the keyboard's focus ring for the rest of the
  session.** `GlassCard.mousePressEvent` calls `setFocus`, and both painted
  rings — the card's and the sidebar entry's — were drawn on `hasFocus()`
  alone, which cannot tell a Tab from a click. Clicking the page
  *background* then moves focus nowhere, because a plain `QWidget` is not a
  focus candidate, so Qt leaves the previous holder where it was: a 2px
  accent border welded to whichever card was touched first, on a window
  nobody had pressed a key on. Clicking a different card only moved the
  weld.

  The ring now follows the focus **reason** rather than the fact of focus —
  the same thing `:focus-visible` settled on, for the same reason. A
  pointer is already visible to the person holding it, and a click is
  answered by the ripple, the press tint and the glow; the ring exists to
  answer "where would my next keystroke go?" for someone who cannot see a
  cursor. Re-activating the window changes nothing in either direction, so
  alt-tabbing away and back neither invents a ring nor erases one.

- **A ring survived a click on the card that already had focus.** Qt
  delivers no `focusInEvent` when `setFocus` names the widget that already
  holds focus, so a fix living only in that handler left the ring on for
  the exact sequence a person performs: tab to a card, then reach for the
  mouse. Measured at zero changed pixels before the press handlers cleared
  it themselves.

- **`Tab` / `Shift+Tab` was missing from the F1 sheet** — the one row a
  keyboard user needs first. Arrow keys move *within* the card grid; Tab is
  what reaches the grid and leaves it again for the sidebar, the search
  doorway and the status rail. Documenting only the arrows described the
  second half of a journey whose first half the sheet never mentioned.

### Fixed — a screen subscription that silently stopped working

- **PulseApp held a `QScreen` that PySide could destroy underneath it.**
  Measured: one window keeps `handle.screen()`, a second top-level window
  is built and deleted, and the first window's reference comes back
  *"Internal C++ object (QScreen) already deleted"* while
  `QGuiApplication` still reports one screen and hands out a fresh, valid
  wrapper for it — with no `screenAdded` or `screenRemoved` emitted,
  because from Qt's point of view nothing happened.

  `logicalDotsPerInchChanged` was then connected to a dead object, so
  re-scaling the display Pulse is sitting on stopped re-rendering every
  ratio-baked pixmap — precisely the defect `_watch_screen_dpi` exists to
  prevent, failing silently. `dpi_screen()` re-establishes the
  subscription when it finds the reference invalid. A monitor being
  unplugged destroys a `QScreen` for real, so this is not only a
  test-harness accident; a test harness is simply where it surfaced,
  because building and tearing down windows is what a suite does and what
  an application does not.

### Added — the app's own icon, read out of its own binary

- **The Startup Manager and the Update Center had no icon column at all,**
  and they are the two lists that needed one most. A startup entry is
  identified by a *registry value name*, so the rows read
  `MicrosoftEdgeAutoLaunch_1C40B5E8F2…`, `RtkAudUService`,
  `SecurityHealth` — strings that name the thing exactly and identify it to
  nobody. The Update Center lists whatever winget reports, so it is not
  limited to the catalog and its rows are winget ids. Both ask for a
  decision per row; the icon is the only part of the row most people can
  match against something they recognise.

- **`utils/nativeicons.py` reaches the 256px artwork Qt cannot ask for.**
  `QFileIconProvider` requests `SHGFI_LARGEICON` — 32×32 — and every mark
  in this app is drawn into a 36px well, 54 device pixels at 150%. So the
  one tier showing the vendor's real artwork was the one tier delivering
  an upscale, and it degraded as the display improved. Windows has carried
  a 256px frame for every well-behaved binary since Vista; Qt6 exposes no
  way to ask for it, `QtWinExtras` and `QtWin::fromHICON` having gone with
  Qt5. The ladder is `SHIL_JUMBO` → `SHIL_EXTRALARGE` → `ExtractIconExW` →
  the generic mark, and the last real rung matters more than its size
  suggests: `ExtractIconExW` reads the binary's own `RT_GROUP_ICON`
  resource and still answers for a file the shell's association layer has
  given up on.

- **Every Win32 signature is declared, and that is a correctness fix
  rather than tidiness.** ctypes assumes a 32-bit C int for anything
  undeclared, so a 64-bit handle raises `OverflowError: int too long to
  convert` for *some* inputs and not others, depending on where Windows
  happened to allocate it. Measured mid-development: `notepad.exe`
  extracted perfectly while `explorer.exe`, `cmd.exe` and `git.exe` all
  raised, in one process, on one call path — a bug that reads as "those
  binaries have no icon" and moves between runs.

- **`IImageList::GetIcon` is vtable slot 10.** Written as slot 9 it is not
  a failed call but a *different* one: slot 9 is `Remove(int i)`, whose
  signature the first argument alone satisfies, and the object it removes
  from is the shell's own system image list, shared by every process on
  the desktop. Windows answered `E_INVALIDARG`, which was the good
  outcome.

- **Startup rows resolve their target out of the command line.** A `Run`
  key holds whatever an installer wrote, and the unquoted-with-spaces form
  is both the hard case and a common one — splitting on the first space
  turns `C:\Program Files\App\app.exe /q` into `C:\Program`, which exists
  on no machine. The longest leading run that names a real file wins,
  which is how Windows itself resolves it. Nothing resolvable yields the
  generic executable mark rather than a guess: drawing the *wrong*
  application's icon beside a startup entry is worse than drawing a
  neutral one, because people act on what they recognise.

### Changed — PATH Doctor becomes a PATH sanitizer

- **The catalogue stopped recommending software.** It is walked on every
  run and every tool it does not find prints a `[MISSING]` line telling the
  user to install it — fair for a toolchain a developer machine is expected
  to have, a nag for one it is not. Measured on the maintainer's own
  machine the two `[MISSING]` lines were GCC and **Ollama**, and the Ollama
  line was advice to install a local LLM runner offered to someone who had
  deliberately uninstalled it. The test for an entry is not "is this tool
  good" but "is a machine without it *misconfigured*", and the universal
  half of the doctor is unaffected: it reads the machine's actual PATH, so
  it finds the dead Ollama entry the uninstall left behind without needing
  to have heard of Ollama.

- **Shadowed toolchains are reported.** Every entry can exist, be unique
  and be well-formed, and the machine can still run the wrong Python: the
  first directory on PATH wins, always, and nothing in Windows says so. A
  user who installs 3.13 and keeps getting 3.11 is not looking at a broken
  install. `[CONFLICT]` names the winner, `[SHADOWED]` names each copy that
  can never be reached.

- **"Prune Dead & Duplicate Entries" — the repair half, behind its own
  confirmation.** The scan's doctrine was right and was read as an argument
  against pruning at all, which left the user with a list of four dead
  entries and an instruction to edit the registry by hand. Only what is
  *provably* safe is removed: a duplicate (the first copy already answers
  everything the second would), a malformed entry (Windows already skips
  it), and a folder missing from a **mounted internal disk**. Everything
  else is kept with its reason printed — `C:\Tools\Ollama` missing from a
  mounted `C:` is rubbish an uninstaller left, while `D:\Tools` missing
  because `D:` is a USB stick in a drawer is a working entry with the drive
  unplugged. A restore point and a readable copy of the previous PATH are
  written first, and the prune refuses to run if the backup fails.

- **PATH Doctor is a hub,** for the reason the Edge and OneDrive teardowns
  are: the scan and the prune are a pair, and the destructive half is only
  safe to offer beside the report that justifies it. `VerifyEnvironment`
  stays read-only and its guarantee stays asserted against its own source.

### Changed — the Bloatware Purge says what it means

- **Cross-Device Experience is not Phone Link.** These were one row
  matching `*YourPhone*|MicrosoftWindows.CrossDevice`, on the reading that
  the app had simply been renamed the way the Xbox app was. It had not:
  `Microsoft.YourPhone` **is** the Phone Link app, while
  `MicrosoftWindows.CrossDevice` is the system component behind *Settings →
  Bluetooth & devices → Mobile devices* — phone photos in File Explorer,
  using a phone as a connected camera — and is present on machines that
  have never opened Phone Link. Folded together, someone searching the list
  for "Phone Link" found a ticked, removable row on a machine where the app
  was not installed, and removing it took their Settings page instead. Two
  rows now, each carrying its own consequence.

- **Every pictogram carries its product's colour.** They were painted in
  one colour — the accent when the package was present, `text_faint` when
  it was not — so a purge list on a clean machine was thirty near-invisible
  grey outlines. Two things were wrong with that. The faint tone said
  "absent" a *fourth* time, after the row's own dimming, the disabled
  checkbox and the NOT PRESENT badge, and it was inconsistent: the fourteen
  rows carrying bundled brand artwork render in full colour whether present
  or not, so an absent Xbox row was vivid beside an absent Maps row that
  was a ghost. And one accent made the pictograms do half their job — a
  weather glyph and a news glyph in identical periwinkle are two shapes to
  decode, where a blue one and a red one are already told apart.

  These are **not logos** and are not claimed to be: the same bounded,
  labelled departure `DRAWN_MAP` records for the hardware-diagnostics
  marks. The alternative was re-checked rather than assumed — Iconify's
  federated search returns no square colour artwork for any of these
  products, and the marks it does return for Prime Video and Disney+ are
  wordmarks, measured at 3.25∶1 and 1.84∶1, an illegible smear in a 20px
  box. Every colour is solved against the well it actually sits in, so a
  value chosen for a vendor's white page cannot ship unreadable on
  obsidian.

- **The purge list has a rhythm.** The note under each package name was a
  word-wrapping `QLabel`, so a row's height was a function of how long
  somebody's sentence happened to be. Measured across the whole catalog at
  the dialog's own width: 49 rows in **five** distinct heights — 26 at
  71px, 9 at 72px, 12 at 76px, and outliers at 88px and 100px. The 71/72
  pair is the tell, a one-pixel difference nobody can name and everybody
  can see, which is the same "almost aligned" quality `GlassCard`'s height
  ladder exists to remove. The note is now a `ClampedLabel` on a two-line
  budget — this app's own answer to that problem, and what a card's
  description already uses — with the full string in the tooltip so the
  package names appended to it stay reachable. Three heights now, 7px
  apart, and the two outliers are gone.

- **The Office deployment step is three Fluent action cards.** They were
  already `GlassCard`s, so they already had the app's whole card material —
  bevelled frame, contact shadow, top sheen, pointer-tracking glow, ripple
  and weighted press tint. What made the step read as primitive was what
  they were handed: colour **emoji** (a rocket, a folder, a blue book) in
  the one dialog a beginner is most likely to open, and one accent for all
  three, so the icon column carried no information at all.

### Removed

- **"Fetch Missing Hardware Drivers", and the plumbing that served only
  it.** The errand moved before it died: a dashboard card in v10.9, the
  Runtimes pillar's `action` in v10.10, and gone in v10.11 along with the
  `DriverSync` dispatcher case, `Invoke-PulseDriverSync`, and the anchored
  `UsoClient.exe` path that existed for nothing else. The section `action`
  mechanism went with it — `SoftwareCatalogDialog`'s second accepted
  outcome and `main.py`'s branch on it had exactly one declared caller in
  the app's history, and generic support for a feature nothing declares
  reads as maintained while being dead. `DriverScan`, the read-only card,
  is a different task and stays; so does console mode's own driver scan,
  which never went through this code.

### Changed — motion

- **`PRESS_MS`, and hover and press on one 120ms ease-out.** The press ramp
  was a bare `90` written twice — once as the animation's duration and once
  as the timer that releases it — in different methods, with nothing saying
  they had to agree. Naming it makes the pair provably equal, which is what
  keeps an <kbd>Enter</kbd> press feeling like a click.

- **Windows' own animation setting is honoured.** *Settings →
  Accessibility → Visual effects → Animation effects* is a real
  accessibility control — it is what someone with a vestibular disorder
  turns off, and what some managed images and remote-desktop profiles
  disable wholesale — and nothing in this app had ever asked. Every hover
  ramp, press tint and glow ran at full length regardless. `motion_ms()`
  returns zero when the user has said no, which still runs the animation
  and still ends in the right resting state; it simply gets there in one
  frame, so honouring the preference is one call per `setDuration` rather
  than a branch around every ramp.

### Fixed — the Bloatware Purge was reporting the wrong machine

- **A catalog pattern named a product that had been renamed.** The Xbox
  console companion is `Microsoft.XboxApp` on Windows 10 and
  `Microsoft.GamingApp` on 11, and matching only the retired name printed
  **NOT PRESENT** beside a visible Xbox tile. A `Match` may now carry
  alternatives separated by `|` — one row, several names, which keeps the
  catalog's "one entry is one decision" promise. (Two entries would not:
  this file already carries the scar from `*CandyCrush*` beside `king.com.*`
  matching the same packages twice.)

  Phone Link was folded into the same fix on the reading that it had been
  renamed to `MicrosoftWindows.CrossDevice`, which turned out to be wrong —
  see *Cross-Device Experience is not Phone Link* above, in this same
  release. The alternatives mechanism is for a **rename**; a related but
  separate product gets its own row.

- **The scan declared a blind spot it did not have.**
  `Get-AppxProvisionedPackage -Online` needs Administrator, so an unelevated
  scan reported that staged packages could not be read — honest about the
  DISM call and wrong about the machine.
  `HKLM\…\Appx\AppxAllUserStore\Applications` holds the same set and is
  readable by everyone; measured on an unelevated shell it returns 33
  entries where DISM returned *Access is denied*. The caveat is now raised
  only when that fallback fails too.

- **A Start-menu stub was invisible to every source the scan had.** Windows
  11 pins promotional apps before anyone opens them, so until first launch
  there is no registered package and `Get-AppxPackage` reports nothing.
  `Get-StartApps` sees them, needs no rights, and is now the fourth tier.
  A user looking at a Disney+ tile while Pulse denied it existed had been
  told something plainly false.

- **`Presence` replaces a boolean that could not express any of this.** Each
  row reports the strongest claim its evidence supports — `installed`,
  `staged`, `pinned` or `absent` — and the badge says which, with a tooltip
  explaining what it means. `$Script:BloatProtected` applies to the new tier
  exactly as it does to the others.

### Fixed — the "show packages that aren't installed" toggle did nothing

- On a clean machine the dialog forced the toggle **on**, **disabled** it,
  and rendered all forty-eight rows greyed and captioned NOT PRESENT, with a
  one-line "this system is clean" label underneath. So the good news was the
  smallest text on screen, at the bottom, under three sections of evidence
  against it — and pressing the toggle did nothing because it had been
  switched off and locked. (The detection defects above are why a normal
  machine reached that state at all.)
- The checkbox maps to a **page** now rather than to a set of row
  visibilities, so one control serves both states: off is the clean page,
  on is the catalog. The redundant bottom label is gone, and the subtitle
  describes the scan instead of repeating the verdict.

### Added — every bloatware row looks like itself

- The plaque glyph was chosen per catalog **group**, so twenty-five promo
  rows were twenty-five identical trash cans in the one dialog whose whole
  job is deciding about apps one at a time. Three tiers now, the same order
  the rest of the app uses: the vendor's own mark where one exists and
  survives 20px (14 fetched into `BLOAT_LOGO_MAP`, namespaced `Bloat.<Id>`
  so the purge's key space cannot collide with winget's), this app's Fluent
  pictogram where it does not, and the group glyph as the floor — which
  nothing now reaches.
- **Disney+ and Prime Video deliberately have no mark.** Every published
  logo for either is a *wordmark*, illegible in a 20px square; the same rule
  rejected `logos:instagram`, `logos:linkedin`, `logos:spotify` and
  `logos:tiktok` in favour of their `-icon` variants. Nothing is invented
  and no lookalike is taken.
- A **"Your system is clean"** empty state — a painted mark at the plaque
  well's own scale rather than an emoji, the verdict at dialog-title weight,
  what was checked and in which senses, and one link to the catalog for
  anyone asking "does Pulse know about TikTok?".

### Removed — three controls that reopened a decision the user had made

- **The catalog's `Filter apps…` field.** It narrowed fifteen to twenty
  rows that a strip of counted, labelled chips had already narrowed. It
  also auto-focused on show, so the catalog opened with the keyboard in a
  text box rather than on the list — Space could not tick the row under the
  cursor — and it forced the group-header rule to carry an exception for a
  query state no chip press can produce. That rule is one condition now,
  and the field's row comes back as list height.

- **`Preview` on the confirmation dialog.** It accepted like `Proceed` and
  set a flag the caller read to append `-WhatIf`. A confirmation appears
  once the user has already decided and is being asked to say so; a third
  same-sized button there does not inform that decision, it reopens it —
  and two of the three accepted. The Update Center's *"Some of these apps
  are running"* made it plainest, offering to simulate an upgrade the user
  had already queued and ticked. The engine's `-WhatIf` path is untouched
  and still reached by `PlaybookDialog`, whose whole subject is a sequence
  worth rehearsing, and `_start_task` keeps the parameter.

- **The `⋯` on every catalog and Update Center row.** It opened a sheet
  whose two options were *"Automated Install (winget)"* — the row's own
  checkbox, one click further away — and *"Visit Official Website"*, which
  was the only thing the sheet added, three clicks deep. Worse, accepting
  it ran `set_all(False)`, ticked one row and deployed, so a stray press
  discarded a selection built over a minute. Both row types now carry a
  direct link button: one press opens the vendor's page in the browser and
  nothing else moves. The URL is the catalog's curated one where Pulse has
  it and a search naming the product otherwise, which is the Update
  Center's normal case since it lists every upgradable program rather than
  the catalog's forty-five. `ToolInstallWizardDialog` survives for the
  Edge / OneDrive / Store restore cards, where nothing has been ticked and
  its two options really are the two answers.

### Fixed — brand marks that shipped as solid white cards on the dark theme

- **The manifest was calling four silhouettes full-colour artwork.**
  7‑Zip, Epic Games, Ollama and MSYS2 rendered as solid black shapes bolted
  onto glaring near-white tiles, in a column where Chrome, Spotify and VLC
  sat quietly on the neutral well. The classifier asked
  `"currentColor" in body`, and a brand-logo set publishes two shapes of
  monochrome mark — the second declares nothing at all, a bare
  `<path d="…"/>`, which the SVG spec paints black. Flagged `color: true`
  they took the render-as-drawn path, painted black, and the runtime did
  the only thing left to it. `is_silhouette` reads the file for any
  declaration that actually names a colour, and the manifest test imports
  that function rather than re-implementing the rule: the old copy agreeing
  with the old fetcher is exactly what made this invisible from the tests.

- **The rescue plate had one step where it needed two.** It tried the
  resting neutral and then jumped to near-white. On the dark theme the
  resting well *lifts* with white, which helps a bright mark and harms a
  dark one, so simply not lifting is often enough — VirtualBox measures
  2.55 against the lifted plate and 3.06 against the bare surface. That
  tier exists now, and `test_contract` asserts by measurement that no mark
  this repo ships reaches the white tile on dark.

- **The contrast guard stopped at the readability floor.** It returns the
  first candidate clearing 2.6, which for Cursor's black cube on obsidian
  is `#666666` — the "nearly black, not sharp" report. Walking to the floor
  is right while a *hue* is being preserved; there is no hue in black, so
  an achromatic mark now resolves to the theme's own high-contrast
  foreground. Cursor reads `#eef1f6` at 13.6∶1 on dark and stays `#000000`
  on light.

### Changed — marks, and the surfaces they sit on

- **Two dashboard cards** that were the Runtimes pillar restated outside
  itself. *Install All Essential Dependencies* was that pillar's own
  one-click action with a card around it, running the same five packages
  blind where the button ticks them first; its dispatcher case had that one
  caller and is gone too. *Fetch Missing Hardware Drivers* was not
  duplicated but **orphaned** — the same errand as the runtimes, sitting
  outside the hub that owns it — so the pillar declares it as an `action`
  and `SoftwareCatalogDialog` grew a second accepted outcome for tasks with
  no AppId to tick. The band went with them.
- **The Startup Manager's toolbar**, standardised against the Update
  Center: Rescan moves from the bottom-left corner, diagonally opposite the
  chips that filter the list it re-reads, up beside them. The footer keeps
  only Close.
- **The Optimize banner is a link.** A full-width accented button between
  the chips and the list, rendering on a clean machine as *"⚡ Optimize
  Startup — all clear"* — the loudest control on the dialog, present only to
  announce it had nothing to do. It appears when there is something to
  optimize and is absent otherwise; the capability and its "never sweep a
  System Critical item" safeguard are unchanged.
- **`startup_row_qss` joins the shared hover recipe.** It was the third row
  factory and the last one disagreeing: it moved its *border alone* at a
  weight of 0.30, which is the "reads as inert next to a GlassCard" defect
  `dev_hub_row_qss`'s own note records having fixed, and it named the
  icon-well radius tier for a surface that is a card.

- **Node.js** takes `devicon:nodejs`, the three-face isometric solid. It
  was `logos:nodejs-icon`: the hexagon drawn as one flat silhouette with
  the facet edges cut out of it, and at 20px those cut-outs close.
- **MSYS2** is drawn. It carried `thesvg-color:mingw-w64`, which names a
  toolchain MSYS2 can install rather than MSYS2 itself.
- **WinRAR** and **OpenAL** are drawn. Both gaps were re-measured:
  OpenMoji's books-and-belt mark is CC BY-SA, which an MIT app cannot
  bundle for one row, and every published OpenAL mark is a wordmark that is
  four illegible letterforms in a 20px square.
- **BlueStacks** is the four-colour layered stack, and it is the closest
  thing in `DRAWN_MAP` to a rendition of a vendor's mark — called out as
  such in that map's own note, and the first entry to delete the day
  BlueStacks publishes to an open set.
- **The radius ramp's top step moves 16 → 20.** Three tiers is still the
  whole point; 16 sat only 4px above the surface tier, so a 900px dialog
  panel drew its container corner at almost the corner of the rows it
  holds.
- **One hover recipe for both list-row factories.** They lifted their fill
  by different means — a blend against a swap that drops off the card tier
  — and firmed their borders by different weights, inside one dialog.
- **Both selector lists move to the `md` step.** At 8px two bordered rows
  read as one 2px rule with a gap in it.
- **The modal backdrop takes a third blur pass.** Measured, and stated as
  measured: residual edge energy on synthetic app chrome goes 1.86 → 1.58
  of a 5.41 raw, so the hairlines behind a sheet stop being individually
  legible.

### Known, and deliberately not fixed here

- Adoptium's **gradient** mark variant has no source in any openly licensed
  set, so Temurin keeps its authentic solid magenta arch.
- On the **light** theme, OpenWebUI's pure-white artwork is still
  near-invisible. That is a classification problem rather than a plate
  problem: the directional plate that would fix it puts a near-black tile
  under thirteen perfectly legible logos, Chrome, Spotify and VLC among
  them. Documented on `_RESCUE_PLATE`.

---

## [10.10.0] — 2026-09-05

A MINOR bump rather than a patch, and the reason is the shape of the
release rather than its size: the tripartite catalog, the `-WhatIf`
preview system and the module integrity manifest all landed since 10.9.4
without a version of their own, and this release adds a backend task, a
new module surface and nine new bundled assets on top of them. 10.9.5
would have been a lie about all of it.

### Fixed — eight brand marks shipped as solid black blocks

- **The icon fetcher was writing a manifest record that did not describe
  the file it named.** `tools/fetch_app_icons.py` runs two passes over the
  same output path: Simple Icons first (monochrome silhouettes), then
  `LOGO_MAP` (the vendors' real full-colour artwork). The second pass
  guarded its download with `if args.force or not os.path.isfile(path)` —
  correct in the first pass, wrong in the second, because the first pass
  had *just created that file*. So the download was skipped and the
  manifest was written anyway, claiming the LOGO_MAP source and
  `color: true` over a Simple Icons silhouette.

  `color: true` means "render as drawn, do not touch the colours", and a
  Simple Icons path carries no fill at all, so it defaults to black. Eight
  marks therefore painted a solid black shape and never reached the
  contrast guard that exists to prevent exactly that — because the
  manifest had told the runtime they were not silhouettes. AnyDesk,
  Oracle VirtualBox, Visual C++, .NET Framework 3.5, Temurin and MSYS2
  were all affected; Steam and NetBeans were wrong for their own separate
  reasons below.

  The classification test could not see it either, and that is worth
  recording: it checks the artwork for `currentColor`, and a Simple Icons
  path has no fill attribute rather than a `currentColor` one. Both halves
  looked locally consistent. Only the *pairing* was wrong.

- **Steam is the authentic blue-gradient disc.** It was `logos:steam`, a
  single `#1a1918` silhouette — Steam as a near-black circle. The colour
  artwork exists under MIT (`thesvg-color:steam`) and Qt could not draw
  it: QSvgRenderer implements SVG Tiny 1.2, which has no `<symbol>` and no
  `<use>` that resolves to one, and it fails *silently* — the mark came
  out as a flat white disc, indistinguishable from a broken asset.
  `_flatten_symbols()` now rewrites that container on the way in, turning
  each `<use>` into a `<g>` with the same translate. No geometry moves and
  no colour changes; a file with no `<symbol>` is passed through
  byte-for-byte.

- **NetBeans carried the retired logo.** `logos:netbeans` is the
  Sun/Oracle-era red wireframe mesh, which at 20px is a tangle of
  hairlines in a colour the project no longer uses. Replaced with
  `devicon:netbeans` (MIT) — the current Apache NetBeans cube, built from
  filled faces rather than strokes, so it survives being small.

- **Visual C++ wears Microsoft's purple.** What that row installs is the
  *Microsoft Visual C++ Redistributable*, a Visual Studio component; the
  generic C++ hex identified the language it was written in rather than
  the product. Now `logos:visual-studio` (CC0).

- **Antigravity was a dim grey arch, not a brand mark.** Its manifest hex
  was `#000000` on the reasoning that the contrast guard would carry it to
  white on obsidian — but the guard stops at the readability floor, so
  what it actually produced was mid-grey on dark and flat black on light.
  The hex is now `#3186ff`, lifted from Antigravity's own full-colour
  artwork rather than chosen here. (That artwork cannot be used directly:
  it is a masked composition, and Qt has no `<mask>`, so it renders blank
  or as blobs spilling outside their own viewBox.)

### Added — marks for nine products that have none

- **BlueStacks, DirectX, CPU-Z, GPU-Z, CrystalDiskInfo, HWMonitor,
  HWiNFO64, FurMark and Cinebench now have icons**, and they are
  **Pulse-drawn pictograms, not the vendors' logos**. The manifest records
  `drawn: true` and `source: "pulse-drawn"` for every one, in the same
  field a fetched mark uses to name its collection, so the two can be told
  apart by anyone reading the asset folder.

  This reverses a decision this project made deliberately and had a test
  for. `test_no_mark_is_fabricated` existed because a purpose-drawn
  pictogram set was tried once and reverted, on the rule that "a mark
  which DESCRIBES software is not that software's logo". The availability
  has not changed — Iconify's federated search across every collection it
  aggregates still returns **zero** results for all nine — but the cost of
  the alternative was re-measured: nine grey "no logo available" parcels
  in a nine-row group is not a graceful fallback, it is a Hardware
  Diagnostics list with no icons in it, beside two pillars where every row
  has one.

  The guard was narrowed rather than deleted, and the half that was always
  doing the real work is untouched: **no lookalike**. The index will
  happily answer `campaignmonitor` for HWMonitor and `crystal` — the
  programming language — for CrystalDiskInfo, and a mark taken that way
  claims to be the vendor's and is not.
  `test_no_mark_is_a_lookalike` now requires every drawn mark to be
  declared in `DRAWN_MAP`, flagged in both fields, and reachable from the
  catalog. **WinRAR and OpenAL are deliberately still unmarked**: their
  gaps have different causes — a copyleft licence, and a wordmark geometry
  that cannot survive a 20px square — both of which can still close
  properly.

### Fixed — a minimize stranded every open dialog on the desktop

- **Sheets now follow the window down and back up.** A Pulse sheet is a
  frameless *top-level* window (that is what lets it paint a scrim over
  the body while the title bar stays live), and nothing minimizes a second
  top-level window when the first goes down: Qt does not, and
  `FramelessWindowHint` means Windows draws no owner relationship that
  would. Measured, not assumed — with the catalog open,
  `showMinimized()` left the sheet `isVisible() == True` at its original
  coordinates. The app vanished and a lone frosted panel stayed on the
  desktop with no title bar, no taskbar button and nothing behind it.

  `PulseDialog.park()`/`unpark()` are the third member of the family
  `moveEvent → reanchor_dialog` and `resizeEvent → refit_dialog` already
  formed. A parked sheet stays *registered as open*, because the user
  cancelled nothing — so `hideEvent` no longer deregisters one, and
  restoring re-shows every parked sheet oldest-first, so a nested wizard
  lands back in front of the sheet it was opened from rather than behind
  it.

  Aero Snap needed nothing: snapping changes the geometry as well as the
  state, so `resizeEvent` already refits every open sheet.

### Fixed — a scale change left sheets rendered for the old display

- **`logicalDotsPerInchChanged` is now watched, on the screen the window
  is actually on.** `screenChanged` fires when the window *moves* to
  another monitor; it does not fire when the monitor Pulse is already on
  is rescaled in Settings, which is the case a user produces deliberately.
  Nothing was subscribed to that signal, so every ratio-baked pixmap
  stayed at the old scale until the next theme toggle. The subscription
  moves with the window, because the signal belongs to a `QScreen` rather
  than to the application.

- **Open sheets are re-fitted, re-frosted and re-rasterised.** The
  screen-change handler dropped the icon cache and re-applied the theme,
  which covers the pages — and a sheet is not on a page. Its geometry, its
  frost (a pixmap captured at the old device-pixel ratio and blitted 1:1)
  and its row marks were all left as they were. `PulseDialog.rescale_marks`
  redraws the marks; rows opt in with a declared `RATIO_BAKED` flag rather
  than being found by duck-typing on an attribute name.

### Changed — the catalog

- **The "All" tab is a flat, continuous list.** The filter chips and the
  section headers were the same categorisation stated twice. On any single
  tab that costs nothing — one header is on screen, repeating the chip
  just pressed. On "All" it was the dominant texture: every group title in
  the pillar, stacked down the one list whose whole promise is that it is
  unfiltered. A **search query still keeps the headers**, and the
  asymmetry is deliberate: a query narrows across every group at once with
  no chip pressed, so the headers are then the only thing saying which
  part of the catalog each surviving row came from.

- **BlueStacks 5 moved to Gaming Launchers**, out of "Utilities &
  Virtualization" where it sat beside VirtualBox. Both run another
  operating system; only one of them is installed to play a game.

- **BlueStacks' package id was wrong for the life of the row.** winget has
  no `BlueStacks.BlueStacks`; the real package is `BlueStack.BlueStacks`
  (singular publisher segment, now.gg, Inc.). Every tick of that row
  queued an id that resolved to nothing and the deploy reported a clean
  skip. Found while verifying ids against the live source rather than by
  report.

- **Network & Connectivity moved to Utilities & Tools.** It was the one
  card in Software Management that installed nothing — adapter
  diagnostics, a driver-age check and a Winsock rebuild are system
  diagnostics, not an installable application. It gets its own band there
  rather than being folded into the reports, because Reset Network Stack
  is the one exception to that module's "nothing here changes a setting on
  its own" promise and the exception should be visible on the page rather
  than discovered one click in. It stays a hub, which is what keeps the
  destructive row beside the two read-only tools that say whether it is
  needed at all.

### Added — hardware diagnostics and driver acquisition

- **HWiNFO64, FurMark and Cinebench R23** join the diagnostics lineup.
  CPU-Z and GPU-Z *identify* parts and HWMonitor reads sensors at one
  moment; none of them says whether the machine survives being **worked**,
  which is the question behind "it crashes in games" and "it throttles
  after ten minutes". Package ids were verified against the live winget
  source rather than guessed — FurMark ships as `.1` and `.2` side by side
  and 2 is current, and Cinebench's only winget package is R23. None of
  the three is in the one-click dependency pass: someone whose game will
  not start is not asking to be handed a GPU stress test.

- **"Fetch Missing Hardware Drivers"** (task `DriverSync`) asks Windows
  Update's driver channel for the chipset, Realtek audio, Wi-Fi and
  Bluetooth drivers a fresh install leaves as "Unknown device". Those
  drivers *are* available — published by the vendor, under names nobody
  would search for. What was missing was the **asking**: the existing
  `DriverScan` card only READS the update agent's current answer, and on a
  fresh install that answer is "nothing pending", because no scan has run
  yet. So the module that exists to make a new machine complete reported a
  clean bill of health on exactly the machine that needed the most work.

  `USOClient StartScan` requests the scan and a COM search reports what it
  found, which is what turns an asynchronous request into something the
  card can say anything about. **Nothing is installed here** — requesting
  a scan is what makes Windows download and stage what it finds, on its
  own schedule and with its own rollback, which is the correct owner for a
  driver install. USOClient is undocumented, absent on some builds and
  declined outright where Windows Update is policy-managed, so its refusal
  is a *warning* and the report still runs; only losing the update agent
  entirely fails the task. Not elevation-gated: the scan is performed by
  the Update Orchestrator, which runs as SYSTEM, so an unelevated Pulse
  gets the same scan an elevated one does and a UAC prompt would buy
  nothing. `usoclient` joins `$Script:SystemBinaries`, since a bare
  executable name is a `$env:PATH` search the unelevated user controls.

### Removed — the single-app modal's third option

- **"Local File / Manual Selection" is gone, end to end.**
  `ToolInstallWizardDialog` presented three equal cards; every tool it
  opens for *has* a working winget package, since it is only ever reached
  from a catalog row, an update row or a bundled-app restore. So the
  automated install was the right answer in every case, and presenting it
  as one of three peers made a solved problem look like an open question.
  The local path was worse than redundant: it was the only route in the
  app that ran an arbitrary executable the engine had never seen, offered
  to a user who would first have had to find and download an installer the
  dialog was about to fetch for them.

  It is now an elevated primary **button** ("Automated Install (winget)")
  and a secondary **link** ("Visit Official Website") — a shape that says
  which of the two acts on the machine and which one leaves. The removal
  is complete rather than cosmetic: `mode == "local"`, the
  `local_installer` outcome on both selector dialogs, main.py's plumbing,
  `PowerShellTask`'s `local_installer_path`, core.ps1's
  `-LocalInstallerPath`, the `InstallLocalFile` dispatcher case and
  `Invoke-GuiLocalInstall` all went with it. A half-removed feature is
  worse than either state — an entry point nothing can reach still runs an
  arbitrary executable if something finds it.

  The argv and injection guards that used `-LocalInstallerPath` as their
  vehicle were **re-pointed at `-ScanPath`, not deleted**: same shape of
  value (a filesystem path the user picked, arbitrary contents, straight
  into an elevated process), on a parameter that still exists. A guard
  aimed at a deleted parameter proves nothing about the app.

### Internal

- 45 new tests across `tests/test_window_lifecycle.py` (13),
  `tests/test_install_wizard.py` (12) and `tests/test_catalog_pillars.py`
  (20), each confirmed **failing against the pre-fix code** before the
  change that makes it pass — 9, 9 and 13 of them respectively, with the
  remainder written as guards against the fix regressing (a dismissed
  sheet must not be resurrected by a restore; a chip must bring its header
  back; the read-only network tools must stay outside the elevation gate).
- `pytest` 1,303 collected / 1,301 passed / 2 skipped / 0 failed.
- README and ROADMAP carried a 1,012-test count that 10.9.4's own entry
  below had just corrected. It had drifted again by 291 tests across the
  releases since; both now read the number this release measured.

---

## [10.9.4] — 2026-09-03

The live console finally says what colour the backend meant, the state
pill keeps its own clock, and two numbers in the project's own docs
stopped disagreeing with this changelog.

### Added — console severity colour
- **`LiveConsole` tints every line by the severity the backend actually
  reported.** `Write-Success` / `Write-Warn` / `Write-ErrorX` colour their
  PowerShell host output with `-ForegroundColor`, and that colour never
  survives the pipe `Popen` reads from — `Console.Out` is not a console —
  so a 500-line winget/DISM transcript put a real failure in the exact
  same flat colour as routine progress noise, and the console had no way
  to answer "did anything go wrong in here?" without reading every word.
  `_console_line_tone()` recovers the severity from the TEXT these
  helpers always emit — the `SUCCESS|`/`ERROR|` verdict line, the ✓/✗
  marks, the `!` warn prefix — and applies it as a `QTextCharFormat`
  overlay on the block just written; `toPlainText()` (what copy/export
  read) is unaffected. `[DRY-RUN]`/`[WHATIF]` is checked first, so a
  simulated run's own `SUCCESS|[DRY-RUN] ... simulated` verdict reads
  amber, not green — it must not look like a real success in the one
  place meant to show it wasn't.
- **Auto-scroll now pauses for a reader who has scrolled up.** It
  previously snapped to the newest line on every single append, so
  scrolling up mid-task to re-read an error was undone by the very next
  line of output. Both `append_line` and the carriage-return path
  (`_replace_last_line` — winget/SFC/DISM progress) now check whether the
  scrollbar was already at its maximum *before* the line arrived, and
  only follow if it was.

### Added — a clock on the state pill
- **`StatePill` shows `RUNNING · 02:41` instead of a bare `RUNNING`.** The
  per-task duration history recorded for a card's own "last run" line
  (v10.1) made a *live* elapsed reading possible from data Pulse already
  collects; nothing had wired it to the pill, which said RUNNING for the
  full length of an eight-minute install with no sense of how long it had
  already run. A 1-second `QTimer` owned by the pill itself starts on
  `set_state("running")` and stops on any terminal state — no call site
  elsewhere changed.

### Fixed — the project's own docs disagreed with its own changelog
- **`ROADMAP.md` opened with "Current release: v10.0 · 80-test regression
  suite"** while the actual release was v10.9.3 at 991 collected tests —
  a fact this very changelog's own 10.9.3 entry below states. `README.md`
  carried two further stale counts (713 and 838) for the same suite,
  disagreeing with each other as well as with reality. All three now read
  the number this release measured directly (`pytest --collect-only`):
  1,012.

### Internal
- 21 new tests across `tests/test_console_polish.py` and
  `tests/test_state_pill_elapsed.py`, each written and confirmed failing
  against the pre-fix code before the corresponding change made it pass —
  the console's colour classification, the sticky-scroll rule, and the
  pill's clock arithmetic (including the minute rollover) are all pinned
  directly rather than by inspection.
- pytest 1,012 collected / 1,011 passed / 1 skipped / 0 failed.

---

## [10.9.3] — 2026-09-02

The two themes stopped rendering as two different apps.

Everything here came out of reading a light-mode and a dark-mode
screenshot of the dashboard side by side. Three of the four defects are
why the modes did not look like the same product, and none of them raises
— the suite was green through all of them.

### Fixed
- **The sidebar drew four outlined boxes in light mode.** The nav rail was
  the one place in the app painting a theme-agnostic edge: it took the
  bevel painter's own defaults (0.14 white / 0.20 black) instead of the
  theme's, and the two canvases receive that diagonal in opposite
  directions. On obsidian both halves vanish into the panel, so dark got
  the airy "ghost rail" the design specifies; on porcelain both land, so
  every entry wore a closed grey rectangle — an outline around a row whose
  fill is transparent. The weights come from the theme now, and are spent
  only where a row actually has a surface: full when selected, ramping in
  under the pointer.
- **A health tile lost its severity colour on every theme switch.** ACTIONS
  DUE is emerald at zero and amber above it — a state no threshold on the
  number itself would express — but re-theming re-derived the tone from
  the ratio and discarded the override. The same three overdue actions
  therefore read amber in whichever mode the app started in and plain
  indigo in the other. The override is stored as a token name now and
  re-resolved against whichever palette is current.
- **The search box led with a colour emoji**, the last one left in the
  app's persistent chrome, sitting above four monochrome Fluent icons it
  did not match. It is a real line icon now, rendered from the same glyph
  table at the screen's device pixel ratio, with the emoji kept as the
  fallback where Windows has no icon font.
- **The MODULES label sat two pixels left of the column it names.** The
  rail's left rule had three spellings; it has one, and the nav entries
  read it rather than repeating it.

### Changed
- **The label roles are back on the type scale.** Eleven type decisions —
  every card title, every dialog heading, the page header, the wordmark —
  were bare strings outside `TYPE`, invisible to the test that exists to
  catch exactly that. Three sizes that existed nowhere in the scale are
  steps now, added with their reasons rather than snapped onto a
  neighbour. No rendered size moves: verified by generating all 178 QSS
  strings the app can build, in both themes, against the old tables.
- **The icon plaque's retired material is gone.** Six tokens and helpers
  described a halo, an outer hairline, a lit inner rim and an accent wash
  that nothing has painted since 10.6, and the docs still described all of
  it. The module-glyph contrast floor was being computed *through* that
  dead wash — so it measured a surface the product no longer had, and
  would have kept passing if the real well had been taken to an alpha that
  swallowed the glyph. It now measures the neutral the app actually
  paints, across five surfaces where it checked one, worst case 4.12:1
  against a 3:1 floor.

### Internal
- CI's native-suite floor re-measured rather than adjusted: 991 collected,
  80 native, so a desktop-less runner executes 911 and the floor moves
  670 → 950. The native subset has *shrunk* (115 → 80) while the suite
  grew, which the old figures had no way to show.
- pytest 990 passed / 0 failed. Every new guard was confirmed to fail
  against the shipped behaviour before it passed against the fix.

---

## [10.9.2] — 2026-08-31

A modern Setup wizard, and four defects that only a long session would
have shown you.

The installer stopped shipping stock Inno clipart — which it had been
doing by omission rather than by choice, since Inno supplies its own when
you name none. The other four are the kind that pass every test: a state
badge that could report the world as it was before your click, a modal
that was never deleted, a revert that announced it had applied, and an
apply-direction idempotence check that was never asked in reverse.

### Fixed — a card could report the state it had BEFORE the action
- **A state refresh requested while one was already running was dropped,
  not queued.** `_refresh_tweak_state` returned early when a probe was in
  flight, which reads as harmless de-duplication and was not: both callers
  that matter fire 400ms after a task ends, and a probe takes about a
  second (measured: 0.91-0.99s for `GetTweakState`). Any task finishing
  within roughly a second of a previous refresh therefore lost its own
  refresh permanently, and the card kept its pre-action badge until some
  later, unrelated action happened to schedule another probe — "not
  applied" sitting under a tweak that had just succeeded. The likeliest
  ways to hit it were also the most ordinary: two quick tweaks in a row, or
  a first action taken while the startup probe was still running. A
  pending request is now remembered and served when the probe in flight
  finishes.

### Fixed — every modal the shell opened lived until the app quit
- **No modal was ever deleted.** Each one is built as `SomeDialog(self,
  …)` — parented to the window — and dropped when the local goes out of
  scope; the C++ object belongs to `PulseApp` and outlives every one of
  them. Measured: ten Ctrl+K presses left ten live `CommandPalette`s
  holding 120 list rows and 970 child QObjects between them, and all
  twenty-two call sites through `_exec_dialog` had the same shape. The
  funnel now deletes what it showed. Deferred deletion is what makes that
  safe in one place: every caller reads its result (`chosen_item`,
  `selected_ids`) synchronously on the next line, before the event loop
  turns. The playbook's run-mode dialog is deliberately exempt — it calls
  `exec()` itself because its lifetime belongs to the run, not the call.

### Fixed — reverting a tweak announced that it had applied one
- **`Invoke-Tweak` printed "`<Key>` applied successfully" in both
  directions**, so reverting Dark Mode wrote "DarkMode applied
  successfully" into the live console. The message now follows the
  direction.
- **Only the apply direction was asked whether it had anything to do.**
  `Test-TweakAlreadyOn` was consulted for `State="On"` alone, so
  re-reverting an already-reverted tweak walked the whole write path again
  and reported success for a no-op. The end state was never wrong — the
  values written are the ones already there, and the snapshot layer is
  first-write-wins — but it was the half of idempotence a user can see.
  `Test-TweakInState` now answers for either direction; the original
  single-direction helper is kept as a shim for the console menus.

### Changed — the idle brand mark repaints at the rate it needs
- `BrandMark` repainted on every one of Qt's 60Hz animation ticks, which
  also repainted every transparent ancestor between it and the window.
  Quantising the breath to 24 steps takes it to ~19 repaints a second —
  474/s against 640/s across the whole window, a 27% reduction — with no
  visible difference in a 2.6s sine ease. Idle CPU is directionally better
  (median 3.67% of a core against 4.14%, n=5) but that difference sits
  inside this machine's measurement noise, so it is reported as a paint
  reduction rather than a CPU win. See the note in the code: most of the
  remaining idle cost is the 60Hz animation machinery itself, not painting.

### Changed — the Setup wizard stopped looking like 2009
- **The stock Inno artwork was never removed, because there was nothing to
  remove.** `pulse.iss` set neither `WizardImageFile` nor
  `WizardSmallImageFile`, and Inno does not default to "no image" — with
  `WizardStyle=modern` it supplies its own teal abstract graphic. Every
  Pulse installer up to 10.9.1 therefore shipped stock Inno clipart *by
  omission*. Both directives are now set, so the artwork is overridden
  rather than inherited.
- **Real dark mode, following the user's Windows setting.**
  `WizardStyle=modern dynamic windows11`. Inno 6.6 added native dark mode
  and custom styles; 6.7.3 is what this builds against. `dynamic` rather
  than forced `dark` on purpose: Pulse's own UI defaults to dark and offers
  a toggle, so an installer that hard-forced dark would be the one surface
  in the product ignoring the same system preference the app respects.
  `windows11` supplies a deliberate light counterpart, and is what themes
  the controls — the licence memo's border, the tasks checkboxes, the
  buttons.
- **Pulse's own mark, at every DPI.** A dark sidebar banner (star, wordmark,
  accent hairline) and a transparent header mark, rendered at five scales
  each from 100% to 200% so Inno never has to upscale. Generated by the new
  `tools/make_installer_art.py` from `assets/pulse.ico` — the real brand
  asset, matted off its tile, never redrawn. The header mark is PNG with
  alpha precisely so ONE file serves both appearances: it sits directly on
  a page that is off-white in light mode and near-black in dark, and
  anything with a background of its own would show as a rectangle in one of
  them.
- **One page fewer.** `DisableReadyPage=yes`. The Ready page recites the
  user's own choices back one screen after they made them; with a single
  optional task there is nothing on it they have not just seen. The flow is
  now Licence → Destination → Tasks → Install → Finished.
- Verified by compiling throwaway light and dark previews and driving them
  through every page. Not asserted from the source alone: the source says
  what was asked for, and a screenshot says what Windows actually drew.

### Fixed — a build-only dependency that was only ever there by accident
- `Pillow` is now declared in `requirements-dev.txt`. The new wizard-art
  tool needs it, and so do the packaging tests that read each image back to
  check it is the size its name claims and that the header mark still
  carries alpha. It was present on the author's machine only as a
  dependency of an unrelated package — the exact shape of a thing that
  passes locally and fails on a clean runner.

### Added — guards for the wizard's appearance
- The stock artwork cannot come back by deletion: both image directives
  must be set, non-blank, and must not point at a `compiler:` bitmap.
- Every image `pulse.iss` names must exist, and its pixel size must match
  the size in its filename — a correctly-named wrong-sized file would
  silently reintroduce the upscaling the per-DPI set exists to avoid.
- The header mark must be a PNG with genuinely transparent pixels.
- `WizardStyle` must stay `dynamic` (never forced `dark`), no `[Setup]`
  directive may be written twice, and `WizardResizable` — dropped in Inno
  6.7, a no-op on every version before it, and still silently accepted by
  the compiler — must not be resurrected.

---

## [10.9.1] — 2026-08-30

The build that actually contains what 10.9.0 announced.

Five defects, and what they have in common is that every one of them was
invisible from a green test run: a spec omission that only changed the
frozen build, a time budget enforced against a walk that had already
finished, a scan that crashed on the input it existed to diagnose, a path
test that answered about the wrong file, and a success line printed for
work that never happened.

### Fixed — the release build was missing its brand marks
- **No vendor logo shipped in any built copy of v10.9.0.** `main.spec` had
  no `assets/appicons` entry, so none of the 37 marks or their manifest
  reached the bundle: every catalog row fell through to the neutral grey
  glyph, in the released build only. Both halves of the silence were by
  design — `appicons._manifest()` degrades a missing manifest to "no
  bundled marks" so decoration can never stop the installer UI opening, and
  every icon test reads the source tree — so nothing anywhere looked inside
  the bundle. Verified against a real rebuild: 0 marks before, 37 after.
  `tools/build_release.ps1` now fails the build if the marks are absent,
  and a new packaging test derives the required resources from the
  `find_resource()` / `resource_dirs()` call sites so the next one is
  covered the day it is written.

### Fixed — the Storage Analyzer ignored its own time budget
- **A 90-second budget that could run for minutes.** `Measure-DirectorySize`
  assigned a recursive `Get-ChildItem` to a variable, which runs the
  pipeline to completion — so the entire tree was walked before the
  deadline was consulted once, and the accumulator grew an object per file
  on the volume. Measured: a scan of `C:\` was still going after nine
  minutes; the only real bound was the GUI's 900-second timeout, which
  surfaces as a wedged task rather than the partial report intended. The
  walk is now an explicit lazy enumeration with the deadline tested per
  directory and per file. Same scan: 119 seconds, reported as partial.

### Fixed — the PATH Doctor crashed on the entry it existed to find
- **One malformed PATH entry aborted the whole scan.** `Test-Path` does not
  return `$false` for a path containing `|`, `<` or `>` — it throws, and
  `$ErrorActionPreference = "Stop"` turned that into the task's verdict
  (`##PULSE##ERROR|Illegal characters in path.`) with no report at all. The
  probe is guarded, and an unparseable entry is now its own `[INVALID]`
  finding, kept distinct from `[DEAD]` because "the folder does not exist"
  is the wrong advice for a string that could never have named one.

### Fixed — a file the user picked could be reported as missing
- **`[` and `]` are legal in Windows filenames, and `-Path` reads them as a
  character class.** `Invoke-GuiLocalInstall` and the Office ODT flow
  probed picker-supplied paths with `-Path`, so a real `setup [1].exe` —
  what a browser names a second download of the same installer — was
  rejected as "Installer file not found", as was any deployment folder with
  a bracket in its name. Both now use `-LiteralPath`, the idiom
  `Disable-StartupItem` already carried for `Game [2].lnk`.

### Fixed — the purge could claim a removal it had not performed
- **"Removed News" for a package that was already gone.** An empty pipeline
  is not an error in PowerShell: when `Get-AppxPackage` matched nothing,
  `Remove-AppxPackage` was never invoked, no exception was raised, and the
  success line after it ran anyway — counting a removal that never
  happened. The package is now enumerated first, and "already gone by the
  time the purge reached it" is reported as what it is.

### Added — guards for invariants that were only ever comments
- The installer's post-install launch flags (`runasoriginaluser`,
  `shellexec`), which are what keep Windows App Control from refusing the
  "Launch PULSE" checkbox with error 4551.
- Catalog-to-icon coverage in both directions: an app added without a mark
  now fails, and so does a mark left behind for an app the catalog dropped.
- `SEARCH_ALIASES` keys must be stored already normalised — an alias
  written with a hamza'd alef is unreachable for the life of the table, and
  looks exactly like a word nobody added.
- `Esc` closes the Command Palette without launching the highlighted row.

---

## [10.9.0] — 2026-08-30

Silent, resilient, and drawn in the vendors' own colours.

### Fixed — nothing flashes a console any more
- **Two backend launches allocated a console window and threw it over the
  UI.** The bloatware codec uninstaller (`08-Privacy.ps1`) and the
  local-file installer (`04-SoftwareEngine.ps1`) called `Start-Process`
  without `-NoNewWindow`, so a *silent* uninstall showed a black box for as
  long as it ran. Both now share the engine's console, which — because the
  engine is spawned with `CREATE_NO_WINDOW` — is no console at all. The
  Python side was already correct; both halves are now pinned by tests that
  read every launch site individually, because one call carrying the flag
  has never made its neighbour safe.

### Fixed — uninstalls that report the truth
- **OneDrive: "already gone" is a success state.** Exit code
  `-2147219813` (`0x8004069B`) means the product is not registered for this
  user — and since Windows leaves the setup stub in System32 regardless,
  the purge found an uninstaller, ran it, and reported a hard failure for a
  machine already in the state the user asked for. That code, and a missing
  `OneDriveSetup.exe` entirely, now report `AlreadyRemoved` and run the same
  cleanup a live uninstall does.
- **The leftovers are cleared on every path.** `HKCU\Software\Microsoft\
  OneDrive` (the account, tenant and sync-endpoint hive) and the two
  Explorer namespace CLSIDs outlive the client, which is why a "removed"
  OneDrive kept a dead cloud folder in the sidebar. Folders are deleted
  **only when empty** — a sync root can hold the only copy of a file that
  never finished uploading, so the emptiness test recurses and stops at the
  first file found.
- **Edge: exit 93 is a refusal, not a fault.** `setup.exe` returns it for
  `UNINSTALL_NOT_ALLOWED`, and winget's `1603` is the same wall through the
  MSI layer. Retrying reproduces it forever, which is exactly what the
  previous implementation did. Both codes now ESCALATE: Microsoft's own
  `AllowUninstall` EdgeUpdate policy, then the DMA-compliant EEA region
  path, then forceful package deregistration. The policy and the region are
  each restored in a `finally` — GeoID feeds regional defaults well outside
  this app, and a utility that quietly moved a user to another country to
  win an argument with a browser would be doing something they could never
  trace back.
- **Edge is deprovisioned as well as unregistered.** `Remove-AppxPackage`
  unregisters it for the users who have it; only
  `Remove-AppxProvisionedPackage` takes it out of the image, which is what
  stops it returning for the next user to sign in.

### Changed — authentic full-colour brand marks
- **The catalog was 34 recoloured silhouettes to 2 real logos.** Simple
  Icons is a monochrome set, so Chrome was a flat blue disc and Steam a
  flat black one — authentic in shape, and missing the exact thing that
  makes those marks recognisable at 20px. The fetcher now prefers the CC0
  `logos` collection and the MIT `thesvg-color` / `devicon` sets: **36 of
  37 marks are full colour**, including Chrome, Steam, Epic Games,
  Rockstar, Java, .NET and MSI Afterburner. Cursor stays monochrome because
  its own brand cube is.
- **One presentation for every icon**: a 20px mark centred in a 36px well
  at an 8px radius. Brand SVGs disagree about their own internal padding,
  so "as large as fits" produced a column at visibly different optical
  sizes. The well's GEOMETRY is fixed and only its TONE is measured — black
  artwork gets the near-white plate an app store would give it, everything
  else keeps a quiet neutral, and the two fallback tiers sit on the same
  plate so one unknown app never looks broken.
- **Six apps still have no bundled mark, and nothing was invented for
  them.** BlueStacks, DirectX, CPU-Z, GPU-Z, HWMonitor and CrystalDiskInfo
  have no authentic logo in any open licensed set — re-measured across the
  full Simple Icons index, the `logos` collection, both MIT sets and
  Iconify's federated search. The near-misses are traps the search returns
  readily: `campaignmonitor` for HWMonitor, `crystal` (the programming
  language) for CrystalDiskInfo, `unrealengine` for Epic. A wrong logo is
  worse than no logo.

### Fixed — the hover border stopped changing the card's shape
- **Measured before it was touched: a hovered card painted 116 pixels of
  accent ink OUTSIDE its own rounded corners** (alpha up to 58, against 8
  pixels at alpha 13 at rest). The QSS was already geometry-stable in every
  state; the cause was the glow's 5px pen, centred on a path 1px inside the
  boundary, putting 1.5px of itself past the card at the corners. A
  silhouette that changes between two states reads as the box having moved.
  The edge painters now clip to the surface's own path and the halo is
  inset by half its pen width, so the light stops exactly where the card
  does. Inside the boundary nothing changed.

### Added — search that speaks the user's language
- **Arabic queries reach the operations they name.** `تحديث` → Check for
  Updates, `تنظيف` → Aggressive Cache Clean, `تسريع` → Optimize Drives,
  `برامج` → Software Catalog. The query is normalised first: harakat are
  optional, tatweel is decoration, and the alef, yeh and ta-marbuta forms
  depend on the keyboard — so the same word typed four ways folds to one
  string before anything compares it. The query is translated into the
  words the interface already uses; the results stay in the language the
  rest of the app is written in.
- **Typo tolerance**, as a bounded Damerau-Levenshtein pass over title
  WORDS: `cahce` finds Aggressive Cache Clean, `powr` finds the power plan,
  `startap` finds the Startup Manager. Bounded at one edit for short
  queries and two for long ones, and scored below every deliberate match —
  at distance 5 every short word is near every other short word.
- **English verbs**, for the same reason: a user types `uninstall` far more
  often than the noun a card happens to be titled with.
- **Group headings belong to their own rows again** — 12px of air above,
  tight below, and a hairline closing the group before. Bottom-aligned in a
  short box, a heading sat nearly equidistant between two groups and the
  list read as one undifferentiated column.

### Changed — chrome
- **The version appears once.** `v10.8.0` and a `BETA` pill sat immediately
  right of the title-bar wordmark, duplicating the sidebar status rail's
  `PULSE v10.9.0 · BETA` — which is also a button that checks for updates.
  One home, and it is the one that does something.
- **The title-bar brand lockup hides on the dashboard**, which carries its
  own masthead at six times the size forty pixels below it, and returns on
  every other view where it is the only thing naming the app.

### Fixed — packaging
- **Inno Setup's "launch when Setup finishes" no longer trips Windows App
  Control error 4551.** Setup runs elevated, so a direct `CreateProcess` of
  an exe whose own manifest asks for `requireAdministrator` is the shape
  App Control blocks. `shellexec` routes it through `ShellExecuteEx` for a
  normal elevation handshake, and `runasoriginaluser` starts it as the
  signed-in user — which is also what makes the first launch write its
  theme, geometry and log under the profile the user will actually look in.

### Fixed — tests
- **A once-in-ten-runs failure was a race, not a flaky widget.** Two
  bloatware assertions read `isVisible()` after a fixed 60ms settle, and
  showing a top-level window is asynchronous — inside the full suite it
  occasionally took longer. `conftest.wait_until` waits on the condition
  instead, which removes the race rather than re-tuning the sleep.

---

## [10.8.0] — 2026-08-30

Bloatware that stays removed.

### Added — the bloatware purge, in three tiers
- **`Remove-AppxPackage` alone is a temporary fix, and that is why removed
  apps came back.** The purge now runs three tiers, and skipping any one of
  them is a different way for the same app to return:
  1. the INSTALLED package, for every profile;
  2. the PROVISIONED template — the staged copy servicing re-applies, which
     is what puts an app back after a feature update or on a new profile;
  3. the CONTENT DELIVERY subscription that silently reinstalls promotional
     apps and re-pins their tiles on its own schedule
     (`SilentInstalledAppsEnabled`, `SubscribedContent-338388Enabled`,
     `PreInstalledAppsEnabled`, `OemPreInstalledAppsEnabled`,
     `SubscribedContent-338389Enabled`, `ContentDeliveryAllowed`), plus a
     Start-menu tile-cache rebuild so a dead tile stops being a live
     install link.
  Tier 3 is the one that makes the other two permanent. Every value is
  snapshotted through `Backup-OriginalRegValue`, so **Reset All Tweaks**
  puts the user's own settings back like any other policy Pulse writes.
- **A classified catalog replaces the flat name list.** 30 bare package
  names became 48 entries carrying an Id, a display name, a layer and a
  sentence saying what removing it costs — because a user looking at
  `Microsoft.549981C3F5F10` cannot tell it is Cortana, and a user looking
  at `Microsoft.XboxGamingOverlay` cannot tell that removing it takes Game
  Bar's screen capture with it. Four layers: `promo` (Instagram, Prime
  Video, Messenger, TikTok, Facebook, Disney+, the Spotify Store stub, the
  King suite, Sudoku, Solitaire, To Do, OneNote for Windows 10, Paint 3D
  and the rest), `core` (Phone Link and its host, Copilot and its web
  wrapper, Cortana, Mail and Calendar, the four Bing feeds, Maps, Feedback
  Hub, Get Help, Tips, Widgets), `gaming` (the Xbox stack) and `codec`
  (K-Lite, removed through the registry's uninstall string rather than the
  AppX pipeline).
- **The Xbox tier is optional and stays untouched by a bulk purge.** Game
  Bar's overlay is what Win+G opens and what most capture tools hook, and
  Store games sign in through `XboxIdentityProvider`. A control labelled
  "Select All Bloatware" that swept those would be the single most
  damaging click in the app, so `Optional` entries are never ticked by
  Select All and never removed by a headless `-Task RemoveBloatware`.
  **This changes `ApplyAllPrivacy`**, which previously took the whole Xbox
  stack with it.
- **Matching moved to wildcards, and wildcards needed a net.** Publisher
  prefixes and package suffixes move between builds — Phone Link is
  `Microsoft.YourPhone` on one and `WindowsPhoneExperienceHost` on the
  next — so the catalog matches on stable fragments. The cost is that a
  pattern can grow a match nobody intended, and the thing it grows a match
  on might be the shell: every candidate is therefore filtered through
  `$Script:BloatProtected` (the Store, winget, the VCLibs/.NET Native/WinUI
  runtimes, the shell and Start hosts, Search, Windows Security, Settings)
  and a pattern that reaches one of those **fails closed** — recorded as
  blocked, named in the log, never removed.

### Added — the Bloatware Purge selector
- **Scan first, then decide.** The card used to remove whatever the catalog
  listed without ever saying which of those were on the machine. It now
  opens a selector that scans, groups by layer, badges each row
  DETECTED / NOT PRESENT, names the actual package ids, and hands back
  exactly the shape every other selector does — a list on `-AppIds`, so the
  concurrency guard, the live console and the toasts are unchanged.
- **The selector replaces the confirm sheet rather than sitting behind
  one.** It names every package it is about to remove, which is a stronger
  confirmation than a yes/no dialog and a worse experience to click through
  twice.
- **Absent rows are folded away by default.** The catalog is 48 entries and
  a clean machine has one of them; the first build buried that one result
  under forty-seven "NOT PRESENT" rows across three sections. The section
  headers still report "1 of 25 present", and one checkbox unfolds the rest.
- **The scan is unprivileged; the purge is not.** Enumerating packages
  needs no rights, so opening the dialog never raises a UAC prompt. Reading
  the PROVISIONED list does need elevation, and when it fails the dialog
  says so — "clean" and "clean as far as I could see" are different claims,
  and only the second is true unelevated.

### Fixed
- **The applied-state probe would have reported every machine clean.**
  `11-StateProbe.ps1` tested the catalog with `-contains`, which is exact
  equality; against a list that had become wildcards it matches nothing,
  and "nothing remaining" is that probe's definition of APPLIED. It
  survived a live check only because two catalog entries are still literal
  names. Now matched with `-like`.

### Tests
- `tests/backend/Bloatware.Tests.ps1` — 20 Pester cases against a **mocked
  AppX inventory**. `Resolve-BloatwareTargets` takes the installed,
  provisioned and protected lists as arguments precisely so the dangerous
  rules can be exercised without removing anything: a protected package
  caught by a catalog wildcard, an entry that is provisioned but not
  installed, an empty selection meaning "the recommended set" rather than
  "everything", and a deliberately reckless `*Windows*` pattern that must
  fail closed.
- `tests/test_bloatware.py` — 13 cases on the seam between the two halves
  (every catalog group has a section and a plaque glyph, the optional tier
  agrees end to end) and on the safety policy only the GUI enforces
  (Select All never sweeps the optional tier, an absent package can never
  be selected).

---

## [10.7.0] — 2026-08-29

One accent, flat surfaces, and a shell that stops moving underneath you.

### Changed — the semantic palette
- **Seven module colours collapse to one interactive accent**, in both
  themes. The "Spectrum" identity was solved harder than anything else in
  the palette — a contrast floor per colour, peer parity measured
  in-plaque, an OKLCh chroma ceiling, a pairwise ΔE floor so no two
  modules rendered as one colour — and every one of those constraints was
  met while the result stayed the app's loudest problem. A module colour is
  constant INSIDE the module it names and redundant BETWEEN modules (the
  page header, the breadcrumb and the selected nav rail have already said
  where you are), so the hue was never distinguishing anything the user
  was looking at. What it did do was spend the whole chromatic budget on
  decoration, leaving emerald, amber and ruby competing with teal, pink
  and violet for the eye.
- **The brand sweep re-hues violet → magenta to indigo → cyan**, at FIXED
  LUMINANCE. WCAG's ratio is a function of luminance alone, so every
  measured relationship in the app — the beta pill, the update badge's
  tone ordering, the nav indicator, the aurora edge — carries over
  untouched and only the hue moves. Chroma falls 10.79 → 8.53 and
  12.01 → 7.17 as a consequence of the hue, not as a second edit.
- `test_no_two_modules_are_the_same_colour` **inverts** into
  `test_every_module_resolves_to_the_one_interactive_accent`, and a new
  ΔE floor guards the four tones that now do all the work (accent, ok,
  warn, err) — the guarantee it was making matters more with one accent,
  not less.

### Changed — surfaces are flat
- **No surface paints a gradient across its own face.** Every elevated
  surface was a `glass_fill`: a white sheen running down into the base
  over its top 13–20%. Consistent, and still the loudest thing on a
  category page — fourteen cards is fourteen luminance ramps on the exact
  surfaces whose job is to be a calm plate for text. Elevation is bought
  twice over at the EDGE, where it costs the plate nothing: the 1px
  hairline, plus the painted top sheen and multi-layer cast shadow.
- **The dark stack is the two neutrals the design language has**: canvas
  `#090A0B`, elevated surface `#121418`. v14 had spent the elevated value
  on the CONTAINERS, so the sidebar and content frame sat at card
  brightness and cards had to climb above them — three tones, with the
  card in the wrong place.
- **One hover weight, app-wide.** A card lifted toward indigo at 0.085
  while a menu row lifted toward white at 0.06: same pointer, same
  meaning, two colours at two weights depending on what it was over.

### Changed — the shell
- **The dashboard is a System Health & Quick Hub.** Four KPI tiles (CPU,
  memory, system drive, and the count of overdue operations across every
  module) sit above the quick actions, at ~84px against the 210px band the
  v1.0 RC pass deleted. The pending count is computed inside
  `_refresh_card_badges` — the one place the state probe and the run
  history are reconciled — so it cannot drift from the ACTION DUE chips
  the cards themselves are wearing.
- **One status rail closes the sidebar**, replacing four surfaces: the
  title-bar theme toggle, a full-width elevate CTA (or a full-width admin
  chip in its place), and the version line. ~110px becomes 36.
- **The title bar has no client holes left.** The theme toggle was an
  ordinary Qt button inside a strip answered entirely as HTCAPTION, so it
  needed a hand-measured HTCLIENT hole (`_over_theme_button`, DPI-aware
  physical-pixel mapping that had to track the button's geometry) just to
  receive a click. Both are gone;
  `test_the_caption_strip_has_no_client_holes_left` keeps it uniform.
- **The brand mark splits into a hero and a logo.** The title-bar
  instance was a Light-weight glyph at 58% of a 26px box, in the mid-tone
  accent, breathing down to 45% opacity — four choices each costing
  contrast. The static face is DemiBold, 20px in a 30px box (the app's own
  plaque glyph size), full opacity, painted in the brand sweep. The 58px
  dashboard mark still breathes.
- **The machine spec caption is gone** — `Windows 11 Professional · Build
  26200 · 12 Cores · 31.8 GB`, four facts that never change while the app
  is open, three of which the health row now reports live in the units
  that matter.

### Changed — the command palette
- **Results group under module dividers.** Rows were one concatenated
  string (icon, title, category, and the reason a catalog card matched),
  so they had one alignment: the module name was repeated on every row and
  long titles were pushed into an ellipsis by context nobody read twice.
  Rows are widgets now — glyph, title, right-aligned hint — with a `↵`
  keycap on the active row.
- Groups are ordered by their own best-scoring member, so **grouping costs
  no relevance**: the top hit is still the first row, it has simply
  acquired a heading. Arrow keys step over the dividers and wrap.
- **A hint bar states the palette's own bindings** (`↑↓ navigate · ↵ run ·
  esc close`) with a live result count. The app's only keyboard-first
  surface shipped with nothing saying what its keys did.
- The search field became a bordered frame around a chromeless input so it
  can carry a leading search mark; its focus ring moves to a dynamic
  property, because QSS has no parent selector and a `:focus` rule on the
  input would light a border nobody draws.

### Fixed — dialogs stop reserving space for content that is not there
- **`FitScroll` measured its content at the wrong width.**
  `layout.sizeHint()` is measured against the layout's PREFERRED width, and
  every wrapping label in the app prefers a narrower column than an 840px
  selector panel gives it — so the hint described a taller, skinnier
  version of the content than the one that got painted. The dialog sized
  itself to that phantom, the real text wrapped onto fewer lines, and the
  difference became dead space under the last row. Measured on the DNS
  switcher: 45px of void on a 467px dialog, entirely from asking the wrong
  question. Height-for-width is used where the layout has it, and a width
  change now invalidates the hint the same way a row change does.

### Changed — one spacing vocabulary
- **`SPACE` gains `ml` (20)** — the ramp's only 8px gap, and exactly where
  a dialog panel's padding wants to sit. **`PAD` names two of its steps**:
  `surface` (16) for anything with a hairline that sits in the layout,
  `sheet` (20) for a panel that floats. Dialogs drop from an unexplained
  24/24/24/16 to a square 20.
- **Home and a module page share one content column.** Both are swapped
  into the same stack inside the same content frame, and five containers
  had five padding recipes for one question: measured at 1500px wide, the
  dashboard's column started at x=347 and a category page's at x=331, so
  the content jumped sideways on every navigation.
- **One card-grid gutter (16px)** across the health row, the quick actions
  and every module page. Three grids ran at 12, 24 and 16 — and the first
  two sit one above the other on the same screen.
- **The quick actions are a 2×3 block at every width.** v14 allowed six
  columns from ~1440p up; at 2560 maximised that gave a 340px card whose
  own title wrapped, above a void. A capped-and-centred content measure was
  tried as the alternative and removed — it re-introduced the column jump
  at exactly the sizes this app is used at.
- Catalog tabs, the filter field, the page's filter combo, the storage
  drive picker and the Back/Home pills all move onto `CONTROL_H`; the
  control-height exemption list shrinks rather than grows.

### Changed — every launch elevates
- **The manifest now requests `requireAdministrator`** (`uac_admin=True` in
  `main.spec`), so Windows prompts for UAC before Pulse starts and the
  process always holds an Administrator token. ~24 of Pulse's tasks write
  HKLM, services or machine state, and prompting separately for each of
  them interrupts the work the tool was opened to do.
- **This reverses a v1.0 decision, and its consequences are real rather
  than theoretical.** Two are documented in the spec and accepted:
  the per-task elevation UI (`ElevatePromptDialog`, the sidebar CTA, the
  locked-card affordance, the "Not Elevated" chip) is now unreachable in
  the packaged app — it still runs from source; and packages whose
  installers set `elevationProhibited` (Spotify is the catalogued example)
  can no longer be installed through Pulse at all, because there is no
  unelevated mode left to fall back to.
- **Five messages that told the user to "run Pulse without elevating" are
  rewritten**, because that advice became impossible to follow. Being
  un-installable is a cost of this flag; advice that cannot be followed is
  a bug, and `test_packaging` now guards the difference.

### Changed — one place for everything Pulse writes
- **All logs, backups and downloads live under `%LOCALAPPDATA%\PULSE\`**:
  `Logs\`, `Backups\{Edge,OneDrive,Startup,Drivers}\` and `updates\`.
  Resolved through a single `Get-PulseDataPath` helper that creates the
  directory on the way, so a future writer cannot invent a fifth location
  by writing its own `Join-Path`.
- **Nothing is written to the Desktop any more.** Four backup folders were
  still landing there — `Pulse_EdgeBackup`, `Pulse_OneDriveBackup`,
  `Pulse_StartupBackup`, `Pulse_DriverBackup` — on the one surface where
  clutter is most visible, and on exactly the folder most likely to be
  cloud-synced, so a driver backup could upload itself. The log moved off
  the Desktop in v6.1 for that reason; the backups had the same problem
  and were left behind.
- **Legacy folders are MOVED, not read in place**, including the
  pre-rebrand `HTCore_*` names. A backup the user can still find is the
  point of taking one, so leaving the old copy behind would let "Open
  Backup Folder" and the restore path disagree about which snapshot is
  current. The Startup Manager's old code re-pointed its variable at the
  legacy folder instead of moving it, which had exactly that effect.
- The GUI's "Open Backup Folder" action resolves the new home first, with
  every historical location behind it, so a machine whose engine has not
  yet run and migrated still opens the right thing.

### Fixed
- `test_closing_settles_all_three_background_threads` held a Python handle
  on a QThread across the `deleteLater()` its own drain loop delivers, and
  raised `Internal C++ object already deleted` intermittently under load.
  The thread going away is what the loop is waiting for, so that is now
  the success case rather than a failure.
- Seven user-facing messages named a Desktop folder that no longer exists
  — a message pointing at the wrong place is as broken as writing there,
  since the user goes looking, finds nothing, and concludes no backup was
  taken. `tests/test_data_paths.py` guards both halves.
- `Restore-EdgeState`'s v5.x read fallback is gone rather than relocated:
  with the migration moving that folder at start-up, a second read path
  aimed at it could only ever disagree with the first.

---

## [10.6.0] — 2026-08-29

The background is gone, the dialogs fit what is in them, and every leading
icon is the same object.

### Removed — the ambient field, entirely
- **The canvas is one two-stop gradient (`#101216` → `#090A0B`) and
  nothing else.** v10.5 froze the ambient field; this release deletes it —
  five aurora orbs, 126 depth-tiered stars, the raster renderer, the
  OpenGL 3.3 renderer, the capability probe that chose between them, the
  frame governor, the deferral mechanism, and the occlusion system
  (`_sync_ambient_occluders`, `_queue_occluder_sync`, `_viewport_clip`,
  `GlassCard.opaque_core`, `theme.is_opaque`, `theme.opaque_core`) that
  existed only to stop it repainting pixels nobody could see. ~2,600 lines.
  A still field is a picture, and the picture it drew was noise over a
  gradient the shell was already painting underneath it.
- `PULSE_AMBIENT` and the OpenGL 3.3 optional requirement go with it.

### Changed — dialogs fit their content
- **Selectors hug their height.** A selector used to be handed a FIXED
  height derived from the window, so the Update Center holding ONE update
  rendered at the same size as one holding thirty — ~500px of empty black
  under a single row, which is the screenshot this release exists to
  delete. A one-row Update Center is now 255px tall; a 60-row one stops at
  the cap and scrolls inside it.
- Two causes, both fixed. `FitScroll` reports the height its CONTENT wants
  (a plain QScrollArea has no opinion, being a viewport onto something
  arbitrarily large) and subscribes to the content's LayoutRequest, so a
  list that streams rows in after construction re-measures itself.
  `fit_stack` makes a QStackedWidget report the CURRENT page rather than
  its tallest — the Update Center's one-row results page was reserving the
  height of its empty-state page, ~90px of black, forever.
- **Selector width comes down 800–1280 → 760–840**, and the action band
  stays 580–640. Past ~840 a row's text runs beyond the measure at which
  prose stays readable and a two-column row becomes two things separated
  by a void. The documented exception survives: a content floor wider than
  the band still wins, because a ceiling that clipped content would be
  choosing empty margins over legibility.

### Changed — one icon, one well, one row
- **Every leading icon is a 36×36 well, radius 8, filled
  `rgba(255,255,255,0.04)`** (inverted for light). It used to be four
  accent-tinted passes — an ambient halo walking outward through reserved
  padding, a gradient wash, an outer hairline and a lit inner rim — in the
  module's own colour, in both the card grid and the sidebar. Six accents
  across fourteen cards is six competing hues on one screen, and the glyph
  inside each well already carried that colour, so the well was saying it
  twice. The colour stays on the glyph; the well became a surface.
- `IconPlaque._PAD` is 0, so the widget IS the well: a leading icon is
  exactly `PLAQUE_SIZE` square everywhere, which is what made it worth
  standardising. Sidebar selection lifts the same neutral rather than
  colouring it.
- **`row_padding()`**: one 12px/16px inset for all five row types. Three
  had already converged on it; the action row ran 16/12/12/12 and the
  playbook step row 12/8/12/8.

### Fixed
- **A green test run could exit non-zero and abort the process**, with no
  traceback and its summary line missing — first on CI, then reproducibly
  here once deleting the ambient field removed ~150–360ms of deferral from
  every page transition and let dialogs be destroyed sooner. Two distinct
  causes, both real outside the suite:
  - a worker thread emitting a Qt signal whose owner had already been
    destroyed raises `RuntimeError` inside a slot on a non-main thread,
    which PySide6 treats as fatal (0xC0000409). Every emit in
    `PowerShellTask` and both self-update workers now goes through
    `safe_emit`, because a signal exists to tell an owner something and
    there is no owner left to tell.
  - `tests/conftest.py`'s `fresh_window` closed its cold windows but never
    destroyed them, so their C++ objects were freed whenever CPython
    collected the wrapper — potentially after `QApplication` was gone.
- `test_module_navigation_does_not_accumulate` counted every QObject under
  the window, which made it a function of how FAST navigation ran rather
  than of whether it leaked: toasts expire on a wall clock, and a faster
  sweep moved them across the baseline. It now counts pages and cards,
  which is what its docstring always claimed.

### Tests
- 833 pytest (832 passing, 1 environment skip) and 126 Pester. Down from
  893 because the two ambient suites (58 tests) tested a subject that no
  longer exists; the native count falls 119 → 80 for the same reason.
- New: content-hugging guards (a selector grows with its rows, stops at
  the cap, stays inside the width band at three window sizes, its stack
  reports the current page, `FitScroll` follows rows added later), the
  canvas ramp's two ends and neutrality, and an explicit assertion that
  every piece of the ambient field is gone.

---

## [10.5.0] — 2026-08-28

A still background, a compact action dialog, and an updater that says what
it is doing.

### Changed — the background stopped moving
- **The ambient field is static.** Five aurora orbs drifting and breathing
  on independent sine paths, 126 stars rising and twinkling, and a whole
  sheet leaning toward the pointer — all of it gone. The removal is
  implemented by *stopping time* rather than by deleting the field
  (`_AmbientSimulation.STATIC`): every pixel is a pure function of `_t`,
  the seeded scatter and the theme, so pinning `_t` at 0 yields the exact
  frame the animated field rendered at t=0. The constellation is still a
  constellation — each star's brightness comes from its own seeded twinkle
  phase, which is what keeps a motionless field from reading as 126
  identical dots — and every measured quality of the wash (star weight in
  both themes, wash neutrality, paint cost) is unchanged by construction.
- **An idle window now costs nothing at the bottom of its z-order.** The
  timer is built and never started: `_arm()` is the single choke point
  every path re-schedules through, and it refuses. The animated field's
  *cheapest* configuration was a full-window repaint ten times a second,
  and a repaint here is never "repaint the wash" — every surface above it
  is translucent, so Qt re-rasterised the whole stack (18.5ms at 1300x860,
  of which the card grid alone was 10.9ms).
- The pointer lean is neutered at its gain (`_POINTER_GAIN = 0.0`), because
  it is the one piece of motion a frozen clock would *not* have stopped: it
  integrates from `QCursor.pos()`, not from `_t`.
- `suspend()`/`resume()` keep their job — they still freeze the composited
  orb layer across an OS move/resize loop, which is a real cost even for a
  field that does not animate. `defer()` becomes a no-op; its callers are
  asserting "the GUI thread is about to be busy", which stays true.
- The GPU renderer's orb texture is now explicitly invalidated on a theme
  change. It was rebuilt on a cadence measured against `_t`, so against a
  frozen clock a toggle would have baked the previous theme's aurora into
  the texture for the life of the process — a bug that could not exist
  while the field was animating.

### Changed — dialogs
- **A new ACTION band, 580–640px wide, with height that hugs its content.**
  The Microsoft Edge and Microsoft OneDrive hubs offer two actions each and
  were built on the *selector* band, so they opened at up to 1280x900: two
  tiles, stretched and centred, in a panel sized for a fourteen-card page.
  Card-shaped rows made that unfixable — a `GlassCard` caps at 156px and
  cannot absorb a panel's worth of slack, so the surplus fell into the gaps
  whatever the layout did with it. A two-action hub is now a ~320px panel
  holding exactly two actions.
- **`ActionRow`**, the row those hubs are built from: left-aligned icon in
  the shared `PLAQUE_SIZE` well, title over description, and one button at
  the right edge. A column of them has two hard vertical rules, which is
  what makes a list scan as a list rather than as three independent boxes.
- **Destructive rows are a translucent tinted fill plus a hairline**
  (`DANGER_TINT` 0.08, `DANGER_LINE` 0.22), replacing the high-contrast red
  wireframe. A wireframe makes the teardown the loudest thing on a dialog
  whose other option is the safe one — it advertises exactly the action the
  user is least likely to want. Text contrast on the new fill is measured
  and pinned (14.0:1 / 15.8:1 for the title, 8.1:1 / 7.4:1 for the
  description).
- A destructive row is **button-only**: the whole row is clickable
  elsewhere, the way a native settings list behaves, but a stray click on a
  description must never start something irreversible.
- **`dialog_footer` / `size_dialog_button`.** Footer button widths came off
  twelve different literals — 90, 96, 110, 112, 120, 122, 128, 132, 140,
  150, 160, 170, 214 — one per button, for one element. They are now
  `CONTROL_H` tall with a 96px floor and grow to fit their label, which
  also fixes the buttons whose labels are not fixed: the Update Center's
  CTA cycles through "Update Selected", "Update Selected (3)" and "Update
  All (14)" inside what used to be one 160px box.
- The three read-only inspectors' Close buttons were 88px — the one family
  in the app whose Close was visibly narrower than every other dialog's.
- **Dialog panels finally cast both halves of their elevation.** Every
  panel was built without a theme, so it wore an outer shadow with no
  contact edge and no lit top face — a shadow printed behind a flat shape,
  which is the exact failure `DepthCard`'s own docstring calls out. The
  ambient layer moves to `DIALOG_SHADOW` (`0 12px 32px rgba(0,0,0,0.45)`,
  down from a 42px blur at 0.59) and the contact ramp is now painted.

### Changed — menus, dropdowns and icons
- **One shared material for every floating list** (`menu_surface_qss` /
  `menu_item_qss`): 12px surface radius, 10px of vertical lead per row, and
  a *neutral* translucent hover pill. The command palette was hovering on
  `card_hover`, the accent-tinted card lift, so scrubbing the results
  painted an indigo streak down them; the combo popup had no hover rule at
  all and no item padding. New `row_hover` token, inverted rather than
  re-alphaed for light (white at any weight is invisible on porcelain).
- **`TH.ICON`, the fifth scale.** Glyphs shipped at six hand-picked sizes,
  and three of those were the *same element* — a Fluent glyph in a
  `PLAQUE_SIZE` well — drawn at 16px in the sidebar, 21px on a card and
  19px in a dialog row. `PLAQUE_SIZE` exists so that object is one object;
  letting the well agree while the glyph disagreed by five pixels was the
  same defect one level further in. Three tiers (`micro`/`inline`/`plaque`),
  enforced by `test_layout_contract`.

### Added — the live app updater
- **A process termination guard that is not a nine-entry lookup table.**
  Windows will not replace a file that is open for execution, so an update
  applied over a running app either fails outright or half-applies.
  Termination used to be `$Script:LockProcessMap` alone — exactly right for
  its nine apps, and silently absent for the ones most likely to be running
  when the user updates them. The map survives as the authoritative layer;
  under it, an app is now matched by process name, by the executable's
  `ProductName`, or by its install directory.
- **The guard is conservative on purpose.** Terminating the wrong process
  is unsaved work, gone, with no undo and no error message. Every rule is
  an *equality* on a normalised name, never a substring; candidates under
  four characters are refused as coincidences; and a hard denylist (the OS,
  the shell, and Pulse's own process tree) outranks every rule. When
  nothing matches, nothing is killed.
- **Closing is graceful first.** `CloseMainWindow()` sends the same WM_CLOSE
  clicking the X does, so an app with unsaved work shows its own save
  prompt and the user gets to answer it; only what survives six seconds is
  terminated.
- **The Update Center says which apps are running before the button is
  pressed.** The scan reports it per row (a `RUNNING` chip naming the
  processes), and applying a selection that includes one confirms it *by
  name* — "3 apps will be closed" is not something anyone can decide with,
  because the whole question is which ones.
- **The phase channel is wired to the pipeline every operation runs
  through.** `##PULSE##STAGE|` has existed since v10.3 and only the Update
  Center's own scan dialog listened to it, so a task that closed a running
  app, downloaded 90MB and verified the result reported all three as an
  undifferentiated scroll of winget output under a rail that said
  "Executing: Update Selected Apps" for eight minutes. Phases now reach a
  fixed chip in the Activity drawer, the rail (alongside the task name),
  and the console transcript: `[3/14] Mozilla Firefox` → `Closing Mozilla
  Firefox (firefox)...` → `Downloading Mozilla Firefox 145.0 (replacing
  144.0)...` → `Verifying...` → `Verified 144.0 -> 145.0`.
- **Updates are verified against the machine, not against an exit code.**
  After a successful winget run the installed version is re-read and the
  actual `old -> new` transition is reported. Never downgraded to a
  failure: a package whose version winget cannot resolve after a clean
  install is a reporting gap, not a broken install.

### Fixed
- **Phase markers could be eaten by carriage-return progress.** A marker
  appended just before a winget percentage frame became the console's
  newest line, so the frame *rewrote* it and every completed phase vanished
  from the exported log. `LiveConsole.append_marker` makes a marker
  un-overwritable exactly once — a CR rewrite means "replace what I just
  wrote", and a marker is not something the stream wrote.
- **The process guard's match set could silently become substring
  matching.** PowerShell enumerates a collection on return, so a
  `HashSet[string]` holding one key came back as a bare `[string]` and
  `$Keys.Contains($x)` stopped being set membership. Combined with an
  unreadable `ProductName` comparing as `""` (and `"anything".Contains("")`
  being true), the guard matched 107 of 235 processes for an app that does
  not exist. Comparison now goes through `Test-AppKeyMatch`, which
  validates both ends and can only ever test equality.
- **The install-directory rule matched ancestors.** Steam installs every
  game under `Steam\steamapps\common\<game>\`, so "update Steam" resolved
  to the user's running game and offered to close it. Only the leaf
  directory is consulted now, which still catches everything the rule
  exists for.

### Tests
- 893 pytest (up from 838) and 126 Pester (up from 101).
- New: `tests/backend/ProcessGuard.Tests.ps1` (25) covers the guard's
  matching rules, its denylist and its dry-run behaviour against a
  synthetic process table — a real `Get-Process` would make "did this
  match?" mean something different on every machine.
- New: `tests/test_live_updater.py` (19) covers the phase channel end to
  end, marker survival against CR progress, and the running-app
  confirmation.
- `ElidedCaption` gains two: a caption on a padded plate must elide
  inside its contents rect, not clip against its outer width.
- `test_ambient.py`'s motion section is replaced by a stillness section
  that asserts the inverse contract at every layer that could reintroduce
  motion; `TestAmbientDefer` becomes
  `TestAmbientQuietDuringNavigation`, which keeps the guarantee the
  deferral existed to provide now that it is unconditional.

---

## [10.4.0] — 2026-08-28

The v14 surface pass, a decluttered Activity rail, and the first release
whose CI is green end to end.

### Changed — the v14 surface pass
- **Both palettes move to Fluent 2 / macOS container layering.** Canvas →
  raised container → card, each step lighter, with elevation carried by a
  hairline and a cast shadow rather than by tone. Dark runs `#090A0B` /
  `#121417` / `#181A1F` on neutral greys (the old `#14171F` shell top
  carried a visible blue cast); light runs an `#F3F4F6` canvas with pure
  white surfaces. The dark content well **inverts** — it used to recess
  into near-black, which a jet base has nowhere left to do — and light's
  cast shadow rises `0.080 → 0.105` to pay for the tone it gave up.
- **Dark ambient orb peaks come down 40%.** The wash was solved against a
  well that was 45% near-black and *subtracted* from it; on the raised
  container the old peaks took the canvas to `#1A1D25`, the muddy navy the
  obsidian pass exists to remove. `test_ambient`'s wash-neutrality guard
  now covers both modes instead of light alone.
- **The Activity rail carries four controls, not nine.** Everything that
  describes the *output* moved into the drawer body where the output is; a
  "clear the output" button beside a collapsed drawer acts on something the
  user cannot see. The size grip went entirely — the window owns a real
  Win32 sizing frame on every edge. The status line is now an
  `ElidedCaption`, which takes the rail's minimum from 621px to 206px, so
  it finally fits at the window's own minimum width with a task running.
- **The update chip became the sidebar's `UpdateBadge`,** sitting directly
  above the identity line that was already its manual trigger, and shows
  only when it has something actionable to say.
- **Grids and dialogs bound both axes.** Category grids cap at six columns,
  not four — at four a maximised 4K window handed every card ~860px, which
  is not density. Dashboard actions split evenly (1/2/3/6, never an orphan
  row) and their top air is a *bounded* stretch. Responsive dialogs gain a
  height ceiling; on a 2160p display one was opening 1674px tall around
  eight rows of content.
- `PLAQUE_SIZE` and `CONTROL_H` join `SPACE`/`RADIUS`/`TYPE` as named
  scales, both enforced by `test_layout_contract`.

### Fixed — rendering and window behaviour
- **The black edge during a live resize.** The window now paints its own
  canvas with an object-bounding gradient brush — the same ramp the shell
  paints, rescaled to any rect — so the strip Windows reveals mid-drag
  carries the right colours, and `WM_ERASEBKGND` is answered so
  `DefWindowProc` never fills between the two. A flat fill had replaced the
  black tear with a visibly mismatched band.
- **A maximized window showed resize cursors on edges it cannot be resized
  from.** "No resize border while maximized" was only ever expressed by
  *not answering* `WM_NCHITTEST` and trusting `DefWindowProc` to infer it
  from `WS_MAXIMIZE`. On PySide6 6.11.2 that assumption stopped holding —
  same styles, same `-9,-9` rect, `HTLEFT` two pixels inside the left edge.
  The intent is stated outright now.
- **`$profile` was assigned in two scopes in `15-Network.ps1`,** shadowing
  the PowerShell automatic variable. Renamed to `$dnsProfile`.
- **`11-StateProbe.ps1` and `14-Inspectors.ps1` carried non-ASCII with no
  BOM,** so Windows PowerShell 5.1 was *misreading* them at runtime.

### CI — green end to end
- **All four jobs are green for the first time in this history.** The two
  PowerShell jobs had been red on a cause outside the repo: the runner
  writes each `run:` block as BOM-less UTF-8 and `shell: powershell` reads
  it as cp1252, so an em-dash in a message decoded to a smart quote —
  which PowerShell accepts as a *string delimiter* — and the step cascaded
  into parse errors naming unrelated lines.
- **The pytest job's twelve failures were three problems.** The runner's
  desktop was 1024×768, clamping every window (`resize(1150,780)` came back
  `(1044,780)`) and taking seven geometry tests with it; the wall-clock
  render budget was set for a developer box; and two playbook tests guarded
  on `PULSE_TESTS_ELEVATED`, an environment variable nothing set, so they
  asserted on a `CreateRestorePoint` failure that an elevated runner never
  produced. `conftest.is_elevated()` asks the OS instead.
- **The native-suite floor had gone toothless.** Written when 713 tests
  collected and 106 were native, it stayed at 670 while the suite grew to
  838 with 115 native — so a headless runner would have executed ~716,
  cleared the floor, and passed having tested no Win32 behaviour at all.
- `tools/build_release.ps1` finds a `winget`-installed Inno Setup, and no
  longer resolves `$Iscc` to the single character `C` when exactly one
  candidate is found.


### Also in this release

Work that had accumulated under `[Unreleased]` and ships here for the first time.

#### Removed
- **The Software Catalog's quick-select stack chips** — *Java / University
  Stack*, *AI / Python Stack* and *Web Dev Stack*. They were a third way
  to narrow a list that already narrows two ways (tabs by category, field
  by name), they applied to one tab out of five, and they were the only
  control in the dialog that appeared and disappeared as the tab changed.
  The Development & Tools tab answers the same question by being read.
  `CATALOG_BUNDLES` / `CATALOG_BUNDLE_SECTION` and their backend mirror
  `$Script:DevHubBundles` are gone with them (nothing in the backend ever
  read the mirror), and `test_contract.py` now fails if either comes back.

#### Fixed
- **Light mode rendered black chrome on every GPU machine.** The ambient
  field's star pass blended with `glBlendFunc(ZERO, ONE_MINUS_SRC_ALPHA)`
  in light mode — `dst = (1-a)*dst` on colour *and* alpha, applied by every
  fragment a point sprite rasterises, rim fragments included. Across 126
  overlapping sprites the canvas decayed toward black and toward alpha 0,
  and `QOpenGLWidget` composites a transparent pixel to black rather than
  revealing the shell beneath. Measured standalone: 23 of 25 sample points
  fully transparent at 0.09 luminance where the light canvas should be
  0.92. Now a single premultiplied source-over (`ONE,
  ONE_MINUS_SRC_ALPHA`) for both themes — which is what `_STAR_FRAG`
  always emitted — giving 25/25 opaque at 0.93, with dark byte-identical.
- **A displaced grey rectangle hung outside the shell at fractional DPI.**
  `_draw_orbs` restored the viewport with `glViewport(0, 0, w, h)` in
  *logical* pixels after rendering the orb buffer, but `QOpenGLWidget`
  allocates its framebuffer in *device* pixels. At 125% that rasterised
  the blit and every star into the bottom-left 80%×80% of the surface,
  leaving an unpainted band across the top and down the right edge. It
  struck roughly one frame in six — only when the orb buffer rebuilt on
  its 100 ms cadence — which is why it read as a random flicker, and it
  vanished at integer scaling or on the raster path. `gl_PointSize` had
  the same logical/device confusion and drew every star 1/dpr too small.
- **Closing the window during a background check could abort the process.**
  `closeEvent` joined the task thread and neither of the other two. The
  state probe and the self-update check were left running while Qt
  destroyed them, which raises `RuntimeError: Signal source has been
  deleted` at best and qFatals at worst. All three now settle through one
  path: cancel, quit, bounded join, and — only if still running — signals
  severed and the thread un-parented so Qt cannot destroy it mid-run.
- **The maximized `WM_NCCALCSIZE` inset never ran.** It was guarded by
  `IsZoomed()`, which reads the `WS_MAXIMIZE` style that this very message
  is part of setting; traced live it returns `False` for every
  `NCCALCSIZE` of a maximize, so the branch was dead
  (`GetWindowPlacement().showCmd` is stale in exactly the same way).
  Replaced with a state-free clamp to the monitor work area, which is a
  no-op on the path Qt actually takes and a correction on any path that
  proposes an oversized rect. `theme.resize_border_thickness()` went with
  it — that inset was its only caller.

#### Changed
- **Cards now read as surfaces in both themes.** A card measured 1.12:1
  against the content well in light and 1.11:1 in dark — legible text on a
  surface that was itself invisible. Light buys its separation from
  `overlay` (the well behind the cards, which carries no text) rather than
  the canvas, reaching 1.38:1; dark raises the card itself, since near
  black the WCAG `+0.05` floor dominates and darkening the well bought
  only 1.11 → 1.15:1. Both land at a ceiling set by *existing* AA
  contracts, not by preference: the status badge holds dark's card at
  `#22252E`, and the active filter chip — whose knockout text is
  `bg_solid` — is why light's canvas could not move at all. Two new
  guards, `_SURFACE_PAIRS` and `_BORDER_PAIRS`, pin elevation and hairline
  separation, which nothing measured before.

#### Added
- **`tools/diagnose_edge_bleed.py`** — a rendering-artifact bisector that
  runs the app with one subsystem disabled at a time (integer DPI, raster
  ambient, no `QGraphicsEffect`, square corners). It located the
  fractional-DPI viewport bug in one pass after geometry analysis had
  cleared every "obvious" suspect, because the defect was in the viewport
  drawn *into* a correctly sized surface.
- **The self-updater is wired into the GUI.** `src/utils/updater.py`'s
  `check()` / `download()` / `verify()` / `apply()` had no caller anywhere
  in `src/frontend/` before this — the SHA-256 verification described in
  the README's Safety Model ran in no live code path. Three call sites now
  exist: a silent background `check()` ~2.5s after launch (never an error
  dialog — see the module's EVERY NETWORK FAILURE IS SILENT policy), the
  sidebar footer's version label doubling as a manual "Check for updates"
  button, and a new `widgets.SelfUpdateDialog` (notes → progress → ready →
  error) that owns `download()`/`verify()` on its own worker thread —
  following the same `PulseDialog.done()` teardown contract as every other
  worker dialog — before handing a verified installer path back to
  `main.py`, which calls `apply()` and quits. A build that fails
  `updater.can_apply()` (running from source) gets a "View Release" link
  instead of a button that would fail the moment it's clicked. Still moot
  for the live v10.3 release asset, which publishes no `SHA256SUMS`; that
  remains tracked in the Roadmap.
- **A denser, deeper ambient field.** The background wash went from three
  orbs and 42 flat motes to **five orbs and 126 stars in three depth
  tiers** — far stars small, dim and slow; near ones larger, brighter and
  quicker — plus two smaller, dimmer orbs that lean hardest on the pointer
  parallax, so the field has a front and a back instead of reading as one
  sheet. Stars are now cached soft-glow textures blitted at native size
  rather than antialiased ellipses, which is what makes 3x the density
  cost *less* than the old field did (0.26ms per paint for 126, against
  0.17ms for 42); the first cut scaled one texture per star and cost
  1.5ms, which is the difference between a blit and a resample.
  - Density is not intensity: per-star alpha and the light-mode orb peaks
    are unchanged in character, and the light canvas still measures as the
    neutral system grey the palette specifies (mean channel spread 3.9,
    against 10.4 for the peaks that once dyed it lavender). Four new
    ambient contract tests pin the tier structure, the texture cache, that
    wash measurement and the orb layer's 10Hz rebuild budget.
- **Two new spacing steps and a test that enforces the whole scale.**
  `SPACE["xxs"]` (2px, leading inside one text block) and `SPACE["xxl"]`
  (32px, air around an empty state) close the ramp at both ends, and
  `test_layout_contract.py::test_every_layout_measurement_comes_off_the_scale`
  now walks the frontend's AST and fails on any `setSpacing` /
  `addSpacing` / `setContentsMargins` literal that is not a scale step.
  57 calls had drifted back to hand-picked numbers (1, 2, 3, 6, 7, 9, 10,
  14, 18, 20, 28, 30, 34) — every one within 2px of a step it could have
  used, which is precisely the "almost aligned" feel the scale exists to
  prevent. All 57 now come off the scale.
- **A guard against stock platform chrome.** Stacks, scroll areas and
  self-scrolling lists are the only widgets that paint Windows' own
  chrome when left unstyled, and four surfaces were: the Office wizard,
  the Update Center and the Startup Manager each drew a sunken Fusion
  frame around their pages, and the Ctrl+K palette and both card grids
  showed stock scrollbars with arrow buttons. `theme.stack_qss()` is now
  the one place a stack is styled, `command_list_qss` carries the shared
  scrollbar rules, and a new test constructs every dialog and page and
  fails on any unstyled one.
- **Activation Status** — a new read-only card under *Safety & Recovery*
  reporting Windows and Office licence state. It answers the three
  questions a technician actually has about a machine: is it licensed,
  under which channel (retail / OEM / volume-KMS / MAK / subscription),
  and does that licence expire. Each state is shown as a tone-coloured
  verdict pill plus a plain-English sentence explaining what it means —
  `LicenseStatus` is an integer the licensing service never explains, and
  it is now translated in exactly one place (`Get-ActivationStatusDetail`)
  so the GUI, the console view and the log cannot describe the same code
  differently.
  - New backend module `src/backend/modules/13-Activation.ps1`, with a
    HARD READ-ONLY contract inherited from `11-StateProbe.ps1`: it reads
    the Software Licensing WMI providers and formats what they say. It
    does not install a product key, contact a licensing server, or alter
    licence state — pinned by
    `test_contract.py::test_activation_module_is_read_only`, which fails
    on `slmgr`, `ospp`, `ActivateProduct`, `Invoke-CimMethod`,
    `Invoke-Expression`, `Invoke-WebRequest` and `Start-Process` alike.
  - Needs **no elevation**: every property read is available to a standard
    user, so the card answers in full from an unelevated Pulse. The one
    field that genuinely requires admin (the OEM firmware licence) reports
    *unknown* rather than a false "absent".
  - Both Office licensing platforms are queried and merged — modern
    Click-to-Run / Microsoft 365 under `SoftwareLicensingProduct`, and
    Office 2010-era installs under `OfficeSoftwareProtectionProduct` — so
    an absent provider is never mistaken for "Office is unlicensed". A
    separate install probe distinguishes *no Office on this machine* from
    *Office installed but holding no licence*, which are opposite findings
    that both produce an empty licence list.
  - When something needs changing, the dialog hands off to Windows' own
    activation page (`ms-settings:activation`) rather than acting on the
    licence itself.
  - Also reachable from the standalone console app: **Safety & Recovery →
    [5] Activation Status**.
- **Contract tests** for three drift classes that previously had none: a
  GUI-local `@action` with no handler in `main.py` (it used to fail at
  click time with "Unknown local action"), a card `glyph` absent from
  `theme.GLYPHS` (renders a blank icon plaque, silently), and the
  activation module's read-only guarantee.

#### Changed
- `HealthReportDialog`'s private row/note/heading renderers were lifted to
  module-level `report_row` / `report_note` / `report_heading` primitives
  now shared with the activation report. Both surfaces render the same
  shape of content and must colour a tone identically — two private copies
  of that mapping would eventually disagree about what amber means.

#### Fixed
- **The ambient field froze through every tab switch and resumed from a
  stale position** — reported from real-world testing on low-spec hardware
  as the background orbs stopping dead and restarting their path. Nothing
  ever reset them (`_build_particles` runs once, in `__init__`);
  `AmbientGlow._tick` returned *before* integrating while deferred, so a
  page switch cost the field the entire deferral — 150 ms warm, 360 ms the
  first time a module is opened. Measured over a three-lap sweep of all
  four modules: the field advanced **661 ms of a 2695 ms sweep (75%
  frozen)**, in dead stalls of up to **1061 ms**; on a simulated low-spec
  profile, 74.8% frozen with 1194 ms stalls. It now advances **99.9%** of
  wall time, with no stall longer than one tick interval.
  - The deferral itself is unchanged and still does its job: the cost it
    exists to keep out of a transition is the **full-window repaint**
    (18.5 ms, of which 10.9 is the card grid) forced through every
    translucent surface above the glow — not the arithmetic over 126
    particles and five orbs, which is microseconds. The tick now skips the
    paint and keeps the maths.
  - The frame governor no longer reads a **deferred** tick's lateness as
    thread contention. It was ratcheting the field toward its 220 ms
    ceiling on the way through a transition that added no repaint, then
    crawling back at 10% a frame for ~1 s *after* the switch had finished
    — most of "the particles choke when I change tabs" on a slow machine.
  - `test_navigation_perf.py`'s `test_a_deferred_field_does_not_advance`
    asserted on `_t` as a *proxy* for "did not repaint" (sound only while
    the two were the same event). It now asserts the repaint directly, and
    a sibling pins that the field keeps simulating.
- **Destroying a dialog with a live worker thread aborted the process.**
  Seven dialogs run a `PowerShellTask` on a `QThread` parented to
  themselves and cancelled the worker on close — but cancelling only kills
  the backend *process*; the thread lives on while its read loop unwinds,
  and destroying a running `QThread` is `qFatal`, not an exception: no
  traceback, no Qt warning. `main.PulseApp.closeEvent` had always paired
  `cancel()` with `wait(3000)`; the dialogs only ever did the first half.
  `PulseDialog.done()` — the funnel `accept()` and `reject()` share — now
  joins them, discovering threads by scanning `__dict__` so no name list
  can go stale.
  - **Grace before cancel**, not cancel-first: the DNS switcher and
    context-menu manager run tasks that *write* and neither overrides
    `reject()`, so a plain cancel could strand an adapter with its IPv4
    resolvers changed and its IPv6 ones not. A worker gets
    `_WORKER_GRACE_MS` (1200) to finish on its own before it is killed.
    Measured: 0.5 ms for already-cancelled read-only dialogs, ~740 ms for
    a DNS apply that is allowed to complete.
  - Unreachable from the shipped UI by luck rather than design —
    `_exec_dialog` drops its reference but the dialog is parented, so C++
    keeps it alive past the danger. It was reachable from the test suite,
    where it **killed the runner mid-session** instead of failing, which
    is why the leak roster in `test_audit_hardening.py` had stopped at the
    eleven thread-free dialogs. All eighteen are now covered.

---

## [10.0.0] — 2026-07-28

The v10 UX overhaul. The app version was pinned at 6.1 while the
design system moved through v7-v10; this release reconciles them,
so `APP_VERSION`, `$Script:ScriptVersion`, the README badge and
this changelog all read 10.0.

### Added
- **Keyboard access to the operation grid.** `GlassCard` was a `QFrame`
  with mouse handlers only — no focus policy, no key handling — so the
  app's primary surface was unreachable by keyboard and Tab stopped at the
  sidebar. Cards now take `StrongFocus`, activate on Enter/Space with the
  same press + ripple feedback a click gives, traverse with the arrow keys
  across the live (filter-aware) grid, carry accessible names/descriptions,
  and paint a solid 2px accent focus ring — Qt's dotted default is
  invisible against this material.
- **A real shortcut layer**, up from two bindings (Escape, Ctrl+K):
  `Ctrl+1…6` jump to a module, `Ctrl+H` the dashboard, `Ctrl+L` / `Ctrl+F`
  the page filter, `Ctrl+\` the live output, `F1` / `?` a keyboard sheet.
  Bindings and the help sheet are generated from one table
  (`PulseApp.SHORTCUTS`), so a shortcut cannot exist undocumented — which
  is how Ctrl+K stayed undiscoverable for four releases.
- **Category filter rail** — an inline filter field and an operations count
  chip fill the previously empty right two-thirds of every module header.
  The filter matches titles, descriptions *and* a hub's sub-item titles, so
  searching "office" surfaces the hub that contains it instead of hiding a
  real match; the chip switches to "3 OF 12" and takes the module accent
  while a filter is active, and an explicit empty state replaces the blank
  grid when nothing matches.
- **Live output is no longer a dead end** — copy, save-to-file, clear and a
  timestamp toggle in the Activity rail. Copy and export report line counts
  through the app's toast stack, and a failed write is reported as a
  failure rather than silently implying the log was saved.
- **Applied-state badges** — cards for readable tweaks now show a green
  `APPLIED` chip when the setting is currently active on the system, so
  Pulse finally answers "did I already do this?" without re-running an
  operation and reading the log. Backed by a new read-only backend probe
  (`src/backend/modules/11-StateProbe.ps1`, task `GetTweakState`) covering
  Dark Mode, mouse acceleration, Minimalist Taskbar, Classic Context Menu,
  Game Mode, Advertising ID, Activity History, Telemetry, Hibernation and
  the Ultimate Power Plan. The probe runs on its own thread outside the
  single-task pipeline, needs no elevation, writes nothing (verified: its
  output is byte-identical with and without `-WhatIf`), and is never
  cached — settings changed outside Pulse are reflected immediately. An
  unreadable check reports *unknown* and shows no chip rather than
  guessing.
- **Recent Operations panel** in the sidebar — the last three completed
  operations with their module colour and a pass/fail dot, one click to
  re-run. Fills what was ~360px of dead rail. Re-runs resolve back to the
  live catalog entry, so they always use the current definition.
- **Preference persistence** (`src/utils/prefs.py`, QSettings) — theme,
  window geometry, Activity-drawer pin state and the recent-operations
  trail now survive a restart. Previously every session opened dark, at
  the default size, with the drawer unpinned.
- **Windows 11 Snap Layouts on the maximize button** — hovering the
  custom maximize button now summons the native Snap Layouts flyout,
  via the `WM_NCHITTEST → HTMAXBUTTON` contract from Microsoft's
  custom-titlebar guidance: Windows owns the button's mouse events
  (hover is mirrored with a `nchover` property flip, the click is
  re-injected from `WM_NCLBUTTONUP`), and hit-testing is computed
  window-relative in physical pixels so mixed-DPI multi-monitor setups
  can't skew it.
- **Smart Skip, made visible**: `Smart-Deploy` now returns a distinct
  `AlreadyCurrent` flag alongside `Status='Success'` (never renamed
  `Status` itself — several existing call sites checked `-eq 'Success'`
  directly and would have silently broken from a rename). Already-current
  results now print with `Write-AlreadyOK` (green ✓, same color as
  `Write-Success` by design — see the color-scheme note below) and a
  distinct "already up to date - skipped" message, and both
  `Invoke-GuiBulkDeploy` (GUI) and `Process-AppCategory` (console) tally
  them in their own bucket: "3 installed, 2 already up to date" instead of
  the old blended "5 installed or already current."
- **Strict 3-color status scheme, enforced**: `Write-AlreadyOK` used a
  mismatched `DarkCyan` instead of `Write-Success`'s green — a real
  inconsistency in exactly the way the request described. Green (✓) now
  means success or already-current everywhere, uniformly; red (✗) means
  failure; yellow (!) means warning/notice. Session summary
  (`Show-MainMenu`) gained a `$Script:SessionSkipCount` tracked separately
  from successes, shown as "N succeeded / N already up to date / N failed"
  when non-zero.
- **MSYS2 added to `LockProcessMap`** (`mintty`, `bash`, `pacman`) — a
  leftover MSYS2/MinGW terminal holding files open is the most common
  real-world cause of the `SHELLEXEC_INSTALL_FAILED` conflict above;
  closing them before install/upgrade avoids it instead of just reporting
  a cryptic failure afterward.
- **Path Doctor, re-engineered for plain-language clarity**: opens with a
  beginner-friendly explanation of what PATH actually is and why the check
  is harmless (user-scope, no elevation). Each of the 7 tracked tools
  (`$Script:DevToolCatalog`) gained a `Why` field — a one-line "why you'd
  want this" reason surfaced both after "already working" confirmations
  and next to "not installed yet" notices — and the closing summary
  distinguishes "nothing to fix" from "N fixed, N still missing" instead
  of a flat stats line. Mirrored in the GUI's toast message and the
  Software Management card description.
- **Developer & University Hub moved back inside Software Management** —
  it was split out into its own top-level sidebar category last session;
  per this request it's folded back in as two cards (Developer Toolkit,
  PATH Doctor) right after Essential Apps, keeping the sidebar to the
  original six categories. The underlying `DevHubSelectorDialog` /
  `ToolInstallWizardDialog` / catalog data are unchanged — only where the
  entry point lives moved.
- **Developer & University Hub** — a new top-level category, precisely
  separated from every other app list (zero hardware drivers, zero
  general-purpose apps): 16 tools across five sections (Core Runtimes &
  Compilers, IDEs & Editors, AI & Local LLM Stack, Databases & API Tools,
  Containerization), all new to the catalog except the six migrated from
  the retired "Programming & AI Core" card. New entries: IntelliJ IDEA
  Community, Docker Desktop, DBeaver, Postman, Bruno, Open WebUI, Node.js
  and Java JDK promoted from PATH-doctor-only to directly installable,
  Python promoted the same way. Every winget ID was verified live via
  `winget show` before being added — nothing here is guessed.
  - **`DevHubSelectorDialog`** — manual-first (nothing pre-checked), with
    a master Select All/Deselect All, three quick-select bundles (Java/
    University Stack, AI/Python Stack, Web Dev Stack) that tick their
    tools without forcing anything, live dependency hints (checking
    NetBeans/IntelliJ/PyCharm softly highlights its still-unchecked
    runtime — correctly handles two IDEs sharing one runtime, verified
    with an explicit test), and a per-tool "⋯" button.
  - **`ToolInstallWizardDialog`** — the "⋯" button's generic 3-path
    dialog: Path A narrows the normal bulk winget deploy to just that one
    tool (no new backend code — it's the existing selection/deploy
    pipeline with one AppId), Path B opens the vendor's official page,
    Path C hands a picked local installer to the new generic
    `InstallLocalFile` task (`Invoke-GuiLocalInstall` in
    `04-SoftwareEngine.ps1`: msiexec for `.msi`, direct run otherwise, no
    forced elevation — installers that need it self-elevate via their own
    UAC manifest, same as a manual double-click).
  - **PATH Doctor**, promoted to its own prominent card in the new hub
    (moved out of Software Management). Runs at user scope
    (`[Environment]::SetEnvironmentVariable(..., "User")`) — genuinely no
    elevation required for a per-user PATH/JAVA_HOME repair; over-elevating
    a user-scope operation would be a step backward, not a feature.
  - Fixed a real bug caught during verification: `,@("id","name")`, not
    `@(@("id","name"))`, for a single-tool catalog array — PowerShell
    silently flattens the latter (`@( @(x,y) )` unwraps to a flat 2-element
    array when it's the ONLY item), which broke Docker Desktop's entry
    until an explicit array-shape test caught it.
- **Three-path Office wizard** — `OfficeWizardDialog`'s single "locate your
  files" flow is now three up-front paths:
  - **Path A: Automated Cloud Download** (task `InstallOfficeODTAuto`,
    backend `Invoke-GuiOfficeAutoDownload`) — fetches
    `officecdn.microsoft.com/pr/wsus/setup.exe` directly (the same stable
    CDN endpoint winget's own `Microsoft.Office` manifest uses) rather than
    scraping Microsoft's download-center page for the versioned
    `officedeploymenttool_*.exe` link. That file already IS the extracted
    Click-to-Run client, so there's no self-extractor dialog to click
    through at all. Writes a built-in default `configuration.xml`
    (`Get-OfficeDefaultConfigXml`) only if the target folder doesn't
    already have one. The wizard states plainly that this default targets
    Volume License/KMS activation, not a plug-and-play key.
  - **Path B**: unchanged auto-detect / browse / individual-file-pick flow.
  - **Path C: Beginner Guide** — numbered, plain-language walkthrough of
    downloading the ODT and building a configuration.xml via Microsoft's
    own tools (the former single "download" step), feeding into Path B's
    locate flow once the files exist.
  - **Multi-config detection** — `Find-OfficeConfigFile` / the wizard's
    `_find_office_files` now recognize OCT's own export naming
    (`configuration-Office365-x64.xml` etc.) in preference order; if a
    folder has more than one `.xml`, the wizard shows a picker (top match
    marked "recommended") instead of silently grabbing the first one
    alphabetically.
- **Office Deployment Tool wizard** (`widgets.OfficeWizardDialog`, task
  `InstallOfficeODT`) — replaces the winget-based Office install (which
  could only apply Microsoft's stock default configuration) with a
  4-step guided flow that preserves full `configuration.xml` control:
  choose to download the official ODT + Customization Tool (direct
  browser links) or locate files already on disk (auto-detects
  `Desktop\Office`, including the OneDrive-redirected and Public Desktop
  variants, with a folder browser and an individual-file-picker fallback),
  then a confirm step with a prominent amber warning ("don't close the
  setup window") before handing off to the normal task pipeline — same
  live console, Stop button and toast machinery as every other task.
  Backend: `10-Office.ps1`'s new `Invoke-GuiOfficeODTInstall` reuses the
  existing self-extractor/validation helpers but never prompts (the
  wizard already collected consent client-side); gated by
  `AdminRequiredTasks` since `setup.exe /configure` needs elevation.
  `core.ps1` gained `-OfficeSetupPath`/`-OfficeConfigPath` params, threaded
  through `PowerShellTask` from the resolved wizard paths. The
  `$Apps_Office` winget catalog entry for the Office bundle itself is
  removed (Word/Excel/etc. have no per-app winget package, only a
  default-config ODT run); Teams and OneDrive remain on the ordinary
  winget path as `$Apps_OfficeCompanions`, exposed as their own card.
- **Unified glass material system** (`theme.glass_fill`) — cards, Welcome
  insight tiles and dialog panels now share one frosted-glass gradient
  definition instead of three that had quietly drifted apart (card/insight
  sheen stops were 0.12 vs 0.15). Dialogs (`ConfirmDialog`,
  `AppSelectorDialog`, `CommandPalette`) also gained the same painted
  bevel edge (`DepthCard`) cards already had — previously every dialog was
  a flat rectangle while every card had visible glass depth.
- **Brand duotone gradient** (`theme.brand_gradient`) — the violet `accent2`
  color existed only in the shimmer bar; it's now part of a deliberate
  accent→accent2 sweep reused on the primary dialog button, the selected
  sidebar item, and the running-state pill, so the two-tone brand reads as
  one system. Danger confirmations (Purge OneDrive, Remove Edge, etc.)
  deliberately keep a flat solid red — no gradient on a "hard to undo"
  action.
- **Active nav indicator bar** — the selected sidebar item now shows a
  short rounded accent→accent2 bar on its left edge, the same affordance
  Windows 11 Settings uses for its selected nav entry.
- **Horizontal scrollbar styling** — `scroll_area_qss`/`console_qss` only
  styled the vertical scrollbar; any control needing horizontal scroll
  (the card grid or app-selector list at a narrow width) fell back to the
  raw unstyled OS scrollbar. Both now match.
- **Microsoft Office Suite catalog entry** (`$Apps_Office` in
  `01-Catalogs.ps1`, mirrored in `menu_structure.py` as `InstallOfficeApps`)
  — Word, Excel, PowerPoint, Outlook, OneNote, Access and Publisher via the
  `Microsoft.Office` winget package (Microsoft 365 Apps for enterprise,
  silent Click-to-Run default install — no `configuration.xml` needed),
  plus Microsoft Teams and OneDrive as real standalone winget packages.
  Reachable from the GUI's Software Management category and the console's
  App Deployment Hub `[E]`, through the same checkbox multi-selector and
  `Smart-Deploy` pipeline as every other app category. The advanced,
  config.xml-driven ODT flow (`Show-OfficeDeployment`, console-only) is
  unchanged and still covers custom deployments winget's default config
  can't express.
- **Command palette (Ctrl+K)** — fuzzy-search quick launcher over every
  task in `menu_structure.py`. Runs picks through the normal
  `request_task()` pipeline (confirmations, the app selector, and the
  single-task-at-a-time guard all apply, exactly as a card click would).
- **Glass bevel on every surface** (`animations.paint_bevel_frame`) — a
  permanent diagonal-gradient stroke (bright top-left highlight → soft
  bottom-right shadow) on operation cards, sidebar nav buttons, and the
  new `DepthCard` (Welcome insight tiles + status dock). One painted
  stroke, no offscreen shadow buffer, and no Qt corner artifacts (the
  failure mode per-side `border-*-color` QSS rules hit on rounded rects).
- **Click ripple** (`animations.RippleController` /
  `paint_ripple_frame`) — an expanding, fading accent-tinted ripple from
  the click point on cards and nav buttons, clipped to the rounded rect.
- **Icon "pop" on hover** — GlassCard icons grow subtly (28→31px), driven
  by the existing hover-glow intensity via a managed `QFont` (never a
  per-frame stylesheet rebuild).
- **Breathing status dot** — the bottom-bar `●` now pulses softly only
  while a task is actually running (`widgets.StatusDot`, the same
  pure-paint technique as `BreathingIcon`), and goes still the instant
  it's done.
- **Custom console empty state** — `LiveConsole` paints a small on-brand
  "pulse" waveform motif + message in place of the generic placeholder
  text, replaced live the instant real output streams in.

### Changed
- **Design-system foundations** — a single spacing scale (`TH.SPACE`) and
  semantic radius scale (`TH.RADIUS`) replace 13 ad-hoc spacing values and
  17 ad-hoc corner radii; card padding is symmetric.
- **Light-mode ambient wash pulled back** (multiply peaks 0.30→0.16) — the
  v10 canvas deepening made the old strength read as a lavender haze.
- **Modal presentation system** — every dialog now shares one
  construction path (`widgets._dialog_chrome`): frameless panel at its
  exact content width inside a transparent shadow gutter, a soft
  elevation drop shadow, and body-anchored positioning
  (`_present_dialog`) that always places the panel fully below the
  title bar (command palette top-anchored, everything else centered in
  the body; nested wizards climb to the app window). Opening any dialog
  raises a dense theme-aware **scrim** over the app body, so the card
  grid and console are completely masked while a modal is up — and the
  scrim deliberately stops at the title bar, which stays uncovered.
  Dialog action buttons unified at 36px height.
- **Title bar strip is now native HTCAPTION** — dragging, Aero Snap,
  double-click-to-maximize and the right-click system menu are handled
  by Windows itself (only the theme toggle keeps a client hole), which
  also means the strip keeps working while a modal dialog is open.
- **Software Management unified with the Developer Hub pattern** — every
  `apps` catalog card (Essential Apps, Gaming Launchers, Hardware
  Diagnostics, Core API Runtimes, Teams & OneDrive) now opens the same
  elite selector the Dev Hub uses: identical rows (checkbox + per-tool
  "⋯" install-options wizard offering **winget / official website /
  local installer file**), a Select All / Deselect All toolbar with a
  live "n selected" counter, and a "Deploy Selected (n)" primary
  action. Catalog entries gained GUI-only description + official-URL
  metadata (4-tuples, legacy 2-tuples still accepted); the backend
  contract is untouched — core.ps1 still receives only the ticked
  winget IDs, and a wizard's local-file pick routes through the
  existing InstallLocalFile task exactly like the Dev Hub.
- **Responsive card grid** — category pages no longer force 3 columns:
  column count follows the viewport (1 col under ~680px of content
  width, 2 at the default window size, 3 maximized on widescreen), so
  cards keep a ≥340px footprint, descriptions never clip, and the
  default view reads as a spacious 2-column layout instead of three
  cramped slivers. Verified live on the Windows platform at
  1020/1180/1860px → 1/2/3 columns.
- **Breathing-room pass** — body/sidebar/content margins, card padding
  (20×16, min height 132), grid gutters (18px), dialog padding (28×24)
  and the type scale (title 20px, body 13px, desc/tagline 12px) all
  moved one comfortable step up; long card titles now wrap instead of
  clipping.
- **Full dual-theme re-grade (frontend only — zero backend changes).**
  Dark mode moved from saturated navy + neon cyan to a deep
  charcoal/slate register (Linear / GitHub-dark territory): `#0f1115`
  base, elevation via lightness steps, calm azure `#58a6ff` + soft
  violet `#a78bfa` brand pair reserved for interactive states. Light
  mode is no longer blinding: a cool porcelain-gray canvas (`#eceff4`)
  with translucent soft-white cards — pure white never appears as a
  full-page surface. All four text tones re-tuned for WCAG AA on the
  new surfaces.
- **Toast notifications redesigned from scratch** (`utils/helpers.py`):
  now theme-aware (the old toast was a hardcoded dark rectangle that
  looked broken in light mode), anchored bottom-right in the VS Code
  register so they never cover the title bar or caption buttons,
  click-anywhere-to-dismiss, hover pauses the auto-hide countdown,
  duplicate messages extend the live toast instead of stacking, and the
  stack is capped at four with oldest-yields eviction. Status reads as
  a quiet ✓/✕/i chip + colored spine instead of emoji.
- **Title bar rebuilt to native-caption grade**: Segoe Fluent Icons /
  MDL2 caption glyphs (the OS's own minimize/maximize/restore/close
  characters), a solid caption-red close hover exactly like native
  Win11 windows, and the brand block now renders name · version · an
  elegant violet **BETA** channel pill (`APP_CHANNEL` in `main.py`).
- Card/nav spacing tightened for a cleaner rhythm: card description
  spacing 4→6px, category grid gutter 14→16px.
- `ConfirmDialog`'s outer panel margin (26, 24, 26, 22) now matches
  `AppSelectorDialog`'s (24, 22, 24, 20) — the two are the same "panel +
  body + actions" pattern and had drifted to slightly different insets.
- **Faster, snappier motion**: hover glow, page fade, card cascade, dialog
  entrance, theme cross-fade, and toast animations were all retuned into
  the 90–190ms band (from up to 300ms) for a lighter, more immediate feel.
  The shimmer progress sweep (an indeterminate loop, not a transition) is
  unchanged.

---

### Fixed
- **Card descriptions were being silently truncated.** Measured across the
  real catalog at the 3-column grid width, 14 cards had their description
  cut off mid-sentence (worst: PATH Doctor, losing 88px — over half its
  text) and 5 also lost part of their title; nothing warned, the text was
  simply painted outside the card's clip. Cards are rebuilt with a header
  row (icon + title) above a **full-width** description — the description
  column was ~256px and is now ~312px — plus a hard per-block line budget
  (`ClampedLabel`) that elides with the full text in a tooltip. Catalog
  copy was tightened to match. Result: **0 truncated cards** across 540
  instantiations (2 themes × 6 widths × the whole catalog).
- **Window resizing leaked ~12 GB and stuttered.** `AmbientGlow` cached its
  aurora orbs keyed on the window size, so every pixel of a drag-resize
  minted three fresh ~1800×1800 pixmaps and kept them forever: a single
  1000→1440px drag produced **1,323 cached pixmaps totalling 11.9 GB** at
  34.9 ms/frame. Orbs are now rendered once at a fixed texture size and
  scaled on blit — **3 pixmaps, 3.0 MB, 15.3 ms/frame**.
- **Grid reflow could place cards outside their container.** Column counts
  were derived from the page width while cards were laid out inside a
  scroll host whose width settles a layout pass later; when the two
  disagreed the grid overflowed (measured: a 1719px-wide grid inside a
  590px host). Reflow is now driven by the host's own resize
  (`ResponsiveGridHost`), so the width that picks the column count is the
  width the cards are laid out in.
- **Card entrance animation fought the layout.** `CascadeAnimator` drives
  card positions directly; a resize mid-cascade left cards stranded at
  stale coordinates. It now abandons the entrance when the host resizes
  and hands placement back to the layout.
- **Minimum window size is derived, not guessed** — it is computed from the
  chrome plus one minimum-width card, so the window can no longer be
  dragged to a size where the grid cannot lay out. The Welcome page's
  Quick Actions gained a scroll area; without one a short window resolved
  the impossible constraint by crushing cards to as little as 17px.
  Verified across 448 (page × size) combinations.
- **Light mode's colour system failed contrast.** The six module accents
  were single hex literals shared by both themes and tuned for a near-black
  canvas; against the light card they measured **1.86–2.64:1**, far under
  the 3:1 floor for an icon. They are per-theme tokens now
  (`theme.resolve_accent`), re-resolved on every theme switch, and every
  one clears 4.5:1 as text and 3:1 as a glyph in both modes.
- **The text ramp's bottom two steps failed AA.** `text_faint` measured
  3.00:1 and `text_muted` 3.98:1 on a card while carrying 10–13px copy.
  The ramp is rebuilt evenly in CIE L\* with its floor pinned at 4.55:1 —
  four visibly distinct steps, all legible.
- **Elevation was nearly invisible.** Card-vs-content-well separation was
  1.20:1 (dark) / 1.21:1 (light). Depth now comes from recessing the
  content well rather than brightening the card (which would have wrecked
  the text ramp above it): **1.46:1 dark, 1.27:1 light**.
- **Toasts covered the live console.** A fixed bottom margin put the toast
  stack on top of the Activity drawer exactly when a task was running. The
  stack now tracks the drawer's height live.
- **Dialog titles were never actually enlarged** — all 8 built their header
  as `label_qss(t, "card").replace("14px", "16px")`, but the card role has
  been 16px since v7, so the replace matched nothing. Added a real
  `dialog` type role (18px/700).
- **Edge force-removal now resolves `setup.exe` dynamically** — Edge's
  uninstaller lives under a per-version folder
  (`…\Edge\Application\<VERSION>\Installer\setup.exe`) that changes on
  every update; `Remove-MicrosoftEdge` (`06-Tweaks.ps1`) now hunts it
  recursively under both Program Files roots (newest version wins)
  instead of relying on a path that went stale (the cause of setup.exe
  exiting with code 93 / never running). The Appx cleanup pass now
  **excludes `Microsoft.MicrosoftEdgeDevToolsClient`**, a hard-protected
  Windows 11 OS component that always fails `Remove-AppxPackage` with
  `0x80070032` and previously aborted the whole removal into a false
  failure.
- **Window controls blocked while a modal was open (critical)** — the
  old dialogs centered over the whole window, physically covering the
  caption buttons, and Qt's application modality blocked title-bar
  clicks besides. Dialogs are now always positioned below the title
  bar, and because minimize/maximize/close run through the raw
  non-client path (`WM_NCLBUTTONUP` in `nativeEvent`), they bypass
  Qt's modal input blocking entirely — verified live with real window
  messages while a selector was open: hit-testing answered
  HTCLOSEBUTTON and a posted NC click minimized the window with the
  modal still up. Closing during a modal settles open dialogs first
  (reject) so no exec() loop is orphaned.
- **Modal bleed-through, eliminated at the source** — beyond the opaque
  panels, the new body scrim masks *everything* around an open dialog;
  nothing underneath is legible anymore in either theme.
- **Caption-button hitbox (critical)** — closing the window demanded a
  pixel-perfect hit on the 40×30 glyph. WM_NCHITTEST now maps
  generously expanded non-client zones over minimize/maximize/close
  (HTMINBUTTON/HTMAXBUTTON/HTCLOSEBUTTON): the strip from the window's
  top edge to below the buttons, from the minimize button's left edge
  to the window's right edge, split at gap midpoints — so clicking
  anywhere in the top-right corner region registers, exactly like a
  native app, and the literal screen corner closes a maximized window
  (Fitts corner-slam). Clicks are re-injected from WM_NCLBUTTONUP with
  hover mirrored per-button; a swept probe confirmed zero dead pixels
  across the entire strip. Resize borders keep priority while floating,
  matching native ordering.
- **Text bleed-through in overlays** — dialog surfaces were 98–99%
  opaque, so the card grid/console underneath ghosted through as
  overlapping text when selectors and wizards opened. Dialog
  backgrounds are now fully opaque (toasts 99%), and card titles wrap
  rather than overflow.
- **Maximized click-through corners (critical)** — on a frameless
  per-pixel-alpha window, the corner pixels DWM rounds away are alpha-0
  and clicks fell straight through to whatever app sat behind Pulse.
  DWM corner rounding is now explicitly disabled while maximized
  (`DWMWCP_DONOTROUND`) and restored on unmaximize, so a maximized
  Pulse is square, opaque and click-owning edge-to-edge like every
  native Win11 app.
- **Fixed-size first launch overflowed small screens** — the hardcoded
  `1180×740 @ (140, 80)` geometry was taller than a 1366×768 laptop's
  work area (and worse at 125%+ DPI scale). The window now sizes to the
  monitor's available geometry, centers itself, and clamps its minimum
  size so it can never be forced larger than the screen it lives on.
  Fractional DPI scale factors are passed through exactly
  (`HighDpiScaleFactorRoundingPolicy.PassThrough`) for pixel-crisp
  rendering at 125/150/175%.
- **Console UTF-8 output encoding** — `core.ps1`'s interactive console mode
  never set `[Console]::OutputEncoding`, so on the default OEM code page
  (437 on US-English Windows, confirmed live) every box-drawing character
  and status glyph (✓/✗/═/║) rendered as mangled question marks and
  garbage. The GUI's spawned subprocess already had this fix
  (`helpers.PowerShellTask` sets it before invoking `core.ps1`); the
  interactive console never did. This was very likely the actual cause of
  "the UI looks chaotic" — verified before/after with the exact same
  glyphs: garbage without the fix, clean boxes with it.
- **Three winget exit codes were mislabeled** in `Resolve-WingetExitCode`,
  cross-checked against winget-cli's own `AppInstallerErrors.h` (not
  memory or a forum post): `-1978335215` was labeled "no applicable
  upgrade" and treated as a **silent success** — it's actually
  `INSTALLER_HASH_MISMATCH`, a corrupted-or-tampered-download failure that
  was being reported as "completed successfully." `-1978335189` and
  `-1978335153` were labeled "package not found" / "file in use" — both
  are actually "nothing to update" signals and are now correctly treated
  as an already-up-to-date skip instead of a failure. Added the exit code
  from this request, `-1978335226` (`SHELLEXEC_INSTALL_FAILED` — the
  wrapped installer itself failed, the common MSYS2 case), with a
  specific, actionable message instead of a generic "unhandled exit code."
- **`Get-InstalledVersion`'s column parsing was silently broken** for
  every call site: it split `winget list` output on 2+ spaces, but winget
  only pads columns for a real interactive console — the instant Pulse
  captures the output (which is always), padding can collapse to a single
  space and the split always failed, meaning the "already up to date"
  fast-path check *always* fell through to a live `winget upgrade`
  invocation it didn't need to make. Fixed to find the exact-match AppId
  token and read the next token as the version — verified against a real
  installed package (Git) confirming the instant-skip path now actually
  fires, plus a constructed edge case where the display name collides
  with winget's own Name column.
- Retry-with-`--force` no longer fires on an "already current" exit code
  it didn't recognize — the gate checked one hardcoded code, so the two
  newly-recognized "nothing to update" codes would have forced an
  unnecessary reinstall instead of honoring the skip.
- **Maximized/fullscreen layout** — the shell's floating margins no longer
  survive maximize: `body`'s content margins now collapse to a slim
  comfort gap in lock-step with the existing corner/border flush, so a
  maximized window sits truly edge-to-edge instead of floating inside a
  dead-space frame.

### Removed
- Dead code: `total_operations()` (`menu_structure.py`), `HoverGlow` /
  `PulseAnimation` (`helpers.py`, long superseded by `animations.py`), and
  the unused `hero` / `value` / `meta` label roles — all with zero call
  sites. (`category_operations()` was removed as dead and then reinstated
  later in this same release, when the new category count chip gave it a
  real call site.)

- **Dual-theme legibility & finish pass** — light mode's two lower text
  steps deepened (`text_muted` #5d6879 → #4e5a6c ≈ 6:1, `text_faint`
  #8d97a8 → #75808f ≈ 4:1) killing the washed-out body/caption reading,
  and card hairlines strengthened (0.11 → 0.14 alpha) so white-on-porcelain
  cards keep distinct edges; dark mode's `text_faint` lifted one step
  (#5a6272 → #646e80) for 10px captions on dim laptop panels. Grouped hub
  landing screens gained commercial-grade section headers: accent-tinted
  letter-spaced titles finished with a 1px accent rule fading toward the
  panel edge (`hub_group_header_qss` / `hub_group_rule_qss`), with
  proximity-correct rhythm (headers sit tight over their own cards, a
  full step clear of the previous group). Interaction polish: selector
  rows now lift fill *and* border on hover (matching GlassCard),
  checkbox wells pre-tint with the accent on hover and acknowledge the
  cursor when checked, and dialog Cancel/Close buttons match the primary
  button's 600 weight with a firmer hover border.
- **System Tools & Utilities hub is now grouped, not a flat list** — its
  eight sub-actions are split into three scannable sub-groups the
  HubDialog renders under small section headers: **Diagnostics &
  Optimization** (Hardware Diagnostics, PATH Doctor, Startup Manager,
  Check for Updates), **Microsoft Edge** (Remove / Install-Restore), and
  **Microsoft OneDrive** (Purge / Install-Restore) — each app's teardown
  now sits directly beside its restore. Hubs may now carry `groups`
  (titled sections) in place of a flat `items` list; `menu_structure.hub_items()`
  flattens either shape so the command palette, counters and hub
  navigation are unaffected.
- **Browsers & Daily Apps trimmed to three core selections** — Browsers,
  Chat & Media / Microsoft Office Suite / Core API Runtimes. The combined
  "Teams & OneDrive" card was removed; OneDrive's install/restore now
  lives beside Purge OneDrive under System Tools & Utilities
  (`RestoreOneDrive`).
- **Microsoft Teams dropped from the catalog entirely** — purged from
  `$Apps_OfficeCompanions`, the download-URL and lock-process maps
  (`01-Catalogs.ps1`), the retired `InstallOfficeApps` GUI task
  (`30-GuiDispatcher.ps1`) and the console App Deployment Hub
  (`20-Menus.ps1`, now a OneDrive-only category).

---

## [6.1.0] — 2026-07-19

### Added
- **Official application icon** (`assets/pulse.ico`, seven sizes 16–256px):
  the Pulse four-pointed star on a deep-navy plate, shown in the title bar
  and taskbar (with an explicit `AppUserModelID` so source runs don't group
  under python.exe) and embedded into `Pulse.exe` via `main.spec`.
- **Native Windows 11 window behavior**: dragging uses the OS system-move
  loop (real Aero Snap zones, drag-to-top maximize, native
  restore-from-maximized), the outer 8px is a native `WM_NCHITTEST` resize
  border with real cursors, Win+Up/Down work via min/max window hints, and
  a maximized window drops the floating radius/border so corners sit flush.
- **Micro-interactions**: 220ms cross-fade on theme switch, weighted press
  tint on operation cards, `:pressed` states on every button, dialog
  entrance fade, and a settle-upward fade on returning Home.

### Changed
- **Enterprise color grading** for both themes: neutral deep charcoal-navy
  dark mode and cool-gray light mode, calmer Fluent-adjacent accents
  (`#4cc2ff` dark / `#0067c0` light), GitHub-grade status colors replacing
  the neon green/gold/coral, matching category accents and toast colors,
  and the sheen-gradient glass treatment extended to the Welcome insight
  cards for one consistent material.
- **Hardened verdict contract**: the backend's final line is now sentinel-
  prefixed (`##PULSE##SUCCESS|…` / `##PULSE##ERROR|…`) and the GUI scans
  backwards for it, so stray trailing output from a module or external tool
  can never shadow the verdict. Bare `SUCCESS|`/`ERROR|` lines from pre-6.1
  backends still parse via a strict fallback; the console displays the
  verdict without the machine sentinel.
- **Log relocated** from the Desktop to `%LOCALAPPDATA%\Pulse\logs\
  Pulse_Log.txt` with size rotation (5 MB threshold, five archives kept).
  A OneDrive-synced Desktop no longer pays sync traffic per log line. An
  existing v6.0 Desktop log is migrated automatically; the in-app log opener
  falls back to the legacy Desktop locations.
- **UPX disabled** in `main.spec` — packed executables are a classic
  antivirus false-positive heuristic; an elevated system tool cannot afford
  that reputation risk.

### Added
- `ROADMAP.md` — the three-phase plan (v6.1 Trust & Hardening, v6.5
  Resilience & Native Feel, v7.0 Orchestration).

---

## [6.0.0] — 2026-07-19

### Changed — Rebrand to Pulse
- The project, application, window branding, terminal banners, and executable
  are now **Pulse** (`dist\Pulse.exe`).
- Runtime artifacts renamed: session log `Desktop\Pulse_Log.txt`, snapshot
  registry root `HKCU:\Software\Pulse`, Desktop backups
  `Pulse_{Edge,OneDrive,Startup,Driver}Backup`, power scheme
  **Pulse Power Plan**, restore point **Pulse Restore Point**.
- **Migration shims** keep v5.x machines whole: the legacy
  `HKCU:\Software\HTCoreArchitecture` snapshot root is copied once to the
  Pulse root; Edge/startup restores and the in-app log/backup openers fall
  back to the old `HTCore_*` Desktop artifacts; an old-named power plan is
  renamed in place instead of duplicated.

### Added
- **Global kill switch** — a danger-styled *■ Stop Task* button in the console
  header hard-terminates the running task's entire process tree
  (`taskkill /T /F`: PowerShell plus its winget/sfc/DISM children). The engine
  reports a distinct `cancelled` outcome — never a fake error — and the UI
  resets immediately. One terminal signal per task, guaranteed:
  cancel > timeout > contract verdict.
- **True real-time console** — the worker reads the pipe in binary chunks with
  an incremental UTF-8 decoder and understands bare carriage-return rewrites,
  so `sfc` / `DISM` / `winget` progress updates a single console line live;
  per-chunk coalescing keeps the GUI event queue bounded on chatty tools.
- **Execution state pill** (IDLE / RUNNING / SUCCESS / ERROR / STOPPED) beside
  the console header, plus a transient green/red **verdict flash** on the card
  that launched the task.
- Refined frosted-glass theme tokens (stronger borders, card sheen gradient)
  in both dark and light modes.

### Changed
- Complete repository meta-file overhaul: rewritten `README.md`, comprehensive
  `.gitignore`, added `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`,
  `.editorconfig`, `.gitattributes`, and GitHub issue/PR templates.
- `requirements.txt` cleaned up: removed the unused `customtkinter` dependency
  (the GUI is pure PySide6); build tooling moved to `requirements-dev.txt`.
- `main.spec` (PyInstaller build recipe) is now version-controlled.

### Core (PowerShell v4.0 → v6.0)
- Version aligned with the GUI. Every GUI task now opens with a timestamped
  start banner in the live console, and SFC output streams line-by-line while
  it scans (previously buffered until the scan finished).

---

## [5.1] — 2026-07-07

### Added
- **PySide6 (Qt 6) frontend** replacing the earlier CustomTkinter prototype:
  frameless glass-morphism window, dual light/dark themes with live switching,
  60 fps motion system (glow, shimmer, cascade, page fade), live task console,
  and toast notifications.
- **Modular frontend blueprint** — menu data (`menu_structure.py`), design
  tokens (`theme.py`), motion (`animations.py`), components (`widgets.py`),
  and threading utilities (`utils/helpers.py`) fully separated from the
  orchestrator (`main.py`).
- **Per-app checkbox selector** for winget catalogs — install only the apps
  you tick.
- **System insights dashboard** — OS build, CPU, and RAM read via registry
  and kernel32 with zero third-party dependencies.
- **One-file PyInstaller distribution** (`main.spec`) bundling the GUI and
  the PowerShell core into a single elevated, windowed executable.

### Fixed
- Qt thread-safety: PowerShell now runs on a `QThread` and reports back
  exclusively through Qt signals — widgets are never mutated from a
  background thread.
- Non-interactive guard: when dispatched from the GUI, the core never blocks
  on console input or pops browser/Store windows mid-run.

### Core (PowerShell v3.3 → v3.4)
- New **Safety & Recovery** hub: one-click rollback to the session restore
  point, *Reset ALL Tweaks*, *Restore All Services*, and an in-app log viewer.
- Every reversible tweak snapshots its **original** value before changing
  anything, so resets restore your real prior settings.
- Automatic System Restore point before the first system change of any
  session, across all modules.
- Edge removal backs up Preferences/Bookmarks/Favicons; OneDrive removal
  offers a Desktop backup first.
- Failed operations (SFC/DISM, Edge removal/reinstall, restore points) can be
  retried in place.

---

## [1.0] — 2026-07-06

### Added
- Initial release: data-driven PowerShell deployment & optimization framework
  (`core.ps1`) with a self-elevating launcher, hierarchical terminal menu,
  winget-based software deployment, registry tweak engine, SFC/DISM repair
  automation, privacy hardening, and session logging.

[Unreleased]: https://github.com/Humam-Taibeh/Pulse/compare/master...HEAD
