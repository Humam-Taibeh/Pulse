<a name="top"></a>

# Pulse reference

Technical detail moved out of the [README](../README.md).

- [The Live Operations Console](#the-live-operations-console)
- [Architecture & Tech Stack](#architecture--tech-stack)
- [Repository Structure](#repository-structure)
- [Environment & Configuration](#environment--configuration)
- [Building](#building)
- [Available Scripts & Commands](#available-scripts--commands)
- [Task API & Core Modules](#task-api--core-modules)
- [Testing & Continuous Integration](#testing--continuous-integration)

## The Live Operations Console

The execution engine is built for **observability and control**, not fire-and-forget:

- **⏱️ True real-time streaming** — the worker reads the PowerShell pipe in binary chunks through an incremental UTF-8 decoder, so output appears the instant the backend writes it. Every task opens with a timestamped start banner inside the first second.
- **📈 In-place progress** — bare carriage-return rewrites (the progress idiom of `sfc`, `DISM` and `winget`) update a **single console line**, exactly like a real terminal, instead of flooding the log with thousands of percentage lines.
- **🛑 Global kill switch** — a danger-styled **■ Stop Task** button is present for the whole run. One click terminates the entire process tree: the child is assigned to a Windows **Job Object** (`KILL_ON_JOB_CLOSE`) at spawn, with `taskkill /T /F` as the fallback, so even orphaned grandchildren die. It reports a distinct *stopped* outcome — never a fake error.
- **🚦 Execution state pill** — a compact `IDLE / RUNNING / SUCCESS / ERROR / STOPPED` chip mirrors engine state at a glance.
- **📊 Structured verdicts** — each task emits one `##PULSE##META|{…}` envelope (duration, dry-run and elevation flags, succeeded/failed/skipped counts) parsed into `TaskResult.meta`, alongside the human-readable verdict.
- **✅ Visual feedback** — the launching card glows while running, then flashes green or red; glass toasts carry the verdict text.

---

## Architecture & Tech Stack

### Stack

| Concern | Choice | Notes |
|---|---|---|
| GUI framework | **PySide6 (Qt 6.6+)** | Frameless window with real DWM rounded corners (`DWMWCP_ROUND`) and native `WS_THICKFRAME` resize |
| GPU layer | **OpenGL 3.3 Core** via `QOpenGLWidget` | Full-screen-triangle shader; capability-probed at startup |
| Win32 integration | **`ctypes`** (no extra dependencies) | `WM_NCCALCSIZE` hit-testing, DWM attributes, Job Objects, registry/kernel32 system facts |
| Concurrency | **`QThread` + Signals** | Qt widgets are touched from the GUI thread only |
| Engine | **PowerShell 5.1+** | 20 numbered modules dot-sourced into one shared script scope |
| Package manager | **`winget`** (lazy-bootstrapped) | Chocolatey fallback inside the software engine |
| Persistence | **`QSettings`** → `HKCU\Software\HumamTaibeh\Pulse` | No file format to corrupt; every getter degrades to a default |
| Packaging | **PyInstaller (onedir)** + **Inno Setup 6** | Installs to Program Files; `uac_admin` on — the manifest requests `requireAdministrator`, so every launch elevates (v10.7). See [Building](#building). |
| Update channel | **GitHub Releases API** | Digest-verified, unauthenticated, failure-silent; called from `src/frontend/main.py` (background check on launch) and `SelfUpdateDialog` (download/verify/apply). Still needs a release that publishes `SHA256SUMS` to be end-to-end usable. |
| CI | **GitHub Actions** on `windows-latest` | Parse → lint → Pester → pytest |
| Tests | **pytest 8** (1,776) + **Pester 5+** (442) | 111 tests marked `native` need a real window station |

### Data flow

```
   ┌────────────────────────────────────────────────────────────────┐
   │  GUI THREAD  (PySide6)                                         │
   │    menu_structure.py ──renders──▶ main.py ──▶ GlassCard        │
   │                                      │                         │
   │                                 request_task(name)             │
   └──────────────────────────────────────┼─────────────────────────┘
                                          ▼
   ┌────────────────────────────────────────────────────────────────┐
   │  WORKER QThread  (utils/helpers.PowerShellTask)                │
   │    spawn powershell.exe ──▶ assign to Job Object               │
   │    core.ps1 -Task <name> [-AppIds …] [-WhatIf]                 │
   │    binary pipe read ──▶ incremental UTF-8 ──▶ Signal(line)     │
   └──────────────────────────────────────┼─────────────────────────┘
                                          ▼
   ┌────────────────────────────────────────────────────────────────┐
   │  ENGINE  (src/backend/core.ps1 → 30-GuiDispatcher.ps1)         │
   │    switch ($TaskName) { … } ──▶ module function                │
   │    stdout:  live output                                        │
   │             ##PULSE##DATA|{json}      optional payload         │
   │             ##PULSE##META|{json}      metrics envelope         │
   │             ##PULSE##SUCCESS|message  ── exactly one verdict   │
   │             ##PULSE##ERROR|message   ──┘                       │
   └────────────────────────────────────────────────────────────────┘
```

### Design contracts

These are intended to be enforced by tests rather than by convention — coverage is real but not exhaustive:

- **`menu_structure.py` is the single source of truth.** Adding a button means adding *one dict* — `main.py` renders whatever is defined there, with zero UI code changes.
- **Every GUI task maps 1:1** to a `switch ($TaskName)` case in `Invoke-GuiTask`, which must emit exactly one sentinel-prefixed verdict line. The `##PULSE##` sentinel exists so no external tool's stray output can spoof a result; the frontend scans **backwards** for it.
- **One terminal signal per task.** The worker emits exactly one of `finished` / `failed` / `cancelled`. The kill switch and the timeout watchdog only terminate the process — the read loop owns the verdict, so the UI can never receive conflicting outcomes.
- **Tweaks are data, not code.** Each tweak declares its registry paths, on/off values and description; one generic engine function applies, snapshots and reverses all of them.
- **Read-only means read-only.** `11-StateProbe`, `12-HealthReport`, `13-Activation` and `14-Inspectors` mutate nothing — they run every time a report opens, so a mutating probe would change the very system it claims to describe.
- **The engine is never resolved from a user-writable directory.** `resources.py` splits `bundled_roots()` from `user_roots()`: playbooks are user-extensible, `core.ps1` is not. Elevation anchors (`powershell.exe`, system binaries) are absolute paths, never `$env:PATH` lookups.
- **The shell is unconditionally opaque.** No `WA_TranslucentBackground`, ever; shell gradient tokens must be solid hex. Pinned by pixel-level and Win32-level tests.
- **Frame cost is a budget.** Whole-window render is held under a 12 ms median ceiling by `tests/test_shell_budget.py`.
- **No `QGraphicsEffect` in steady state, no `setStyleSheet()` inside timers.** Glows are painted directly in `paintEvent`; QSS is rebuilt once per theme switch.

---

## Repository Structure

```
Pulse/
│
├── VERSION                          # the ONE version fact everything quotes
├── start.bat                        # Dev launcher: layout check + venv + GUI
├── main.spec                        # PyInstaller recipe (onedir PULSE bundle)
├── pytest.ini                       # Test config and the `native` marker
├── requirements.txt                 # Runtime dependency (PySide6)
├── requirements-dev.txt             # + PyInstaller, pytest
├── PSScriptAnalyzerSettings.psd1    # Lint rule set; every exclusion carries a rationale
│
├── src/
│   ├── backend/
│   │   ├── core.ps1                 # Thin orchestrator: params, elevation, module loader
│   │   └── modules/                 # 20 single-responsibility engine modules
│   │       ├── 00-Foundation.ps1        # logging, console vocabulary, dry-run primitives
│   │       ├── 01-Catalogs.ps1          # ALL data: tweaks, app catalogs, services, bloatware
│   │       ├── 02-Safety.ps1            # restore points, snapshots, backups, rollback
│   │       ├── 03-Environment.ps1       # winget bootstrap, PATH doctor, JAVA_HOME
│   │       ├── 04-SoftwareEngine.ps1    # Smart-Deploy, winget/choco engine, version audit
│   │       ├── 05-Startup.ps1           # startup discovery + per-entry manager
│   │       ├── 06-Tweaks.ps1            # tweak engine, power, network, Edge/OneDrive removal
│   │       ├── 07-Maintenance.ps1       # SFC/DISM, cache clean, disks, services optimizer
│   │       ├── 08-Privacy.ps1           # bloatware, telemetry, ad ID, activity history
│   │       ├── 09-SystemInfo.ps1        # read-only system insight
│   │       ├── 10-Office.ps1            # Office Deployment Tool suite
│   │       ├── 11-StateProbe.ps1        # read-only "is this tweak applied?" probe
│   │       ├── 12-HealthReport.ps1      # read-only health + configuration-drift snapshot
│   │       ├── 13-Activation.ps1        # read-only Windows/Office licence report
│   │       ├── 14-Inspectors.ps1        # power health, restore points, storage scan
│   │       ├── 15-Network.ps1           # per-adapter DNS profile switching
│   │       ├── 16-ContextMenu.ps1       # shell context-menu extension manager
│   │       ├── 17-Leftovers.ps1         # leftovers of uninstalled software — scan, backed-up purge, restore
│   │       ├── 20-Menus.ps1             # the full interactive terminal experience
│   │       └── 30-GuiDispatcher.ps1     # Invoke-GuiTask — the GUI task contract
│   │
│   ├── frontend/
│   │   ├── main.py                  # Orchestration ONLY: pages, navigation, task pipeline
│   │   ├── menu_structure.py        # SINGLE SOURCE OF TRUTH for the menu hierarchy
│   │   ├── theme.py                 # Dual-theme tokens, QSS factories, DWM glass
│   │   ├── widgets.py               # TitleBar, GlassCard, LiveConsole, StatePill, dialogs
│   │   ├── animations.py            # Glow, shimmer, cascade, page fade (60 fps doctrine)
│   │   ├── brand.py                 # The Pulse mark — one geometry for app, icon, installer
│   │   ├── i18n.py                  # English/Arabic UI strings, RTL rules
│   │   ├── i18n_catalog.py          # Arabic for every catalog title and description
│   │   ├── playbooks.py             # Playbook loading, validation and step runner
│   │   └── health_report.py         # Pure HTML/JSON rendering of the drift report
│   │
│   └── utils/
│       ├── helpers.py               # PowerShellTask engine: streaming reader, Job Object
│       ├── resources.py             # Where Pulse's files live (bundled vs user roots)
│       ├── prefs.py                 # QSettings-backed preferences + per-task history
│       ├── updater.py               # Digest-verified self-updater (no Qt, pure logic)
│       ├── appicons.py              # Vendor icon resolution for catalog rows
│       ├── nativeicons.py           # An installed app's own icon, extracted from its binary
│       ├── crashlog.py              # Last-resort excepthook: a crash always leaves a log
│       ├── datastore.py             # Everything Pulse stores on disk, and how to remove it
│       ├── singleton.py             # One Pulse per desktop session
│       └── version.py               # Reads VERSION; the only version accessor
│
├── playbooks/                       # Shipped JSON baselines (user-extensible)
│   ├── gamer-rig.json
│   ├── privacy-hardening.json
│   └── post-install-clean.json
│
├── assets/
│   ├── pulse.ico                    # App, exe and installer icon (generated — 9 native layers)
│   ├── brand/                       # Logo masters: icon + mark as SVG and 512px PNG (generated)
│   ├── installer/                   # Setup wizard banner and header art (generated)
│   └── appicons/                    # Bundled vendor SVG marks
│
├── installer/
│   └── pulse.iss                    # Inno Setup 6 script (stable AppId, Program Files)
│
├── tools/
│   ├── build_release.ps1            # Bundle + Setup + SHA256SUMS in one command
│   ├── make_brand.py                # Renders pulse.ico + assets/brand/ from brand.py
│   ├── make_installer_art.py        # Renders the Setup wizard art from the brand mark
│   ├── fetch_app_icons.py           # Build-time vendor icon fetcher
│   ├── create_dev_signing_cert.ps1  # Local test-only code-signing certificate
│   └── diagnose_edge_bleed.py       # Rendering-artifact bisector (dev diagnostics)
│
├── tests/                           # 1,776 collected pytest tests
│   ├── conftest.py                  # Preference isolation + `native` auto-skip
│   ├── backend/                     # 442 Pester tests (safety, startup, leftovers, hardening, …)
│   └── test_*.py                    # contract, rendering, updater, playbooks, budgets …
│
└── .github/workflows/
    ├── ci.yml                       # Four gates, ordered cheapest-first
    └── release.yml                  # Tag -> build -> verify -> publish
```

---

## Environment & Configuration

**Pulse ships no `.env` file and requires none.** It is a desktop application with no service credentials, no API keys and no database connection string — every runtime path is resolved from the executable's own location or from Windows' own environment (`%LOCALAPPDATA%`, `%SystemRoot%`, `%USERPROFILE%`). Configuration that *is* available comes in two forms.

### Optional environment variables

Set these only to override a decision Pulse makes for itself.

| Variable | Values | Purpose |
|---|---|---|
| `QT_QPA_PLATFORM` | `offscreen` | Standard Qt switch. Under it the 100 `native` tests auto-skip — useful for headless experimentation, **not** supported for CI (see [Testing](#testing--continuous-integration)). |

```powershell
# Example: force the raster field on a machine with a flaky GL driver
python src\frontend\main.py
```

### Runtime state locations

| What | Where |
|---|---|
| Preferences (theme, geometry, drawer, task history) | `HKCU\Software\HumamTaibeh\Pulse` |
| Tweak & service snapshots (the rollback data) | `HKCU\Software\Pulse` |
| Session log (5 MB rotation, 5 archives) | `%LOCALAPPDATA%\Pulse\logs\Pulse_Log.txt` |
| Edge / OneDrive backups | `%USERPROFILE%\Desktop\Pulse_*Backup` |
| User-supplied playbooks | `playbooks\` beside the executable, or the repo's `playbooks/` |

> **Extending playbooks:** drop `workstation-standard.json` into the `playbooks` folder next to `PULSE.exe`. It is validated against the live task catalog at load time and appears in the Playbooks dialog on the next launch — no rebuild, no Python.

---

## Building

One command produces all three release artifacts:

```powershell
.venv\Scripts\activate
.\tools\build_release.ps1
```

| Output | Description |
|---|---|
| `dist\PULSE\` | The onedir bundle — portable, no Python required on the target |
| `dist\PULSE_Setup_v<VERSION>.exe` | The Inno Setup wizard |
| `dist\SHA256SUMS` | Digests for both |

**`SHA256SUMS` is not optional.** `verify()` in `src/utils/updater.py` refuses to hand a downloaded installer to the installer step unless its digest appears in this file — that refusal is a loud `UpdateError`, not a silent one. As of v10.3 the GUI does call `check()`/`download()`/`verify()` (see [Safety Model](../README.md#safety-model)), so a release published without `SHA256SUMS` now fails loudly in `SelfUpdateDialog`'s error page — rather than harmlessly, as it did before the GUI had a call site at all. Publish it with every release.

> **v10.4.0 is the first release this pipeline actually produced.** Its assets are `PULSE_Setup_v10.4.0.exe` (~35 MB) and `SHA256SUMS`, both emitted by `tools\build_release.ps1` from the repo's `VERSION` file. Anything published before it — notably v10.3's single ~46 MB `Pulse.exe` — was not built this way and ships no checksum file, so the in-app updater declines it. Older assets remain on [Releases](https://github.com/Humam-Taibeh/Pulse/releases) as history, not as a description of this section.

Everything is stamped from the repo's `VERSION` file: the GUI imports it, PowerShell reads it, the PyInstaller spec writes it into the Windows version resource, Inno Setup preprocesses it into the output filename, and CI tags from it. Nothing computes the version; everything quotes it.

```powershell
.\tools\build_release.ps1 -SkipInstaller   # bundle only (no Inno Setup required)
.\tools\build_release.ps1 -KeepBuild       # skip the clean; faster, riskier
pyinstaller main.spec                      # the bundle step on its own
```

> **Why onedir, and why Program Files.** One-file self-extraction to `%TEMP%` is slower and a well-known AV heuristic (UPX is disabled in the spec for the same reason). Installing to Program Files is a security decision, and it matters *more* now that every launch elevates: if the executable lived in a user-writable directory, any process running as the user could replace it and the next launch would run that code with an Administrator token — a straight privilege-escalation path. Program Files is not writable without elevation, which closes it.

---

## Available Scripts & Commands

| Command | What it does |
|---|---|
| `start.bat` | Dev launcher — layout check, venv activation, GUI start |
| `python src\frontend\main.py` | Start the GUI directly |
| `powershell -File src\backend\core.ps1` | Interactive terminal engine (self-elevating) |

### Where Pulse keeps its files

Everything Pulse writes for itself lives under one root, and nothing is
written to the Desktop:

```
%LOCALAPPDATA%\PULSE\
├── Logs\            Pulse_Log.txt + up to 5 rotated archives (5 MB each)
├── Backups\
│   ├── Edge\        version + Preferences/Bookmarks/Favicons before a purge
│   ├── OneDrive\    local files rescued before OneDrive is removed
│   ├── Startup\     shortcuts moved aside by the Startup Manager
│   └── Drivers\     third-party driver packages exported by Driver Backup
└── updates\         installers the self-updater has downloaded
```

Through v10.6 the four backup folders sat on the **Desktop** (`Pulse_EdgeBackup`
and friends) — the log had already moved to LocalAppData in v6.1 because a
OneDrive-synced Desktop turned every appended line into sync traffic, and the
backups had the same problem plus the clutter. The engine **moves** any legacy
folder it finds into the root on start, including the pre-rebrand `HTCore_*`
names, so an upgraded machine keeps its snapshots.

| `powershell -File src\backend\core.ps1 -WhatIf` | Full dry-run of the terminal engine — zero mutations |
| `powershell -File src\backend\core.ps1 -Task <Name>` | Run one task headlessly; emits a single verdict line |
| `python -m pytest tests` | The full 1,776-test regression suite |
| `python -m pytest tests -m native` | Only the tests needing a real window station |
| `python -m pytest tests -m "not native"` | The headless-safe subset |
| `Invoke-Pester -Path tests\backend` | The 442-test Pester suite (backup/restore, startup, leftovers, hardening) |
| `Invoke-ScriptAnalyzer -Path src\backend -Recurse -Settings .\PSScriptAnalyzerSettings.psd1` | Lint the engine — must report **zero** findings |
| `pyinstaller main.spec` | Build `dist\PULSE\` |
| `.\tools\build_release.ps1` | Build bundle + installer + `SHA256SUMS` |
| `python tools\fetch_app_icons.py` | Refresh the bundled vendor icon marks |
| `iscc installer\pulse.iss` | Compile the installer by hand |

---

## Task API & Core Modules

### The dispatch contract

The GUI always invokes `core.ps1` — never a module file directly.

```powershell
core.ps1 -Task <Name>                                    # dispatch one task
core.ps1 -Task InstallCatalogApps -AppIds "Git.Git,Valve.Steam"
core.ps1 -Task StartupDisableItem -StartupItemId "<id>"  # own param: ids may contain commas
core.ps1 -Task InstallOfficeODT -OfficeSetupPath <p> -OfficeConfigPath <p>
core.ps1 -Task StorageScan -ScanPath "D:\"
core.ps1 -Task NetworkProfiles -AdapterName "Ethernet" -DnsProfile cloudflare
core.ps1 -Task <Name> -WhatIf                            # dry-run: report, never mutate
```

**Response protocol** — every task writes free-form output to stdout, then closes with:

| Sentinel line | Cardinality | Meaning |
|---|---|---|
| `##PULSE##SUCCESS\|message` | exactly one of these two | The verdict. Single source of truth for the outcome. |
| `##PULSE##ERROR\|message` | ↑ | |
| `##PULSE##DATA\|{json}` | 0..n *(last wins)* | Structured payload — version audits, reports, scan results |
| `##PULSE##META\|{json}` | exactly one | Metrics envelope: task, duration, dry-run/elevation flags, succeeded/failed/skipped counts. Emitted from `finally`, so every exit path is measured. |

An unknown task name is answered with `##PULSE##ERROR|Unknown task: <name>`. A task requiring elevation in an unelevated session is refused *before* it starts — reachable when the engine is driven directly, since the packaged GUI always runs elevated.

### Task catalog

53 task identifiers are reachable from the UI: 43 dispatch to the engine, and 10 prefixed with `@` are handled locally by the GUI. (Counted from `menu_structure.iter_leaf_items()` for v10.13.0 — the previous figures had drifted and the table below was missing seven engine tasks.)

| Domain | Tasks |
|---|---|
| **Software** | `InstallCatalogApps` · `InstallOfficeODT` · `UpdateSelectedApps` · `StartupReport` · `VerifyEnvironment` · `PathConflictReport` · `PathSanitize` · `RemoveBloatware` · `RemoveEdge` · `RestoreEdge` · `RemoveOneDrive` · `RestoreOneDrive` · `LeftoversPurge` · `LeftoversRestore` |
| **Tweaks & UI** | `DarkMode` · `MinimalistTaskbar` · `ClassicContextMenu` · `GameMode` · `DisableMouseAccel` · `UltimatePowerPlan` · `ContextMenuScan` |
| **Network** | `NetworkOptimization` · `NetworkProfiles` · `NetworkAdapterReport` · `NetworkDriverCheck` · `NetworkStackReset` |
| **Privacy** | `DisableTelemetry` · `DisableAdvertisingID` · `DisableActivityHistory` |
| **Maintenance** | `RunSFC` · `CleanCache` · `OptimizeDrives` · `RemoveWindowsOld` · `DisableHibernation` · `EnableHibernation` · `DriverBackup` · `DriverScan` |
| **Storage & info** | `DriveSpaceReport` · `StorageScan` · `SystemInfo` |
| **Recovery** | `CreateRestorePoint` · `ResetTweaks` · `RestoreServices` |
| **Local (`@`)** | `@playbooks` · `@health_report` · `@activation` · `@power_health` · `@restore_points` · `@open_log` · `@open_onedrive_backup` · `@open_edge_backup` · `@open_leftovers_backup` · `@data_hygiene` |

Local `@` actions open a Pulse surface instead of spawning a task through the main pipeline; the dialogs that need engine data (`HealthReport`, `ActivationStatus`, the inspectors) run their own `PowerShellTask`. `tests/test_contract.py` fails if any GUI task lacks a dispatcher case, or if any dispatcher case becomes unreachable without being allow-listed.

### Playbook schema

```jsonc
{
  "id": "gamer-rig",
  "name": "Gamer Rig Setup",
  "icon": "🎮",
  "description": "Latency, power and input tuned for play, with the launchers installed last.",
  "steps": [
    { "task": "CreateRestorePoint", "note": "Always first — everything after this is undoable." },
    { "task": "GameMode",           "note": "Game Mode on, background recording off." },
    { "task": "InstallCatalogApps", "note": "Launchers plus the matching GPU suite.",
      "app_ids": ["Valve.Steam", "EpicGames.EpicGamesLauncher"],
      "optional": true }
  ]
}
```

A step is *just* a task name, dispatched through exactly the same contract a card click uses — so a playbook can never reach anything the GUI could not already reach, and no step needs a dispatcher case of its own. A failed **required** step halts the run; a step marked `"optional": true` records the failure and continues. Every playbook is validated against the live catalog at load time, and an invalid one is *reported*, never silently skipped: a technician who mistyped a task name needs to know before they walk away, not after.

---

## Testing & Continuous Integration

```powershell
python -m pytest tests -v          # 1,776 collected tests
Invoke-Pester -Path tests\backend  # 442 tests
```

The pytest suite covers the engine contract, rendering and paint caches, the frame budget, window state and native Win32 behaviour, dialogs, packaging, the updater, playbooks, history and resources. **Around 100 tests are marked `native`** — they hit-test the non-client area, query DWM and pump real Win32 messages, none of which exist on Qt's offscreen platform. `conftest.py` skips them automatically if the suite ever lands somewhere headless. The figure is not counted by hand — every hand-counted number in this file had drifted by the time anyone re-read it — it is what `pytest --collect-only -m native` reports, which was 99 of 1,309 when this line was written. Re-run that rather than trusting this sentence.

The Pester suite does **real registry I/O**, deliberately — mocking the registry would test the mock, and invariants like first-write-wins and the `__NOTSET__` sentinel only bite against a real hive. Everything is confined to a throwaway key and removed in `AfterAll`; nothing needs elevation.

CI runs four gates on `windows-latest`, ordered cheapest-first so an obvious break reports in seconds:

| # | Gate | Budget |
|---|---|---|
| 1 | Every `.ps1` tokenizes | ~10 s |
| 2 | PSScriptAnalyzer — **zero** findings against the tuned rule set | ~40 s |
| 3 | Pester — the backup/restore engine actually executes | ~1 m |
| 4 | pytest — with a **floor assertion** that the native tests really ran | ~3 m |

Gate 4's floor exists because a runner that lost its desktop session would still report green while silently testing a quarter of the suite. It fails loudly instead.

Both workflows run on `windows-latest` and nothing else. There is no Linux
fallback to be had: the GUI tests pump real Win32 messages and the engine
calls DWM, the registry and `winget`.

### Releases are automated

[`release.yml`](../.github/workflows/release.yml) is tag-driven. Pushing a
`vX.Y.Z` tag is the entire release procedure:

```powershell
git tag -a v10.12.0 -m "Pulse v10.12.0"
git push origin v10.12.0
```

| Step | What it does |
|---|---|
| **Gates** | Calls `ci.yml` as a reusable workflow — the *same* four gates, not a second copy. A commit CI rejects cannot be released. |
| **Tag ↔ `VERSION`** | Refuses a tag that disagrees with the `VERSION` file. The installer is named from the file and the updater compares against the tag, so a mismatch ships an update that reinstalls itself forever. |
| **Build** | Runs [`tools/build_release.ps1`](../tools/build_release.ps1) — the same script a developer runs locally, not a reimplementation of it. |
| **Verify** | Re-hashes the installer and checks `SHA256SUMS` actually lists *that* filename with *that* digest. |
| **Publish** | Creates the GitHub release with the installer and `SHA256SUMS` attached, and the release body taken from this version's `CHANGELOG.md` section. |

The verify step exists because the failure it catches is invisible from the
releases page: `updater.py` declines any download whose digest is not
published in `SHA256SUMS`, so a release missing that file — or carrying one
that names a different filename — looks perfectly fine to a human and reads
as "no update available" on every installed copy. Every release before v10.4
had exactly that defect.

Releases are **never** marked as GitHub prereleases, regardless of the beta
language above: `updater.py` reads `/releases/latest` on its primary path,
and that endpoint excludes prereleases.

`workflow_dispatch` runs the identical build **without** publishing, so the
pipeline can be exercised from a branch before a tag is cut.

### A note on the GPU measurement

The ambient-field figures this section used to qualify — ~10.9% of one core on the GPU path against 40.2% for raster at 60 fps — described a background that no longer exists. v10.6 deleted the field, both renderers and the occlusion system built to afford them; the canvas is now a static gradient and costs nothing to leave on screen. The numbers are kept in the v10.4.0 changelog entry as the record of why the GPU path was built, not as a claim about anything that ships.

**There is no committed benchmark harness, and these numbers are not reproducible from this repository.** No hardware, OS or driver version was recorded. The performance test that *is* in the suite ([test_shell_budget.py](../tests/test_shell_budget.py)) measures per-paint cost in milliseconds against a frame budget — a different metric, which does not corroborate a CPU-percentage claim. Treat the ratio as directionally indicative of the author's hardware, not as a benchmark. The same caveat applies to the "0.000 card repaints per frame" figure in that docstring.


---

[Back to top](#top) · [README](../README.md)

## Features in detail

### Software Management
- **Curated `winget` catalogs** across four tabs — Browsers & Media, Development & Tools, Gaming Launchers, System Runtimes & Utilities — with a per-app checkbox selector, live search and **authentic full-colour vendor logos** — the real artwork, gradients and all, each centred at 20px in a uniform 36px well. 36 of the 37 bundled marks are full colour (Cursor's own brand cube is monochrome); six catalog apps have no authentic logo in any open licensed set and fall back to the app's own installed binary artwork, then to a neutral "no logo available" glyph. Nothing is ever invented
- **Update Center** — live audit of installed apps with per-app version deltas; update exactly what you tick
- **Microsoft Office Suite** deployment through the official ODT, driven by an in-app wizard
- **Startup Manager** — Run keys, Startup folders and third-party sign-in / boot **scheduled tasks**, each with an instant, reversible toggle (`\Microsoft\Windows\` tasks are never listed). Where Windows' Diagnostics-Performance log is readable, a row says how long that entry **actually** delayed recent boots — `DELAYS BOOT 3.8s` — and everywhere else the badge is labelled an estimate rather than passing for a measurement
- **Leftovers Cleaner** — finds what uninstalled software left behind: startup entries and scheduled tasks whose program is **provably** gone from a mounted local disk, app folders their own uninstaller marked dead, and right-click entries pointing at deleted binaries. Nothing under Windows' own directories is ever flagged, and name-alike folders are deliberately not guessed at. Every purge re-scans first, takes a restore point, and backs each item up — `.reg` exports, task XML, and folders **moved** aside rather than deleted, indexed under `HKCU\Software\Pulse\Backups` — so *Restore Last Purge* puts it all back
- **PATH Doctor** (`VerifyEnvironment`) — resolves Git, Python, Java, Node, VS Code, GCC and Ollama, repairs missing user-PATH entries from known install roots, and sets `JAVA_HOME` when resolvable — then **scans the whole system PATH** (both scopes, read from the registry) for dead and duplicate entries. Every finding is one scannable `[TAG] name -> path` line; the PATH scan reports and never removes, because a folder that is merely offline looks exactly like a dead one

### System & Tweaks
- **Data-driven tweak engine** — every tweak (Dark Mode, Mouse Acceleration, Minimalist Taskbar, Classic Context Menu, Game Mode) is a *declarative catalog entry* processed by one generic function, not bespoke code
- **Pulse Power Plan** — unlocks the hidden Ultimate Performance scheme
- **Network & Ping Optimizer** plus **DNS Profiles** — per-adapter switching to Cloudflare / Quad9 / AdGuard, each with a real way back
- **Right-Click Menu Manager** — prune shell context-menu extensions through Windows' own official block list
- **Edge & OneDrive removal** with automatic pre-removal backups and one-click reinstall/restore. Edge's purge resolves its own versioned `setup.exe`, disables both EdgeUpdate services and unregisters its scheduled tasks before removing the payload — and when a build **refuses** (`setup.exe` exit 93, winget 1603) it escalates rather than retrying: Microsoft's own `AllowUninstall` EdgeUpdate policy, then the DMA-compliant EEA path, then forceful Appx de-registration *and* de-provisioning so it cannot return for the next user. Both the policy and the region are restored in a `finally`. OneDrive's evacuates **every** local sync root — the personal folder, each `OneDrive - <Organisation>` tenant folder, and any root redirected off the profile — into `%LOCALAPPDATA%\PULSE\Backups\OneDrive` before the uninstaller runs, treats "already not installed" as success, and clears the leftover `HKCU\Software\Microsoft\OneDrive` hive plus any folders left **empty** (never one that still holds a file). Each hub offers a third row that opens what was saved

### Maintenance & Security
- **SFC + DISM automation** with in-place retry logic and live scan progress
- **Aggressive cache clean**, drive optimization, `Windows.old` removal, hibernation toggle
- **Storage Analyzer** — what is actually filling a drive
- **Driver backup** and missing-driver scan
- **Restore Point Browser** — every System Restore checkpoint on the machine, listed

### Privacy
- Bloatware removal, telemetry shutdown, Advertising ID and Activity History disablement — three granular, individually probeable actions. The old composite "Apply ALL Privacy Settings" card is gone: bundling is the job of the **Playbooks** below, which compose named steps a user can see, reorder and drop
- The purge's 48-row catalog carries **quick-select pills** — *Select All Installed* and *Select All Stubs*, which are different decisions (an app registered on this PC versus a Start-menu tile Windows has not downloaded yet) — plus a **debounced filter** by name or package ID. Neither pill can touch the optional Xbox tier, and both are scoped to what the filter is actually showing

### Reporting & Automation
- **Health & Drift Report** — read-only snapshot of applied-tweak drift, drives, restore-point status, startup load and system facts, exportable as a **self-contained HTML deliverable** (inline styles, no scripts, opens offline years later) or as diffable JSON
- **Ctrl+K command palette** — fuzzy search over every operation, with typo tolerance (a bounded Damerau-Levenshtein pass, so `cahce` finds Aggressive Cache Clean), **Arabic query support** (Arabic words for update, clean and speed up reach the operations they name, with common letter variants and diacritics normalised away), and English verb matching (`uninstall` finds Remove Bloatware)
- **Playbooks** — declarative machine baselines as JSON (*Gamer Rig Setup*, *Privacy Hardening*, *Post-Install Clean*), validated against the live catalog at load time, previewable under `-WhatIf`, and run one step at a time through the ordinary dispatcher
- **Activation Status** — read-only Windows & Office licence report (state, channel, expiry) in plain English; it reports only, and hands activation itself off to Windows' own settings page
- **Battery & Power Health** — wear level, cycle count, active power plan
- **Session log** at `%LOCALAPPDATA%\Pulse\logs\` (5 MB rotation, 5 archives), viewable in-app

### Experience
- **A static obsidian canvas** — one two-stop gradient (`#101216` → `#090A0B`), and nothing else. v10.5 froze the ambient field; v10.6 deleted it, along with its OpenGL renderer, its capability probe, its frame governor and the occlusion system that existed to make a moving background affordable. An idle window now paints nothing at all
- **Three theme modes** — Premium Dark, Clean Light, and **System Sync**, which follows Windows' own light/dark setting and changes with it while the app is open. What is read from Windows is the *preference*, never a colour: every token still comes from Pulse's own two palettes, whose semantic per-module accents resolve differently per theme so light mode clears its contrast floors
- **`Ctrl+K` command palette** over the whole catalog, plus a full keyboard layer (grid navigation, module jumps, filter, shortcut sheet)
- **A Settings surface** — grouped the way Windows 11 groups its own: appearance, system protection (the newest restore point, and a button to take one), configuration management, and updates (a second, synced view onto the same self-updater check the sidebar badge already drives — one source of truth, two places to read it). *Export Setup* writes this PC's applied tweaks and catalogued apps to a `.pulse.json` profile and *Import & Apply* runs one on another machine — a profile **is** a playbook, so it is validated against the live catalog and can never name an operation the GUI could not already run. Pinned to the very bottom of the sidebar, past the module list, matching the Fluent/Windows-11 placement for a Settings destination
- **English / Arabic display language** — a manual choice under Settings → General, scoped to the surfaces a user reaches before choosing what to do (Settings itself, the sidebar's own chrome, shared dialog chrome), not a full-app translation yet. Choosing Arabic mirrors the shell's layout direction independently of what has been translated so far — RTL is a layout question, not a translation one — with [frontend/i18n.py](../src/frontend/i18n.py) naming exactly what still reads in English and why
- **Durable preferences** — the theme CHOICE (including "follow Windows"), the display language, window geometry and drawer state survive restarts; per-task history powers each card's *"Ran 3d ago · ~2m"* caption and its `ACTION DUE` badge
- **Self-updater** ([utils/updater.py](../src/utils/updater.py)) with SHA-256 verification and a silent-on-failure network policy, wired into the GUI via a background check on launch plus the sidebar footer's version label ("Check for updates" on click). Live from v10.4 onward: `tools/build_release.ps1` emits `SHA256SUMS` beside the installer, which is what the updater verifies a download against — see [Safety Model](../README.md#safety-model).
