"""
src/frontend/main.py

Pulse — GUI orchestrator (PySide6).

MODULAR BLUEPRINT (v6)
======================
    menu_structure.py   data      — categories, cards, task IDs, timeouts
    theme.py            design    — dual-theme tokens, QSS factories, DWM glass
    animations.py       motion    — glow, shimmer, cascade, page fade (60 fps)
    widgets.py          components— TitleBar, NavButton, GlassCard, ConfirmDialog
    utils/helpers.py    threading — PowerShellTask worker, ToastManager
    main.py (this)      orchestration ONLY — pages, navigation, task pipeline

Runtime guarantees:
    - Qt widgets touched only from the GUI thread; PowerShell runs on a
      QThread and reports back through signals.
    - One task at a time; extra clicks get an info toast.
    - No QGraphicsEffect in steady state, no setStyleSheet() in timers —
      see animations.py for the performance doctrine.
    - Theme switches live via ThemeManager.changed -> _apply_theme(t).
"""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time

if sys.platform == "win32":
    import ctypes.wintypes  # MSG / RECT for native window hit-testing

from PySide6.QtCore import (
    QEvent, QPoint, QPropertyAnimation, QSize, Qt,
    QThread, QTimer, Signal,
)
from PySide6.QtGui import (
    QFont, QIcon, QKeySequence, QPalette, QShortcut,
)
from PySide6.QtWidgets import (
    QApplication, QBoxLayout, QComboBox, QDialog, QFileDialog, QFrame,
    QGraphicsOpacityEffect,
    QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QPushButton,
    QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

# Allow "from utils.helpers import ..." / "from frontend import ..." when
# running as src/frontend/main.py or from a PyInstaller bundle.
_FRONTEND_DIR = os.path.dirname(os.path.abspath(__file__))
_SRC_DIR = os.path.dirname(_FRONTEND_DIR)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from utils import (  # noqa: E402
    appicons, crashlog, prefs, resources, singleton, updater, version,
)
from utils.helpers import (  # noqa: E402
    PowerShellTask, SelfUpdateCheckWorker, SystemPulseSampler, TaskResult,
    ToastManager, has_battery,
)
from frontend import theme as TH  # noqa: E402
from frontend import i18n  # noqa: E402
from frontend import i18n_catalog  # noqa: E402
from frontend.animations import (  # noqa: E402
    EASE_INOUT, CascadeAnimator, PageFader,
)
from frontend.menu_structure import (  # noqa: E402
    CATEGORIES, SOFTWARE_CATALOG, catalog_section, category_bands,
    category_operations, find_action_anywhere,
    hub_items, iter_leaf_items, recurring_days, requires_admin,
)
from frontend.widgets import (  # noqa: E402
    ActivationStatusDialog, ActivityDrawer,
    BrandMark,
    CloseConfirmDialog,
    DataHygieneDialog, CommandPalette, ConfirmDialog, DepthCard,
    ContextMenuDialog, DnsSwitcherDialog, ElidedCaption,
    BloatwarePurgeDialog,
    ElevatePromptDialog, GlassCard, HealthReportDialog, HealthTile,
    HubDialog, LeftoversDialog,
    # SettingsView rides beside NavButton rather than in alphabetical
    # order: the page and the rail entry that opens it are one feature.
    NavButton, SettingsView,
    NavPill, NoticeDialog, OfficeWizardDialog, PathConflictDialog,
    PlaybookDialog,
    PowerHealthDialog,
    PulseDialog, RestorePointDialog, RevertChoiceDialog,
    ResponsiveGridHost, SelfUpdateDialog, ShortcutSheetDialog,
    SoftwareCatalogDialog,
    StartupManagerDialog, StorageAnalyzerDialog, TitleBar,
    ToolInstallWizardDialog, UpdateCenterDialog,
    reanchor_dialog, refit_dialog,
    # v1.1 instant category filter — the exact matcher Ctrl+K already
    # uses (see widgets.match_entry's own docstring for why it is shared
    # rather than reimplemented here).
    match_entry, name_clear_button, normalise_query,
)
from frontend import playbooks  # noqa: E402
from frontend.playbooks import PlaybookRunner, load_playbooks  # noqa: E402

# ============================================================
#  APP CONSTANTS
# ============================================================
APP_NAME = "PULSE"
# The app version tracks the UI/design-system generation the codebase
# actually is. It had been pinned at 6.1 while the design system moved
# through v7-v10, then at 10.0 through the 10.1/10.2/10.3 releases — so
# the title bar, the sidebar footer and QApplication all reported a
# version no document, changelog entry or bug report matched.
#
# NO LONGER A LITERAL HERE. It is read from `VERSION` at the repo root,
# which core.ps1, the PyInstaller spec, the Inno Setup script and the
# updater all quote from as well — see utils/version.py for why five
# copies of one string was the problem and a "keep in lockstep" comment
# was not the fix.
APP_VERSION = version.VERSION
APP_CHANNEL = version.CHANNEL   # rendered as a badge, never in prose
PS1_FILENAME = "core.ps1"
DEFAULT_TIMEOUT = 900

# Body-layout margins: comfortable while floating, collapsed to a slim
# comfort gap when maximized/flush so the (now border-less, radius-less)
# shell doesn't leave a dead-space frame around the sidebar/content.
_FLOAT_MARGINS = (TH.SPACE["xl"], TH.SPACE["sm"],
                  TH.SPACE["xl"], TH.SPACE["lg"])
_FLUSH_MARGINS = (TH.SPACE["md"], TH.SPACE["sm"],
                  TH.SPACE["md"], TH.SPACE["md"])

# ============================================================
#  TWO-WAY TOGGLES (v1.0) — GUI task -> its dispatcher revert case
# ============================================================
# The safely invertible set, and ONLY it. Every entry restores backed-up
# original values (02-Safety.ps1's Restore-* functions, the same code the
# bulk Reset All Tweaks composes). Deliberately absent: the Hibernation
# pair (each card is already the other's revert), UltimatePowerPlan
# (switching schemes is a choice, not a revert), the Remove* tasks
# (reinstalling software is its own explicit action, not a toggle), and
# NetworkOptimization (transient — nothing to revert to).
#
# Literal strings on purpose: tests/test_contract.py's _PROGRAMMATIC
# reachability check reads the Revert* names out of this file, which is
# what keeps a dispatcher case from going quietly dead.
_REVERT_TASKS: dict[str, str] = {
    "DarkMode": "RevertDarkMode",
    "DisableMouseAccel": "RevertDisableMouseAccel",
    "MinimalistTaskbar": "RevertMinimalistTaskbar",
    "ClassicContextMenu": "RevertClassicContextMenu",
    "GameMode": "RevertGameMode",
    "DisableTelemetry": "RevertDisableTelemetry",
    "DisableAdvertisingID": "RevertDisableAdvertisingID",
    "DisableActivityHistory": "RevertDisableActivityHistory",
    # v1.1 Start Menu customization / File Explorer behavior — all nine
    # write only HKCU values, so none needs $Script:AdminRequiredTasks.
    "StartHideRecommended": "RevertStartHideRecommended",
    "StartDisableWebSearch": "RevertStartDisableWebSearch",
    "StartDisableRecentTracking": "RevertStartDisableRecentTracking",
    "StartDisableSuggestions": "RevertStartDisableSuggestions",
    "ExplorerLaunchToThisPC": "RevertExplorerLaunchToThisPC",
    "ExplorerShowFileExt": "RevertExplorerShowFileExt",
    "ExplorerShowHidden": "RevertExplorerShowHidden",
    "ExplorerShowProtected": "RevertExplorerShowProtected",
    "ExplorerHideRecommended": "RevertExplorerHideRecommended",
    # v1.2 granular taskbar toggles — same shape, same reasoning.
    "TaskbarSearchIconOnly": "RevertTaskbarSearchIconOnly",
    "TaskbarShowEndTask": "RevertTaskbarShowEndTask",
    "TaskbarHideCopilot": "RevertTaskbarHideCopilot",
    "TaskbarHideTaskView": "RevertTaskbarHideTaskView",
    "TaskbarDisableTransparency": "RevertTaskbarDisableTransparency",
}

#: The bundled-Microsoft-app restores that check the machine BEFORE offering
#: to install (v1.1). Maps the restore task to
#: (state-probe key, winget id, display name, official download page).
#:
#: The probe key is the REMOVAL task, and its verdict is inverted relative
#: to what this asks: 11-StateProbe.ps1 answers "has the removal been
#: applied?", so "applied" means the app is absent and "default" means it is
#: still installed. Reusing that probe rather than adding a new backend task
#: is what keeps this in step with the hub's own APPLIED badges — a separate
#: presence check would be a second opinion that could disagree on screen.
_RESTORE_TARGETS: dict[str, tuple[str, str, str, str]] = {
    "RestoreEdge": (
        "RemoveEdge", "Microsoft.Edge", "Microsoft Edge",
        "https://www.microsoft.com/en-us/edge/download"),
    "RestoreOneDrive": (
        "RemoveOneDrive", "Microsoft.OneDrive", "Microsoft OneDrive",
        "https://www.microsoft.com/en-us/microsoft-365/onedrive/download"),
}


def _locate_icon() -> str | None:
    """assets/pulse.ico — project root in dev, _MEIPASS in the bundle."""
    return resources.find_resource("assets/pulse.ico")


def _live(obj):
    """`obj`, or None when its C++ half has already been destroyed.

    PySide hands back a Python wrapper whose underlying object Qt (or
    shiboken's own refcounting) may delete independently. Touching one
    afterwards raises RuntimeError from deep inside the binding, which is
    both unhelpful and easy to miss, so the check is made explicit at the
    one place that keeps such a reference across events.
    """
    if obj is None:
        return None
    try:
        import shiboken6
    except ImportError:          # pragma: no cover - shiboken ships with PySide
        return obj
    return obj if shiboken6.isValid(obj) else None


def _focus_neighbour(cards: list, cols: int, current, direction: str) -> bool:
    """Move keyboard focus to `current`'s neighbour in a `cols`-wide grid.

    Shared by every card grid in the app so arrow traversal behaves
    identically on the dashboard and on a module page. Operates on the
    VISIBLE card list, which is what makes traversal stay correct while a
    filter is narrowing the grid — stepping right from the last match must
    not land on a hidden card.

    Left/right wrap within a row's bounds by clamping (not wrapping to the
    next row), matching how Windows list grids behave; up/down move a whole
    row. Returns False when there is nowhere to go, so the caller can let
    the key fall through to normal tab handling."""
    if current not in cards or cols <= 0:
        return False
    index = cards.index(current)
    row, col = divmod(index, cols)
    if direction == "left":
        target = index - 1 if col > 0 else index
    elif direction == "right":
        target = index + 1 if col < cols - 1 else index
    elif direction == "up":
        target = index - cols if row > 0 else index
    else:  # down
        target = index + cols
        if target >= len(cards):
            # a short final row: land on its last card rather than nothing
            target = len(cards) - 1 if row < (len(cards) - 1) // cols else index
    if target == index or not (0 <= target < len(cards)):
        return False
    cards[target].setFocus(Qt.FocusReason.OtherFocusReason)
    return True


# ============================================================
#  PAGES
# ============================================================
def flush_pending_theme(view) -> None:
    """Settle a theme a hidden view was not re-skinned for.

    The other half of PulseApp._apply_view_theme. A page that was hidden
    when the theme changed carries the new tokens on `_pending_theme`
    instead of having applied them; this drains that on the way back in.

    Called from showEvent, which Qt delivers BEFORE the first paint, so a
    deferred page is never SEEN in the previous theme — it simply is not
    computed while nobody is looking at it.

    A plain function rather than a mixin class: PySide6 widgets carry
    Shiboken's metaclass, and inserting an ordinary base in front of
    QWidget is a metaclass conflict waiting for the next PySide upgrade.
    """
    pending = getattr(view, "_pending_theme", None)
    if pending is None:
        return
    view._pending_theme = None
    view.apply_theme(pending)


class WelcomePage(QWidget):
    """SYSTEM HEALTH & QUICK HUB — the landing view, and a control centre
    rather than a splash:

        ┌──────────────────────────────────────────────────────┐
        │ ∿  PULSE                                             │  masthead
        │    Windows Orchestration Toolkit                     │
        │                                                      │
        │ SYSTEM HEALTH ────────────────────────────────────── │
        │ ┌───────┐ ┌───────┐ ┌───────┐ ┌───────┐              │  the KPI row
        │ │ 5%    │ │ 47%   │ │466 GB │ │ 3     │              │
        │ │ CPU   │ │MEMORY │ │ FREE  │ │ DUE   │              │
        │ └───────┘ └───────┘ └───────┘ └───────┘              │
        │                                                      │
        │ QUICK ACTIONS ────────────────────────────────────── │
        │ ┌──────────┐ ┌──────────┐ ┌──────────┐               │
        │ │  action  │ │  action  │ │  action  │               │  … 6, each RUNS
        │ └──────────┘ └──────────┘ └──────────┘               │
        │ ──────────────────────────────────────────────────── │
        │                         Administrator · Engine ready │  status line
        └──────────────────────────────────────────────────────┘

    FOUR ELEMENTS, AND THE MIDDLE TWO ARE THE PAGE. The QUICK ACTIONS band
    is still the centerpiece and still NOT a repeat of the sidebar: the
    left rail navigates modules, so duplicating them here as a grid would
    be redundant. Instead the dashboard surfaces the highest-value single
    OPERATIONS as live cards that RUN on click (action_requested).

    v15 PUTS A HEALTH ROW BACK ABOVE THEM, and it is worth saying why,
    because the v1.0 RC pass deliberately deleted one. What it removed was
    a 210px band — a telemetry ribbon, a System Pulse meter card and a
    Maintenance & Attention list — that between them restated facts the
    Health Report and the cards' own ACTION DUE badges already carried,
    and cost a third of the canvas to do it. Everything that critique said
    is still true, and none of it argues for the empty page it left:
    with six short cards centred in a void, the dashboard read as a view
    that had failed to finish loading.

    So the band comes back at a QUARTER of the height and answers only
    what nothing else on this screen can:

      * CPU / MEMORY / STORAGE are the machine's live state, and a
        launcher for maintenance operations that cannot tell you whether
        the machine needs maintenance is missing its own premise. As four
        figures with meters they cost ~84px, against the 158px two cards
        of meter bars used to.
      * ACTIONS DUE is the count of badged, overdue operations ACROSS
        EVERY MODULE — which is precisely the fact the old "Maintenance &
        Attention" list was criticised for duplicating per-card, stated
        once instead of enumerated. It is the number that decides whether
        to open a module at all.

    The status line beneath the actions keeps the machine's static
    identity and gains the SESSION's: whether Pulse is elevated and
    whether the engine is present. Those two facts used to be a pair of
    outlined pills crowding the masthead's right edge, where they competed
    with the wordmark for the top of the page; as a caption on the footer
    rule they sit with the other things that are true of this run.
    """

    #: Narrowest a Quick Action card may be laid out at, and therefore what
    #: decides the column count (see _columns_for).
    #:
    #: v1.0 RC: 250 -> 224, and the number is DERIVED, not tuned by eye. At
    #: the app's own default window (1180px) the content viewport is 754px,
    #: which with 24px gutters gives three columns only while the unit is
    #: <= 240. At 250 it resolved to TWO — six cards became three rows,
    #: 473px of grid inside a 413px viewport, and the dashboard scrolled at
    #: the size it opens at. A launcher whose six actions do not fit on the
    #: default window is not a launcher. 224 leaves margin below the 240
    #: ceiling (three columns hold from ~1130px wide) and stays well clear
    #: of the 192px the card's own content actually needs, so nothing is
    #: squeezed to buy the extra column. The app's MINIMUM window still
    #: resolves to two columns and scrolls, which is correct: at 620px tall
    #: no arrangement of six cards fits, and scrolling beats crushing.
    ACTION_MIN_W = 224
    #: v15.1 RETURNS IT TO 3, and the reason the v14 value existed is the
    #: reason it can now go: it was 6 because "three columns stretch each
    #: quick action past 500px from about 1440p up, and the dashboard
    #: reads as six placards instead of a launcher". True of the width
    #: alone, and answered by making each card wider rather than by
    #: doubling how many there are: six across at 2560px maximised gave a
    #: 340px card whose own title wrapped to two lines, which is the
    #: crowded half of the very same defect.
    #:
    #: 2x3 IS THE COMPOSITION, at every width the app can be opened at,
    #: and stating it is the whole job this constant does.
    #:
    #: A CONTENT MEASURE WAS TRIED HERE AND REMOVED, which is worth
    #: recording because it is the obvious second fix and it is the wrong
    #: one. Capping the dashboard's column at 3 x 416 + gutters and
    #: centring it does stop the crowding — and it re-introduces, at
    #: exactly the window sizes this app is used at, the defect the page
    #: padding was just unified to remove: the column jumps sideways when
    #: you open a module, because a category page still fills the width
    #: and the dashboard no longer does. Rendered side by side at 2200px
    #: the capped version also simply looks worse: a dense block of cards
    #: with 400px of empty canvas either side, inside a bordered frame
    #: that goes all the way to the edge.
    #:
    #: Three columns filling the width is what the rest of the app does,
    #: and at 2200px it lands each action at ~530px — wide, but a card
    #: whose description is one short line does not suffer for it, and
    #: nothing wraps.
    ACTION_MAX_COLS = 3

    #: Ceiling on the air between the health band and the QUICK ACTIONS
    #: header — see the note where it is spent.
    #:
    #: v15.1: one clean section break, down from a section break PLUS a
    #: card gutter (56px). The larger figure was solved when this stretch
    #: was the only thing standing between the masthead and a header 190px
    #: below it, and it had to be generous or the page read as unfinished.
    #: With the health band occupying that slot the stretch stopped holding
    #: the page together and went back to being what it is named for: the
    #: step between two sibling sections, which is SPACE["xxl"] everywhere
    #: else in the app.
    ACTION_TOP_AIR = TH.SPACE["xxl"]

    #: Width the masthead tagline may ask for before it starts eliding.
    #: MEASURED as the natural width of the tagline set below, at the
    #: `tagline` type role and including its 1px letter-spacing, so the
    #: line renders in full on any window with room for it and degrades to
    #: an ellipsis only once the masthead is genuinely squeezed.
    #:
    #: RE-MEASURE THIS WHENEVER THE TAGLINE TEXT CHANGES, and measure it
    #: off the LIVE, POLISHED widget — a QLabel's font-size arrives from
    #: QSS during polish, so QFontMetrics(label.font()) before that reads
    #: the default type size and under-reports (the same polish-timing trap
    #: ClampedLabel.changeEvent documents). "Windows Orchestration Toolkit"
    #: measures 191px live and 234px if measured wrong.
    #:
    #: It was 260 for the previous, longer "Enterprise-Grade Windows
    #: Orchestration" (255px live). At 192 the current text fits inside its
    #: own cap at every window size the app can be at, including the 980px
    #: minimum — which is what
    #: TestMastheadTagline::test_the_shipped_tagline_fits_at_the_apps_
    #: minimum_width pins, so lengthening the copy without revisiting this
    #: number fails loudly rather than shipping a truncated masthead.
    _TAGLINE_W = 192

    # (category index, task) for each Quick Action — one per module, so the
    # band reads as a full-spectrum control surface. Resolved via
    # menu_structure.find_action (skips any the backend no longer defines).
    # v1.0: task names only, resolved through find_action_anywhere. The old
    # (category_index, task) form silently lost two actions when the module
    # count went from seven to four — see find_action_anywhere's docstring.
    QUICK_ACTIONS = [
        "UpdateSelectedApps",    # Software              — Check for Updates
        "UltimatePowerPlan",     # System & Tweaks       — Ultimate Power Plan
        "CleanCache",            # Maintenance & Security— Aggressive Cache Clean
        "DisableTelemetry",      # System & Tweaks       — Disable Telemetry
        "SystemInfo",            # Utilities & Tools     — System Info Snapshot
        "CreateRestorePoint",    # Maintenance & Security— Create Restore Point
    ]

    # Concise, dashboard-tailored one-liners so a Quick Action reads as a
    # crisp control-surface button, not a dense paragraph (the category page
    # keeps each operation's fuller description). Keyed by task name.
    ACTION_BLURBS = {
        "UpdateSelectedApps": "Scan installed apps and update your picks.",
        # The desktop-only caveat outranks the feature description here: a
        # laptop owner needs to know this one isn't for them BEFORE they
        # read what it does. The category card carries the full wording.
        "UltimatePowerPlan":  "Desktop PCs only — not for laptops/mobile.",
        "CleanCache":         "Wipe temp, Update and system caches.",
        "DisableTelemetry":   "Stop diagnostic data collection.",
        "SystemInfo":         "Hardware, uptime and disk snapshot.",
        "CreateRestorePoint": "A safety checkpoint before big changes.",
    }

    #: The KPI row, in reading order: (key, label). Sentence-cased at the
    #: source and upper-cased by the tile, so the copy stays readable here
    #: and the row stays a set of ALL-CAPS labels on screen.
    #:
    #: FOUR, and four is a composition rather than a shortlist: three
    #: leaves a gap at the right of a row the quick-action grid fills
    #: exactly, and five squeezes a 26px figure under 160px of tile at the
    #: app's minimum width. The first three are the machine's live
    #: pressure; the fourth is the only thing on this page that is about
    #: PULSE rather than about Windows, which is why it closes the row.
    #: (key, i18n caption key) — a key, not literal text, since
    #: retranslate() needs to re-look-up each tile's caption by the same
    #: name construction already keys _tiles by.
    HEALTH_TILES = [
        ("cpu",     "dashboard.tile.cpu"),
        ("memory",  "dashboard.tile.memory"),
        ("storage", "dashboard.tile.storage"),
        ("due",     "dashboard.tile.due"),
    ]

    #: A health tile's height. Enough for a 26px figure over a 10px label
    #: with the meter beneath, and NOT enough to be mistaken for a card —
    #: which matters, because the quick actions directly below it are
    #: cards and clicking one of them does something.
    TILE_H = 84

    # (item, card) -> PulseApp.request_task — the card rides along so a
    # dashboard action gets the same running-glow + ok/err flash a category
    # card gets (v9.4); object (not GlassCard) keeps this module import-light.
    action_requested = Signal(dict, object)

    def __init__(self, t: dict, engine_ok: bool, is_admin: bool,
                 lang: str = "en"):
        super().__init__()
        self._action_cards: list[GlassCard] = []
        self._cols = 0
        self._lang = lang

        # THE SAME ROOT PADDING A CategoryPage USES, and that is the whole
        # point of the number rather than a coincidence: both pages are
        # swapped into the same QStackedWidget inside the same content
        # frame, so any difference here moves the entire content column
        # sideways the moment you open a module. It did: measured at
        # 1500px wide, this page's column started at x=347 against a
        # category page's x=331. The frame owns the page's air (see
        # PulseApp._build_ui); a page adds only the sliver its own
        # scroll area needs.
        # THE SAME ROOT PADDING A CategoryPage USES, and that is the whole
        # point of the number rather than a coincidence: both pages are
        # swapped into the same QStackedWidget inside the same content
        # frame, so any difference here moves the entire content column
        # sideways the moment you open a module. It did: measured at
        # 1500px wide, this page's column started at x=347 against a
        # category page's x=331. The frame owns the page's air (see
        # PulseApp._build_ui); a page adds only the sliver its own scroll
        # area needs.
        root = QVBoxLayout(self)
        root.setContentsMargins(TH.SPACE["sm"], TH.SPACE["sm"],
                                TH.SPACE["sm"], TH.SPACE["sm"])
        root.setSpacing(TH.SPACE["lg"])

        # ============ 1. HERO BANNER — identity masthead ==================
        # v1.0: a clean identity band. The Engine/Admin status chips that
        # used to crowd its right edge moved down into the status strip, so
        # every system fact now lives in one place and the masthead reads as
        # a calm wordmark rather than a banner competing with its own
        # metadata. Shorter, too (116 → 96), reclaiming vertical canvas.
        # radius from the scale, not a literal: hero_banner_qss rounds this
        # same surface from RADIUS["panel"], and the two drifted (22 vs 20)
        # for as long as the number was written out here by hand.
        self._hero = DepthCard(radius=TH.RADIUS["panel"], t=t)
        self._hero.setObjectName("heroBanner")
        self._hero.setFixedHeight(96)
        hb = QHBoxLayout(self._hero)
        hb.setContentsMargins(TH.SPACE["xl"], 0, TH.SPACE["xl"], 0)
        hb.setSpacing(TH.SPACE["lg"])

        self._logo = BrandMark(size=58, accent=t["accent"])
        hb.addWidget(self._logo, 0, Qt.AlignmentFlag.AlignVCenter)

        id_col = QVBoxLayout()
        id_col.setSpacing(TH.SPACE["xxs"])
        id_col.addStretch()
        self._name = QLabel(APP_NAME)
        id_col.addWidget(self._name)
        # ElidedCaption, not a plain QLabel. MEASURED at the app's own
        # minimum window width: the masthead's two status pills and the
        # wordmark hold their size, so the tagline is what gets squeezed,
        # and a QLabel squeezed below its text width does not elide — it
        # CLIPS, mid-glyph, with no ellipsis to say anything was lost.
        # At 1000px it lost 20px; at the 980px minimum, 40px, rendering
        # the tagline cut off mid-word against a hard edge.
        #
        # ElidedCaption already solves exactly this (it is the horizontal
        # twin of ClampedLabel) and brings the right second half of the fix
        # with it: a minimum width of zero, so the tagline stops being a
        # floor the masthead has to honour at all.
        self._tag = ElidedCaption(max_width=self._TAGLINE_W)
        self._tag.setFullText(i18n.tr("dashboard.tagline", lang))
        id_col.addWidget(self._tag)
        id_col.addStretch()
        hb.addLayout(id_col)
        hb.addStretch()

        # v15: THE MASTHEAD IS A WORDMARK AND NOTHING ELSE. Two outlined
        # state pills used to sit at its right edge — "Engine Ready" and
        # "Administrator" — and they had already been moved twice looking
        # for a home (into a 66px status strip in v1.0, back out of it in
        # the v1.0 RC pass). The reason they never settled is that they
        # are not identity: they are two facts about THIS RUN, rendered as
        # the loudest chrome on the page, competing with the app's own
        # name for the top-right corner.
        #
        # They now report where the run's other facts are — the footer
        # status line below, as a caption — and the elevation half of the
        # pair also has a permanent home in Settings' own Session group
        # (widgets.SettingsView._build_session). Neither place shouts.
        self._engine_ok = engine_ok
        self._is_admin = is_admin
        root.addWidget(self._hero)

        # ============ 2. QUICK ACTIONS ====================================
        # The header travels INSIDE the scroll area with its own grid, and
        # the pair is centred between two stretches rather than pinned to
        # the top.
        #
        # Both halves of that are load-bearing. Removing the 210px health
        # band left the six cards top-anchored above a half-canvas void,
        # which reads as a page that failed to finish loading rather than
        # as breathing room. Centring the block turns the same emptiness
        # into margin. And the header has to ride WITH the grid to do it —
        # centring the grid alone would have stranded "QUICK ACTIONS" at
        # the top of the scroll area, a section title floating 200px above
        # the section it names, which is exactly the proximity failure the
        # category pages' band headers are tested against.
        grid_host = ResponsiveGridHost()
        host = QVBoxLayout(grid_host)
        host.setContentsMargins(0, 0, 0, 0)
        host.setSpacing(0)
        # A STRETCH WITH A CEILING, which is the only shape that holds at
        # every canvas height.
        #
        # The rule this replaces was 1:2 — a third of the air above the
        # block, two thirds below — chosen because true centring puts ~200px
        # between the masthead and the section it introduces, and a gap that
        # size reads as a missing element rather than as margin: the eye
        # looks for what used to be there. But a PROPORTION cannot hold a
        # gap; it only holds a ratio. The moment v14's column ceiling let
        # the six actions collapse from two rows to one, the block lost
        # ~180px of its own height, a third of that went straight back into
        # the top gap, and the ratio dutifully reproduced the exact ~190px
        # void it was introduced to prevent.
        #
        # Stated as a bound instead, it cannot drift: the air above grows
        # with the canvas up to a section break's worth and then stops, so
        # the header stays with the masthead at every size, and everything
        # left over falls below the last card — where it is the page's
        # bottom margin, closed by the footer rule.
        # ---- SYSTEM HEALTH: the KPI row --------------------------------
        # It sits FIRST, directly under the masthead and hard against it.
        # A dashboard's state belongs above its controls: you read what the
        # machine is doing, then decide what to do about it, and reversing
        # that order turns the health row into a footnote under the thing
        # it is supposed to inform.
        #
        # It also does the job the centring stretch below used to be doing
        # on its own. That stretch exists because deleting the old health
        # band left ~190px of nothing between the masthead and the section
        # header, and a gap that size reads as a missing element rather
        # than as margin — the eye looks for what used to be there. With
        # a real band back in the slot, the stretch is no longer holding
        # the page together; it only tunes the air BETWEEN the two bands.
        host.addLayout(self._band_head(
            i18n.tr("dashboard.system_health", lang), health=True))

        self._tile_row = tiles = QHBoxLayout()
        tiles.setContentsMargins(0, TH.SPACE["lg"], 0, 0)
        tiles.setSpacing(TH.SPACE["lg"])
        self._tiles: dict[str, HealthTile] = {}
        for key, caption_key in self.HEALTH_TILES:
            tile = HealthTile(i18n.tr(caption_key, lang), t)
            tile.setFixedHeight(self.TILE_H)
            self._tiles[key] = tile
            tiles.addWidget(tile, 1)
        host.addLayout(tiles)

        # ---- QUICK ACTIONS ---------------------------------------------
        top_air = QWidget()
        top_air.setSizePolicy(QSizePolicy.Policy.Minimum,
                              QSizePolicy.Policy.Expanding)
        top_air.setMaximumHeight(self.ACTION_TOP_AIR)
        # Stretch factor 1, NOT the default 0. An Expanding size policy only
        # says a widget is WILLING to grow; a QBoxLayout hands its surplus
        # to items with a stretch factor first, so next to the addStretch
        # below this stayed at its zero sizeHint and welded the header to
        # the band above it — the opposite failure, reached in one line.
        host.addWidget(top_air, 1)

        host.addLayout(self._band_head(
            i18n.tr("dashboard.quick_actions", lang), health=False))

        self._grid = QGridLayout()
        # THE SAME GUTTER EVERY CARD GRID IN THE APP USES. It was `xl`,
        # on the argument that six cards on an otherwise empty canvas want
        # more air than a category page's twelve — which was true of the
        # empty canvas and stopped being true the moment the health row
        # landed above it. What is left of that argument is three card
        # grids at three gutters (12 here, 24 there, 16 on a module page),
        # which is the "almost aligned" feel the scale exists to remove.
        # The header gap matches the gutter, so a band title sits exactly
        # one step above the cards it names — the same relationship a
        # category page's band headers have (see _band_header).
        self._grid.setContentsMargins(0, TH.SPACE["lg"], 0, 0)
        self._grid.setSpacing(TH.SPACE["lg"])
        host.addLayout(self._grid)
        host.addStretch(1)
        # the grid re-columns off its OWN width — see ResponsiveGridHost
        grid_host.resized.connect(
            lambda w: self._relayout_actions(self._columns_for(w)))
        for task in self.QUICK_ACTIONS:
            item, accent = find_action_anywhere(task)
            if item is None:
                continue   # backend no longer defines it — skip gracefully
            # DISPLAY copy: a concise blurb and no meta-producing keys, so all
            # six cards read as uniform, crisp action buttons (no stray pill /
            # chevron on the one update_center action). The CLICK still emits
            # the ORIGINAL item, so request_task keeps full behaviour — e.g.
            # 'Check for Updates' still opens the UpdateCenter dialog.
            card_item = {**item, "desc": self.ACTION_BLURBS.get(task, item["desc"])}
            for meta_key in ("update_center", "note", "apps", "devhub"):
                card_item.pop(meta_key, None)
            locked = requires_admin(task) and not is_admin
            card = GlassCard(card_item, accent, t, locked=locked, lang=lang)
            # v10: Quick Actions share the STANDARD card envelope. They used
            # to be capped tighter (104/132) to read as compact buttons, but
            # that cap sits below the 119px the v10 card anatomy needs once a
            # blurb wraps to three lines, so at narrow widths the text was
            # forced outside the card. Their blurbs are short, so they still
            # settle near the minimum and read compact — now by content
            # rather than by a cap that could clip them.
            card.clicked.connect(
                lambda it=item, c=card: self.action_requested.emit(it, c))
            card.navigate.connect(
                lambda direction, c=card: _focus_neighbour(
                    self._action_cards, self._cols, c, direction))
            self._action_cards.append(card)
        self._relayout_actions(3)

        # v10: the Quick Action grid lives in a scroll area, exactly like a
        # CategoryPage's card grid. Without one, a short window had nowhere
        # to put the overflow — Qt resolved the impossible constraint by
        # violating the cards' own minimum heights, crushing them to as
        # little as 17px with their content spilling out. Scrolling is the
        # correct answer to "not enough room"; crushing never is.
        #
        # The centring stretches above cost this nothing: they carry no
        # minimum, so on a short window they collapse to zero first and the
        # block goes back to being top-anchored and scrollable. Air is
        # what's given up when room runs out — never the cards.
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setStyleSheet(TH.scroll_area_qss(t))
        self._scroll.setWidget(grid_host)
        self._scroll.viewport().setStyleSheet("background: transparent;")
        root.addWidget(self._scroll, 1)

        # ============ 3. STATUS LINE — one rule, one caption ==============
        # v15.1 REMOVES THE MACHINE SPEC. This rule used to carry
        # "Windows 11 Professional · Build 26200 · 12 Cores · 31.8 GB" on
        # its left — four facts, none of which changes while the app is
        # open, none of which any Pulse operation depends on, and three of
        # which the health row above now reports LIVE and in the units
        # that matter (a percentage of the RAM, not its size). What was
        # left was a build number: the single most technical string in the
        # product, sitting at the bottom of its most-looked-at screen.
        #
        # The rule stays, and so does the one caption that reports
        # something the user can act on. A closing hairline with a quiet
        # right-aligned status is what a status line is; the spec was a
        # readout that had nowhere better to be.
        # v1.0 RC LAYOUT PASS. This slot used to be a 158px band of two
        # cards: SYSTEM PULSE (three meter bars) and MAINTENANCE &
        # ATTENTION (a list of overdue routines). Together they cost ~210px
        # of the dashboard's height — a third of the canvas — to say things
        # the app already says elsewhere: the routine-due list duplicates
        # the ACTION DUE badge every affected card carries, and the meters
        # duplicate the Health Report. A launcher's job is to launch, so
        # the whole band collapses to what actually could not be read
        # anywhere at a glance: the machine's identity and its live load,
        # on ONE hairline-separated caption row.
        #
        # No card chrome, deliberately — a bordered surface here would
        # re-introduce the visual weight the band was removed for. The
        # rule alone is enough to close the page.
        self._foot_rule = QFrame()
        self._foot_rule.setFixedHeight(1)
        root.addWidget(self._foot_rule)

        foot = QHBoxLayout()
        foot.setContentsMargins(0, TH.SPACE["xs"], 0, 0)
        foot.setSpacing(TH.SPACE["lg"])
        foot.addStretch()
        # THE SESSION, in one caption. This slot used to carry the live
        # CPU / memory / disk figures as text; those are the health row's
        # job now, and repeating them here would be the same number twice
        # on one screen at two sizes. What lands in the space they leave
        # is the pair of facts the masthead's outlined pills used to shout
        # — is the engine present, is this process elevated — at the
        # weight a fact about the current run actually deserves.
        self._session = QLabel("")
        foot.addWidget(self._session)
        root.addLayout(foot)

        self._t = t

        # Sampling is kernel32 reads on a 2 s timer that runs ONLY while
        # this page is visible (showEvent/hideEvent below) — the AmbientGlow
        # suspend discipline applied to data instead of paint.
        self._pulse_sampler = SystemPulseSampler()
        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(2000)
        self._pulse_timer.timeout.connect(self._tick_pulse)

        self.apply_theme(t)

    # -- section bands -------------------------------------------------
    def _band_head(self, title: str, health: bool) -> QHBoxLayout:
        """A section label with a rule running to the right margin — the
        one header shape this page uses, built once so its two bands
        cannot drift apart the way the app's headers did before the type
        and spacing scales existed."""
        row = QHBoxLayout()
        row.setSpacing(TH.SPACE["lg"])
        label = QLabel(title)
        rule = QFrame()
        rule.setFixedHeight(1)
        row.addWidget(label)
        row.addWidget(rule, 1)
        if health:
            self._health_section, self._health_rule = label, rule
        else:
            self._section, self._rule = label, rule
        return row

    # -- system pulse lifecycle: sample only while the page is shown ----
    def showEvent(self, e):
        super().showEvent(e)
        # FIRST, before the pulse tick: _tick_pulse re-styles the tiles from
        # self._t, and a stale _t would paint them in the outgoing theme for
        # one frame.
        flush_pending_theme(self)
        self._tick_pulse()          # prime immediately (CPU fills on tick 2)
        self._pulse_timer.start()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._pulse_timer.stop()

    def _tick_pulse(self):
        """Re-report the three live tiles. Kernel32 reads on a 2 s timer
        that runs ONLY while this page is visible (showEvent/hideEvent) —
        the same suspend discipline every painted animation in the app
        follows, applied to data instead of pixels."""
        sample = self._pulse_sampler.sample()

        cpu = sample["cpu"]
        self._tiles["cpu"].set_value(
            f"{round(cpu * 100)}%" if cpu is not None else "—", cpu)

        mem = sample["mem"]
        self._tiles["memory"].set_value(
            f"{round(mem * 100)}%" if mem is not None else "—", mem)
        # the absolute figure is what the percentage does not say, and it
        # is the reason the tile carries a tooltip rather than a second
        # line: 47% of 8 GB and 47% of 64 GB are different situations.
        self._tiles["memory"].setToolTip(
            i18n.tr("dashboard.tile.memory_tooltip", self._lang)
                .format(mem_text=sample["mem_text"]) if sample["mem_text"] else "")

        disk = sample["disk"]
        disk_gb = sample["disk_free_gb"]
        self._tiles["storage"].set_value(
            i18n.tr("dashboard.tile.storage_value", self._lang).format(gb=disk_gb)
            if disk_gb is not None else "—", disk)
        self._tiles["storage"].setToolTip(
            i18n.tr("dashboard.tile.storage_tooltip", self._lang).format(gb=disk_gb)
            if disk_gb is not None else "")

    def set_pending_actions(self, due: int, total: int):
        """Report how many operations across the WHOLE app are overdue.

        Fed from PulseApp._refresh_card_badges, which is the one place the
        state probe and the run history are reconciled into a badge — so
        this count can never disagree with the ACTION DUE chips the cards
        themselves are wearing, which is exactly what a second source
        would eventually do.

        The tone is not a threshold on the number: one overdue routine is
        already the answer to "is there anything to do", so the tile is
        emerald at zero and amber at anything above it. The METER still
        carries a real ratio (due out of everything that can be due), so
        the length says how much of the app is waiting even though the
        colour is binary.
        """
        tile = self._tiles["due"]
        tile.set_value(str(due), (due / total) if total else None)
        tile.set_tone("ok" if due == 0 else "warn")
        tile.setToolTip(
            i18n.tr("dashboard.tile.due_none", self._lang) if due == 0 else
            i18n.tr("dashboard.tile.due_some", self._lang)
                .format(due=due, total=total))

    def action_cards(self) -> list[GlassCard]:
        """The dashboard's Quick Action cards — the applied-state probe
        badges these too, so a tweak shown on both the dashboard and its
        category page reports identically in both places."""
        return list(self._action_cards)

    # -- responsive quick-action grid ---------------------------------
    def _columns_for(self, width: int) -> int:
        """v10: content-aware, matching CategoryPage._columns_for. The old
        version divided by a flat ACTION_MIN_W (250) with no regard for what
        the cards actually need, so once a card's real content minimum
        exceeded that constant the grid confidently laid out a column count
        that squeezed cards below their minimum width and clipped them."""
        gap = self._grid.spacing()
        widest = max((c.minimumSizeHint().width() for c in self._action_cards),
                     default=self.ACTION_MIN_W)
        unit = max(self.ACTION_MIN_W, widest)
        fits = max(1, min(self.ACTION_MAX_COLS, (width + gap) // (unit + gap)))
        return self._even_split(fits)

    def _even_split(self, fits: int) -> int:
        """The largest column count <= `fits` that divides the action count
        exactly — so the launcher is always a full rectangle.

        A category grid can end a row short without anyone noticing; six
        cards is a COMPOSITION, and 4 columns leaves 4 + 2 with two orphans
        sitting under a full row, which reads as a layout that ran out
        rather than one that was designed. Six actions therefore lay out at
        1, 2, 3 or 6 across and never at 4 or 5 — the widths between those
        steps buy air around the cards instead of a broken last row.
        """
        n = len(self._action_cards)
        if n <= 0:
            return max(1, fits)
        for cols in range(min(fits, n), 0, -1):
            if n % cols == 0:
                return cols
        return 1

    def _relayout_actions(self, cols: int):
        if cols == self._cols:
            return
        self._cols = cols
        for card in self._action_cards:
            self._grid.removeWidget(card)
        for col in range(self.ACTION_MAX_COLS):
            self._grid.setColumnStretch(col, 1 if col < cols else 0)
        n_rows = (len(self._action_cards) + cols - 1) // cols
        # NO row takes stretch — not even a trailing one. The grid's job is
        # now only to be exactly as tall as its cards; all vertical slack
        # belongs to the two stretches wrapping header+grid in the host, so
        # the whole block moves as one. A stretch row here would eat that
        # slack first and re-anchor the cards to the top of a centred
        # block, and an earlier version that stretched every CONTENT row
        # instead flung the two rows to opposite ends with a canyon between
        # them. Rows stay at their natural height; the gutter is the gutter.
        for row in range(max(self._grid.rowCount(), n_rows) + 1):
            self._grid.setRowStretch(row, 0)
        for i, card in enumerate(self._action_cards):
            self._grid.addWidget(card, i // cols, i % cols)

    # Column counts are driven by ResponsiveGridHost.resized (see the grid
    # construction above), so no resizeEvent/showEvent width guessing here.

    def apply_theme(self, t: dict):
        self._logo.apply_theme(t)
        self._hero.setStyleSheet(TH.hero_banner_qss(t))
        self._hero.set_theme(t)
        # authoritative masthead wordmark — larger and tighter than the old
        # spread-out splash "hero" role
        self._name.setStyleSheet(
            f"color: {t['text']}; font-size: {TH.TYPE['display']}px; font-weight: 800;"
            "letter-spacing: 2px; background: transparent; border: none;")
        self._tag.setStyleSheet(
            TH.label_qss(t, "tagline")
            + f"font-size: {TH.TYPE['body']}px; letter-spacing: 1px;")
        for label in (self._health_section, self._section):
            label.setStyleSheet(TH.label_qss(t, "section"))
        for rule in (self._health_rule, self._rule):
            rule.setStyleSheet(TH.hub_group_rule_qss(t, t["accent"]))
        for tile in self._tiles.values():
            tile.apply_theme(t)
        self._scroll.setStyleSheet(TH.scroll_area_qss(t))
        for card in self._action_cards:
            card.apply_theme(t)

        # -- footer status line --------------------------------------------
        self._t = t
        self._foot_rule.setStyleSheet(TH.hairline_qss(t))
        self._session.setStyleSheet(TH.label_qss(t, "caption"))
        self._session.setText(self._session_line())
        # re-run the sampler so the tiles carry the new theme's tones
        # immediately rather than at the next 2 s tick
        self._tick_pulse()

    def _session_line(self) -> str:
        """The run's two facts as one caption: elevation, then the engine.

        Elevation first because it is the one that changes what the app
        can DO; the engine is a precondition the user cannot influence
        from here. Only the failing half is ever spelled out at length —
        a healthy session says so in three words and stops."""
        parts = [i18n.tr("dashboard.session.admin" if self._is_admin
                         else "dashboard.session.not_admin", self._lang)]
        parts.append(i18n.tr("dashboard.session.engine_ok" if self._engine_ok
                             else "dashboard.session.engine_missing", self._lang))
        return "  ·  ".join(parts)

    def retranslate(self, lang: str):
        """This page is built once and kept alive for the app's lifetime
        (PulseApp._build_ui constructs it a single time), so a live
        language switch has to walk everything it already built rather
        than relying on fresh construction — the same requirement
        GlassCard.retranslate exists for, extended to this page's own
        chrome around the cards."""
        self._lang = lang
        self._tag.setFullText(i18n.tr("dashboard.tagline", lang))
        self._health_section.setText(i18n.tr("dashboard.system_health", lang))
        self._section.setText(i18n.tr("dashboard.quick_actions", lang))
        for key, caption_key in self.HEALTH_TILES:
            self._tiles[key].set_caption(i18n.tr(caption_key, lang))
        for card in self._action_cards:
            card.retranslate(lang)
        self._session.setText(self._session_line())
        # Tooltips carrying live data (memory/storage/due) resolve fresh
        # on their own 2s tick — no stale-tooltip window worth chasing
        # here, since _tick_pulse already reads self._lang each time.
        self._tick_pulse()


class _ModuleSearchBox(QFrame):
    """The header's in-page filter: 220px wide when the row has the room,
    and willing to give some of it back when it does not. A fixed width
    made the module title the thing that lost, and it was cut off."""

    PREFERRED_W = 220
    MIN_W = 160

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumWidth(self.MIN_W)
        self.setMaximumWidth(self.PREFERRED_W)

    def sizeHint(self):            # noqa: N802 - Qt casing
        hint = super().sizeHint()
        hint.setWidth(self.PREFERRED_W)
        return hint


class CategoryPage(QWidget):
    """One category: header (back · title · home) + scrollable card grid.

    The grid is responsive: column count follows the viewport width so a
    card never drops below MIN_CARD_W and clips its copy. Floating at the
    default size reads as a spacious 2-column layout; maximized widescreen
    gets 3 columns; a small floating window falls back to a single,
    fully-readable column."""

    #: v14: 4 -> 6, and the number is a measurement of the displays this
    #: app actually runs on rather than a preference. The grid stretches
    #: its columns equally, so the ceiling is what decides how wide a card
    #: gets on a big screen — and at 4 columns a maximised 4K window handed
    #: every card ~860px. A 156px-tall card 860px wide is not a denser
    #: layout, it is the same 14 cards with 500px of empty plate each,
    #: which is exactly the "massive dead space when maximized" the
    #: redesign calls out. Six columns land those same cards at ~570px, and
    #: nothing below 1440p is affected at all: the width floor still
    #: decides everywhere else (1080p maximised resolves to 5, the default
    #: window to 3, the minimum window to 2).
    MAX_COLUMNS = 6
    MIN_CARD_W = 288   # v9.1: tighter cards → more columns, higher density

    # SPARSE MODE — pages with this many cards or fewer trade the
    # fill-the-canvas grid for a centered, width-capped row. The
    # equal-stretch grid is the right answer for 3+ cards; for two it
    # produced two ~700px slabs floating mid-canvas with a void on every
    # side (see the v1.0 audit renders). Centered at a readable width and
    # top-anchored, the same two cards read as a deliberate composition.
    #
    # v1.0+ : 3 -> 2. The threshold was tuned for the 2-card Automation
    # page, which no longer exists (it merged into Utilities & Tools). At
    # 3 the only page it still caught was Software Management — a page it
    # was never designed for, and one whose hero + 2 cards read better in
    # the normal balanced grid. No page has 2 cards today, so this is now
    # a dormant guard for a future short page rather than live styling.
    SPARSE_MAX_CARDS = 2
    SPARSE_CARD_W = 430

    #: (i18n label key, badge-state key) for the header's status filter.
    #: "" is the unfiltered default; every other key is a state GlassCard
    #: can badge (see GlassCard._BADGE_KEYS), so no option can be a dead
    #: end. Label is a KEY, not literal text, since the combo box's items
    #: need retranslating in place — see retranslate().
    FILTERS = [
        ("category.filter.all", ""),
        ("category.filter.applied", "applied"),
        ("category.filter.not_applied", "default"),
        ("category.filter.modified", "mixed"),
        ("category.filter.action_due", "due"),
    ]

    home_requested = Signal()
    task_requested = Signal(dict, object)  # (item, GlassCard)

    def __init__(self, category: dict, t: dict, lang: str = "en"):
        super().__init__()
        self.category = category
        self.cards: list[GlassCard] = []
        self._visible: list[GlassCard] = []
        #: (header_widget | None, cards) per section band, render order.
        self._bands: list[tuple[QWidget | None, list[GlassCard]]] = []
        #: English band title, parallel to _bands (None entries excluded)
        #: — see retranslate() for why _band_header's own return value
        #: cannot be re-looked-up by itself.
        self._band_titles: list[str] = []
        self._t = t
        self._lang = lang
        self._cols = 0
        self._applied_unit = 0     # see _relayout / _sparse_unit
        #: Highest grid row this page has ever given a stretch factor to.
        #: _relayout clears stretches up to here (and no further) before
        #: setting the new ones — see the note where it is used.
        self._stretch_high = 0
        #: Coalescing timer for the deferred row re-measure. ONE timer,
        #: restarted, instead of a QTimer.singleShot per _relayout: a live
        #: drag-resize fires _relayout per resize step, and singleShot
        #: queued an independent invalidate+activate for every one of them.
        self._remeasure = QTimer(self)
        self._remeasure.setSingleShot(True)
        self._remeasure.setInterval(0)
        self._remeasure.timeout.connect(self._remeasure_rows)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(TH.SPACE["sm"], TH.SPACE["sm"],
                               TH.SPACE["sm"], TH.SPACE["sm"])
        lay.setSpacing(TH.SPACE["lg"])

        # -- header: breadcrumb trail -------------------------
        # v8 navigation doctrine: a single, depth-aware breadcrumb path —
        # `⌂ Home  ›  Module` — replaces the old redundant Back+Home pill
        # pair (both did the same thing on a two-level app, so "Back" on a
        # top-level page pointed nowhere the sidebar didn't already reach).
        # Only the HOME crumb is interactive; the trailing crumb is the
        # current location, led by the module's own accent rail — the exact
        # Finder / VS Code path-bar pattern, which scales cleanly if the app
        # ever nests deeper (each new level just appends another crumb).
        head = QHBoxLayout()
        head.setSpacing(TH.SPACE["sm"])

        self._home = NavPill(f"⌂  {i18n.tr('category.home', lang)}", t, width=88)
        self._home.setToolTip(i18n.tr("category.home_tooltip", lang))
        self._home.clicked.connect(self.home_requested)
        head.addWidget(self._home)

        self._crumb_sep = QLabel("‹" if i18n.is_rtl(lang) else "›")
        self._crumb_sep.setFixedWidth(10)
        self._crumb_sep.setAlignment(Qt.AlignmentFlag.AlignCenter)
        head.addWidget(self._crumb_sep)
        head.addSpacing(TH.SPACE["xs"])

        # the current-location crumb: a short vertical rail in the module's
        # own accent leads the title — the same 'you are here, and this is
        # its color' cue the sidebar's active-rail uses.
        self._accent_rail = QFrame()
        self._accent_rail.setFixedWidth(3)
        self._accent_rail.setFixedHeight(34)
        head.addWidget(self._accent_rail)
        head.addSpacing(TH.SPACE["xs"])

        title_col = QVBoxLayout()
        title_col.setSpacing(TH.SPACE["xxs"])
        self._title = QLabel(i18n_catalog.tr_title(category["title"], lang))
        title_col.addWidget(self._title)
        self._tagline = QLabel(i18n_catalog.tr_desc(category["tagline"], lang))
        title_col.addWidget(self._tagline)
        head.addLayout(title_col)
        head.addStretch()

        # The controls live in their own widget so that, on a window too
        # narrow for them AND the whole title, they move to a second row
        # (_reflow_head) instead of squeezing the title until it is cut off.
        self._tools = QWidget()
        tools = QHBoxLayout(self._tools)
        tools.setContentsMargins(0, 0, 0, 0)
        tools.setSpacing(TH.SPACE["sm"])

        # -- v1.1 INSTANT filter: text, ahead of the status combo --------
        # The v1.0 note below explains why a free-text box was removed
        # from here once already — it sat on screen at the same time as
        # the sidebar's "Search everything…" doorway (Ctrl+K) and the two
        # competed to answer the same question. This is not that box
        # again: Ctrl+K is a MODAL that jumps anywhere in the app and
        # closes; this narrows the grid you are already looking at,
        # in place, and stays open while you read the result — the same
        # split VS Code draws between Ctrl+P and in-file Ctrl+F. Ctrl+F
        # itself stays bound to the palette (main._install_shortcuts) for
        # exactly that reason; this field's own key is "/".
        #
        # Reuses widgets.match_entry verbatim rather than a second
        # matcher — see that function's own docstring — plus one check
        # match_entry does not cover: a literal substring of the CURRENT
        # display language's translated title/description, so pasting the
        # Arabic text actually on screen matches even when it is not one
        # of SEARCH_ALIASES' curated verbs. See _card_matches_query.
        self._search_field = _ModuleSearchBox()
        self._search_field.setObjectName("categorySearchField")
        self._search_field.setFixedHeight(TH.CONTROL_H)
        search_lay = QHBoxLayout(self._search_field)
        search_lay.setContentsMargins(TH.SPACE["sm"], 0, TH.SPACE["sm"], 0)
        search_lay.setSpacing(TH.SPACE["sm"])
        search_mark = QLabel()
        search_char, search_is_fluent = TH.glyph("search")
        if search_is_fluent:
            search_font = TH.icon_font(TH.ICON["inline"])
            if search_font is not None:
                search_mark.setFont(search_font)
        search_mark.setText(search_char)
        search_lay.addWidget(search_mark)
        self._search = QLineEdit()
        self._search.setPlaceholderText(
            i18n.tr("category.search_placeholder", lang))
        self._search.setFrame(False)
        self._search.setClearButtonEnabled(True)
        name_clear_button(self._search, lang)
        # INSTANT, deliberately not debounced: the status filter beside it
        # reflows this same grid on every currentIndexChanged with no
        # debounce either, and this page never holds enough cards (the
        # densest module today is in the low dozens) for a per-keystroke
        # relayout to be the wrong call — "zero perceptible lag" is the
        # requirement, not "as fast as a debounce allows".
        self._search.textChanged.connect(lambda _t: self.refresh_filter())
        self._search.installEventFilter(self)
        search_lay.addWidget(self._search, 1)
        tools.addWidget(self._search_field, 0, Qt.AlignmentFlag.AlignVCenter)

        # -- v1.0 STATUS filter: the header's right-hand side ------------
        # This was a free-text "Filter…" box, which sat on screen at the
        # same time as the sidebar's "Search everything…" doorway and left
        # two inputs competing to answer the same question. Text search is
        # now unambiguously GLOBAL (one implementation, the Ctrl+K palette,
        # which already searches every app, tweak and tool); this control
        # does the thing the palette cannot — narrow the page you are on by
        # the STATE its cards are in.
        #
        # The options are exactly the badge states the app can actually
        # produce, so a filter can never present a category that renders
        # empty for a state nothing ever reports.
        self._filter = QComboBox()
        self._filter.setFixedSize(190, TH.CONTROL_H)
        self._filter.setCursor(Qt.CursorShape.PointingHandCursor)
        for label_key, key in self.FILTERS:
            self._filter.addItem(i18n.tr(label_key, lang), key)
        self._filter.currentIndexChanged.connect(lambda _i: self.refresh_filter())
        tools.addWidget(self._filter, 0, Qt.AlignmentFlag.AlignVCenter)

        self._count_chip = QLabel()
        self._count_chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tools.addWidget(self._count_chip, 0, Qt.AlignmentFlag.AlignVCenter)

        # -- the applied ratio (v10.14) ---------------------------------
        # "12 OF 24 APPLIED", beside the count it qualifies. The cards have
        # carried per-card APPLIED / MODIFIED / DEFAULT chips since v1.0,
        # but nothing answered the question a technician actually opens a
        # module with: how much of this is already done?
        #
        # Fed by the same reconciliation the badges are
        # (main._refresh_card_badges -> refresh_filter -> here), so the
        # header and the chips on the cards cannot disagree — which is
        # precisely what a second count computed from the probe would
        # eventually do.
        self._applied_chip = QLabel()
        self._applied_chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._applied_chip.hide()
        tools.addWidget(self._applied_chip, 0, Qt.AlignmentFlag.AlignVCenter)

        self._lead = head
        self._tools_stacked = False
        self._head_grid = QGridLayout()
        self._head_grid.setContentsMargins(0, 0, 0, 0)
        self._head_grid.setHorizontalSpacing(TH.SPACE["sm"])
        self._head_grid.setVerticalSpacing(TH.SPACE["sm"])
        self._head_grid.setColumnStretch(0, 1)
        self._head_grid.addLayout(head, 0, 0)
        self._head_grid.addWidget(
            self._tools, 0, 1, Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter)
        lay.addLayout(self._head_grid)

        # -- card grid ----------------------------------------
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setStyleSheet(TH.scroll_area_qss(t))

        grid_host = ResponsiveGridHost()
        self._grid = QGridLayout(grid_host)
        # SYMMETRIC, and zero on the sides. The page layout's own 8px
        # margin is what insets the content column, so the header row and
        # the card grid share one left and right edge.
        #
        # This was (2, 4, 12, 4). Measured on a 1440px window that put the
        # last card's right edge 34px inside the count chip above it while
        # the left edge sat 2px outside the breadcrumb — a content column
        # that was flush on one side and floating on the other, which is
        # the kind of misalignment that reads as "unfinished" without ever
        # being obvious enough to point at. The scroll area shrinks its own
        # viewport when the scrollbar appears, so no manual right gutter is
        # needed to clear it.
        self._grid.setContentsMargins(0, TH.SPACE["xs"], 0, TH.SPACE["xs"])
        self._grid.setSpacing(TH.SPACE["lg"])
        # the grid re-columns off its OWN width — see ResponsiveGridHost
        grid_host.resized.connect(lambda w: self._relayout(self._columns_for(w)))

        # SECTION BANDS (v1.0+): one band per titled group, or a single
        # untitled band for a flat category — see menu_structure.
        # category_bands. Cards stay in ONE flat self.cards list in render
        # order, so filtering, badge refresh and arrow-key navigation are
        # completely unaware that bands exist; only _relayout draws them.
        idx = 0
        for band_title, band_items in category_bands(category):
            band_cards: list[GlassCard] = []
            for item in band_items:
                # v7 bento: the first card of a landing page (Software
                # Management) is the featured hero — squircle + Aurora lit
                # edge on the top elevation tier. Reserved for the two card
                # kinds that OPEN SOMETHING rather than acting immediately —
                # a hub container or the software catalog — so dense action
                # pages still get the balanced fill grid and no destructive
                # one-click tweak is ever dressed as the page's centrepiece.
                featured = idx == 0 and bool(item.get("hub") or item.get("catalog"))
                card = GlassCard(item, category["accent"], t, featured=featured,
                                 lang=lang)
                card.clicked.connect(
                    lambda it=item, c=card: self.task_requested.emit(it, c))
                card.navigate.connect(
                    lambda direction, c=card: _focus_neighbour(
                        self._visible, self._cols, c, direction))
                self.cards.append(card)
                band_cards.append(card)
                idx += 1
            header = (self._band_header(
                          i18n_catalog.tr_title(band_title, lang), t,
                          first=not self._bands)
                      if band_title else None)
            self._bands.append((header, band_cards))
            # English source text, parallel to _bands, purely for
            # retranslate() to re-look-up each header's label by —
            # _band_header's own return value is an opaque container.
            self._band_titles.append(band_title)
        # Everything below re-columns over VISIBLE cards only, so filtering
        # reflows the grid instead of leaving holes where hidden cards were.
        self._visible = list(self.cards)
        # Page-level, not filter-level: filtering a dense page down to two
        # matches must NOT recentre it mid-keystroke — sparse is a property
        # of what the page is, not of what a query left showing.
        self._sparse = len(self.cards) <= self.SPARSE_MAX_CARDS

        # Empty state — a filter that matches nothing must say so; a blank
        # grid is indistinguishable from a broken page.
        self._empty = QLabel(i18n.tr("category.empty_unfiltered", lang))
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty.hide()
        # PLACED BY _relayout, on the row directly after the last band —
        # not parked at a fixed row far below the content.
        #
        # Parking it at a fixed row 900 was the safe answer to a real
        # problem: a banded page interleaves header rows with card rows and
        # reaches row 5 easily, so the label's old home at MAX_COLUMNS+1 sat
        # in the middle of the grid. But a QGridLayout is sized by its
        # highest occupied cell, so one widget at row 900 gave every page a
        # 901-row grid — and _relayout cleared row stretches by sweeping
        # `range(rowCount() + 1)`, which both cost ~0.29 ms of pure
        # bookkeeping per relayout AND grew the grid by one more row every
        # single time it ran (setRowStretch on a row past the end EXTENDS
        # the grid). Measured live it had already reached 904 rows, climbing
        # by one per resize step, forever.
        #
        # Putting the label where it actually belongs removes both the sweep
        # cost and the growth by construction: the grid is now exactly as
        # tall as its content, and _relayout's own high-water mark
        # (_stretch_high) bounds the clear.
        self._empty_row = -1
        self._relayout(2)   # safe default; the first resize event corrects it

        self._scroll.setWidget(grid_host)
        self._scroll.viewport().setStyleSheet("background: transparent;")
        lay.addWidget(self._scroll, 1)

        self.apply_theme(t)

    def _band_header(self, title: str, t: dict, first: bool = False) -> QWidget:
        """A section band's header: an accent-tinted title plus a 1px rule
        fading out to the right.

        Byte-for-byte the same construction a grouped HubDialog uses
        (hub_group_header_qss / hub_group_rule_qss) — a band on a page and
        a group inside a hub are the same idea at two scales, and giving
        them two different looks would say they were different things.

        Returned as ONE container widget so the grid can add, remove and
        hide the title and its rule as a single unit; hiding them
        separately is how a filtered-empty band leaves a stray rule
        floating over the cards of the band below it.
        """
        host = QWidget()
        host.setStyleSheet("background: transparent;")
        row = QHBoxLayout(host)
        # PROXIMITY: a band header belongs to the cards BELOW it, so the
        # gap above it is larger than the gap under it. Every band after
        # the first opens with a full step of air; the first sits tight
        # under the page header, which already provides that separation.
        # Without this the grid's uniform 16px row gap made each header
        # equidistant from the band it labels and the band it follows,
        # which reads as three loose rows rather than three groups.
        row.setContentsMargins(0, 0 if first else TH.SPACE["md"], 0, 0)
        row.setSpacing(TH.SPACE["md"])
        label = QLabel(title)
        label.setObjectName("bandTitle")
        row.addWidget(label)
        rule = QFrame()
        rule.setObjectName("bandRule")
        rule.setFixedHeight(1)
        row.addWidget(rule, 1)
        return host

    # -- responsive grid ------------------------------------------
    def _columns_for(self, viewport_w: int) -> int:
        """Column count that ACTUALLY fits. Two guards beyond the naive
        `viewport // MIN_CARD_W`: (1) it is spacing-aware — N columns need
        N·MIN_CARD_W plus (N-1) gaps — and (2) it never returns more columns
        than the widest card's real content minimum allows, so a card can
        never be squeezed below its minimum and pushed off the right edge
        (the v9.1 density pass exposed this: note-badge cards had a wide
        minimum that overflowed a 3-up grid). The result is dense where the
        content permits and gracefully drops a column where it doesn't."""
        gap = self._grid.spacing()
        widest = max((c.minimumSizeHint().width() for c in self.cards),
                     default=self.MIN_CARD_W)
        # sparse pages column against their fixed display width, so the
        # 2-card row drops to a single column exactly when two capped
        # cards genuinely no longer fit
        floor = self.SPARSE_CARD_W if self._sparse else self.MIN_CARD_W
        unit = max(floor, widest)
        fits = (viewport_w + gap) // (unit + gap)
        return max(1, min(self.MAX_COLUMNS, fits))

    # -- filtering -------------------------------------------------
    def _card_matches_query(self, item: dict, query_norm: str) -> bool:
        """Does this card answer the instant filter's (already-normalised)
        query? Two independent yeses, either is enough:

        1. widgets.match_entry against the item's ENGLISH source text —
           title, description, note and (for a hub) what it contains —
           with typo tolerance and SEARCH_ALIASES' EN<->AR verb table.
           This is the exact function Ctrl+K scores results with, so a
           query behaves identically in both places.
        2. A literal substring of the item's title/description AS
           CURRENTLY DISPLAYED (i18n_catalog, this page's own `_lang`).
           match_entry never looks at translated text — see its own
           docstring — so without this a query built from copying the
           Arabic actually on screen would not match unless that exact
           phrase happened to also be a SEARCH_ALIASES key. Folded through
           the same normalise_query as the query itself, so the alef/yeh/
           teh-marbuta variance that makes typed Arabic inconsistent is
           handled once, not twice.
        """
        if not query_norm:
            return True
        if match_entry(query_norm, item, self.category.get("title", ""),
                        fuzzy=False) is not None:
            return True
        title = normalise_query(i18n_catalog.tr_title(item.get("title", ""), self._lang))
        if query_norm in title:
            return True
        desc = normalise_query(i18n_catalog.tr_desc(item.get("desc", ""), self._lang))
        return query_norm in desc

    def _empty_message(self) -> str:
        """Why the grid is showing nothing — the search text if there is
        one (the more specific, more recently-changed signal), else the
        status filter's name, else the empty string a fully-populated
        page never needs to show."""
        query = self._search.text().strip()
        if query:
            return i18n.tr("category.empty_search", self._lang).format(query=query)
        state = self._filter.currentData() or ""
        if state:
            return i18n.tr("category.empty_filtered", self._lang).format(
                filter=self._filter.currentText().lower())
        return ""

    def refresh_filter(self):
        """Re-apply the status filter AND the instant text filter — the
        card grid shows their AND, exactly like narrowing a spreadsheet by
        two columns at once.

        Called when either control changes, when card badges are
        re-decided (main._refresh_card_badges, since the status filter
        selects on badge state and a probe result arriving after the user
        picked "Action due" has to reflow the grid), and once more from
        retranslate() (the empty-state sentence and the search
        placeholder are language-dependent)."""
        state = self._filter.currentData() or ""
        query = normalise_query(self._search.text())
        self._visible = [
            card for card in self.cards
            if (not state or card.state() == state)
            and self._card_matches_query(card.item, query)
        ]
        shown = set(id(c) for c in self._visible)
        for card in self.cards:
            card.setVisible(id(card) in shown)
        self._empty.setText(self._empty_message())
        self._empty.setVisible(bool(state or query) and not self._visible)
        # force a rebuild: the column count may not change, but WHICH cards
        # occupy which cells certainly has
        self._cols = 0
        self._relayout(self._columns_for(self._grid_available_width()))
        self._sync_count_chip()

    def _grid_available_width(self) -> int:
        host = self._grid.parentWidget()
        margins = self._grid.contentsMargins()
        return host.width() - margins.left() - margins.right() if host else 0

    #: The card states that mean "this operation has a readable setting" —
    #: exactly GlassCard._STATE_BADGES minus "due", which is a routine's
    #: timing rather than a configuration. The denominator of the applied
    #: ratio, so a module of reports and routines shows no chip at all
    #: instead of "0 OF 0 APPLIED".
    PROBE_STATES = ("applied", "mixed", "default")

    def _sync_count_chip(self):
        total = category_operations(self.category)
        filtering = bool(self._filter.currentData()) or bool(self._search.text().strip())
        if filtering:
            self._count_chip.setText(
                i18n.tr("category.count.filtered", self._lang)
                    .format(visible=len(self._visible), total=len(self.cards)))
        else:
            key = ("category.count.singular" if total == 1
                   else "category.count.plural")
            self._count_chip.setText(i18n.tr(key, self._lang).format(total=total))
        self._count_chip.setStyleSheet(TH.count_chip_qss(
            self._t, TH.resolve_accent(self._t, self.category["accent"]),
            filtered=filtering))
        self._sync_applied_chip()
        self._reflow_head()

    def _reflow_head(self):
        """One header row when everything fits at its preferred width,
        otherwise the controls take a second row under the title. Decided
        from size hints, which do not depend on the current arrangement,
        so it cannot oscillate."""
        margins = self.layout().contentsMargins()
        available = self.width() - margins.left() - margins.right()
        self._tools.layout().invalidate()
        self._lead.invalidate()
        needed = (self._lead.sizeHint().width()
                  + self._head_grid.horizontalSpacing()
                  + self._tools.sizeHint().width())
        stacked = needed > available
        if stacked == self._tools_stacked:
            return
        self._tools_stacked = stacked
        self._head_grid.removeWidget(self._tools)
        row, column = (1, 0) if stacked else (0, 1)
        self._head_grid.addWidget(
            self._tools, row, column, Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter)

    def resizeEvent(self, event):  # noqa: N802 - Qt casing
        super().resizeEvent(event)
        self._reflow_head()

    def _sync_applied_chip(self):
        """How much of this module is already in effect.

        Counted over ALL the module's cards, not the visible ones: the
        status filter narrows what you are looking at, and a ratio that
        moved when you filtered would be reporting the filter rather than
        the machine.
        """
        probed = [card for card in self.cards if card.state() in self.PROBE_STATES]
        if not probed:
            self._applied_chip.hide()
            return
        applied = [card for card in probed if card.state() == "applied"]
        self._applied_chip.setText(
            i18n.tr("category.applied_ratio", self._lang)
                .format(applied=len(applied), probed=len(probed)))
        self._applied_chip.setToolTip(
            i18n.tr("category.applied_ratio_tooltip", self._lang)
                .format(probed=len(probed), applied=len(applied)))
        self._applied_chip.setStyleSheet(TH.stat_chip_qss(
            self._t, "ok" if len(applied) == len(probed) else "neutral"))
        self._applied_chip.show()

    def _relayout(self, cols: int):
        # A sparse page also rebuilds when its shared column WIDTH changes,
        # not only its column COUNT. Card minimums are resolved lazily by
        # Qt, so the first pass after construction reads a smaller minimum
        # than the cards finally want; with a count-only guard that stale
        # width was latched forever and the row shipped mismatched tiles.
        unit = self._sparse_unit() if self._sparse else 0
        if cols == self._cols and unit == self._applied_unit:
            return
        self._cols = cols
        self._applied_unit = unit
        for card in self.cards:
            self._grid.removeWidget(card)
        for header, _cards in self._bands:
            if header is not None:
                self._grid.removeWidget(header)
        if self._empty_row >= 0:
            self._grid.removeWidget(self._empty)
            self._empty_row = -1
        if self._sparse:
            self._relayout_sparse(cols, unit)
            return
        for col in range(self.MAX_COLUMNS + 2):
            # +2 clears sparse-mode leftovers if a page ever flips modes —
            # gutter stretches and minimum widths are sparse-only state
            self._grid.setColumnStretch(col, 0)
            self._grid.setColumnMinimumWidth(col, 0)
        for col in range(self.MAX_COLUMNS):
            self._grid.setColumnStretch(col, 1 if col < cols else 0)
        # v1.0: content rows take NO stretch and one trailing row takes it
        # all — the dashboard's rule (WelcomePage._relayout_actions), now
        # shared so every grid in the app anchors the same way.
        #
        # This replaces v7's equal-stretch-per-occupied-row, which existed
        # to stop a short grid top-anchoring above a void. It solved that
        # for a FULL page and created the mirror-image problem for a short
        # one: cards are height-capped (CARD_MAX_H), so a stretched row
        # cannot grow — it just centres its cards inside the slack. With
        # the v1.0 status filter a page can now show three cards out of
        # eleven at any time, and those three floated in the middle of the
        # canvas with dead space above AND below. Anchoring to the top and
        # pushing all slack below reads as a deliberate result set.
        shown = {id(c) for c in self._visible}
        row = 0
        for header, band_cards in self._bands:
            visible_here = [c for c in band_cards if id(c) in shown]
            # A band header lives only as long as one of its OWN cards
            # does. Filtering to "Action due" can empty three of four
            # bands, and a surviving title over the next band's cards
            # mislabels them — worse than the wall the bands replaced.
            if header is not None:
                header.setVisible(bool(visible_here))
                if visible_here:
                    # Span the LIVE column count, not MAX_COLUMNS. Spanning
                    # unused columns still includes the grid spacing before
                    # them, so on a 3-up page the header's rule overhung the
                    # last card's right edge by exactly one 16px gutter.
                    #
                    # ...and never more columns than the band actually
                    # FILLS. v1.1 gave the app its first bands smaller than
                    # the column count (NETWORK holds two cards), and the
                    # status filter can reduce any band to one at any time.
                    # A header spanning the full width then draws its rule
                    # out across empty canvas, which reads as cards that
                    # failed to load rather than as a small deliberate
                    # group — the same overhang defect as above, just at
                    # the scale of whole columns instead of one gutter.
                    # Hugging keeps every rule flush with the last card of
                    # the row it labels.
                    self._grid.addWidget(header, row, 0, 1,
                                         min(cols, len(visible_here)))
                    row += 1
            for i, card in enumerate(visible_here):
                self._grid.addWidget(card, row + i // cols, i % cols)
            if visible_here:
                row += (len(visible_here) + cols - 1) // cols
        # The filtered-empty label lands on the row after the content — it
        # is the only thing on screen when it is visible, so "after the
        # content" and "row 0" are the same place in practice, and it can
        # never be caught between two bands the way a fixed row could.
        self._empty_row = row
        self._grid.addWidget(self._empty, row, 0, 1, max(1, cols))
        # Content rows take NO stretch and one trailing row takes it all —
        # the dashboard's rule (WelcomePage._relayout_actions), shared so
        # every grid in the app anchors the same way.
        #
        # This replaces v7's equal-stretch-per-occupied-row, which existed
        # to stop a short grid top-anchoring above a void. It solved that
        # for a FULL page and created the mirror-image problem for a short
        # one: cards are height-capped (CARD_MAX_H), so a stretched row
        # cannot grow — it just centres its cards inside the slack. With
        # the status filter a page can show three cards out of eleven at
        # any time, and those three floated in the middle of the canvas
        # with dead space above AND below. Anchoring to the top and pushing
        # all slack below reads as a deliberate result set.
        #
        # Swept against our OWN high-water mark, never against
        # grid.rowCount(). Two reasons, both measured:
        #
        #   * setRowStretch() on a row past the end EXTENDS the grid, so
        #     sweeping `range(rowCount() + 1)` added a row on every call —
        #     unbounded growth driven by how much the user navigated and
        #     resized (observed at 904 rows and still climbing by one per
        #     relayout).
        #   * that sweep was ~100% of _relayout's cost: 925 setRowStretch
        #     calls at 0.29 ms against 0.003 ms for the nine rows a real
        #     page actually has.
        #
        # The high-water mark clears exactly what a previous, taller layout
        # may have left set, which is the only thing rowCount() was ever
        # standing in for.
        self._stretch_high = max(self._stretch_high, row)
        for r in range(self._stretch_high + 1):
            self._grid.setRowStretch(r, 1 if r == row else 0)
        # ...then make Qt re-measure once the cards know their real heights.
        #
        # A card's height is heightForWidth-dependent (ClampedLabel wraps
        # its description against the final column width), and Qt resolves
        # that lazily — so this first pass sizes every ROW from provisional
        # heights. A band whose last row is only partly filled then leaves
        # the next band's header overlapping its own cards: Utilities &
        # Tools (4 cards over 3 columns) drew its AUTOMATION & LOGS title
        # 18px INSIDE the Playbooks card. Nothing re-ran the layout either,
        # because _relayout early-returns while the column count is
        # unchanged, so the page stayed wrong until an unrelated resize
        # happened to re-activate the grid.
        #
        # This is the same lazy-resolution defect the sparse branch above
        # already guards against by re-checking its unit width; the banded
        # path needs the row equivalent. Deferred by one turn so the
        # pending geometry has actually settled before we re-measure.
        #
        # Coalesced onto ONE restartable timer rather than a fresh
        # singleShot per call: a drag-resize runs _relayout per resize step,
        # and each singleShot queued its own independent invalidate+activate
        # to run after the drag — dozens of redundant full layout passes
        # landing back to back at exactly the moment the window settles.
        self._remeasure.start()

    def _remeasure_rows(self):
        """Drop the grid's cached sizes and re-activate it — see the note at
        the end of _relayout. Safe to call spuriously: it re-runs a layout
        pass and never touches _relayout's own state, so it cannot recurse."""
        self._grid.invalidate()
        self._grid.activate()

    def _sparse_unit(self) -> int:
        """The ONE column width every sparse card shares.

        A column minimum is a floor, not a size: an unstretched column
        still grows to the widest sizeHint it contains. The Software
        Catalog hero carries a longer description than the cards beside
        it, so only ITS column grew and a row meant to read as a set of
        matching tiles shipped at 526px next to 430px.

        Measured off sizeHint, NOT minimumSizeHint — the minimum is what a
        card can be squeezed to (~214px, with its description wrapped
        hard), which is not what the column actually resolves to and left
        the mismatch in place."""
        widest = max((c.sizeHint().width() for c in self.cards),
                     default=self.SPARSE_CARD_W)
        return max(self.SPARSE_CARD_W, widest)

    def _relayout_sparse(self, cols: int, unit: int):
        """Centered, equal-width composition for a page of ≤3 cards: the
        cards sit in equal fixed-width columns between two stretch
        gutters, top-anchored with the slack below (the dashboard's v1.0
        row rule) — never two slabs stretched across the full canvas,
        never a row floating in the vertical middle."""
        n = max(1, min(cols, len(self._visible) or 1))
        for col in range(self.MAX_COLUMNS + 2):
            self._grid.setColumnStretch(col, 0)
            self._grid.setColumnMinimumWidth(col, 0)
        self._grid.setColumnStretch(0, 1)
        self._grid.setColumnStretch(n + 1, 1)
        for col in range(1, n + 1):
            self._grid.setColumnMinimumWidth(col, unit)
        n_rows = (len(self._visible) + n - 1) // n
        # Bounded by our own high-water mark, not by rowCount() — see the
        # matching note in _relayout for why sweeping rowCount() both cost
        # and LEAKED a row per call.
        self._stretch_high = max(self._stretch_high, n_rows)
        for row in range(self._stretch_high + 1):
            self._grid.setRowStretch(row, 1 if row == n_rows else 0)
        for i, card in enumerate(self._visible):
            self._grid.addWidget(card, i // n, 1 + i % n)
        self._empty_row = n_rows
        self._grid.addWidget(self._empty, n_rows, 0, 1, n + 2)

    # Column counts are driven by ResponsiveGridHost.resized (see the grid
    # construction above): the width that chooses the column count IS the
    # width the cards are laid out in, so the two can never disagree. This
    # replaces the old resizeEvent/showEvent pair, which measured the page
    # and the scroll viewport respectively — two different numbers, one of
    # them lagging a layout pass behind the other.

    def entrance_waves(self) -> tuple[list[GlassCard], list[int]]:
        """The cards to animate on this page's first reveal, paired with the
        WAVE (grid row) each one belongs to.

        Two things this fixes about the old `cascade.play(page.cards)`:

        * it hands over the VISIBLE cards. `self.cards` includes everything
          the status filter has hidden, and the cascade staged each of those
          too — an opacity effect installed, a position driven and an effect
          torn down for cards that were never on screen, and (worse) their
          indices still consumed stagger slots, so a filtered page waited
          out an entrance for cards it wasn't showing.
        * it groups by ROW instead of by index. A row lights as one, which
          is how the eye reads a grid, and it divides the wave count by the
          column count — 14 cards over 3 columns is 5 waves, not 14.

        The row arithmetic deliberately mirrors _relayout's; the cascade
        must animate the layout that exists, not a second guess at it.
        """
        shown = {id(c) for c in self._visible}
        cols = max(1, self._cols)
        cards: list[GlassCard] = []
        waves: list[int] = []
        wave = 0
        for _header, band_cards in self._bands:
            here = [c for c in band_cards if id(c) in shown]
            if not here:
                continue
            for i, card in enumerate(here):
                cards.append(card)
                waves.append(wave + i // cols)
            wave += (len(here) + cols - 1) // cols
        return cards, waves

    def focus_filter(self):
        """Ctrl+Shift+F target — open the status dropdown.

        Plain Ctrl+F still does not land here: it is bound to the global
        Ctrl+K palette (main._install_shortcuts), and stays there even
        now that this page has its own text search too — see the v1.1
        comment above self._search_field for why the two are different
        questions rather than the same one twice. This shortcut reaches
        the status filter specifically."""
        self._filter.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self._filter.showPopup()

    def focus_search(self):
        """"/" target — focus the instant filter with its current text
        selected, so typing immediately replaces rather than appends."""
        self._search.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self._search.selectAll()

    def eventFilter(self, obj, event):
        if obj is not self._search:
            return super().eventFilter(obj, event)
        if event.type() == QEvent.Type.FocusIn:
            self._apply_search_focus(True)
        elif event.type() == QEvent.Type.FocusOut:
            self._apply_search_focus(False)
        elif event.type() == QEvent.Type.ShortcutOverride:
            # Claims bare Escape BEFORE PulseApp's own WindowShortcut
            # (Escape -> go_home) sees the key event at all — without
            # this, Qt's shortcut map wins the key first and the field
            # never gets a chance to clear itself; the user's Escape
            # navigates them off the page they were trying to narrow.
            # Only claimed while there is text TO clear, so an empty
            # field's Escape still falls through to "go home" — the
            # same two-stage behaviour a browser's own address bar has.
            if event.key() == Qt.Key.Key_Escape and self._search.text():
                event.accept()
                return True
        elif event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Escape and self._search.text():
                self._search.clear()
                return True
        return super().eventFilter(obj, event)

    def _apply_search_focus(self, on: bool):
        """The field's focus ring lives on its container frame, because
        the QLineEdit inside is chromeless — same reasoning and same
        mechanism as CommandPalette._apply_field_focus (theme.
        category_search_qss's own docstring)."""
        self._search_field.setProperty("focused", on)
        self._search_field.setStyleSheet(
            TH.category_search_qss(self._t, TH.resolve_accent(self._t, self.category["accent"])))

    def showEvent(self, e):
        super().showEvent(e)
        # A page the stack was not showing when the theme changed re-skins
        # here instead — see main.flush_pending_theme and
        # PulseApp._apply_view_theme.
        flush_pending_theme(self)

    def apply_theme(self, t: dict):
        self._t = t
        accent = TH.resolve_accent(t, self.category["accent"])
        self._filter.setStyleSheet(TH.filter_combo_qss(t, accent))
        self._search_field.setStyleSheet(TH.category_search_qss(t, accent))
        self._empty.setStyleSheet(TH.empty_state_qss(t))
        self._sync_count_chip()
        self._home.apply_theme(t)
        self._crumb_sep.setStyleSheet(
            f"color: {t['text_faint']}; font-size: {TH.TYPE['heading']}px; font-weight: {TH.WEIGHT['normal']};"
            "background: transparent; border: none;")
        self._accent_rail.setStyleSheet(
            f"background: {TH.resolve_accent(t, self.category['accent'])};"
            "border: none; border-radius: 2px;")
        self._title.setStyleSheet(TH.label_qss(t, "title"))
        self._tagline.setStyleSheet(TH.label_qss(t, "tagline"))
        self._scroll.setStyleSheet(TH.scroll_area_qss(t))
        for header, _cards in self._bands:
            if header is None:
                continue
            title = header.findChild(QLabel, "bandTitle")
            if title is not None:
                title.setStyleSheet(TH.hub_group_header_qss(t, accent))
            rule = header.findChild(QFrame, "bandRule")
            if rule is not None:
                rule.setStyleSheet(TH.hub_group_rule_qss(t, accent))
        for card in self.cards:
            card.apply_theme(t)
        # again, now that the title and tagline have their new fonts
        self._reflow_head()

    def retranslate(self, lang: str):
        """This page is built once per module and kept alive for the
        app's lifetime (PulseApp._build_ui builds one per CATEGORIES
        entry up front), so a live language switch has to walk what
        already exists — the header, the filter combo's items, every
        band title and every card — the same requirement
        WelcomePage.retranslate exists for.

        The breadcrumb separator is a literal character, not a layout —
        main._apply_language's RTL cascade reverses the HEADER ROW itself
        (home crumb moves after the title, mirroring which edge each
        sits against) but never rewrites glyph content, so the glyph
        that reads as "deeper this way" under the new reading direction
        has to be chosen here explicitly."""
        self._lang = lang
        self._home.setText(f"⌂  {i18n.tr('category.home', lang)}")
        self._home.setToolTip(i18n.tr("category.home_tooltip", lang))
        self._crumb_sep.setText("‹" if i18n.is_rtl(lang) else "›")
        self._title.setText(i18n_catalog.tr_title(self.category["title"], lang))
        self._tagline.setText(i18n_catalog.tr_desc(self.category["tagline"], lang))
        self._search.setPlaceholderText(i18n.tr("category.search_placeholder", lang))
        name_clear_button(self._search, lang)
        for i, (label_key, _key) in enumerate(self.FILTERS):
            self._filter.setItemText(i, i18n.tr(label_key, lang))
        for (header, _cards), band_title in zip(self._bands, self._band_titles):
            if header is None:
                continue
            label = header.findChild(QLabel, "bandTitle")
            if label is not None:
                label.setText(i18n_catalog.tr_title(band_title, lang))
        for card in self.cards:
            card.retranslate(lang)
        # Re-derives the empty-state sentence off the (now retranslated)
        # filter combo's currentText(), and the count/applied chips —
        # the same recompute a real filter change already triggers.
        self.refresh_filter()


class _NCCALCSIZE_PARAMS(ctypes.Structure):
    """WM_NCCALCSIZE's lParam payload. rgrc[0] is the proposed new client
    rect (in, then out) — writing it back unchanged is what collapses the
    non-client frame to nothing. See PulseApp.nativeEvent."""
    _fields_ = [("rgrc", ctypes.wintypes.RECT * 3),
                ("lppos", ctypes.c_void_p)]


def monitor_work_area(hwnd) -> tuple[int, int, int, int] | None:
    """(left, top, right, bottom) of the work area `hwnd` sits on, in
    physical pixels — the desktop minus the taskbar. None off-Windows or if
    the query fails, which callers must treat as "do nothing"."""
    if sys.platform != "win32" or not hwnd:
        return None
    try:
        class _MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_ulong),
                        ("rcMonitor", ctypes.wintypes.RECT),
                        ("rcWork", ctypes.wintypes.RECT),
                        ("dwFlags", ctypes.c_ulong)]

        info = _MONITORINFO()
        info.cbSize = ctypes.sizeof(_MONITORINFO)
        monitor = ctypes.windll.user32.MonitorFromWindow(
            ctypes.wintypes.HWND(int(hwnd)), 2)   # MONITOR_DEFAULTTONEAREST
        if not monitor or not ctypes.windll.user32.GetMonitorInfoW(
                monitor, ctypes.byref(info)):
            return None
        work = info.rcWork
        return (work.left, work.top, work.right, work.bottom)
    except (OSError, AttributeError, ValueError):
        return None


def clamp_maximized_client(hwnd, rect, work=None) -> bool:
    """Trim a proposed WM_NCCALCSIZE client rect that has swallowed the
    whole work area. Returns whether it changed anything.

    A maximized WS_THICKFRAME window is normally oversized by the frame on
    every side, so a custom frame that keeps client == window has to pull
    it back or the content hangs off all four monitor edges and over the
    taskbar.

    THIS REPLACES AN IsZoomed() TEST THAT NEVER FIRED. The old code insets
    by resize_border_thickness() when IsZoomed() reports maximized — but
    IsZoomed() reads the WS_MAXIMIZE style, and this message is part of the
    transition that sets it. Traced live, IsZoomed() returns False for
    every NCCALCSIZE of a showMaximized(), so the branch was dead;
    GetWindowPlacement().showCmd was measured too and is stale in exactly
    the same way, so swapping probes fixes nothing.

    Clamping needs no state at all, which is why it is used instead. It is
    also self-correcting where a blind inset was not: when Windows proposes
    exactly the work area — which is what Qt's maximize path produces here,
    and why the dead branch was never missed — this is a no-op, whereas
    firing the old inset would have carved a frame-sized gap out of a
    correctly sized window.

    The guard is that the rect must cover the work area on ALL FOUR sides.
    A floating window dragged off the left spills past `left` but stops
    short of `right`, so it is never clamped and can still be moved
    partly off-screen.
    """
    work = work if work is not None else monitor_work_area(hwnd)
    if work is None:
        return False
    left, top, right, bottom = work
    if not (rect.left <= left and rect.top <= top
            and rect.right >= right and rect.bottom >= bottom):
        return False
    if (rect.left, rect.top, rect.right, rect.bottom) == (left, top, right, bottom):
        return False
    rect.left, rect.top, rect.right, rect.bottom = left, top, right, bottom
    return True


# ============================================================
#  MAIN WINDOW
# ============================================================
class PulseApp(QMainWindow):
    #: The sidebar's two widths (v16, the collapsible rail). Expanded is
    #: the pre-existing 250px. Compact is sized around the plaque alone:
    #: two TH.PAD["surface"] margins (32px) either side of a centred
    #: TH.PLAQUE_SIZE (36px) icon, plus enough slack either side of the
    #: well (16px) that a collapsed row still reads as a padded button
    #: rather than an icon jammed against the rail's own edge.
    SIDEBAR_WIDTH_EXPANDED = 250
    SIDEBAR_WIDTH_COMPACT = 2 * TH.PAD["surface"] + TH.PLAQUE_SIZE + 16

    def __init__(self):
        super().__init__()
        # Must be the very first assignment: Qt can deliver events (notably
        # WindowStateChange, from restoreGeometry below) while __init__ is
        # still running, and the handlers guard on this flag.
        self._ui_ready = False
        # True only between WM_ENTERSIZEMOVE/WM_EXITSIZEMOVE — see nativeEvent.
        self._in_size_move = False
        #: True from the moment closeEvent commits to closing.
        #:
        #: THE PROBE IS SCHEDULED 600ms AFTER LAUNCH and every task
        #: completion re-arms it 400ms later, so a window closed inside
        #: either window has a QTimer in flight that will call
        #: _refresh_tweak_state on a window whose closeEvent has already
        #: settled its threads. That starts a BRAND NEW QThread on an
        #: object about to be destroyed, and destroying a QWidget with a
        #: running QThread child is qFatal — the process aborts with
        #: 0xC0000409, no traceback and no Qt warning.
        #:
        #: Reachable from the shipped UI by launching Pulse and closing it
        #: within 600ms, which is a thing people do to a tool that opened
        #: on the wrong monitor. It surfaced on CI first, where a slower
        #: machine made the race the common case rather than the rare one.
        self._shutting_down = False
        self.setWindowTitle("Pulse")
        # Min/Max hints keep the frameless window a first-class citizen to
        # the OS: taskbar minimize animation and Win+Up/Down work natively.
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowSystemMenuHint
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint)
        # NO WA_TranslucentBackground. It made the top-level window
        # WS_EX_LAYERED (per-pixel alpha, software-composited), which is
        # what produced the launch-time "dark semi-transparent blurred
        # box", the invisible sections, and the tearing/ghosting during
        # drag and resize — a layered window has to re-upload its whole
        # alpha surface on every move and repaint. The shell paints an
        # opaque gradient over every pixel anyway (theme.shell_qss), so
        # the alpha channel bought nothing but glitches. Rounded corners
        # and the frame border now come from DWM itself
        # (theme.apply_native_rounding), which is what Windows 11 apps do.
        # The opaque base colour is set per-theme in _apply_theme.
        icon_path = _locate_icon()
        if icon_path:
            self.setWindowIcon(QIcon(icon_path))
        self._init_geometry()

        # Strong references — Qt/Python will GC these mid-flight otherwise.
        self._thread: QThread | None = None
        self._worker: PowerShellTask | None = None
        self._running_card: GlassCard | None = None
        self._running_item: dict | None = None
        self._run_started_at: float | None = None
        # Playbook orchestration (v10.3). Held so a second playbook — or a
        # single task — cannot start on top of a run already in flight.
        self._playbook_runner = None
        self._playbook_dialog = None
        self._probe_thread: QThread | None = None
        self._probe_worker: PowerShellTask | None = None
        #: A state refresh that arrived while one was already running, and
        #: therefore still owes the user an answer. See
        #: _refresh_tweak_state for why dropping it was wrong.
        self._probe_pending = False
        self._update_check_thread: QThread | None = None
        self._update_check_worker: SelfUpdateCheckWorker | None = None
        #: The Update a background/manual check last found, or None. Kept
        #: so a click on the footer after a silent check reopens the SAME
        #: result instead of spending a second network round-trip on
        #: something already known.
        self._pending_update: "updater.Update | None" = None
        #: Whether the check now in flight should stay quiet about a "no
        #: update" answer. Companion state rather than an argument bound
        #: into the connected slot — see _check_for_updates for why a
        #: lambda there is a thread-affinity bug, not a shortcut.
        self._update_check_silent = True
        self._tweak_state: dict = {}
        self._nav_buttons: list[NavButton] = []
        self._status_state = "ready"
        #: i18n key behind the CURRENT status_text, or None while it shows
        #: dynamic text (a backend phase line, a catalog task name) that
        #: stays English along with the live console it echoes — see
        #: _set_canonical_status. Only a canonical key is worth re-rendering
        #: on a live language switch; _apply_language reads this.
        self._status_key: str | None = "activity.status.ready"
        self._glass_applied = False
        #: The QScreen whose logicalDotsPerInchChanged we are subscribed to,
        #: or None. Held because that signal belongs to a SCREEN rather
        #: than to the application, so the subscription has to be moved
        #: when the window changes monitor — see _watch_screen_dpi.
        self._dpi_screen = None
        #: True once windowHandle().screenChanged is connected. The handle
        #: does not exist until the window is shown, so the connection is
        #: made in showEvent and this keeps it to exactly one.
        self._screen_hooked = False
        #: True while a Win32 shutdown block is registered. Mirrors _busy()
        #: through _sync_shutdown_block; see SHUTDOWN_BLOCK_REASON.
        self._shutdown_blocked = False
        #: True while the run in flight is a Preview (-WhatIf). Read by
        #: _finish_common to keep a simulated pass out of the duration
        #: history, and reset there. Initialised here because
        #: _finish_common can be reached without _start_task having set it.
        self._running_dry_run = False

        # v10: the chosen theme survives a restart (was hardcoded "dark",
        # so switching to light had to be redone on every launch).
        self.theme = TH.ThemeManager(prefs.theme_mode("dark"), self)
        self.theme.changed.connect(self._apply_theme)
        # THE CHOICE IS PERSISTED, NOT WHAT IT RESOLVED TO (v10.14). This
        # used to store `t["name"]` — the palette on screen — which was the
        # same thing as the choice while there were only two modes. With
        # "system" it is not: the first time a light Windows resolved it,
        # "follow Windows" would have been written back as "light" and the
        # setting would have quietly stopped following anything.
        #
        # Through a lambda rather than connected directly, so the module
        # attribute is looked up when it fires (which is also what lets a
        # test observe it).
        self.theme.mode_changed.connect(lambda mode: prefs.set_theme_mode(mode))

        #: Display language (v10.15) — a manual EN/AR choice, not "follow
        #: Windows" (see frontend.i18n's own note on that distinction), so
        #: unlike theme there is no ThemeManager-shaped object to own it:
        #: it is a plain attribute, set through _on_language_chosen and
        #: persisted there directly rather than via a signal, since there
        #: is only ever one writer.
        self._language = prefs.language("en")

        #: Sidebar expanded/collapsed (v16) — same "plain attribute,
        #: persisted where it's written" shape as _language, for the same
        #: reason: one writer (_on_sidebar_toggle_clicked), no live-follow
        #: behaviour to justify a signal-bearing manager object.
        self._sidebar_collapsed = prefs.sidebar_collapsed(False)

        #: ONE read-only reader at a time — restore points, catalog
        #: inventory. Separate from the applied-state probe because it
        #: answers a different question on a different cadence, and joined
        #: alongside it in _settle_background_threads.
        self._reader_thread: QThread | None = None
        self._reader_worker: PowerShellTask | None = None
        #: The last restore-point report, cached for the session: the page
        #: re-reads on demand and after a checkpoint is taken, not on every
        #: visit (Get-ComputerRestorePoint is slow).
        self._restore_report: dict | None = None

        self.cascade = CascadeAnimator(self)
        self.fader = PageFader(self)
        #: Module indices whose entrance cascade has already played. A page
        #: is revealed once; every return to it is instant. See
        #: open_category.
        self._revealed: set[int] = set()

        self.ps1_path = self._locate_ps1()
        self.is_admin = self._check_admin()

        self._build_ui()
        self._ui_ready = True
        # The app opens ON the dashboard, and _build_ui does not route
        # through go_home — so without this the lockup is painted once,
        # beside the masthead's, before the first navigation hides it.
        self.titlebar.set_brand_visible(self.stack.currentIndex() != 0)
        # Catch up on any window state restored before the widgets existed
        # (a geometry saved while maximized comes back maximized here).
        self._sync_window_state()
        self._apply_theme(self.theme.t)
        self._refresh_task_history()
        self._install_shortcuts()
        QTimer.singleShot(300, self._startup_toasts)
        # first applied-state read, after the window has settled
        QTimer.singleShot(600, self._refresh_tweak_state)
        # Silent self-update check (v10.3) — see updater.py's module
        # docstring: EVERY network failure resolves to None, so this can
        # never produce an error dialog on a broken/offline/freshly-imaged
        # machine. Delayed well past the other two: it is the one startup
        # probe that leaves the machine, and it should never be what a slow
        # network makes the user wait on.
        QTimer.singleShot(2500, lambda: self._check_for_updates(silent=True))

    # The width the shell's chrome consumes before a single card can be
    # drawn: sidebar + body margins + body spacing + content padding +
    # grid margins + scrollbar gutter. Below (this + one MIN_CARD_W) the
    # grid physically cannot lay out, so it is the app's true floor.
    _CHROME_W = 250 + 40 + 20 + 48 + 14 + 8
    # title bar + one card row + the Activity rail + vertical padding
    _CHROME_H = 50 + 152 + 44 + 60

    def _init_geometry(self):
        """Screen-aware first launch, centered in the available work area.

        v10: the minimum size is now DERIVED from what the layout actually
        needs (_CHROME_W + one minimum-width card) rather than being a
        hardcoded 980x620 that was then clamped down by the screen size.
        The old `min(980, avail.width() - 48)` could hand back a minimum
        BELOW the layout's real floor on a small display, which let the
        user drag the window down to a size where cards were squeezed past
        their minimum and clipped off the right edge — the layout looked
        broken but nothing was actually wrong except the constraint."""
        desired_w, desired_h = 1180, 760
        floor_w = self._CHROME_W + CategoryPage.MIN_CARD_W
        floor_h = self._CHROME_H
        # the comfortable minimum, never below the hard layout floor
        min_w, min_h = max(floor_w, 980), max(floor_h, 620)

        screen = QApplication.primaryScreen()
        if screen is None:
            self.setMinimumSize(min_w, min_h)
            self.resize(desired_w, desired_h)
            return
        avail = screen.availableGeometry()
        # On a display too small for the comfortable minimum, shrink toward
        # the hard floor rather than below it — a window that cannot lay
        # itself out is worse than one that slightly overhangs the work area.
        min_w = max(floor_w, min(min_w, avail.width() - 48))
        min_h = max(floor_h, min(min_h, avail.height() - 48))
        self.setMinimumSize(min_w, min_h)

        # A remembered geometry wins when Qt can parse it. What it returns
        # False for is a blob it cannot READ — a corrupt preference, or one
        # written by a different Qt — and that is the case this fall-through
        # to the centred default exists for.
        #
        # IT DOES NOT RETURN FALSE FOR A MONITOR THAT IS GONE, which this
        # comment claimed for several releases. Measured: a geometry saved
        # at (4000, 1800) with no such display restores True and Qt itself
        # repositions the window onto a real screen (867, 313). The outcome
        # promised was the outcome delivered, which is why nothing ever
        # noticed — but the mechanism named was not the one doing it, and
        # a change written against that False would have been written
        # against something that never happens. Both behaviours are pinned
        # now: see tests/test_window_geometry.py.
        saved = prefs.window_geometry()
        if saved is not None and self.restoreGeometry(saved):
            return

        w = max(min_w, min(desired_w, avail.width() - 48))
        h = max(min_h, min(desired_h, avail.height() - 48))
        self.resize(w, h)
        self.move(avail.center().x() - w // 2, avail.center().y() - h // 2)

    # ============================================================
    #  UI ASSEMBLY
    # ============================================================
    def _build_ui(self):
        t = self.theme.t

        self._shell = QFrame()
        self._shell.setObjectName("shell")
        self.setCentralWidget(self._shell)

        # THE CANVAS IS THE SHELL'S OWN GRADIENT (theme.shell_qss), and as
        # of v10.6 that is the whole background: a two-stop obsidian ramp
        # and nothing else.
        #
        # There used to be an AMBIENT FIELD widget stacked behind
        # everything here — five drifting aurora orbs and 126 twinkling
        # depth-tiered stars, with a raster renderer, an OpenGL 3.3
        # renderer, a capability probe to choose between them, a frame
        # governor, a deferral mechanism and an occlusion system to keep
        # the cost survivable. v10.5 froze it; v10.6 deletes it, because a
        # still field is a picture, and the picture it drew was noise over
        # a gradient the shell was already painting underneath it.
        #
        # What went with it is the point: an entire occlusion subsystem
        # (_queue_occluder_sync, _sync_ambient_occluders, _viewport_clip,
        # GlassCard.opaque_core, theme.is_opaque, theme.opaque_core)
        # existed ONLY to stop the field repainting pixels nobody could
        # see. With nothing behind the cards to repaint, every one of
        # them was answering a question that is no longer asked, so all
        # of it is gone too.

        root = QVBoxLayout(self._shell)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.titlebar = TitleBar(self, t, APP_NAME, APP_VERSION, APP_CHANNEL,
                                  is_admin=self.is_admin)
        root.addWidget(self.titlebar)

        body = QHBoxLayout()
        body.setContentsMargins(*_FLOAT_MARGINS)
        body.setSpacing(TH.SPACE["xl"])
        root.addLayout(body, 1)
        self._body = body  # margins flip to _FLUSH_MARGINS in changeEvent
                           # when maximized (native edge-to-edge fit)

        # -- sidebar ------------------------------------------
        self._sidebar = QFrame()
        # Named, because its surface rule is ID-scoped and lives in the
        # shell's sheet now — see theme.chrome_qss.
        self._sidebar.setObjectName("sidebar")
        self._sidebar.setFixedWidth(
            self.SIDEBAR_WIDTH_COMPACT if self._sidebar_collapsed
            else self.SIDEBAR_WIDTH_EXPANDED)
        pad_side = TH.PAD["surface"]
        side = QVBoxLayout(self._sidebar)
        side.setContentsMargins(pad_side, pad_side, pad_side, pad_side)
        side.setSpacing(TH.SPACE["sm"])

        # -- collapse / expand toggle (v16) ----------------------
        # First in the rail, above search: the Notion/VS-Code-activity-bar
        # placement, and the one control whose own meaning does not
        # collapse (it IS the thing that toggles collapse), so it is the
        # one thing in this rail that never loses its label to compact
        # mode — only its glyph changes, to the direction the rail is
        # about to move.
        self._sidebar_toggle = QPushButton()
        self._sidebar_toggle.setFixedHeight(TH.CONTROL_H)
        self._sidebar_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self._sidebar_toggle.clicked.connect(self._on_sidebar_toggle_clicked)
        side.addWidget(self._sidebar_toggle)
        side.addSpacing(TH.SPACE["sm"])

        # -- global search doorway (v1.0) ----------------------
        # The Linear/Raycast sidebar pattern: a quiet input-shaped button
        # at the top of the rail that opens the Ctrl+K palette. One search
        # implementation, two entry points — the button exists for
        # discoverability (a keyboard-only affordance is invisible to
        # anyone who hasn't read the shortcut sheet).
        # THE MARK IS A FLUENT GLYPH, NOT AN EMOJI. This button used to lead
        # with a literal magnifier character — the last colour emoji in the
        # app's persistent chrome, sitting at the top of a rail whose every
        # other icon is a monochrome line glyph that re-tints itself with the
        # theme. It cannot simply BE the button's text the way the status
        # rail's glyphs are (one widget, one font: the label beside it would
        # render in the icon family too), so it is carried as an icon —
        # rendered from the same GLYPHS table, re-made per theme so it tracks
        # the placeholder tone. See theme.glyph_icon, which falls back to the
        # emoji-in-the-label wherever the OS icon font is missing.
        self._search_glyph, self._search_fluent = TH.glyph("search")
        self._search_btn = QPushButton(
            "Search everything…" if self._search_fluent
            else f"{self._search_glyph}  Search everything…")
        self._search_btn.setIconSize(
            QSize(TH.ICON["inline"], TH.ICON["inline"]))
        self._search_btn.setFixedHeight(TH.CONTROL_H)
        self._search_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._search_btn.setToolTip(
            "Search every app, tweak and tool  (Ctrl+K)")
        self._search_btn.clicked.connect(self._open_command_palette)
        side.addWidget(self._search_btn)
        side.addSpacing(TH.SPACE["md"])

        self._section = QLabel("MODULES")
        self._section.setAlignment(Qt.AlignmentFlag.AlignLeft)
        # Editor-style left-aligned section label, on the rail's own left
        # rule — the same inset the search field's text and the nav entries'
        # icon wells take. It sat at 10 while those two sat at 12, so the
        # label naming the column of wells was two pixels adrift of it.
        self._section.setIndent(TH.SIDEBAR_GUTTER)
        side.addWidget(self._section)
        side.addSpacing(TH.SPACE["sm"])

        for i, cat in enumerate(CATEGORIES):
            btn = NavButton(cat["glyph"], cat["title"], cat["accent"], t)
            btn.clicked.connect(lambda checked=False, idx=i: self.open_category(idx))
            self._nav_buttons.append(btn)
            side.addWidget(btn)

        # v1.0 RC: the rail ends at the modules, then stretches. A "RECENT"
        # panel used to sit here — three re-run rows added in v10 to fill
        # the empty space below the nav. It was answering the wrong
        # question: the rail's job is "where do I go", and a second,
        # differently-styled list of accented rows directly beneath four
        # nav buttons read as a fifth-through-seventh module far more often
        # than it read as history. Every operation it offered is one click
        # away in its module or one keystroke away in Ctrl+K, so removing
        # it costs no reach and buys the nav an uncontested column.
        side.addStretch()

        # -- settings, pinned to the footer and not one of the modules ---
        # Deliberately NOT in _nav_buttons: that list's INDEX is the module
        # index everywhere else in this file (open_category, _select_nav,
        # the focus-ring tests), and a fifth entry that is not a module
        # would quietly shift all of it.
        #
        # Lives PAST the stretch, at the very bottom of the rail — the
        # Fluent/Windows-11 pattern of a Settings entry pinned to the
        # footer, separated from "where do I go" by the same gap that used
        # to hold the RECENT panel. THE LAST WIDGET IN THE RAIL, FULL STOP
        # (v10.17.2): the footer used to end in widgets.StatusRail, a
        # standalone icon-only elevation/engine indicator clicked maybe
        # once a session — a permanent seat in the busiest real estate in
        # the window for a fact read once and then ignored. That state now
        # lives in Settings' own Session group instead (see
        # widgets.SettingsView._build_session), read alongside every other
        # "how this session is set up" fact rather than standing apart
        # from all of them, and Settings is once again the sidebar's own
        # anchored bottom element with nothing below it.
        #
        # The empty accent key resolves to the app's own accent (see
        # theme.resolve_accent) — Settings has no module colour because it
        # is not a module.
        self._settings_btn = NavButton("gear", "Settings", "", t)
        self._settings_btn.clicked.connect(
            lambda _checked=False: self.open_settings())
        side.addWidget(self._settings_btn)
        body.addWidget(self._sidebar)
        # _sync_sidebar_toggle is called unconditionally further down
        # (after self.welcome/self.pages exist — see the note there),
        # not here: the toggle button is built blank above with no
        # initial text/tooltip at all, and _apply_language now also
        # retranslates those two pages, so both calls wait for the same
        # point in construction.

        # -- content ------------------------------------------
        self._content = QFrame()
        self._content.setObjectName("content")   # see theme.chrome_qss
        content = QVBoxLayout(self._content)
        # PAD["surface"], on all four sides: the content frame is a
        # bordered container in the layout, exactly like the sidebar
        # beside it, and the two ran 24/16 and 16/24 respectively — the
        # same two numbers, swapped, for no reason either of them stated.
        pad = TH.PAD["surface"]
        content.setContentsMargins(pad, pad, pad, pad)
        content.setSpacing(TH.SPACE["md"])

        self.stack = QStackedWidget()
        self.stack.setStyleSheet(TH.stack_qss())
        self.welcome = WelcomePage(t, bool(self.ps1_path), self.is_admin,
                                   lang=self._language)
        self.welcome.action_requested.connect(self.request_task)
        self.stack.addWidget(self.welcome)
        self.pages: list[CategoryPage] = []
        for cat in CATEGORIES:
            page = CategoryPage(cat, t, lang=self._language)
            page.home_requested.connect(self.go_home)
            page.task_requested.connect(self.request_task)
            self.pages.append(page)
            self.stack.addWidget(page)

        # -- apply persisted sidebar-collapse state ---------------
        # _sync_sidebar_toggle is unconditional: the toggle button was
        # built blank (no initial text/tooltip), so even the common
        # expanded case needs this one call to show its first glyph at
        # all. The persisted-language application that used to sit here
        # too has moved past the activity drawer's own construction below
        # — see the note there for why.
        self._sync_sidebar_toggle()
        if self._sidebar_collapsed:
            self._apply_sidebar_collapsed(self._sidebar_collapsed)

        # The settings surface is the last page in the stack rather than a
        # module, so open_category's `index + 1` arithmetic is untouched.
        self.settings_view = SettingsView(t, is_admin=self.is_admin,
                                          lang=self._language,
                                          engine_ok=bool(self.ps1_path))
        self.settings_view.theme_mode_requested.connect(self._on_theme_mode_chosen)
        self.settings_view.restore_point_requested.connect(self._create_restore_point)
        self.settings_view.export_requested.connect(self._export_setup)
        self.settings_view.import_requested.connect(self._import_setup)
        self.settings_view.update_check_requested.connect(self._on_update_check_requested)
        self.settings_view.language_requested.connect(self._on_language_chosen)
        self.settings_view.elevate_requested.connect(self._relaunch_as_admin)
        self.settings_view.set_theme_mode(self.theme.mode)
        self.stack.addWidget(self.settings_view)
        content.addWidget(self.stack, 1)

        # -- Activity drawer (v7): auto-collapsing live output ----
        # Replaces the always-open 170px console + separate status row. The
        # drawer keeps a slim 44px rail visible (status dot, state pill, Stop,
        # pin chevron) and only expands its console body while a task runs —
        # reclaiming ~140px of canvas whenever the app is idle. The rest of
        # the task pipeline still reaches console/state_pill/stop_btn/shimmer/
        # status_dot/status_text as attributes, via the aliases below.
        self.activity = ActivityDrawer(t, on_stop=self._cancel_running_task,
                                       pinned=prefs.drawer_pinned(),
                                       lang=self._language)
        content.addWidget(self.activity)
        self.console = self.activity.console
        self.state_pill = self.activity.state_pill
        self.stop_btn = self.activity.stop_btn
        self.shimmer = self.activity.shimmer
        self.status_dot = self.activity.status_dot
        self.status_text = self.activity.status_text

        body.addWidget(self._content, 1)
        self.toasts = ToastManager(self._shell, t)
        # The Activity drawer owns the bottom-right corner and grows ~186px
        # when a task starts; registering it keeps the toast stack riding
        # above the live console instead of landing on top of it (v10).
        self.toasts.set_bottom_obstacle(self.activity)
        # the drawer's copy/export/clear actions report through the
        # app's own toast stack rather than owning notification UI
        self.activity.set_notifier(
            lambda kind, message: self.toasts.show(kind, message, 3500))
        self.activity.height_changed.connect(self.toasts.reposition)

        # -- apply a persisted non-English language -----------------
        # A PRE-EXISTING GAP, closed here rather than left for later: the
        # sidebar was built above in English/expanded regardless of what
        # prefs.language() had just loaded into self._language, and
        # _apply_language had exactly one caller — the Settings page's
        # own language picker — so a session that chose Arabic last time
        # opened to an untranslated, LTR sidebar until the user reopened
        # Settings and picked it again. welcome/pages/settings_view above
        # were already constructed with lang=self._language, so
        # _apply_language retranslating them again here is a harmless
        # no-op for those — it still owns the sidebar's own chrome, which
        # construction left in English.
        #
        # MUST RUN AFTER THE ACTIVITY DRAWER, not where this used to sit
        # (right after the pages loop, above settings_view). v10.17.1 gave
        # _apply_language an `self.activity.retranslate(lang)` call plus a
        # `self.status_text`/`self.stop_btn` re-render — three attributes
        # that do not exist until the activity-drawer block just above
        # runs, so calling this any earlier crashed every session that had
        # ever chosen a non-English language (AttributeError: 'PulseApp'
        # object has no attribute 'activity' — never reproduced by the
        # test suite's `window` fixture, which always launches in English).
        if self._language != "en":
            self._apply_language(self._language)

    # ============================================================
    #  LIVE THEME PIPELINE
    # ============================================================
    def _apply_theme(self, t: dict):
        # Paint the window's own background with the SHELL'S OWN GRADIENT.
        # During a live resize Windows exposes the newly-revealed strip
        # before Qt has repainted the shell into it, and what sits there in
        # the meantime is what tears along the edge being dragged: raw
        # black, because Qt registers its window class with a NULL
        # background brush.
        #
        # A flat `bg_grad_bottom` fill fixed the black and left a
        # MISMATCHED BAND in its place — a solid colour cannot follow a
        # gradient, so the strip read as a broken border instead of as lag.
        # theme.canvas_brush hands back an object-bounding gradient, which
        # rescales to whatever rect it fills, so the window underneath and
        # the shell on top are painting the same ramp at every size the
        # drag passes through and there is nothing left to mismatch.
        pal = self.palette()
        pal.setBrush(QPalette.ColorRole.Window, TH.canvas_brush(t))
        self.setPalette(pal)
        self.setAutoFillBackground(True)
        # ONE sheet for all three container surfaces — see theme.chrome_qss.
        # setStyleSheet repolishes every descendant unconditionally, so
        # three sheets on three NESTED containers walked the same 500-widget
        # tree three times for three rectangles.
        self._shell.setStyleSheet(TH.chrome_qss(t))
        self._sidebar_toggle.setStyleSheet(TH.sidebar_toggle_qss(t))
        self._search_btn.setStyleSheet(TH.sidebar_search_qss(t))
        if self._search_fluent:
            self._search_btn.setIcon(
                TH.glyph_icon("search", TH.ICON["inline"], t["text_faint"]))
        self._section.setStyleSheet(TH.label_qss(t, "section"))
        self.titlebar.apply_theme(t)
        self._settings_btn.apply_theme(t)
        for btn in self._nav_buttons:
            btn.apply_theme(t)
        # THE PAGES ARE RE-SKINNED LAZILY, and the dashboard with them.
        #
        # A category page costs ~20ms to re-skin and exactly one of the five
        # views is on screen at a time, so re-skinning all five made four
        # fifths of every theme switch work nobody could see. Each view's
        # own showEvent drains what it is owed (flush_pending_theme), and
        # Qt delivers that BEFORE the page's first paint — so a deferred
        # page is never SEEN in the old theme, it is only never computed
        # while nobody is looking at it.
        #
        # Deferred, not skipped: `_pending_theme` records what is owed, and
        # a page shown later applies it rather than inheriting the theme it
        # was built with.
        for view in self._themed_views():
            self._apply_view_theme(view, t)
        self.activity.apply_theme(t)
        self.toasts.apply_theme(t)
        self._set_status(self._status_state, self.status_text.fullText())

    def _themed_views(self):
        """The dashboard, every category page and the settings surface —
        the heavy views the stack pages between, and the only ones eligible
        for deferral. A view missing from this list would sit in the old
        palette until it was rebuilt."""
        return [self.welcome, *self.pages, self.settings_view]

    @staticmethod
    def _apply_view_theme(view, t: dict):
        """Re-skin `view` now if it is visible, or record the debt.

        The visibility test is isVisible(), which is False for every page
        the stack is not showing — that is the whole saving. A hidden page
        stores the tokens on `_pending_theme` and settles up in its own
        showEvent, both of which call flush_pending_theme.
        """
        if view.isVisible():
            view._pending_theme = None
            view.apply_theme(t)
        else:
            view._pending_theme = t

    def _toggle_theme_animated(self):
        """The rail's toggle: flip to the opposite of what is on screen."""
        self._crossfade(self.theme.toggle)

    def _on_theme_mode_chosen(self, mode: str):
        """The settings page's three-way choice.

        Routed through the same cross-fade as the rail's toggle, because a
        theme change is a theme change however it was asked for — and the
        view is told the result rather than assuming it, so a refused or
        unchanged mode cannot leave the pills lying.
        """
        if mode != self.theme.mode:
            self._crossfade(lambda: self.theme.set_mode(mode))
        self.settings_view.set_theme_mode(self.theme.mode)

    def _on_language_chosen(self, lang: str):
        """The settings page's language picker.

        No cross-fade: unlike a theme switch this repaints no colours, so
        the transition machinery _toggle_theme_animated/_on_theme_mode_
        chosen exists for does not apply here — labels and layout
        direction just update in place. The view is told the result
        rather than assuming it, mirroring _on_theme_mode_chosen.
        """
        self._language = lang
        prefs.set_language(lang)
        self._apply_language(lang)
        self.settings_view.set_language(lang)

    def _apply_language(self, lang: str):
        """Retranslates the sidebar's OWN chrome — the search doorway, the
        section label, the four module buttons, the Settings entry and
        the footer's tooltips — flips the sidebar's layout direction, and
        walks every persistent page (the dashboard, every module's own
        grid) so their already-built content retranslates too.

        v16 extends translation to the module buttons and their
        destination pages together, closing the gap v10.15 deliberately
        left open (see i18n.py's own note on that boundary, updated
        alongside this).

        TRUE RTL MIRRORING (v10.17.2): Arabic no longer just translates in
        place — the sidebar physically anchors to the RIGHT edge of the
        window, and every internal component (card grids, breadcrumb,
        header rows) mirrors with it. Two DIFFERENT Qt mechanisms do this,
        deliberately kept apart:

          self._body.setDirection() reorders _body's own two children
          (sidebar, content) WITHOUT touching any widget's own
          layoutDirection — verified empirically (see the scratch script
          this comment survived from): two buttons in a QHBoxLayout swap
          screen position under RightToLeft while both report
          layoutDirection() == LeftToRight unchanged. This is what moves
          the sidebar, and ONLY the sidebar.

          self._content.setLayoutDirection() cascades to every descendant
          that has not set its own direction explicitly — self.stack,
          self.welcome, every CategoryPage, every GlassCard within them —
          so Qt's own automatic BiDi handling reverses their QHBoxLayout/
          QGridLayout item order (a card's icon moves to the right of its
          title, not the left; a category's card grid fills right-to-
          left) and remaps Qt.AlignLeft-family flags to the visual edge
          Arabic readers expect. NavButton is EXEMPT by design (see its
          own set_rtl note on why it never reads isRightToLeft()), so
          this cascade reaching the sidebar's _nav_buttons is harmless.

          self.titlebar is reached by NEITHER: it is a sibling of body
          under root, not body's descendant, and TitleBar.__init__ pins
          its own layoutDirection to LeftToRight explicitly — Windows'
          own minimize/maximize/close cluster and the brand mark stay in
          their standard OS positions regardless of app language, which
          is what every native Windows app does.

          A few glyphs are literal characters, not layout, and do not
          flip from either mechanism — CategoryPage's own breadcrumb
          separator (see CategoryPage.retranslate) and
          _sync_sidebar_toggle's collapse/expand chevron (immediately
          below) are the two that needed an explicit RTL-aware choice.
        """
        rtl = i18n.is_rtl(lang)
        direction = (Qt.LayoutDirection.RightToLeft if rtl
                     else Qt.LayoutDirection.LeftToRight)
        self._sidebar.setLayoutDirection(direction)
        self._content.setLayoutDirection(direction)
        self._body.setDirection(
            QBoxLayout.Direction.RightToLeft if rtl
            else QBoxLayout.Direction.LeftToRight)

        self._sync_search_text()
        self._search_btn.setToolTip(i18n.tr("sidebar.search_tooltip", lang))
        self._section.setText(i18n.tr("sidebar.section", lang))
        for i, btn in enumerate(self._nav_buttons):
            btn.set_title(i18n.tr(f"sidebar.module.{CATEGORIES[i]['id']}", lang))
        self._settings_btn.set_title(i18n.tr("sidebar.settings", lang))
        self._sync_sidebar_toggle()

        for btn in (*self._nav_buttons, self._settings_btn):
            btn.set_rtl(rtl)

        # The activity drawer's own static chrome (Stop button tooltip,
        # pin label) — see ActivityDrawer.retranslate's own note on why
        # status_text/stop_btn's TEXT is handled here instead, from the
        # state main.py already tracks (_status_key; stop_btn's enabled
        # state distinguishes its two visible labels).
        self.activity.retranslate(lang)
        if self._status_key is not None:
            self._set_status(self._status_state, i18n.tr(self._status_key, lang))
        if self.stop_btn.isVisible():
            self.stop_btn.setText(i18n.tr(
                "activity.stop_btn" if self.stop_btn.isEnabled()
                else "activity.stop_btn.stopping", lang))

        # Both pages are built once and kept alive for the app's
        # lifetime — see WelcomePage.retranslate / CategoryPage.retranslate
        # for why a live switch cannot rely on fresh construction.
        self.welcome.retranslate(lang)
        for page in self.pages:
            page.retranslate(lang)

    def _sync_search_text(self):
        """The search doorway's visible text — considers language AND
        collapse state independently, so a caller changing either one
        does not have to know about the other. Collapsed shows the glyph
        alone (or, lacking a real icon font, just the fallback character);
        the tooltip already carries the full sentence regardless."""
        if self._sidebar_collapsed:
            text = "" if self._search_fluent else self._search_glyph
        else:
            search_text = i18n.tr("sidebar.search", self._language)
            text = (search_text if self._search_fluent
                    else f"{self._search_glyph}  {search_text}")
        self._search_btn.setText(text)

    def _sync_sidebar_toggle(self):
        """The toggle's own glyph and tooltip — points the direction the
        rail is about to MOVE (chevron_left "close this way" when
        expanded, chevron "open this way" when collapsed), and this is
        the one control in the rail whose meaning does not collapse away,
        so it keeps a real tooltip in both states rather than losing one
        the way the module buttons do.

        RTL FLIPS WHICH GLYPH MEANS WHICH (v10.17.2): the sidebar now
        anchors to the RIGHT edge under Arabic (see _apply_language), so
        "collapse" points right (toward the edge it is shrinking into)
        and "expand" points left (away from the edge, into the content) —
        the mirror image of the English pair, not the same two glyphs
        read the other way."""
        rtl = i18n.is_rtl(self._language)
        if rtl:
            key = "chevron_left" if self._sidebar_collapsed else "chevron"
        else:
            key = "chevron" if self._sidebar_collapsed else "chevron_left"
        glyph, fallback = TH.glyph(key)
        font = TH.icon_font(TH.ICON["micro"]) if glyph else None
        if font is not None:
            self._sidebar_toggle.setFont(font)
        self._sidebar_toggle.setText(glyph or fallback)
        tooltip_key = ("sidebar.expand_tooltip" if self._sidebar_collapsed
                       else "sidebar.collapse_tooltip")
        label = i18n.tr(tooltip_key, self._language)
        self._sidebar_toggle.setToolTip(label)
        self._sidebar_toggle.setAccessibleName(label)

    def _on_sidebar_toggle_clicked(self):
        self._sidebar_collapsed = not self._sidebar_collapsed
        prefs.set_sidebar_collapsed(self._sidebar_collapsed)
        self._apply_sidebar_collapsed(self._sidebar_collapsed)

    def _apply_sidebar_collapsed(self, collapsed: bool):
        """Expanded <-> compact: icons and text, or icons alone. An
        instant snap rather than an animated width tween — the crossfade
        machinery elsewhere in this file exists for colour transitions,
        and a resizing QFrame drags every layout inside it through
        several intermediate geometries a width animation would only
        multiply."""
        self._sidebar.setFixedWidth(
            self.SIDEBAR_WIDTH_COMPACT if collapsed
            else self.SIDEBAR_WIDTH_EXPANDED)
        self._section.setVisible(not collapsed)
        self._sync_search_text()
        self._sync_sidebar_toggle()
        for btn in (*self._nav_buttons, self._settings_btn):
            btn.set_compact(collapsed)

    def _crossfade(self, apply_change):
        """Run `apply_change` under a 160ms cross-fade: a snapshot of the
        old look sits on top and dissolves into the freshly re-skinned UI.
        One transient overlay + opacity effect — steady state stays
        effect-free per the animations.py doctrine."""
        snap = self._shell.grab()
        overlay = QLabel(self._shell)
        overlay.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        overlay.setPixmap(snap)
        overlay.setGeometry(self._shell.rect())
        overlay.show()
        overlay.raise_()

        apply_change()  # re-skins everything underneath, synchronously

        effect = QGraphicsOpacityEffect(overlay)
        overlay.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", overlay)
        anim.setDuration(160)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.setEasingCurve(EASE_INOUT)
        anim.finished.connect(overlay.deleteLater)
        anim.start()

    def _set_status(self, state: str, text: str | None = None):
        """state: ready | busy | ok | err — colors come from live tokens.
        The dot itself breathes only while busy — see widgets.StatusDot."""
        self._status_state = state
        # Every busy/idle transition in the app passes through here, which
        # is why the shutdown block is driven from this line rather than
        # from the four task/playbook entry points separately.
        self._sync_shutdown_block()
        t = self.theme.t
        color = {"ready": t["ok"], "busy": t["warn"],
                 "ok": t["ok"], "err": t["err"]}[state]
        self.status_dot.set_color(color)
        if state == "busy":
            self.status_dot.start_pulse()
        else:
            self.status_dot.stop_pulse()
        if text is not None:
            # The rail's status line elides (widgets.ElidedCaption), so the
            # untruncated sentence has to live somewhere — a squeezed rail
            # otherwise reports "Executing: Remove Pre-installed Blo…" with
            # no way to read the rest.
            self.status_text.setFullText(text)
            self.status_text.setToolTip(text)

    def _set_canonical_status(self, state: str, key: str):
        """Same as _set_status, but `text` is one of Pulse's own canonical
        strings rather than a dynamic phase/task name — _apply_language
        re-runs this from the remembered key on a live language switch.
        _set_status itself never touches _status_key: a caller passing
        dynamic text (a backend phase line, a catalog item's title) must
        clear it explicitly, so a THEME switch's re-apply of the text
        already on screen (_apply_theme -> _set_status) never has to know
        which kind of text that is."""
        self._set_status(state, i18n.tr(key, self._language))
        self._status_key = key

    # ============================================================
    #  NAVIGATION (cascade on category open, fade on home)
    # ============================================================
    def go_home(self):
        self._select_nav(None)
        # The dashboard carries its own masthead lockup, so the chrome's is
        # a duplicate there and only there — see TitleBar.set_brand_visible.
        self.titlebar.set_brand_visible(False)
        if self.stack.currentIndex() != 0:
            self.cascade.stop()
            # The fade puts a QGraphicsOpacityEffect on the whole page for
            # its duration, which routes every frame through an offscreen
            # buffer (~13.8 ms a frame against ~10.0 plain). Keeping the
            # ambient wash out of that window is the difference between a
            # smooth 150 ms fade and a fade that drops frames.
            self.stack.setCurrentIndex(0)
            self.fader.fade_in(self.welcome, rise_px=10)

    def open_category(self, index: int):
        """Switch to a module. INSTANT for any page already seen.

        The pages are all built up front and live in the QStackedWidget, so
        the switch itself is just a raise: measured at 1.7 ms median, warm,
        on the densest module. Every other millisecond of the old ~500 ms
        switch was the entrance animation withholding cards that were
        already laid out and painted (see animations.CASCADE_BUDGET_MS for
        the arithmetic).

        So the entrance is now what it was always meant to be — a FIRST
        IMPRESSION, not a toll. A module you have already opened comes back
        the way a stacked page should: immediately, at the scroll position
        and filter you left it on. Re-running a staggered reveal on a page
        the user has already read is pure latency dressed as polish, and it
        is what made the four modules feel heavy to move between.
        """
        self._select_nav(index)
        # Off the dashboard there is no masthead, so the bar is the only
        # thing naming the app: the lockup comes back.
        self.titlebar.set_brand_visible(True)
        page = self.pages[index]
        if self.stack.currentWidget() is page:
            return
        self.cascade.stop()
        # Hand the GUI thread to the transition. The ambient wash forces a
        # full-window repaint through every translucent surface above it
        # (~18.5 ms, of which the card grid is ~10.9), and landing one on
        # top of the switch's own repaint is a visible hitch — see
        # AmbientGlow.defer. Covers the instant path too: that still
        # repaints the entire content column.
        self.stack.setCurrentIndex(index + 1)
        if index in self._revealed:
            return
        self._revealed.add(index)
        # let the layout place the cards, then run the staggered entrance
        QTimer.singleShot(0, lambda p=page: self.cascade.play(*p.entrance_waves()))

    def _select_nav(self, index: int | None):
        for i, btn in enumerate(self._nav_buttons):
            btn.set_selected(i == index)
        # Settings is a destination but not a module, so it is cleared here
        # and lit by open_settings — exactly one rail entry may ever look
        # like the place you are.
        self._settings_btn.set_selected(False)

    def open_settings(self):
        """Open the preferences surface.

        No cascade and no `_revealed` bookkeeping: those exist to give a
        module's card GRID a first-impression entrance, and this page is
        three grouped panels. It re-reads the restore points on the way in
        only if it has never read them — see _refresh_restore_points.
        """
        self._select_nav(None)
        self._settings_btn.set_selected(True)
        self.titlebar.set_brand_visible(True)
        if self.stack.currentWidget() is not self.settings_view:
            self.cascade.stop()
            self.stack.setCurrentWidget(self.settings_view)
        self._refresh_restore_points()

    # ============================================================
    #  APPLIED-STATE PROBE (read-only, background)
    # ============================================================
    def _refresh_tweak_state(self):
        """Ask the backend which readable tweaks are currently in effect and
        badge the matching cards.

        Runs on its OWN thread, entirely outside the single-task pipeline:
        it is read-only (see backend 11-StateProbe.ps1), so it must never
        occupy the "one task at a time" slot, block a real operation, or
        show up in the live console. Deliberately NOT cached to disk — the
        user can change any of these settings outside Pulse, so the honest
        answer is always the one the system gives right now.
        """
        # A CLOSING WINDOW STARTS NOTHING. See the note on _shutting_down:
        # this method is reached from timers armed up to 600ms earlier, so
        # "is the window still there?" cannot be assumed from having been
        # called at all.
        if self._shutting_down or not self.ps1_path:
            return
        # A SECOND REQUEST IS REMEMBERED, NOT DISCARDED.
        #
        # This used to `return` when a probe was already in flight, which
        # reads as harmless de-duplication and is not: the two callers that
        # matter both fire 400ms after a task finishes, and a probe takes
        # ~1 second (measured: 0.91-0.99s for GetTweakState). So any task
        # completing within roughly a second of a previous refresh had its
        # own refresh dropped — permanently, because nothing re-ran it.
        #
        # The card then kept its PRE-ACTION badge until some later,
        # unrelated action happened to schedule another probe. "Dark Mode:
        # not applied" sitting under a Dark Mode task that had just
        # succeeded is precisely the false state this probe exists to
        # prevent, and it was most likely exactly where it hurt most: two
        # quick tweaks in a row, or a first action taken while the startup
        # probe (armed at 600ms) was still running.
        #
        # Coalescing rather than queueing is deliberate — the probe reads
        # whole-system state, so one run after the last change answers for
        # all of them; what matters is only that a run STARTS after the
        # final change, never how many were asked for.
        if self._probe_thread is not None:
            self._probe_pending = True
            return
        self._probe_pending = False
        thread = QThread(self)
        worker = PowerShellTask(self.ps1_path, "GetTweakState", timeout=90)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._on_tweak_state)
        # A probe failure is genuinely unimportant: cards simply stay
        # un-badged. It must never toast or change the status line.
        for signal in (worker.finished, worker.failed, worker.cancelled):
            signal.connect(thread.quit)
        thread.finished.connect(self._on_probe_thread_finished)
        self._probe_thread = thread
        self._probe_worker = worker
        thread.start()

    @staticmethod
    def _badge_verdict(task: str | None, verdict) -> str | None:
        """Badge policy for one ONE-SHOT card. "applied" and "mixed" always
        show; "default" shows ONLY on the two-way toggle cards
        (_REVERT_TASKS), where "at Windows defaults" answers a question the
        card genuinely poses — on a removal card ("Remove Edge") a DEFAULT
        badge would just be noise restating that Edge exists. Legacy
        booleans from an older backend normalise so a version-skewed probe
        stays honest."""
        if verdict is True:
            verdict = "applied"
        elif verdict is False:
            verdict = "default"
        if verdict == "default" and task not in _REVERT_TASKS:
            return None
        return verdict if verdict in ("applied", "mixed", "default") else None

    def _card_badge(self, item: dict, history: dict) -> str | None:
        """THE badge decision for any card — one function so the two inputs
        (the state probe and the run history) can never fight over the same
        chip, which is what would happen if _on_tweak_state and
        _refresh_task_history each wrote it.

        A ROUTINE task takes the history branch and never the probe: a
        cache clean has no durable state to read, so "APPLIED" was a
        category error — it was run, and then time passed. It badges ACTION
        DUE once its interval has elapsed (or if it has never run), and
        otherwise nothing, leaving its "Ran 3d ago" caption to say when.
        """
        interval = recurring_days(item)
        task = item.get("task")
        if interval is not None:
            entry = history.get(task)
            last = float(entry.get("last_ts", 0.0)) if entry else 0.0
            if not last:
                return "due"
            return "due" if (time.time() - last) / 86400.0 >= interval else None
        return self._badge_verdict(task, self._tweak_state.get(task))

    def _refresh_card_badges(self):
        """Re-decide every card's badge from the current probe state and
        run history. Called by both producers, so whichever lands last
        renders the same answer.

        It also reports the DASHBOARD'S PENDING-ACTION COUNT, and doing it
        here rather than anywhere else is the whole point: this method is
        the single place the state probe and the run history are
        reconciled into a badge, so a count derived from the same pass
        cannot drift from the ACTION DUE chips the cards are wearing. A
        second traversal computing the same answer independently is
        exactly how two surfaces come to disagree about one fact.
        """
        history = prefs.task_history()
        due = recurring = 0
        for page in self.pages:
            for card in page.cards:
                badge = self._card_badge(card.item, history)
                card.set_applied(badge)
                # Only RECURRING operations can be "due" — a one-shot tweak
                # is applied or it is not, and counting those as pending
                # would report a permanent backlog nobody can clear.
                if recurring_days(card.item) is not None:
                    recurring += 1
                    due += badge == "due"
        for card in self.welcome.action_cards():
            card.set_applied(self._card_badge(card.item, history))
        self.welcome.set_pending_actions(due, recurring)
        for page in self.pages:
            page.refresh_filter()
        # A checkpoint taken from the settings page changes what that page
        # reports, and this runs after every task completes — so the panel
        # is refreshed exactly when it is both stale AND on screen.
        if self.stack.currentWidget() is self.settings_view:
            self._refresh_restore_points(force=True)

    def _on_tweak_state(self, result: TaskResult):
        state = result.data if isinstance(result.data, dict) else None
        if not state:
            return
        self._tweak_state = state
        self._refresh_card_badges()

    def _on_probe_thread_finished(self):
        if self._probe_worker is not None:
            self._probe_worker.deleteLater()
            self._probe_worker = None
        if self._probe_thread is not None:
            self._probe_thread.deleteLater()
            self._probe_thread = None
        # Serve whatever arrived while this one was running. singleShot(0)
        # rather than a direct call: this runs from the thread's own
        # `finished` signal, with the QThread mid-deleteLater, and starting
        # its replacement from inside that handler is how a
        # "QThread: Destroyed while thread is still running" abort gets
        # written. Deferring puts it back on a clean event-loop turn.
        if self._probe_pending and not self._shutting_down:
            self._probe_pending = False
            QTimer.singleShot(0, self._refresh_tweak_state)

    # ============================================================
    #  SELF-UPDATE (v10.3) — ONE manual entry point (Settings' "Check for
    #  Updates" button, via update_check_requested) plus one silent
    #  background check on launch. v16 removed the two chrome-level entry
    #  points this used to have (the sidebar footer's identity line and
    #  the UpdateBadge above it) — Settings is now the only place a user
    #  reaches this from. This is updater.py's ONLY GUI call site:
    #  everything else (download/verify progress, the SHA-256 hand-off)
    #  lives in SelfUpdateDialog, which this only opens.
    # ============================================================
    def _on_update_check_requested(self):
        if self._update_check_thread is not None:
            return   # a check is already in flight
        if self._pending_update is not None:
            self._open_update_dialog(self._pending_update)
            return
        self.toasts.show("info", "Checking for updates…", 2000)
        self._check_for_updates(silent=False)

    def _check_for_updates(self, silent: bool):
        # A CLOSING WINDOW STARTS NOTHING — the third entry point that
        # needs saying so, and they are all the same shape: a QTimer armed
        # during __init__ (2500ms here, 600ms for the applied-state probe)
        # firing into a window the user closed in the meantime. This one
        # touches settings_view on its first line and then starts a
        # QThread, so unguarded it produced both halves of the failure: a
        # printed `libshiboken: Internal C++ object (SettingsView) already
        # deleted`, and a live thread on an object about to be destroyed.
        if self._shutting_down or self._update_check_thread is not None:
            return
        # `silent` travels on self and the slot below is a BOUND METHOD.
        # Both halves of that are the thread-affinity contract, not style.
        #
        # A signal connected to a bare `lambda` gives Qt no QObject
        # receiver to resolve a thread affinity from, so PySide falls back
        # to the SENDER's thread and invokes it directly. `worker` is
        # moveToThread()'d, so binding `silent` into a lambda here ran
        # _on_update_checked ON THE WORKER THREAD, where it mutated the
        # footer label, built a Toast and constructed + exec()'d a modal
        # dialog. That dialog's backdrop capture (widgets._capture_backdrop
        # -> QWidget.grab()) RENDERS, and rendering from a non-GUI thread
        # deadlocks against the GUI thread: the app hung hard ("Python is
        # not responding") with the "Checking for updates…" toast frozen
        # mid-flight — frozen precisely because that toast's own timers had
        # been given worker-thread affinity and had no loop to drive them.
        #
        # A bound method of this window resolves to the GUI thread, so
        # AutoConnection queues it correctly. It is exactly what every
        # other worker in this app connects (see _refresh_tweak_state);
        # this was the one place that reached for a lambda instead.
        #
        # Only one check is ever in flight (guarded above), and both the
        # write here and the read in the slot happen on the GUI thread, so
        # the companion field cannot race or desync from its request.
        self._update_check_silent = silent
        self.settings_view.set_update_state("checking", "Checking for updates…")
        thread = QThread(self)
        worker = SelfUpdateCheckWorker(version.VERSION, version.CHANNEL)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._on_update_checked)
        worker.finished.connect(thread.quit)
        thread.finished.connect(self._on_update_check_thread_finished)
        self._update_check_thread = thread
        self._update_check_worker = worker
        thread.start()

    def _on_update_check_thread_finished(self):
        if self._update_check_worker is not None:
            self._update_check_worker.deleteLater()
            self._update_check_worker = None
        if self._update_check_thread is not None:
            self._update_check_thread.deleteLater()
            self._update_check_thread = None

    def _on_update_checked(self, update):
        """GUI-THREAD ONLY. Connected as a bound method precisely so Qt
        queues it here rather than running it on the check worker's thread
        — see the note in _check_for_updates. Everything below touches
        widgets, so this running anywhere else is the freeze bug.

        AND ONLY IF THERE IS STILL A WINDOW TO PAINT. The check is a
        urllib GET whose only brake is its own timeout (5s connect, 10s
        read), so it routinely outlives a window closed shortly after
        launch. Every line below then addresses a widget whose C++ side is
        gone: measured, `libshiboken: Internal C++ object (SettingsView)
        already deleted`. It surfaces as a printed RuntimeError today
        because Qt delivers this on the GUI thread — on a worker thread the
        same shape aborts the process, which is exactly what the probe
        timer was doing two methods up.
        """
        if self._shutting_down:
            return
        silent = self._update_check_silent
        self._pending_update = update
        if update is None:
            self.settings_view.set_update_state(
                "current", f"Pulse v{version.VERSION} is the latest release. "
                           "Click to check again.")
            if not silent:
                self.toasts.show(
                    "success", f"You're up to date — v{version.VERSION}.", 3500)
            return
        # Settings says so even for a silent check — a toast alone
        # disappears; Settings' Updates section is where the answer stays
        # findable (v16 — previously this was the sidebar footer's own
        # UpdateBadge, a toned AA-at-rest chip; that surface is gone and
        # Settings is now the one place this state lives).
        self.settings_view.set_update_state(
            "available", f"Pulse v{update.version} is available — "
                         "click to install.")
        if silent:
            self.toasts.show(
                "info",
                f"Pulse v{update.version} is available — click "
                "Check for Updates in Settings to install.", 6000)
        else:
            # Deferred one turn rather than opened inline. This slot runs
            # while worker.finished is still being delivered: thread.quit
            # is queued behind it, so the check thread has not unwound yet.
            # exec()ing here would spin a nested event loop at that moment,
            # holding the finished check thread open for as long as the
            # modal is up — while the modal starts a SECOND worker thread
            # of its own for the download. One turn later the check thread
            # has fully settled and the two lifecycles never overlap.
            QTimer.singleShot(0, self._open_pending_update)

    def _open_pending_update(self):
        """Deferred manual-path entry point — see _on_update_checked."""
        if self._pending_update is not None:
            self._open_update_dialog(self._pending_update)

    def _open_update_dialog(self, update):
        dialog = SelfUpdateDialog(self, self.theme.t, update, lang=self._language)
        if dialog.exec() != QDialog.DialogCode.Accepted or not dialog.installer_path:
            return
        if self._busy():
            self.toasts.show(
                "info", "Wait for the current operation to finish before "
                        "restarting to update.", 4000)
            return
        try:
            updater.apply(dialog.installer_path)
        except updater.UpdateError as exc:
            self.toasts.show("error", f"Could not start the installer: {exc}", 6000)
            return
        self.toasts.show("success", "Installing update — Pulse will restart…", 2000)
        QTimer.singleShot(400, QApplication.instance().quit)

    # ============================================================
    #  PER-TASK RUN HISTORY (v10.1) — "Ran 3d ago · ~2m" on the card
    # ============================================================
    def _refresh_task_history(self):
        """Push the stored history onto every card. Mirrors the shape of
        _on_tweak_state deliberately: both answer "what do we know about
        this card?" and both must reach the dashboard's action cards as
        well as the category pages."""
        history = prefs.task_history()
        for page in self.pages:
            for card in page.cards:
                card.set_history(history.get(card.item.get("task")))
        for card in self.welcome.action_cards():
            card.set_history(history.get(card.item.get("task")))
        # A routine task's badge IS a function of its history, so the two
        # must be pushed together — running a cache clean has to clear its
        # ACTION DUE chip in the same pass that updates its caption.
        self._refresh_card_badges()

    def _record_task_history(self, outcome: str):
        """Fold the run that just settled into its task's history.

        Timed from _start_task rather than from the worker, so the figure
        is the WALL CLOCK the user actually waited — including the module
        load and process spawn that a backend-side timer would miss. That
        is the number a "typically ~2m" hint has to describe to be useful.
        """
        item = self._running_item
        if item is None or self._run_started_at is None:
            return
        elapsed_ms = (time.monotonic() - self._run_started_at) * 1000.0
        self._run_started_at = None
        prefs.record_task_run(item.get("task", ""), elapsed_ms, outcome)
        self._refresh_task_history()

    def _open_health_report(self):
        """Read-only, so it deliberately does NOT take the shell's task
        slot — a report can be pulled while nothing else is happening or
        alongside an idle window, and it never mutates anything."""
        if not self.ps1_path:
            self.toasts.show("error", f"{PS1_FILENAME} not found — engine unavailable.", 5000)
            return
        self._exec_dialog(HealthReportDialog(self, self.ps1_path, self.theme.t))

    def _open_activation_status(self):
        """Read-only licence report — same reasoning as the health report:
        it never mutates anything, so it does not take the shell's task
        slot, and it needs no elevation because every property the backend
        probe reads is available to a standard user."""
        if not self.ps1_path:
            self.toasts.show("error", f"{PS1_FILENAME} not found — engine unavailable.", 5000)
            return
        self._exec_dialog(ActivationStatusDialog(self, self.ps1_path, self.theme.t,
                                                 lang=self._language))

    # ============================================================
    #  PLAYBOOKS (v10.3)
    # ============================================================
    # ============================================================
    #  READ-ONLY READERS (settings surface)
    # ============================================================
    def _run_reader(self, task: str, on_result, on_failed=None,
                    timeout: int = 120):
        """Run a READ-ONLY task off the single-task pipeline.

        The applied-state probe's shape, for the probe's reason: these read
        and never write, so they must not occupy the "one task at a time"
        slot, block a real operation, or narrate themselves in the live
        console. One at a time, because the two callers are a page opening
        and a button press — neither benefits from overlapping reads, and a
        single slot is what _settle_background_threads can join.
        """
        if self._shutting_down or not self.ps1_path:
            return False
        if self._reader_thread is not None:
            return False
        thread = QThread(self)
        worker = PowerShellTask(self.ps1_path, task, timeout=timeout)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(on_result)
        if on_failed is not None:
            worker.failed.connect(on_failed)
        for signal in (worker.finished, worker.failed, worker.cancelled):
            signal.connect(thread.quit)
        thread.finished.connect(self._on_reader_thread_finished)
        self._reader_thread, self._reader_worker = thread, worker
        thread.start()
        return True

    def _on_reader_thread_finished(self):
        if self._reader_worker is not None:
            self._reader_worker.deleteLater()
            self._reader_worker = None
        if self._reader_thread is not None:
            self._reader_thread.deleteLater()
            self._reader_thread = None

    # ============================================================
    #  SETTINGS SURFACE (v10.14)
    # ============================================================
    def _refresh_restore_points(self, force: bool = False):
        """Read this PC's checkpoints, once per session unless forced.

        Get-ComputerRestorePoint is slow and the answer only changes when a
        checkpoint is taken, so the page does not pay for it on every
        visit — it pays on the first, and again after anything creates one.
        """
        if self._restore_report is not None and not force:
            self.settings_view.set_restore_points(self._restore_report)
            return
        self._run_reader("RestorePoints", self._on_restore_points,
                         on_failed=self._on_restore_points_failed, timeout=180)

    def _on_restore_points(self, result: TaskResult):
        report = result.data if isinstance(result.data, dict) else None
        if report is None:
            self._on_restore_points_failed("")
            return
        self._restore_report = report
        self.settings_view.set_restore_points(report)

    def _on_restore_points_failed(self, _message: str = ""):
        # Reported as "protection could not be read" rather than left
        # saying "checking…" forever, which would be a spinner that never
        # resolves.
        report = {"available": False, "enabled": False, "count": 0, "points": []}
        self._restore_report = report
        self.settings_view.set_restore_points(report)

    def _create_restore_point(self):
        """Through the ordinary pipeline, card and all.

        request_task owns the elevation pre-check, the confirm sheet and
        the live console; reaching past it would give this one button a
        private, quieter version of an operation the rest of the app runs
        loudly.
        """
        item, _accent = find_action_anywhere("CreateRestorePoint")
        if item is None:
            self.toasts.show("error", "This build has no Create Restore Point "
                                      "action to run.", 5000)
            return
        self.request_task(dict(item))

    def _export_setup(self):
        """Write this PC's configuration to a portable profile.

        THE APP LIST IS READ FIRST, and that read is why this is not
        instant: "what did this machine have installed" is a question only
        the engine can answer (CatalogInventory, one `winget list`). The
        tweak state is already in hand from the applied-state probe.
        """
        if self._reader_thread is not None:
            self.toasts.show("info", "Still reading this PC — try again in a "
                                     "moment.", 3000)
            return
        started = self._run_reader(
            "CatalogInventory", self._on_export_inventory,
            on_failed=self._on_export_inventory_failed, timeout=300)
        if started:
            self.toasts.show("info", "Reading which catalogued apps are "
                                     "installed…", 3000)
        else:
            # No engine: the tweaks alone are still a profile worth having.
            self._write_setup_profile([])

    def _on_export_inventory(self, result: TaskResult):
        data = result.data if isinstance(result.data, dict) else {}
        installed = [str(row.get("id") or "")
                     for row in (data.get("installed") or [])
                     if isinstance(row, dict)]
        self._write_setup_profile([app_id for app_id in installed if app_id])

    def _on_export_inventory_failed(self, _message: str = ""):
        self._write_setup_profile([])

    def _write_setup_profile(self, app_ids: list):
        document = playbooks.build_setup_profile(
            self._tweak_state, app_ids, machine=os.environ.get("COMPUTERNAME", ""))
        suggested = os.path.join(resources.desktop_dir(),
                                 f"pulse-setup{playbooks.SETUP_SUFFIX}")
        path, _selected = QFileDialog.getSaveFileName(
            self, "Export Setup", suggested,
            f"Pulse setup (*{playbooks.SETUP_SUFFIX});;All files (*)")
        if not path:
            return
        try:
            written = playbooks.write_setup_profile(path, document)
        except (playbooks.PlaybookError, OSError) as exc:
            self.toasts.show("error", f"Could not write the profile: {exc}", 8000)
            return
        self.toasts.show(
            "ok", f"Exported {len(written)} step(s) to "
                  f"{os.path.basename(path)}.", 5000)

    def _import_setup(self):
        """Load a profile and run it — as a playbook, because it is one.

        No separate importer: read_setup_profile validates against the live
        catalog and _start_playbook applies it with the admin gate, the
        step-by-step reporting and the stop button every playbook gets.
        """
        path, _selected = QFileDialog.getOpenFileName(
            self, "Import & Apply Setup", "",
            f"Pulse setup (*{playbooks.SETUP_SUFFIX});;Playbooks (*.json)")
        if not path:
            return
        try:
            playbook = playbooks.read_setup_profile(path)
        except playbooks.PlaybookError as exc:
            self.toasts.show("error", str(exc), 9000)
            return
        self._start_playbook(playbook, dry_run=False)

    def _open_playbooks(self):
        """Browse -> preview/run -> watch, all in one dialog.

        The runner drives the SAME dialog that was used to pick the
        playbook (enter_run_mode), so nothing re-layouts under the cursor
        at the moment the run begins.
        """
        if not self.ps1_path:
            self.toasts.show("error", f"{PS1_FILENAME} not found — engine unavailable.", 5000)
            return
        if self._busy():
            self.toasts.show("info", "Something is already running — please wait.", 3000)
            return

        playbooks, errors = load_playbooks()
        dialog = PlaybookDialog(self, playbooks, errors, self.theme.t, self.is_admin,
                                lang=self._language)
        if self._exec_dialog(dialog) != QDialog.DialogCode.Accepted:
            return
        if dialog.chosen is None:
            return
        self._start_playbook(dialog.chosen, dialog.dry_run)

    def _start_playbook(self, playbook, dry_run: bool):
        """Run `playbook` in a fresh dialog left in run mode.

        A real (non-preview) run of an admin-gated playbook is gated up
        front rather than allowed to fail on step 1: every shipped
        playbook opens with Create Restore Point, so an unelevated session
        would halt immediately having done nothing. Preview is exempt —
        simulating what WOULD need elevation is exactly the question
        preview answers.
        """
        if not dry_run and playbook.needs_admin and not self.is_admin:
            item = {"icon": playbook.icon, "title": playbook.name,
                    "desc": i18n.tr("playbook.needs_admin_desc", self._language)}
            if self._exec_dialog(
                    ElevatePromptDialog(self, item, self.theme.t,
                                       lang=self._language)) == QDialog.DialogCode.Accepted:
                self._relaunch_as_admin()
            return

        dialog = PlaybookDialog(self, [playbook], [], self.theme.t, self.is_admin,
                                lang=self._language)
        runner = PlaybookRunner(self.ps1_path, playbook, dry_run=dry_run, parent=self)
        self._playbook_runner = runner
        self._playbook_dialog = dialog

        dialog.enter_run_mode(dry_run)
        dialog.stop_requested.connect(runner.cancel)
        runner.step_started.connect(
            lambda i: dialog.mark_step(i, "running", "running…"))
        runner.step_output.connect(self.console.put_line)
        runner.step_finished.connect(
            lambda i, res: dialog.mark_step(i, res.outcome, res.message))
        runner.finished.connect(
            lambda run: self._on_playbook_finished(run, dialog))

        self.activity.set_running(True)
        self.console.clear_console()
        self.state_pill.set_state("running")
        self._status_key = None   # dynamic: the playbook's own name
        self._set_status("busy", f"Playbook: {playbook.name} …")
        QTimer.singleShot(0, runner.start)
        dialog.exec()

    def _on_playbook_finished(self, run, dialog):
        self._playbook_runner = None
        self._playbook_dialog = None

        # The run can settle AFTER the window began closing (closeEvent
        # cancels the runner, and the cancellation arrives here a moment
        # later), by which point Qt may already have destroyed the dialog
        # and the shell's widgets. Reporting into a torn-down UI is not
        # worth an exception on the way out.
        try:
            self._report_playbook_result(run, dialog)
        except RuntimeError:
            pass

    def _report_playbook_result(self, run, dialog):
        prefix = "[DRY-RUN] " if run.dry_run else ""
        seconds = run.duration_ms / 1000.0
        if run.cancelled:
            summary = f"{prefix}Stopped after {run.succeeded} of {len(run.playbook)} steps."
            kind = "warn"
        elif run.halted_on is not None:
            step = run.playbook.steps[run.halted_on]
            summary = (f"{prefix}Halted at step {run.halted_on + 1} "
                       f"({step.title}). {run.succeeded} step(s) completed.")
            kind = "error"
        else:
            summary = (f"{prefix}{run.succeeded} of {len(run.playbook)} steps "
                       f"completed in {seconds:.0f}s.")
            if run.failed:
                summary += f" {run.failed} optional step(s) failed."
            kind = "warn" if run.failed else "ok"

        dialog.set_status(summary, kind)
        dialog.enter_done_mode()
        self.toasts.show(
            {"ok": "success", "warn": "warn", "error": "error"}[kind], summary, 7000)
        self._set_canonical_status(
            "ok" if kind != "error" else "err", "activity.status.ready")
        self.state_pill.set_state("ok" if kind != "error" else "err")
        self.activity.set_running(False)
        # A playbook changes several probed settings at once.
        QTimer.singleShot(400, self._refresh_tweak_state)
        self._refresh_task_history()

    # ============================================================
    #  KEYBOARD LAYER (v10)
    # ============================================================
    # Before v10 the app had exactly two shortcuts (Escape, Ctrl+K) and the
    # card grid could not be reached from the keyboard at all. The table
    # below is the single source of truth for both the bindings and the
    # help sheet, so a shortcut can never exist without being documented.
    SHORTCUTS = [
        ("Ctrl+K  or  Ctrl+F", "Search everything"),
        ("/",             "Search this module's cards"),
        ("Ctrl+Shift+F",  "Filter this module by status"),
        ("Ctrl+H",        "Go to the dashboard"),
        ("Ctrl+1 … 4",    "Jump to a module"),
        ("Ctrl+\\",       "Show / hide live output"),
        # THE TAB ROW WAS MISSING, and it was the one row a keyboard user
        # needs FIRST. Arrow keys move within the card grid; Tab is what
        # gets you to the grid, and out of it again to the sidebar, the
        # search doorway and the status rail. Documenting only the arrows
        # described the second half of a journey whose first half the
        # sheet never mentioned.
        ("Tab / Shift+Tab", "Move between sections — search, sidebar, cards"),
        ("↑ ↓ ← →",       "Move between cards in the grid"),
        ("Enter / Space", "Run the focused card"),
        ("Esc",           "Back to the dashboard"),
        ("F1  or  ?",     "This shortcut sheet"),
    ]

    def _install_shortcuts(self):
        def bind(sequence, slot):
            QShortcut(QKeySequence(sequence), self, activated=slot)

        bind(Qt.Key.Key_Escape, self.go_home)
        bind("Ctrl+K", self._open_command_palette)
        bind("Ctrl+H", self.go_home)
        # v1.0: the "find" keys now open the ONE search the app has. The
        # page-level control they used to focus is a status filter, not a
        # search, so it moves to its own binding rather than quietly
        # answering a keypress the user meant for text search.
        bind("Ctrl+F", self._open_command_palette)
        bind("Ctrl+Shift+F", self._focus_page_filter)
        # v1.1: the page-local instant filter's own key — deliberately
        # NOT Ctrl+F (see that binding's own comment for why that one
        # stays pointed at the palette). "/" is unclaimed and is the
        # convention this exact split already uses elsewhere (GitHub,
        # Slack, Notion): a bare key for "search what I'm looking at",
        # a modifier chord for "search everything, from anywhere". Safe
        # as a bare WindowShortcut on the same grounds "?" two lines
        # below already relies on: a focused QLineEdit claims an
        # ordinary text key via ShortcutOverride before it ever reaches
        # the shortcut map, so typing "/" into any field — including
        # this one, mid-query — inserts the character instead of
        # re-triggering the focus jump.
        bind("/", self._focus_page_search)
        bind("Ctrl+\\", self.activity.toggle_pinned)
        bind("F1", self._open_shortcut_sheet)
        bind("?", self._open_shortcut_sheet)
        for i in range(len(CATEGORIES)):
            bind(f"Ctrl+{i + 1}", lambda idx=i: self.open_category(idx))

    def _focus_page_filter(self):
        """Ctrl+Shift+F on a module page opens its status filter; on the
        dashboard, which has no filter, it falls back to the command
        palette so the key never does nothing."""
        page = self.stack.currentWidget()
        if isinstance(page, CategoryPage):
            page.focus_filter()
        else:
            self._open_command_palette()

    def _focus_page_search(self):
        """"/" on a module page focuses its instant filter; anywhere else
        (the dashboard, Settings) there is no page-local search to focus,
        so this falls through to the one search that always exists —
        same "never does nothing" rule _focus_page_filter follows."""
        page = self.stack.currentWidget()
        if isinstance(page, CategoryPage):
            page.focus_search()
        else:
            self._open_command_palette()

    def _open_shortcut_sheet(self):
        self._exec_dialog(ShortcutSheetDialog(self, self.theme.t, self.SHORTCUTS,
                                               lang=self._language))

    # ============================================================
    #  COMMAND PALETTE (Ctrl+K)
    # ============================================================
    def _open_command_palette(self):
        # iter_leaf_items() expands hub containers so a sub-action (e.g.
        # "Microsoft Office Suite", tucked inside the Browsers & Daily Apps
        # hub) stays searchable even though its category page now shows
        # only the hub card.
        entries = list(iter_leaf_items())
        palette = CommandPalette(self, self.theme.t, entries, lang=self._language)
        # Top-anchored VS Code / Slack quick-launcher placement comes from
        # _present_dialog(anchor="top") in the palette's own showEvent.
        if (self._exec_dialog(palette) == QDialog.DialogCode.Accepted
                and palette.chosen_item is not None):
            self.request_task(palette.chosen_item, None)

    # ============================================================
    #  MODAL PRESENTATION
    # ============================================================
    def _exec_dialog(self, dialog) -> int:
        """exec() any Pulse dialog, then let it go.

        The dialog itself (PulseDialog) sizes to the shell body and paints
        its own scrim backdrop in showEvent — see widgets._present_dialog —
        so the card grid / console underneath is fully masked and a click
        on the backdrop dismisses the dialog, with no separate scrim widget
        to coordinate here.

        THE deleteLater IS THE POINT OF THIS BEING A FUNNEL. Every modal in
        the app is built as `SomeDialog(self, ...)` — parented to the
        window — and then dropped on the floor when the local goes out of
        scope. A parented QWidget does not care: the C++ object belongs to
        PulseApp and lives until PulseApp does, so each modal survived
        until the app was closed.
        Measured: ten Ctrl+K presses left ten live CommandPalettes holding
        120 list rows and 970 child QObjects between them, and every one of
        the twenty-two call sites through here had the same shape. The
        palette is the app's primary navigation surface, so "dozens per
        session" is the ordinary case rather than the pathological one.

        Deferred deletion is what makes this safe to do here rather than at
        each call site: deleteLater posts a DeferredDelete event for the
        next event-loop turn, while every caller reads what it needs
        (`palette.chosen_item`, `dialog.selected_ids`, `wizard.result`)
        synchronously on the line after this returns. The object is fully
        alive for all of them.

        The one modal NOT covered is the playbook's run-mode dialog, which
        deliberately calls dialog.exec() itself: it is wired to a runner's
        signals that can still arrive after exec() returns, so its lifetime
        belongs to the run rather than to this call.
        """
        try:
            return dialog.exec()
        finally:
            dialog.deleteLater()

    # ============================================================
    #  HUB NAVIGATION — a primary card's drill-down landing screen
    # ============================================================
    def _open_hub(self, hub: dict):
        """A hub with exactly one real action skips the landing screen
        entirely (nothing to choose between) and runs it directly — the
        Developer & University Hub and Gaming & Launchers cards behave
        exactly as they did before Software Management collapsed to 4
        primary cards. A hub with several sub-actions opens HubDialog."""
        sub_items = hub_items(hub)
        if len(sub_items) == 1:
            self.request_task(sub_items[0], None)
            return
        dialog = HubDialog(self, hub, self.theme.t, lang=self._language)
        if (self._exec_dialog(dialog) == QDialog.DialogCode.Accepted
                and dialog.chosen_item is not None):
            self.request_task(dialog.chosen_item, None)

    # ============================================================
    #  TASK PIPELINE
    # ============================================================
    def request_task(self, item: dict, card: GlassCard | None = None):
        if item.get("hub"):
            self._open_hub(item)
            return
        task = item["task"]

        if task.startswith("@"):
            self._run_local_action(task)
            return
        # Elevation pre-check (v9.4): an admin-gated task on a non-elevated
        # Pulse gets an inline one-click "relaunch elevated" prompt BEFORE we
        # spawn PowerShell — cleaner than a spawn-then-access-denied round trip,
        # and it covers category cards, dashboard Quick Actions and Ctrl+K in
        # one place. The backend still enforces the same gate as a backstop.
        if requires_admin(task) and not self.is_admin:
            dialog = ElevatePromptDialog(self, item, self.theme.t, lang=self._language)
            if self._exec_dialog(dialog) == QDialog.DialogCode.Accepted:
                self._relaunch_as_admin()
            return
        if self._busy():
            self.toasts.show("info", "Something is already running — please wait.", 3000)
            return
        if not self.ps1_path:
            self.toasts.show("error", f"{PS1_FILENAME} not found — engine unavailable.", 5000)
            return

        # -- v1.0 chassis guard: the Ultimate Power Plan on battery hardware
        # The card copy already says "Desktop PCs only"; a machine that
        # REPORTS A BATTERY gets an explicit danger-styled confirm on top,
        # because never-sleep AC timeouts on a laptop are a flat (and, in a
        # bag, hot) battery. Only a definite True escalates — unknown stays
        # silent rather than warning every desktop with a quirky driver.
        if task == "UltimatePowerPlan" and has_battery() is True:
            item = {**item, "danger": True, "confirm": True,
                    "desc": ("A battery was detected — this machine looks "
                             "like a laptop or mobile device. This plan "
                             "disables display and sleep timeouts on AC "
                             "power and is designed for desktop PCs only. "
                             "Proceed only if this is genuinely a desktop.")}

        # -- v1.0 two-way toggle: applied tweak -> re-apply / revert choice
        # Only when the probe DEFINITELY reports the tweak applied (or
        # modified): unknown keeps the plain apply flow, because offering a
        # revert for a state we cannot read would promise an undo we cannot
        # scope. The choice dialog replaces the item's own confirm step —
        # one click, one question.
        if (task in _REVERT_TASKS
                and self._tweak_state.get(task) in ("applied", "mixed", True)):
            choice = RevertChoiceDialog(self, item, self.theme.t,
                                        "mixed" if self._tweak_state.get(task) == "mixed"
                                        else "applied", lang=self._language)
            if self._exec_dialog(choice) != QDialog.DialogCode.Accepted:
                return
            if choice.choice == "revert":
                revert_item = {
                    "icon": item.get("icon", "↩"),
                    "glyph": item.get("glyph", ""),
                    "title": f"Revert: {item['title']}",
                    "desc": "Restore this tweak to your original values.",
                    "task": _REVERT_TASKS[task],
                    "timeout": item.get("timeout", 300),
                }
                self._start_task(revert_item, card)
                return
            item = {**item}
            item.pop("confirm", None)   # the choice dialog WAS the confirm

        app_ids: list[str] | None = None
        office_paths: tuple[str, str] | None = None

        # -- v1.1 smart install check for the bundled-app restores ---------
        # "Install / Restore" used to run winget unconditionally, so on a
        # machine that still HAS the app it did a lot of visible work to
        # report "already up to date" — an answer the app already knew
        # before spawning anything. The state probe reports these two
        # (11-StateProbe.ps1), and the verdict is inverted because the probe
        # answers the REMOVAL card's question: "applied" means the app is
        # GONE, "default" means it is still installed.
        if task in _RESTORE_TARGETS:
            probe_key, app_id, app_name, url = _RESTORE_TARGETS[task]
            verdict = self._tweak_state.get(probe_key)
            if verdict in ("default", False):
                self._exec_dialog(NoticeDialog(
                    self,
                    i18n.tr("notice.already_installed_title", self._language)
                        .format(name=app_name),
                    i18n.tr("notice.already_installed_body", self._language)
                        .format(name=app_name),
                    self.theme.t, lang=self._language))
                return
            # Absent — or UNKNOWN, which takes the same branch on purpose:
            # the wizard asks the user rather than guessing, and its winget
            # path is a harmless no-op if the probe was simply unreadable.
            wizard = ToolInstallWizardDialog(
                self, app_id, app_name,
                i18n.tr("tool_install.not_installed_desc", self._language)
                    .format(name=app_name),
                url, self.theme.t, lang=self._language)
            if self._exec_dialog(wizard) != QDialog.DialogCode.Accepted:
                return          # cancelled, or the website opened instead
            # Accepted falls through to the normal Restore* task, which
            # already handles the backup-restore half a bare winget
            # install would skip.

        if item.get("startup_manager"):
            # Fully self-contained: scans, groups by recommendation and
            # flips items live via its own workers. Nothing to hand back —
            # open it and move on, exactly like a plain informational card.
            StartupManagerDialog(self, self.ps1_path, self.theme.t,
                                 lang=self._language).exec()
            return
        if item.get("context_menu"):
            # Self-contained like the DNS switcher: per-row toggles on a
            # live list, re-scanned after every change so the rows show
            # the registry rather than the request.
            self._exec_dialog(ContextMenuDialog(
                self, self.ps1_path, self.theme.t, is_admin=self.is_admin,
                lang=self._language))
            return
        if item.get("path_conflicts"):
            # Self-contained like the DNS switcher: it scans, promotes one
            # folder at a time and re-scans through its own workers, so
            # there is no selection for the task pipeline to carry.
            # `is_admin` is passed in so the dialog can SHOW what is
            # shadowed without elevation and disable only the buttons that
            # would write.
            dialog = PathConflictDialog(
                self, self.ps1_path, self.theme.t, is_admin=self.is_admin,
                lang=self._language)
            # THE SHIELD GOES THROUGH THE ONE RELAUNCH PATH, rather than
            # the dialog re-implementing ShellExecute("runas") behind a
            # card. It appears only when elevation is what is actually
            # standing in the way of a promotion — see _sync_elevate_button.
            dialog.elevate_requested.connect(self._relaunch_as_admin)
            self._exec_dialog(dialog)
            return
        if item.get("dns_switcher"):
            # Self-contained like the Startup Manager: it scans, applies
            # per-adapter and re-scans through its own workers, so there
            # is no selection for the task pipeline to carry. `is_admin`
            # is passed in so the dialog can show what each adapter uses
            # WITHOUT elevation and disable only the change buttons.
            self._exec_dialog(DnsSwitcherDialog(
                self, self.ps1_path, self.theme.t, is_admin=self.is_admin,
                lang=self._language))
            return
        if item.get("storage_analyzer"):
            # Same shape: a read-only scan that hands nothing back. It owns
            # its own drive picker and re-scans in place, so there is no
            # selection for the task pipeline to carry.
            self._exec_dialog(StorageAnalyzerDialog(self, self.ps1_path, self.theme.t,
                                                     lang=self._language))
            return
        if item.get("update_center"):
            dialog = UpdateCenterDialog(self, self.ps1_path, self.theme.t,
                                       lang=self._language)
            if self._exec_dialog(dialog) != QDialog.DialogCode.Accepted:
                return
            if dialog.selected_ids:
                app_ids = dialog.selected_ids
            else:
                self.toasts.show("info", "No updates were selected — nothing to update.", 3500)
                return
        elif item.get("catalog"):
            # A CATALOG SURFACE, scoped to the pillar this card names.
            # `catalog_section` selects one of SOFTWARE_CATALOG's three
            # pillars; a card that omits it gets the combined view. All of
            # them hand back exactly what the old per-pack selectors did —
            # a list of AppIds — so everything downstream (the concurrency
            # guard, the live console, the toasts) is unchanged, and a
            # deploy from any pillar runs the same InstallCatalogApps pass.
            section = catalog_section(item.get("catalog_section", ""))
            dialog = SoftwareCatalogDialog(
                self, item, self.theme.t,
                [section] if section else SOFTWARE_CATALOG,
                lang=self._language)
            if self._exec_dialog(dialog) != QDialog.DialogCode.Accepted:
                return
            if dialog.selected_ids:
                app_ids = dialog.selected_ids
            else:
                self.toasts.show(
                    "info", "No apps were selected — nothing to deploy.", 3500)
                return
        elif item.get("bloatware"):
            # SCAN FIRST, THEN DECIDE. The purge is the one destructive
            # bulk operation in the app, and running it blind was the old
            # behaviour: the card removed whatever the catalog listed,
            # without ever telling the user which of those were actually
            # on their machine. The dialog turns that into a choice, and
            # hands back exactly the shape every other selector does — a
            # list of ids on -AppIds — so the concurrency guard, the live
            # console and the toasts are unchanged.
            #
            # NO SEPARATE CONFIRM STEP: the dialog IS the confirmation, it
            # names every package, and it opens with the recommended set
            # already ticked. A modal asking "are you sure?" on top of a
            # modal the user just finished reading is the kind of double
            # prompt people learn to click through.
            dialog = BloatwarePurgeDialog(self, self.ps1_path, self.theme.t,
                                          lang=self._language)
            if self._exec_dialog(dialog) != QDialog.DialogCode.Accepted:
                return
            if not dialog.selected_ids:
                self.toasts.show(
                    "info", "No packages were selected — nothing was removed.", 3500)
                return
            app_ids = dialog.selected_ids
            item = {**item}
            item.pop("confirm", None)   # the selector WAS the confirm step
        elif item.get("leftovers"):
            # SCAN FIRST, THEN DECIDE - the bloatware purge's shape, for a
            # stronger version of its reason: this list is not a curated
            # catalog but whatever a scan of THIS machine found, so nothing
            # is removed that the user has not been shown. The backend
            # re-scans before removing anything, so an app reinstalled
            # between the scan and the click keeps its entries.
            dialog = LeftoversDialog(self, self.ps1_path, self.theme.t,
                                     lang=self._language)
            if self._exec_dialog(dialog) != QDialog.DialogCode.Accepted:
                return
            if not dialog.selected_ids:
                return
            app_ids = dialog.selected_ids
            item = {**item}
            item.pop("confirm", None)   # the selector WAS the confirm step
        elif item.get("wizard") == "office":
            wizard = OfficeWizardDialog(self, self.theme.t, lang=self._language)
            if self._exec_dialog(wizard) != QDialog.DialogCode.Accepted:
                return
            if wizard.task_override:
                # Path A (Automated Cloud Download): the backend resolves
                # its own setup.exe/configuration.xml after downloading, so
                # there are no paths to pass — just a different task name.
                item = {**item, "task": wizard.task_override}
            elif wizard.setup_path and wizard.config_path:
                office_paths = (wizard.setup_path, wizard.config_path)
            else:
                self.toasts.show(
                    "info", "Office installation cancelled — no files were selected.", 3500)
                return
        elif item.get("confirm"):
            # Accepted has ONE meaning here. The dialog used to carry a
            # third button, "Preview", which also accepted and set a flag
            # this line read to append -WhatIf; see ConfirmDialog on why a
            # confirmation is the wrong surface for it. `dry_run` stays a
            # real parameter of _start_task — PowerShellTask appends
            # -WhatIf for it and the engine honours it — so the simulation
            # path is still one caller away rather than removed.
            if self._exec_dialog(
                    ConfirmDialog(self, item, self.theme.t, lang=self._language)
            ) != QDialog.DialogCode.Accepted:
                return

        # NO dry_run ARGUMENT, and its absence is the point. The confirm
        # branch above was the only thing that could ever set it, and it
        # no longer can (see ConfirmDialog). _start_task keeps the
        # parameter and its default of False, so every dispatch through
        # here starts a real run and the simulation path stays available
        # to a caller that means it.
        self._start_task(item, card, app_ids, office_paths)

    def _start_task(self, item: dict, card: GlassCard | None,
                     app_ids: list[str] | None = None,
                     office_paths: tuple[str, str] | None = None,
                     dry_run: bool = False):
        self._running_card = card
        # remembered so the run's history can be banked once it settles
        self._running_item = item
        # A PREVIEW IS NOT A MEASUREMENT, and _finish_common reads this to
        # keep it out of the duration average — a simulated pass is faster
        # than the real one by exactly the work it skipped. Same reasoning
        # the cancelled-run path already carries.
        self._running_dry_run = dry_run
        # monotonic, not time.time(): this measures an ELAPSED interval, and
        # a wall clock can jump backwards mid-run (NTP correction, DST) and
        # bank a negative or wildly inflated duration into the average.
        self._run_started_at = time.monotonic()
        if card is not None:
            card.set_running(True)
        self.activity.set_running(True)   # expand the drawer for live output
        verb = "Previewing" if dry_run else "Executing"
        self._status_key = None   # dynamic: a catalog item's own title
        self._set_status("busy", f"{verb}: {item['title']} …")
        self.state_pill.set_state("running")
        self.stop_btn.setText(i18n.tr("activity.stop_btn", self._language))
        self.stop_btn.setEnabled(True)
        self.stop_btn.show()
        self.shimmer.start()
        self.console.clear_console()
        self.toasts.show(
            "info",
            (f"Previewing: {item['title']} — nothing will be changed"
             if dry_run else f"Starting: {item['title']}"),
            3500 if dry_run else 2500)

        thread = QThread(self)
        worker = PowerShellTask(
            self.ps1_path, item["task"], timeout=item.get("timeout", DEFAULT_TIMEOUT),
            dry_run=dry_run,
            app_ids=app_ids,
            office_setup=office_paths[0] if office_paths else None,
            office_config=office_paths[1] if office_paths else None)
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.output.connect(self.console.put_line)
        # THE PHASE CHANNEL, finally wired to the pipeline every operation
        # runs through. ##PULSE##STAGE| has existed since v10.3 and only
        # the Update Center's own scan dialog listened to it - so a task
        # that terminated a running app, downloaded 90MB and verified the
        # result reported all three as an undifferentiated scroll of winget
        # output, with a rail that said "Executing: Update Apps" for the
        # whole eight minutes.
        worker.stage.connect(self._on_task_stage)
        worker.finished.connect(self._on_task_finished)
        worker.failed.connect(self._on_task_failed)
        worker.cancelled.connect(self._on_task_cancelled)
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        worker.cancelled.connect(thread.quit)
        thread.finished.connect(self._on_thread_finished)

        self._thread = thread
        self._worker = worker
        thread.start()

    def _on_task_stage(self, text: str):
        """One backend phase line, shown in the two places it is useful.

        THE RAIL KEEPS THE TASK NAME. A phase line alone ("Downloading
        Firefox 145.0...") loses which operation is running, which matters
        most in exactly the case the phase line exists for - a long bulk
        deploy, where the user came back to the window after five minutes
        and needs both halves of the answer at once.
        """
        text = (text or "").strip()
        if not text:
            return
        self.activity.set_stage(text)
        title = (self._running_item or {}).get("title", "")
        self._status_key = None   # dynamic: a live backend phase line
        self._set_status("busy", f"{title} - {text}" if title else text)

    def _on_task_finished(self, result: TaskResult):
        if result.success:
            self.toasts.show("success", result.message, 5000)
            self._set_canonical_status("ok", "activity.status.ready")
            self.state_pill.set_state("ok")
        else:
            message = result.message
            if message.lower().startswith("unknown task"):
                message = ("This module needs the updated core.ps1 backend. "
                           "Update src/backend/core.ps1 to enable it.")
            if "needs administrator rights" in message.lower():
                # A clean amber warning, not a flat red error. This is a
                # backstop: the frontend's own pre-check (request_task +
                # requires_admin) normally shows the inline elevate prompt
                # before a task ever spawns, so reaching here means the backend
                # gate fired — confirmation, not a surprise failure.
                self.toasts.show("warn", message, 7000)
                self._set_canonical_status("err", "activity.status.admin_required")
            else:
                self.toasts.show("error", message, 6000)
                self._set_canonical_status("err", "activity.status.ready")
            self.state_pill.set_state("err")
        self._finish_common("ok" if result.success else "err")

    def _on_task_failed(self, message: str):
        self.toasts.show("error", message, 6000)
        self._set_canonical_status("err", "activity.status.ready")
        self.state_pill.set_state("err")
        self._finish_common("err")

    def _cancel_running_task(self):
        """Global kill switch. Disabling the button makes it one-shot; the
        worker's cancel() only sets an Event and taskkills by PID, so the
        direct cross-thread call is safe (see helpers.PowerShellTask)."""
        if self._worker is None:
            return
        self.stop_btn.setEnabled(False)
        self.stop_btn.setText(i18n.tr("activity.stop_btn.stopping", self._language))
        self._set_canonical_status("busy", "activity.status.stopping")
        self._worker.cancel()

    def _on_task_cancelled(self):
        self.toasts.show(
            "info", "Task stopped. Re-run it later to complete the operation.", 5000)
        self._set_canonical_status("ready", "activity.status.ready")
        self.state_pill.set_state("stopped")
        self._finish_common()

    def _finish_common(self, flash: str | None = None):
        # Only a real verdict is worth remembering — a cancelled run passes
        # flash=None and is deliberately left out of the duration history:
        # a stopped task is a partial measurement that would drag every
        # "typically ~Ns" estimate downward.
        # `_running_dry_run` is the second half of the same rule the
        # comment above states: a preview measured the simulation, not the
        # task, and folding it in would make every "typically ~2m" hint
        # describe a run that never happened.
        if flash and not self._running_dry_run:
            self._record_task_history(flash)
        self._run_started_at = None
        self._running_item = None
        self._running_dry_run = False
        # The phase chip reports something happening NOW; leaving the last
        # one on screen after the verdict would have it report a phase that
        # finished, next to a state pill saying the task is over.
        self.activity.clear_stage()
        # a task may have just changed one of the probed settings
        QTimer.singleShot(400, self._refresh_tweak_state)
        if self._running_card is not None:
            self._running_card.set_running(False)
            if flash:
                self._running_card.flash(flash)
            self._running_card = None
        self.shimmer.stop()
        self.stop_btn.hide()
        # Collapse the drawer after a brief hold so the final verdict stays
        # readable; a pinned drawer (or one still running) stays open.
        self.activity.set_running(False)

    def _on_thread_finished(self):
        # Deferred cleanup so Qt never destroys a worker while one of its
        # queued signals is still in flight.
        if self._worker is not None:
            self._worker.deleteLater()
            self._worker = None
        if self._thread is not None:
            self._thread.deleteLater()
            self._thread = None

    # ============================================================
    #  LOCAL ACTIONS (no PowerShell process)
    # ============================================================
    def _run_local_action(self, task: str):
        # Handled-in-app actions come first: these open a Pulse surface
        # rather than a file, so they never reach the path resolution below.
        if task == "@playbooks":
            self._open_playbooks()
            return
        if task == "@health_report":
            self._open_health_report()
            return
        if task == "@activation":
            self._open_activation_status()
            return
        # Read-only inspectors (Phase 1). Each runs its own PowerShellTask
        # inside its dialog, exactly like the activation report, so opening
        # one never occupies the shell's single-task pipeline.
        if task == "@power_health":
            self._exec_dialog(PowerHealthDialog(self, self.ps1_path, self.theme.t,
                                                lang=self._language))
            return
        if task == "@restore_points":
            self._exec_dialog(RestorePointDialog(self, self.ps1_path, self.theme.t))
            return
        # Pure Python, no engine call: it reads and removes files under
        # %LOCALAPPDATA%\PULSE, which the GUI owns and the backend has no
        # part in.
        if task == "@data_hygiene":
            self._exec_dialog(DataHygieneDialog(self, self.theme.t, lang=self._language))
            return

        desktop = resources.desktop_dir()
        root = resources.data_root()
        # NEWEST HOME FIRST, then every location Pulse has ever used, so an
        # upgraded machine keeps working even in the window before the
        # engine has run once and migrated its folders across. The engine
        # MOVES these on start (see Move-LegacyPulseData in
        # 00-Foundation.ps1); the fallbacks here exist for the case where
        # the user opens a backup before that has happened.
        targets = {
            "@open_log": (
                os.path.join(root, "Logs", "Pulse_Log.txt"),
                os.path.join(resources.local_appdata(), "Pulse", "logs", "Pulse_Log.txt"),
                os.path.join(desktop, "Pulse_Log.txt"),
                os.path.join(desktop, "HTCoreArchitecture_Log.txt"),
            ),
            "@open_onedrive_backup": (
                os.path.join(root, "Backups", "OneDrive"),
                os.path.join(desktop, "Pulse_OneDriveBackup"),
                os.path.join(desktop, "HTCore_OneDriveBackup"),
            ),
            # Same three-deep fallback as OneDrive's, for the same reason:
            # 02-Safety.Backup-EdgeState writes to $Script:EdgeBackupFolder,
            # and 00-Foundation's Move-LegacyPulseData migrates BOTH legacy
            # Desktop homes into it on engine start — so an upgraded machine
            # that has not run the engine yet still finds its backup here.
            "@open_edge_backup": (
                os.path.join(root, "Backups", "Edge"),
                os.path.join(desktop, "Pulse_EdgeBackup"),
                os.path.join(desktop, "HTCore_EdgeBackup"),
            ),
            # 17-Leftovers.ps1 writes one sub-folder per cleanup here: the
            # .reg exports, task XML, and the shortcuts and folders it MOVED
            # aside rather than deleting. No legacy home - the feature is new.
            "@open_leftovers_backup": (
                os.path.join(root, "Backups", "Leftovers"),
            ),
        }
        candidates = targets.get(task)
        if candidates is None:
            self.toasts.show("error", f"Unknown local action: {task}", 4000)
            return
        path = next((p for p in candidates if os.path.exists(p)), None)
        if path is None:
            self.toasts.show("info", "Nothing there yet — run an operation first.", 4000)
            return
        try:
            os.startfile(path)  # noqa: S606 - opening a local file/folder for the user
            self.toasts.show("success", f"Opened {os.path.basename(path)}", 3000)
        except OSError as exc:
            self.toasts.show("error", f"Could not open: {exc}", 5000)

    # ============================================================
    #  ENGINE / ENVIRONMENT
    # ============================================================
    @staticmethod
    def _locate_ps1() -> str | None:
        """The PowerShell engine.

        Searched across BUNDLED roots only — deliberately not the
        directory the exe sits in, unlike playbooks. See
        utils/resources.py: a core.ps1 that could be dropped beside an
        installed Pulse would be a script anyone with write access to the
        install folder could swap, and it runs elevated on every task.
        """
        return resources.find_resource(
            f"src/backend/{PS1_FILENAME}",
            f"src/frontend/{PS1_FILENAME}",
            f"backend/{PS1_FILENAME}",
            PS1_FILENAME,
        )

    @staticmethod
    def _check_admin() -> bool:
        if sys.platform != "win32":
            return False
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except OSError:
            return False

    def _startup_toasts(self):
        if not self.ps1_path:
            self.toasts.show(
                "error",
                i18n.tr("activity.engine_missing_toast", self._language)
                    .format(filename=PS1_FILENAME),
                8000)
        else:
            self.toasts.show(
                "success", i18n.tr("activity.engine_ready_toast", self._language), 2500)
        if not self.is_admin:
            # The copy names Settings' Session group, not a sidebar button
            # that no longer exists — the "Run as Administrator" CTA moved
            # there from the sidebar's status rail in v10.17.2 (widgets.
            # SettingsView._build_session), the same way the theme toggle
            # and the update badge already had in v15/v16.
            self.toasts.show(
                "info", i18n.tr("activity.not_admin_toast", self._language), 8000)

    def _relaunch_as_admin(self):
        """One-click UAC relaunch, triggered by Settings' own Session group
        (widgets.SettingsView._build_session) or by ElevatePromptDialog.
        Spawns a second, elevated Pulse via the 'runas' verb (which shows Windows' own UAC consent prompt) and quits this
        instance once it's confirmed launched — never before, so declining
        the prompt (or the launch failing outright) leaves the user with
        the still-running unelevated app instead of no app at all."""
        if sys.stdout is not None:
            print("[Pulse] _relaunch_as_admin: elevation requested.")
        if self._busy():
            # Relaunching quits this process, which kills whatever the
            # engine is doing — including, before v10.3, a playbook this
            # check could not see.
            self.toasts.show(
                "info", "Wait for the current operation to finish before "
                        "restarting elevated.", 4000)
            return
        if sys.platform != "win32":
            return

        frozen = getattr(sys, "frozen", False)
        # lpFile itself is a single path, never tokenized by ShellExecute -
        # quoting IT would make Windows search for a file literally named
        # with quote characters and fail. Only lpParameters is a command
        # line the target process re-parses, so that's the piece that
        # needs Win32 quoting - list2cmdline wraps any path containing
        # spaces in quotes exactly the way CommandLineToArgvW expects.
        # sys.argv[1:] rides along so a relaunch preserves whatever flags
        # the current run was started with, not just the bare script.
        exe = sys.executable
        extra_args = sys.argv[1:]
        if frozen:
            arg_list = extra_args
            workdir = os.path.dirname(exe)
        else:
            arg_list = [os.path.abspath(__file__), *extra_args]
            workdir = _FRONTEND_DIR
        params = subprocess.list2cmdline(arg_list)

        try:
            # SW_SHOWNORMAL=1. Return value is an HINSTANCE per the Win32
            # contract - values > 32 mean success, <= 32 is a specific
            # SE_ERR_* failure code (declining the UAC prompt included).
            ret = ctypes.windll.shell32.ShellExecuteW(
                None, "runas", exe, params, workdir, 1)
        except OSError:
            ret = 0
        if sys.stdout is not None:
            print(f"[Pulse] ShellExecuteW(runas) -> {ret} "
                  f"(exe={exe!r} params={params!r})")
        if ret <= 32:
            self.toasts.show("info", "Elevation was cancelled.", 4000)
            return
        self.toasts.show("success", "Relaunching elevated…", 1500)
        QTimer.singleShot(400, QApplication.instance().quit)

    # ============================================================
    #  WINDOW EVENTS — native glass, native resize, native corners
    # ============================================================
    def showEvent(self, event):
        super().showEvent(event)
        # SHOWN MEANS ALIVE. `_shutting_down` records that a close is in
        # progress, not that one ever happened: Qt lets a closed window be
        # shown again, and a window on screen that had quietly stopped
        # refreshing its card badges and checking for updates would be a
        # worse bug than the abort the flag exists to prevent.
        self._shutting_down = False
        # THE RATIO IS BAKED INTO TWO PIXMAPS AND NOTHING ASKED FOR THEM
        # AGAIN. The sidebar's search glyph and every catalog row's app
        # icon are rasterised at the screen's device-pixel ratio; moving
        # the window to a monitor at a different scaling leaves both
        # rendered for the old one, and Qt rescales them to fit. Connected
        # here rather than in __init__ because windowHandle() is None until
        # the window has been shown.
        if not self._screen_hooked:
            handle = self.windowHandle()
            if handle is not None:
                handle.screenChanged.connect(self._on_screen_changed)
                self._screen_hooked = True
                self._watch_screen_dpi()
        if not self._glass_applied:
            self._glass_applied = True
            hwnd = int(self.winId())
            # apply_blur_behind() is deliberately NOT called any more: DWM
            # blur-behind only shows through a per-pixel-alpha window, so
            # it required the WA_TranslucentBackground that was causing the
            # rendering glitches. An opaque shell has nothing to see
            # through, and the call would only re-introduce the layered
            # composition path.
            # A real sizing frame, so the edge/corner hit-tests answered in
            # nativeEvent are actually acted on by Windows (see
            # theme.enable_native_sizing_frame). WM_NCCALCSIZE below keeps
            # the client area edge-to-edge, so nothing is drawn for it.
            TH.enable_native_sizing_frame(hwnd)
            TH.apply_native_rounding(hwnd, rounded=not self.isMaximized())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.toasts.reposition()
        # EVERY open sheet, not just the top one, and not via
        # QApplication.activeModalWidget(). Pulse sheets are deliberately
        # NonModal so the title bar stays live behind them (see
        # PulseDialog.__init__), which makes activeModalWidget() answer
        # None — and this is the call that keeps an open scrim glued to the
        # body while the window is being dragged. Stacked wizards each own
        # a full-body scrim, so each needs the refit.
        for sheet in PulseDialog.open_dialogs():
            refit_dialog(sheet)

    def moveEvent(self, event):
        """Drag the window; the open sheets come with it.

        THE SHEETS ARE TOP-LEVEL WINDOWS, not child widgets — that is what
        lets a scrim paint itself over the body while the title bar stays
        live (see PulseDialog.__init__). Nothing in Qt moves a second
        top-level window when this one moves, so an open sheet kept the
        screen coordinates it was given at open time: drag the shell and
        the Ctrl+K palette, the Software Catalog or a wizard visibly slid
        out of the app and sat over the desktop.

        resizeEvent has re-anchored them for as long as sheets have
        existed; a drag is the same requirement with none of the size
        change, so it gets the cheap half — see widgets.reanchor_dialog for
        why a move must NOT run the full refit.

        The toasts are already anchored to this window's own geometry and
        repositioned from resizeEvent, but they are children of it and
        travel for free.
        """
        super().moveEvent(event)
        for sheet in PulseDialog.open_dialogs():
            reanchor_dialog(sheet)

    # ============================================================
    #  AMBIENT OCCLUSION — tell the wash what it is hidden behind
    # ============================================================
    # The ambient field's cost is the full-window repaint an update() forces
    def _sync_window_state(self):
        """Bring every state-dependent visual in line with the window's
        CURRENT normal/maximized/minimized state.

        Split out of changeEvent because it must also run once after the
        UI exists: `_init_geometry()` restores a saved geometry during
        __init__, and if that geometry was saved while maximized, Qt
        emits WindowStateChange *before* `_build_ui()` has created
        `_shell`/`_body`. That event is dropped (see changeEvent's
        guard), so the restored maximized window would otherwise come up
        wearing the floating look — rounded shell, floating margins,
        DWM-rounded corners."""
        # Maximized = edge-to-edge: the shell drops its floating radius
        # and border (see shell_qss) so corners sit flush with the
        # monitor, exactly like a native maximized Win11 window.
        # (`flush`, not `maximized`: QWidget's built-in read-only
        # `maximized` property would swallow the write.)
        flush = self.isMaximized()
        # Kept as a state record for widgets that ask (and for the body
        # margins below); the shell itself no longer restyles on it, since
        # it is square and border-less in both states now.
        self._shell.setProperty("flush", flush)
        # Always 0: the ambient wash fills a square, opaque shell. Its
        # rounded clip only ever existed to stop it painting into the
        # translucent window's rounded corner cut-out, and a rounded clip
        # on an opaque window just carves visible notches at the corners.
        # Removing the border/radius alone just relocates the dead
        # space to the body margins instead of the shell edge — they
        # must collapse too, or "flush" still looks like a floating
        # window with a big empty frame around it.
        self._body.setContentsMargins(*(_FLUSH_MARGINS if flush else _FLOAT_MARGINS))
        # DWM must stop rounding too: on a per-pixel-alpha window the
        # corner pixels DWM shaves off become CLICK-THROUGH holes into
        # whatever sits behind the app — square corners while
        # maximized make every edge pixel opaque and click-owning,
        # exactly like a native maximized window.
        if self._glass_applied:
            TH.apply_native_rounding(int(self.winId()), rounded=not flush)

    #: What Windows shows beside Pulse on the "these apps are preventing
    #: shutdown" screen. Names the consequence, not the app: the reader is
    #: deciding whether to force it, and "applying changes" is the fact
    #: that makes that decision differently.
    SHUTDOWN_BLOCK_REASON = (
        "Pulse is applying changes to this PC. Stopping now can leave them "
        "half-applied.")

    def raise_to_front(self):
        """Come forward, whatever state the window is in.

        Called when a SECOND launch of Pulse is refused (see
        utils.singleton): the user asked for Pulse, so the honest response
        is the window they meant rather than an error about one already
        running.

        THE ORDER MATTERS. showNormal() first, because raising a minimized
        window raises it in the taskbar and answers nothing; then
        activateWindow() for Qt's own focus bookkeeping. SetForegroundWindow
        is called last and only on Windows, because Qt's activateWindow is
        subject to the OS foreground lock — a process that has not had
        recent input cannot steal focus, and the process with the right to
        grant it here is the SECOND instance, which is why it calls
        AllowSetForegroundWindow before signalling.
        """
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()
        if sys.platform == "win32":
            try:
                ctypes.windll.user32.SetForegroundWindow(
                    ctypes.wintypes.HWND(int(self.winId())))
            except (OSError, AttributeError, RuntimeError, ValueError):
                # Cosmetic: the window is already restored and raised by
                # the calls above, this only decides whether it also takes
                # keyboard focus.
                pass

    def _set_shutdown_block(self, reason: str | None):
        """Claim or release the Win32 shutdown block. Isolated so the
        decision above it can be tested without a Win32 call."""
        if sys.platform != "win32":
            return
        try:
            hwnd = ctypes.wintypes.HWND(int(self.winId()))
            if reason:
                ctypes.windll.user32.ShutdownBlockReasonCreate(
                    hwnd, ctypes.c_wchar_p(reason))
            else:
                ctypes.windll.user32.ShutdownBlockReasonDestroy(hwnd)
        except (OSError, AttributeError, RuntimeError, ValueError):
            # A block reason is a courtesy to the shutdown UI. Failing to
            # register one must never take down the task it describes.
            pass

    def _sync_shutdown_block(self):
        """Hold a shutdown block exactly while the engine is mutating.

        Called from _set_status, which every busy/idle transition already
        goes through — so this follows the same signal the rest of the
        chrome does rather than adding a fourth place to remember.

        The guard is not just tidiness: _set_status fires several times
        inside one task ("Executing: ...", each phase line, "Stopping
        task..."), and re-registering per line would be invisible from the
        UI and obvious to anyone watching the API.
        """
        busy = self._busy()
        if busy == self._shutdown_blocked:
            return
        self._shutdown_blocked = busy
        self._set_shutdown_block(self.SHUTDOWN_BLOCK_REASON if busy else None)

    def _on_screen_changed(self, _screen):
        """The window moved to another monitor — re-rasterise what was
        baked for the old one.

        RE-APPLYING THE THEME IS THE WHOLE FIX, and deliberately so: both
        ratio-baked pixmaps in the app (the sidebar search glyph via
        theme.glyph_icon, every catalog row's mark via appicons.app_icon)
        are already regenerated inside _apply_theme, because both also
        depend on the palette. That path is exercised on every theme
        toggle, so this reuses a well-travelled route rather than adding a
        second, thinner one that would drift out of step with it the first
        time a new icon was added.

        The cache is dropped FIRST. It is keyed on the ratio, so a stale
        entry could never be served to the new screen anyway — but without
        the clear, a move back and forth would find the pre-move entry
        still valid and skip the re-render this exists to force.

        Cheap enough to do unconditionally: a screen change is a
        user-scale event, not a per-frame one, and the alternative
        (comparing ratios and skipping when equal) would miss a monitor
        whose scaling was changed in Settings while Pulse sat on it.
        """
        if self._shutting_down or not self._ui_ready:
            return
        self._watch_screen_dpi()
        self._rescale_for_screen()

    def _watch_screen_dpi(self):
        """Listen for a SCALE change on the screen we are currently on.

        screenChanged alone is not the whole signal, and the half it
        misses is the one a user is most likely to produce deliberately:
        changing the scaling of the monitor Pulse is already sitting on,
        in Settings > Display. No screen change occurs — it is the same
        QScreen throughout — so nothing re-rendered, and every ratio-baked
        pixmap stayed at the old scale until the next theme toggle.

        The connection has to MOVE with the window, because
        logicalDotsPerInchChanged belongs to a QScreen rather than to the
        application: staying subscribed to the old monitor would report
        changes to a display Pulse is no longer on and miss changes to the
        one it is. So the previous connection is dropped first.

        Disconnect is guarded because Qt raises RuntimeError when asked to
        undo a connection that is already gone — which is exactly what a
        screen being unplugged does.
        """
        handle = self.windowHandle()
        screen = handle.screen() if handle is not None else None
        previous = _live(self._dpi_screen)
        if previous is None:
            # Either we were subscribed to nothing, or the wrapper we held
            # has been invalidated underneath us — see _live. Nothing to
            # disconnect either way, and pretending otherwise would raise.
            self._dpi_screen = None
        if screen is previous and previous is not None:
            return
        if previous is not None:
            try:
                previous.logicalDotsPerInchChanged.disconnect(
                    self._on_screen_changed)
            except (RuntimeError, TypeError):
                pass
        self._dpi_screen = screen
        if screen is not None:
            screen.logicalDotsPerInchChanged.connect(self._on_screen_changed)

    def dpi_screen(self):
        """The screen this window's scale subscription is actually on.

        READ THIS RATHER THAN `_dpi_screen`, because the attribute alone
        can be a reference to a QScreen that no longer exists and this
        re-establishes the subscription when it is.

        HOW A LIVE APP LOSES A SCREEN IT NEVER STOPPED USING: the wrapper
        is destroyed by PySide, not by Qt. Measured — one window holds
        `handle.screen()`, a second top-level window is created and
        deleted, and the FIRST window's reference comes back
        "Internal C++ object (QScreen) already deleted" while
        QGuiApplication still reports one screen and hands out a fresh,
        valid wrapper for it. No screenAdded or screenRemoved is emitted,
        because from Qt's point of view nothing happened.

        The consequence is silent and is exactly the defect
        _watch_screen_dpi exists to prevent: logicalDotsPerInchChanged is
        left connected to a dead object, so re-scaling the display Pulse
        is sitting on stops re-rendering the ratio-baked pixmaps, and the
        icons quietly stay at the old scale for the rest of the session.

        Nothing about that is specific to a test harness — a QScreen is
        also destroyed for real when a monitor is unplugged — but a test
        harness is where it was found, because building and tearing down
        windows is what a test suite does and what an application does
        not.
        """
        if self._dpi_screen is not None and _live(self._dpi_screen) is None:
            self._dpi_screen = None
            self._watch_screen_dpi()
        return self._dpi_screen

    def _rescale_for_screen(self):
        """Redraw everything that was rasterised for the previous display.

        THE CACHE IS DROPPED FIRST. It is keyed on the ratio, so a stale
        entry could never be served to the new screen anyway — but without
        the clear, a move back and forth would find the pre-move entry
        still valid and skip the re-render this exists to force.

        RE-APPLYING THE THEME covers the shell, and deliberately so: both
        ratio-baked pixmaps on the pages (the sidebar's search glyph via
        theme.glyph_icon, every row's mark via appicons.app_icon) are
        already regenerated inside _apply_theme, because both also depend
        on the palette. That path is exercised on every theme toggle, so
        this reuses a well-travelled route rather than adding a second,
        thinner one that would drift out of step with it.

        THE OPEN SHEETS ARE NOT ON THE PAGES, which is the part the theme
        pass cannot reach. A sheet is a separate top-level window, and
        three things about it are stale after a scale change:

          * its GEOMETRY, because the host's body is now a different
            number of logical pixels — a sheet left at the old size sits
            over the title bar or stops short of the window edge;
          * its FROST, a pixmap captured at the old device-pixel ratio and
            blitted 1:1, which Qt now has to resample;
          * its ROW MARKS, for the same reason the pages' are.

        Cheap enough to do unconditionally: a scale change is a
        user-scale event, not a per-frame one, and the alternative
        (comparing ratios and skipping when equal) would miss a monitor
        whose scaling was changed in Settings while Pulse sat on it —
        which is precisely the case _watch_screen_dpi exists to catch.
        """
        appicons.invalidate_cache()
        self._apply_theme(self.theme.t)
        for sheet in PulseDialog.open_dialogs():
            refit_dialog(sheet)
            sheet.rescale_marks(self.theme.t)
            # AFTER the refit, never before: the frost is registered to the
            # pixels behind the sheet's final rectangle, so capturing at
            # the old geometry renders the wrong region and paintEvent
            # stretches the mistake over the whole backdrop. Same ordering
            # _present_dialog documents.
            sheet._capture_backdrop()

    def changeEvent(self, event):
        super().changeEvent(event)
        # State changes can land before the UI exists — restoreGeometry()
        # inside _init_geometry() re-applies a saved maximized state while
        # __init__ is still running. Touching _shell/_body here used
        # to raise AttributeError and take the whole app down on launch
        # (i.e. "closed while maximized" = never starts again). __init__
        # calls _sync_window_state() once the widgets exist.
        if event.type() == QEvent.Type.WindowStateChange and self._ui_ready:
            self._sync_window_state()
            self._sync_sheet_visibility()

    def _sync_sheet_visibility(self):
        """Take the open sheets down with the window, and bring them back.

        THE ORPHAN OVERLAY. A Pulse sheet is a frameless TOP-LEVEL window
        (see widgets.PulseDialog), and nothing in Qt or in Windows
        minimizes a second top-level window when the first one goes down:
        Qt does not, and the frameless hint means there is no owner
        relationship for the OS to act on either. Measured, not assumed —
        with the catalog open, showMinimized() left the sheet visible at
        its original coordinates. The app disappeared and a lone frosted
        panel stayed on the desktop, over whatever was behind it, with no
        title bar and no taskbar button of its own.

        MOVE AND RESIZE ARE ALREADY HANDLED and this is the third member
        of that family (moveEvent -> reanchor_dialog, resizeEvent ->
        refit_dialog). It is the only one of the three that needs its own
        list, because a parked sheet is deliberately still registered as
        open — see PulseDialog.park.

        AERO SNAP NEEDS NOTHING HERE, which is worth stating because it is
        the case that looks like it should. Snapping changes the window's
        state INSIDE Windows' move/size loop, and it also changes the
        geometry — so resizeEvent fires and refits every open sheet, which
        is the whole requirement. The state change only matters when it
        crosses into or out of MINIMIZED, which is what this reads.

        Restored oldest-first so a nested wizard lands back on top of the
        sheet it was opened from, rather than behind it.
        """
        if self._shutting_down:
            return
        if self.isMinimized():
            for sheet in PulseDialog.open_dialogs():
                sheet.park()
        else:
            for sheet in PulseDialog.parked_dialogs():
                sheet.unpark()

    def _task_is_running(self) -> bool:
        """A single PowerShellTask is in flight (the one-at-a-time slot)."""
        return self._thread is not None and self._thread.isRunning()

    def _playbook_is_running(self) -> bool:
        return self._playbook_runner is not None

    def _busy(self) -> bool:
        """Is the engine mutating this machine right now, by ANY route?

        v10.3: this exists because "is something running" was previously
        asked four different ways, and every one of them inspected only
        `self._thread`. A PlaybookRunner owns its OWN QThread, so all four
        answered False for the longest and most destructive operation the
        app can perform — a playbook halfway through a machine baseline.
        The close guard skipped its confirmation, the elevation relaunch
        offered to quit mid-run, and request_task would have started a
        second engine on top of the first.

        Every one of those questions is the same question, so it now has
        exactly one answer.
        """
        return self._task_is_running() or self._playbook_is_running()

    def closeEvent(self, event):
        """Guard against orphaning the backend process tree: if a
        PowerShellTask is still running when the window closes (the X
        button, Alt+F4, or the custom caption's close control below all
        end up here via Qt's normal close path), cancel it and give the
        process-tree kill a moment to land before the QThread gets torn
        down - otherwise winget/DISM/sfc children spawned by core.ps1 are
        left running headless after the GUI disappears.

        v10.2: that cancellation is no longer silent. A half-applied MSI
        install or a half-finished Edge purge is a worse state than either
        outcome the user was choosing between, so closing mid-task asks
        first (widgets.CloseConfirmDialog). Declining ignores the event and
        the window stays open with the task untouched.

        Geometry is saved only once the close is going ahead — writing it
        before the prompt would persist the geometry of a window the user
        then chose NOT to close, which is harmless today but wrong the
        moment anything else keys off that write.
        """
        if self._busy():
            # Name what is actually in flight. A playbook is the case that
            # matters most here — it is the longest operation the app runs
            # and the one whose half-finished state is hardest to reason
            # about — and it used to slip past this guard entirely.
            if self._playbook_is_running():
                title = f"the playbook “{self._playbook_runner.playbook.name}”"
            else:
                title = (self._running_item or {}).get("title", "")
            if self._exec_dialog(
                    CloseConfirmDialog(self, self.theme.t, title,
                                       lang=self._language)) != QDialog.DialogCode.Accepted:
                event.ignore()
                return

        # SET BEFORE ANYTHING IS TORN DOWN, and after the last chance to
        # cancel. From here the close is going ahead, so nothing may start
        # new background work — see _shutting_down and the probe's guard.
        # Placed after the CloseConfirmDialog above on purpose: a user who
        # declines keeps a fully live window, not one that has quietly
        # stopped refreshing its card badges.
        self._shutting_down = True

        prefs.set_window_geometry(self.saveGeometry())
        prefs.set_drawer_pinned(self.activity.is_pinned())
        if self._playbook_is_running():
            # Stops the step in flight and prevents the next one starting.
            # The steps already applied are deliberately left in place —
            # same policy as the Stop button (see PlaybookRunner.cancel).
            self._playbook_runner.cancel()
            # ...then let the run dialog's exec() loop unwind. It is
            # parented to this window, so leaving it up would outlive its
            # own parent. force_close is the sanctioned override of the
            # run lock that reject() otherwise enforces.
            if self._playbook_dialog is not None:
                self._playbook_dialog.force_close()
        self._close_open_sheets()
        self._settle_background_threads()
        super().closeEvent(event)

    def _close_open_sheets(self):
        """Unwind every open PulseDialog through its OWN done(), newest
        first, before this window tears itself down.

        This became reachable the moment the title bar started working
        behind a sheet (see PulseDialog.__init__): the close button is now
        live while a modal is up, so "close the app with a wizard open" is
        an ordinary gesture rather than something only Alt+F4 could reach.

        It has to funnel through done() rather than deleteLater(), because
        done() is where a dialog joins the QThread it owns. Letting Qt
        destroy a parented dialog whose worker is still running is not an
        exception — it is qFatal, an abort with no traceback, which is the
        exact hazard PulseDialog.done() was written to prevent.

        Newest first so a nested wizard unwinds before the sheet that
        opened it, which is the order the user would have closed them in.
        """
        for sheet in reversed(PulseDialog.open_dialogs()):
            try:
                sheet.reject()
            except RuntimeError:
                continue        # already gone; nothing left to settle

    #: Bound on how long a closing window waits for ONE background thread.
    #: Deliberately the same number as widgets.PulseDialog._WORKER_WAIT_MS —
    #: same hazard, same budget — and test_audit_hardening pins the two
    #: together so they cannot drift.
    _THREAD_WAIT_MS = 3000

    def _settle_background_threads(self):
        """Cancel, silence and join EVERY background thread this window
        owns, not just the task thread.

        There are three, and until now only one was handled. The other two
        are read-only and easy to forget precisely because they never show
        up in the UI: the applied-state probe (_refresh_tweak_state) and
        the self-update check (_check_for_updates). Closing the window
        while either was in flight destroyed the QThread and its worker
        from under a running `run()`, and the worker's next `emit` hit a
        deleted C++ object — observed directly as

            RuntimeError: Signal source has been deleted

        raised out of SelfUpdateCheckWorker.run when the app was closed
        during the startup update check. Destroying a QThread that is still
        running is the worse half of that: it is qFatal, an abort with no
        traceback, which is exactly the hazard PulseDialog.done() already
        guards its own dialogs against.

        THE ORDER MATTERS, and it is the dialogs' order:
          1. cancel — for the probe that kills the PowerShell process tree,
             which is what unblocks its worker's blocking stdout read. The
             update check has no cancel: it is a urllib GET whose only
             brake is its own connect/read timeout.
          2. quit + bounded wait — the same 3000ms grace the task thread
             has always had.
          3. only if it is STILL running: disconnect every signal so a late
             `emit` cannot reach this dying window, and un-parent the
             thread so Qt does not destroy a running QThread when the
             window goes. It then finishes on its own and is leaked, which
             at shutdown costs nothing and is strictly better than an
             abort. This is the escape hatch for the update check, whose
             worst case (5s connect + 10s read) genuinely exceeds the
             grace.
        """
        for worker, thread in ((self._worker, self._thread),
                               (self._probe_worker, self._probe_thread),
                               # v10.14: the settings surface's read-only
                               # reader. Read-only and invisible is exactly
                               # what made the other two easy to forget.
                               (self._reader_worker, self._reader_thread),
                               (self._update_check_worker,
                                self._update_check_thread)):
            if thread is None:
                continue
            try:
                if not thread.isRunning():
                    continue
            except RuntimeError:        # C++ side already gone
                continue

            cancel = getattr(worker, "cancel", None)
            if callable(cancel):
                try:
                    cancel()
                except RuntimeError:
                    pass
            try:
                thread.quit()
                thread.wait(self._THREAD_WAIT_MS)
                if not thread.isRunning():
                    continue
                for obj in (worker, thread):
                    if obj is None:
                        continue
                    try:
                        obj.disconnect()
                    except (RuntimeError, TypeError):
                        # TypeError: PySide raises it for "no connections"
                        pass
                thread.setParent(None)
            except RuntimeError:
                pass

    # Win32 hit-test codes for the native resize border (WM_NCHITTEST)
    _HT = {"L": 10, "R": 11, "T": 12, "TL": 13, "TR": 14,
           "B": 15, "BL": 16, "BR": 17}
    # Non-client caption-button verdicts. HTMAXBUTTON also summons the
    # Windows 11 Snap Layouts flyout.
    _HT_CAPTION = {"min": 8, "max": 9, "close": 20}
    _HTMAXBUTTON = 9
    #: Windows asking whether the session may end (shutdown, restart,
    #: log off). Answered in nativeEvent while the engine is busy.
    _WM_QUERYENDSESSION = 0x0011
    _WM_NCHITTEST = 0x0084
    _WM_NCCALCSIZE = 0x0083
    _WM_NCLBUTTONDOWN = 0x00A1
    _WM_NCLBUTTONUP = 0x00A2
    _WM_NCMOUSELEAVE = 0x02A2
    # Answered so DefWindowProc never fills the client area with the window
    # class brush — see the handler in nativeEvent.
    _WM_ERASEBKGND = 0x0014
    # Windows brackets every OS-driven move/resize (title-bar drag, edge
    # drag, Aero Snap) with this pair.
    _WM_ENTERSIZEMOVE = 0x0231
    _WM_EXITSIZEMOVE = 0x0232

    def _caption_hit(self, rect, gx: int, gy: int) -> str | None:
        """Which caption button owns the (physical-pixel, screen-space)
        point — with Fitts-friendly expanded zones, not the bare 40×30
        glyph rects: the strip from the top of the window down to the
        bottom of the buttons, from the minimize button's left edge all
        the way to the window's right edge, split at the midpoints of the
        gaps. Slamming the cursor into the top-right corner region and
        clicking now behaves exactly like a native Windows app.
        Physical-pixel math is window-relative so mixed-DPI multi-monitor
        setups can't skew the mapping."""
        titlebar = self.titlebar
        if not titlebar.isVisible():
            return None
        buttons = titlebar.caption_buttons()
        dpr = self.devicePixelRatioF()

        def phys(btn):
            top_left = btn.mapTo(self, QPoint(0, 0))
            left = rect.left + round(top_left.x() * dpr)
            top = rect.top + round(top_left.y() * dpr)
            return (left, top, left + round(btn.width() * dpr),
                    top + round(btn.height() * dpr))

        min_l, _, min_r, min_b = phys(buttons["min"])
        max_l, _, max_r, max_b = phys(buttons["max"])
        close_l, _, _, close_b = phys(buttons["close"])

        zone_bottom = max(min_b, max_b, close_b) + round(4 * dpr)
        if not (rect.top <= gy < zone_bottom):
            return None
        if gx >= (max_r + close_l) // 2:
            return "close" if gx < rect.right else None
        if gx >= (min_r + max_l) // 2:
            return "max"
        if gx >= min_l - round(2 * dpr):
            return "min"
        return None

    def nativeEvent(self, eventType, message):
        """Native window integration, in two parts:

        1. Native resize borders: the outer 8px goes back to Windows so
           edge/corner resizing uses real cursors, the OS size loop,
           min-size clamping and snap behavior. Everything inside stays
           HTCLIENT. A maximized window has no resize border, matching
           native apps — which also means the caption zones then reach
           the literal top-right screen corner (Fitts corner-slam close).
        2. Non-client caption buttons: WM_NCHITTEST maps generously
           expanded zones over minimize/maximize/close to HTMINBUTTON /
           HTMAXBUTTON / HTCLOSEBUTTON, so a click anywhere in the
           top-right corner region lands — no pixel-perfect aiming.
           HTMAXBUTTON additionally summons the Windows 11 Snap Layouts
           flyout. Windows owns those buttons' mouse events from then on:
           hover is mirrored via titlebar.set_nc_hover() and clicks are
           re-injected from WM_NCLBUTTONUP (the sequence Microsoft's own
           custom-titlebar guidance prescribes).
        """
        if sys.platform == "win32" and eventType == b"windows_generic_MSG":
            # 3. SESSION END, answered BEFORE the titlebar guard below:
            #    shutdown does not need a title bar to exist, and refusing
            #    to answer because the window is half-built would be the
            #    one moment the answer mattered most.
            #
            #    closeEvent already refuses to close while the engine is
            #    mutating this machine, for a reason it states plainly: a
            #    half-applied purge is worse than either outcome. Windows
            #    ending the session does not go through closeEvent at all,
            #    so that policy had a hole exactly the shape of a Windows
            #    Update reboot. Answering FALSE here closes it. Idle, the
            #    message is left alone — an app that blocks shutdown with
            #    nothing in flight is its own defect.
            probe = ctypes.wintypes.MSG.from_address(int(message))
            if probe.message == self._WM_QUERYENDSESSION and self._busy():
                return True, 0

            # Native messages can arrive while the window is still being
            # constructed — before the title bar exists, fall through to Qt.
            titlebar = getattr(self, "titlebar", None)
            if titlebar is None:
                return super().nativeEvent(eventType, message)
            msg = ctypes.wintypes.MSG.from_address(int(message))

            if msg.message == self._WM_NCCALCSIZE and msg.wParam:
                # The window owns a real WS_THICKFRAME/WS_CAPTION frame so
                # Windows will run the resize loop for it — but that frame
                # must never be DRAWN or it would eat a border-and-caption
                # strip out of our own chrome. Returning the proposed
                # window rect unchanged makes the client area cover the
                # entire window, which is the whole custom-frame trick.
                params = _NCCALCSIZE_PARAMS.from_address(msg.lParam)
                clamp_maximized_client(msg.hWnd, params.rgrc[0])
                return True, 0

            if msg.message == self._WM_NCHITTEST:
                x = ctypes.c_short(msg.lParam & 0xFFFF).value
                y = ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value
                rect = ctypes.wintypes.RECT()
                if not ctypes.windll.user32.GetWindowRect(msg.hWnd, ctypes.byref(rect)):
                    return super().nativeEvent(eventType, message)

                # resize borders first (floating only) — same priority
                # order as native windows
                if not self.isMaximized():
                    border = max(4, int(8 * self.devicePixelRatioF()))
                    left = x < rect.left + border
                    right = x >= rect.right - border
                    top = y < rect.top + border
                    bottom = y >= rect.bottom - border
                    code = 0
                    if top and left:
                        code = self._HT["TL"]
                    elif top and right:
                        code = self._HT["TR"]
                    elif bottom and left:
                        code = self._HT["BL"]
                    elif bottom and right:
                        code = self._HT["BR"]
                    elif left:
                        code = self._HT["L"]
                    elif right:
                        code = self._HT["R"]
                    elif top:
                        code = self._HT["T"]
                    elif bottom:
                        code = self._HT["B"]
                    if code:
                        titlebar.set_nc_hover(None)
                        return True, code

                # expanded caption-button zones
                hit = self._caption_hit(rect, x, y)
                titlebar.set_nc_hover(hit)
                if hit is not None:
                    return True, self._HT_CAPTION[hit]

                # THE REST OF THE TITLE-BAR STRIP IS NATIVE HTCAPTION,
                # with no exceptions any more: OS-driven drag with Aero
                # Snap, double-click maximize, right-click system menu —
                # and, because it bypasses Qt's input routing, a strip that
                # stays LIVE while a modal dialog is open.
                #
                # v15 removed the one carve-out. The theme toggle was a
                # plain Qt button sitting inside this region, so it needed
                # a hand-measured HTCLIENT hole (`_over_theme_button`, DPI
                # -aware physical-pixel mapping that had to track the
                # button's geometry) just to receive a click. It lives in
                # the sidebar's status rail now, and a drag strip with no
                # holes in it is a drag strip that cannot develop a dead
                # spot when a control beside it moves.
                dpr = self.devicePixelRatioF()
                tb_bottom = rect.top + round(titlebar.height() * dpr)
                if y < tb_bottom:
                    return True, 2   # HTCAPTION

                # A MAXIMIZED WINDOW OWNS EVERY REMAINING PIXEL AS CLIENT.
                #
                # "No resize border while maximized" was the intent from the
                # start (see this method's docstring), but it was only ever
                # expressed by NOT answering — the border block above is
                # skipped, nothing else matches, and the message fell through
                # to DefWindowProc on the assumption that Windows would say
                # HTCLIENT because WS_MAXIMIZE is set.
                #
                # That assumption is not ours to make, and it stopped being
                # true: on PySide6 6.11.2 the same window, with byte-identical
                # styles and the same -9,-9 maximized rect, comes back HTLEFT
                # two pixels inside its own left edge, where 6.11.1 did not.
                # The visible symptom is a maximized window showing resize
                # cursors along edges it cannot be resized from, and the
                # regression arrives without a commit — `PySide6>=6.6,<7` in
                # requirements.txt means CI installs whatever shipped most
                # recently.
                #
                # Stating the intent outright costs one line and removes the
                # dependency on a third party agreeing with us. HTCLIENT is
                # correct here by construction: WM_NCCALCSIZE above makes the
                # client area cover the entire window, and the caption zones
                # and title-bar strip have already claimed their pixels.
                if self.isMaximized():
                    return True, 1   # HTCLIENT

            elif (msg.message == self._WM_NCLBUTTONDOWN
                    and msg.wParam in self._HT_CAPTION.values()):
                return True, 0   # consume — no default non-client flicker

            elif msg.message == self._WM_NCLBUTTONUP:
                if msg.wParam == self._HT_CAPTION["min"]:
                    titlebar.set_nc_hover(None)
                    self.showMinimized()
                    return True, 0
                if msg.wParam == self._HT_CAPTION["max"]:
                    titlebar._toggle_max()
                    return True, 0
                if msg.wParam == self._HT_CAPTION["close"]:
                    # The close control works even while a modal dialog is
                    # open (this path bypasses Qt's modal input blocking) —
                    # settle any open dialogs first so their exec() loops
                    # unwind instead of orphaning a floating panel.
                    for widget in QApplication.topLevelWidgets():
                        if isinstance(widget, QDialog) and widget.isVisible():
                            widget.reject()
                    self.close()
                    return True, 0

            elif msg.message == self._WM_ERASEBKGND:
                # "Already erased." The window autofills its own canvas
                # gradient (see _apply_theme) and the shell paints over
                # every pixel of it, so anything DefWindowProc does here is
                # a wasted full-window fill that lands BETWEEN the two —
                # visible during a drag-resize as a flicker in the strip
                # being revealed. Returning non-zero is the documented way
                # to tell Windows the background is the app's business.
                return True, 1

            elif msg.message == self._WM_NCMOUSELEAVE:
                titlebar.set_nc_hover(None)

            elif msg.message == self._WM_ENTERSIZEMOVE:
                # Windows' modal move/size loop is running. The flag used
                # to park the ambient background's full-window repaint for
                # the duration (measured p95 move-step latency 20.45ms
                # against a 5.56ms display frame); with the field deleted
                # there is nothing left to park, but the flag still records
                # the state and _sync_window_state still reads it, so an
                # Aero-snap mid-drag is distinguishable from a real one.
                # Not consumed: DefWindowProc still has to run the loop.
                self._in_size_move = True

            elif msg.message == self._WM_EXITSIZEMOVE:
                self._in_size_move = False

        return super().nativeEvent(eventType, message)


# ============================================================
#  ENTRY POINT
# ============================================================
def main() -> int:
    if sys.platform == "win32":
        # Explicit AppUserModelID: without it, running from source groups
        # Pulse under python.exe on the taskbar with Python's icon.
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "HumamTaibeh.Pulse")
        except (OSError, AttributeError):
            pass
    # Fractional per-monitor DPI (125% / 150% / 175% laptops): pass the
    # exact scale factor through instead of rounding to whole integers,
    # so the UI is pixel-crisp and identically proportioned on every
    # display. Must be set before the QApplication exists.
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("Pulse")
    app.setApplicationVersion(APP_VERSION)
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    icon_path = _locate_icon()
    if icon_path:
        app.setWindowIcon(QIcon(icon_path))

    # Installed AFTER the QApplication exists, because the handler's own
    # notification needs one, and BEFORE the window is built, because
    # construction is one of the two places this exists to cover. See
    # utils/crashlog: a windowed build has no stderr, so without this an
    # exception here ends the process with nothing shown and nothing
    # written.
    crashlog.install(APP_VERSION)

    # ONE PULSE PER SESSION, decided before any window is built. Two
    # instances of this app is not an untidy desktop, it is two elevated
    # engines writing HKLM with no knowledge of each other - see
    # utils/singleton for what that costs the backup layer.
    guard = singleton.SingleInstance()
    if not guard.acquire():
        # The user asked for Pulse; the honest answer is the window they
        # meant. Only exit if the running instance actually ANSWERS -
        # a mutex held by something hung or half-dead must not leave the
        # user with no Pulse at all after they asked for one.
        if singleton.request_activation():
            return 0
    # Held for the life of the process: letting `guard` fall out of scope
    # would close the handle and re-open the door it exists to shut.

    try:
        window = PulseApp()
        window.show()
        # Kept on the window so the listener outlives this frame; a
        # QLocalServer that is garbage collected stops serving, and the
        # symptom would be a second launch that exits without ever raising
        # the first - the worst of both behaviours.
        window._activation_server = singleton.listen_for_activation(
            on_activate=window.raise_to_front)
    except Exception:
        # A failure here means no window will ever appear, so the generic
        # "may not behave correctly until restarted" wording of the hook
        # would be wrong - this IS the end of the run. Report it as such,
        # then exit non-zero rather than falling into an event loop with
        # nothing on screen.
        crashlog.handle(*sys.exc_info())
        guard.release()
        return 1
    try:
        return app.exec()
    finally:
        # Windows frees the mutex when the process dies, so this is for
        # the orderly exit rather than the crash: it makes an immediate
        # relaunch work without depending on how fast the kernel reclaims
        # the handle.
        guard.release()


if __name__ == "__main__":
    sys.exit(main())
