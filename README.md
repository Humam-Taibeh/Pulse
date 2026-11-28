<a name="top"></a>

<div align="center">

<img src="assets/brand/pulse-icon.svg" width="96" alt="Pulse" />

# Pulse

**A Windows orchestration toolkit — a data-driven PowerShell engine wrapped in a GPU-accelerated, glass-morphism PySide6 command center, with a real-time operations console, declarative playbooks, and a global kill switch.**

> ### 🧪 Beta software
> **Pulse is pre-release software.** It is unsigned, has had no third-party security review, and modifies the registry, services and installed software on the machine it runs on. The safety layers described below are real and tested, but they are not a substitute for your own backup. Run it on a machine you can afford to restore.

[![Back to profile](https://img.shields.io/badge/%E2%86%90%20Profile-24292f?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Humam-Taibeh)
[![Quick start](https://img.shields.io/badge/Quick%20start-0969da?style=for-the-badge)](#quick-start)
[![Download release](https://img.shields.io/badge/Download-2ea44f?style=for-the-badge)](https://github.com/Humam-Taibeh/Pulse/releases/latest)
[![Full reference](https://img.shields.io/badge/Reference-6f42c1?style=for-the-badge)](docs/REFERENCE.md)
[![Report a bug](https://img.shields.io/badge/Report%20a%20bug-b35900?style=for-the-badge)](https://github.com/Humam-Taibeh/Pulse/issues/new/choose)

[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D6?logo=windows&logoColor=white)](#prerequisites)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](#prerequisites)
[![PowerShell](https://img.shields.io/badge/powershell-5.1%2B-5391FE?logo=powershell&logoColor=white)](#prerequisites)
[![GUI](https://img.shields.io/badge/GUI-PySide6%20(Qt%206)-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![Release](https://img.shields.io/github/v/release/Humam-Taibeh/Pulse?label=release&color=blueviolet&logo=github)](https://github.com/Humam-Taibeh/Pulse/releases/latest)
[![Tests](https://img.shields.io/badge/tests-1%2C776%20pytest%20%2B%20442%20Pester-success)](docs/REFERENCE.md#testing--continuous-integration)
[![CI](https://github.com/Humam-Taibeh/Pulse/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/Humam-Taibeh/Pulse/actions/workflows/ci.yml)
[![Release build](https://github.com/Humam-Taibeh/Pulse/actions/workflows/release.yml/badge.svg)](https://github.com/Humam-Taibeh/Pulse/actions/workflows/release.yml)
[![Lint](https://img.shields.io/badge/PSScriptAnalyzer-0%20findings-brightgreen?logo=powershell&logoColor=white)](PSScriptAnalyzerSettings.psd1)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

*Built for power users, IT technicians, and developers who need a repeatable and auditable way to deploy, tune, repair, and report on a Windows machine — from a single launcher.*

[Features](#key-features) · [Quick start](#quick-start) · [Safety](#safety-model) · [Reference](docs/REFERENCE.md) · [How it was built](#how-it-was-built)

</div>

---

## Overview

Setting up or rescuing a Windows machine is a long tail of manual work: install twenty apps one at a time, hunt registry keys for the same five tweaks, run `sfc`/`DISM` and watch a console, strip telemetry, purge Edge and OneDrive, back up drivers — then do it all again on the next machine, with no record of what changed and no reliable way back.

**Pulse** collapses that into one application. It pairs two layers bound by a single strict contract:

| Layer | Technology | Role |
|---|---|---|
| 🖥️ **Frontend** | Python 3.10+ · PySide6 (Qt 6) | Frameless glass shell, dual themes, static obsidian canvas, real-time streaming console with live phase reporting, global kill switch, command palette, toasts |
| ⚙️ **Backend** | PowerShell 5.1+ — 20 modules, ~10k lines | Data-driven engine for deployment, tweaks, maintenance, privacy, recovery and read-only reporting |

**The GUI never touches the system itself.** Every card dispatches a *named task* to `core.ps1` on a background `QThread`; the engine executes it, streams progress to the UI as it happens, and closes with exactly one machine-parseable verdict line. The same engine also runs **fully standalone** as a self-elevating terminal application with a hierarchical menu — no Python required.

> **Two different "module" counts, both correct.** The release notes describe a **4-module core architecture**; this README counts **20 backend modules**. They are not in conflict — they count different layers. The **4** are the top-level modules a *user* navigates in the sidebar: Software Management, System & Tweaks, Maintenance & Security, and Utilities & Tools (defined as the four top-level entries in [menu_structure.py](src/frontend/menu_structure.py), each with its own semantic accent token). The **20** are the numbered PowerShell engine files under [src/backend/modules/](src/backend/modules/) that those four surfaces dispatch into — `00-Foundation` through `30-GuiDispatcher`. One user-facing module is served by many engine files: *Maintenance & Security*, for instance, draws on `02-Safety`, `07-Maintenance`, `08-Privacy` and `14-Inspectors`.

Every module follows the same lifecycle:

> **preview → confirm → snapshot → apply → log**

### Why it's different

- **Little is guessed.** Card state (`APPLIED` chips, the Health & Drift report) comes from a strictly read-only probe that queries the live system — not a cache the GUI could disagree with reality about.
- **Designed to be recoverable.** A restore point, per-tweak registry snapshots and per-service state snapshots are captured *before* the first mutation of a session. *Reset All Tweaks* restores **your** prior values, not Microsoft's defaults.
- **Nothing is opaque.** Every action streams live, ends with a verdict plus a structured metrics envelope, and is appended to a rotated session log you can open from inside the app.
- **Nothing downloaded is trusted.** The self-updater refuses to execute any installer whose SHA-256 is not published in the release's `SHA256SUMS` — which also means it declines a release that ships without one — as every release before v10.4 did. See [Safety Model](#safety-model).

---

## Key Features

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
- **English / Arabic display language** — a manual choice under Settings → General, scoped to the surfaces a user reaches before choosing what to do (Settings itself, the sidebar's own chrome, shared dialog chrome), not a full-app translation yet. Choosing Arabic mirrors the shell's layout direction independently of what has been translated so far — RTL is a layout question, not a translation one — with [frontend/i18n.py](src/frontend/i18n.py) naming exactly what still reads in English and why
- **Durable preferences** — the theme CHOICE (including "follow Windows"), the display language, window geometry and drawer state survive restarts; per-task history powers each card's *"Ran 3d ago · ~2m"* caption and its `ACTION DUE` badge
- **Self-updater** ([utils/updater.py](src/utils/updater.py)) with SHA-256 verification and a silent-on-failure network policy, wired into the GUI via a background check on launch plus the sidebar footer's version label ("Check for updates" on click). Live from v10.4 onward: `tools/build_release.ps1` emits `SHA256SUMS` beside the installer, which is what the updater verifies a download against — see [Safety Model](#safety-model).

---

## Prerequisites

| Requirement | Minimum | Notes |
|---|---|---|
| **Windows** | 10 / 11, 64-bit | The app and the engine are both Windows-only by design |
| **PowerShell** | 5.1 | Ships with Windows; nothing to install |
| **Python** | 3.10+ | GUI / development mode only — not needed for the installed `.exe` |
| **Administrator** | every launch | The manifest requests `requireAdministrator`, so Windows prompts before Pulse starts; ~24 tasks touch HKLM, services or machine state |
| **Inno Setup 6** | build only | Required by `tools\build_release.ps1` unless `-SkipInstaller` |

---

## Quick Start

### Option A — Install the release *(recommended for use)*

Download the latest `PULSE_Setup_v<version>.exe` and `SHA256SUMS` from
[Releases](https://github.com/Humam-Taibeh/Pulse/releases), verify the installer, then run it.

```powershell
# the digest must match the line in SHA256SUMS for the version you downloaded
Get-FileHash .\PULSE_Setup_v<version>.exe -Algorithm SHA256
Get-Content .\SHA256SUMS
```

> **Pulse is still a beta and its releases are unsigned**, so Windows
> SmartScreen and Smart App Control will flag it — expected, not a defect;
> see [SmartScreen and Smart App Control](#smartscreen-and-smart-app-control)
> below for what that means and how to get past it safely. A published
> checksum proves the file was not altered in transit; it does not prove
> who built it — that's what code signing (a [roadmap](#roadmap) item)
> is for.
>
> The release is built by `tools/build_release.ps1` and ships
> `SHA256SUMS`, so the in-app updater can verify a download before
> executing it — a release published without that file is one the
> updater declines, silently and correctly.

### Option B — Run from source *(development)*

**1 · Clone**

```powershell
git clone https://github.com/Humam-Taibeh/Pulse.git
cd Pulse
```

**2 · Create the environment**

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt     # runtime + PyInstaller + pytest
```

For runtime only, `pip install -r requirements.txt` is enough.

**3 · Launch**

```powershell
.\start.bat
```

`start.bat` validates the project layout, activates `.venv`, and opens the GUI. Pick a category in the sidebar, click a card, confirm — progress streams into the live console, and **■ Stop Task** stays one click away for the whole run. Press `Ctrl+K` to search every app, tweak and tool.

Equivalent, without the launcher:

```powershell
python src\frontend\main.py
```

### Option C — Terminal mode *(no Python at all)*

The PowerShell core is a complete application on its own:

```powershell
powershell -ExecutionPolicy Bypass -File src\backend\core.ps1
```

It self-elevates if needed and presents the full hierarchical menu in the terminal. Add `-WhatIf` for a complete dry-run simulation that changes nothing.

---

## SmartScreen and Smart App Control

Pulse's releases are **unsigned** — no certificate chained to a Certificate
Authority in Microsoft's trust program stands behind them yet (tracked in
the [roadmap](#roadmap): code signing via Azure Trusted Signing). Windows
weighs two things when it decides whether to trust a downloaded executable:
whether it is signed by a CA it recognises, and how much download/run
history that exact file or publisher has built up. An unsigned beta with a
small user base starts at zero on both counts — that is what you are
seeing, not a sign that the download is unsafe. **Verify the checksum
first, regardless of which of the two systems below you're dealing with**
(see [Option A](#quick-start) above); it is the trust anchor Pulse can
actually offer today.

### Windows SmartScreen ("Windows protected your PC")

The dialog Explorer shows when you double-click a freshly downloaded,
unrecognized `.exe`. It has an override:

1. Click **More info**.
2. Click **Run anyway**.

If your machine doesn't offer that second button, its SmartScreen policy
has been configured to *block* rather than *warn* — common on
managed/corporate devices — and only whoever manages that policy can
change it; there's nothing to click around on the machine itself.

### Smart App Control

A stricter, OS-wide enforcement mode (Windows 11 22H2 and later) — not the
same feature as SmartScreen above, and it behaves very differently:

- **There is no per-app allow-list.** Smart App Control doesn't offer a
  "trust this program" exception the way SmartScreen or Defender's
  exclusion list do. An app it doesn't recognise is blocked, full stop.
- **It is a one-way switch.** Once you turn Smart App Control **Off**, the
  only way to turn it back **On** is a clean install of Windows — this is
  Microsoft's own documented behaviour, not a Pulse limitation. Don't
  disable it on a whim.
- To check its state or turn it off: **Windows Security → App & browser
  control → Smart App Control settings.** A machine that already has it
  **Off** was never going to see this problem, and one running it in
  **Evaluation** mode is still deciding based on the same signing/reputation
  signals described above.

Until Pulse ships signed with a certificate Smart App Control's evaluation
recognises, running it on a machine with Smart App Control **On** means
either turning that setting off (and accepting you can't easily turn it
back on) or waiting for a signed release.

### What "signing infrastructure" in this repo does and does not mean

`tools/build_release.ps1` can Authenticode-sign both release artifacts
(`-SignThumbprint`), and `tools/create_dev_signing_cert.ps1` can generate a
certificate to test that pipeline with. **Using that on a local,
self-signed certificate does not stop these warnings for anyone who
downloads Pulse** — a self-signed certificate chains to nothing Windows
already trusts, so it changes nothing for a machine that hasn't been
individually told to trust that exact certificate. It exists so that the
day a real certificate is available, plugging in its thumbprint is the
only change needed — not so a build can be represented as "signed" when
what backs the signature is a certificate nobody but its own creator has
any reason to trust.

---

## Safety Model

Destructive paths are guarded by up to four independent layers:

1. **🛟 System Restore Point** — `Pulse Restore Point`, created automatically before the first system change of any session, across *all* modules.
2. **📸 Registry snapshots** — every tweak captures its original value under `HKCU:\Software\Pulse` before modification, with **first-write-wins** semantics and a `__NOTSET__` sentinel for values that did not previously exist. *Reset All Tweaks* restores your real prior settings, not Microsoft's defaults.
3. **⚙️ Service snapshots** — startup type *and* running state are captured before any service is disabled, restorable via *Restore Services*.
4. **📜 Session log** — every action is appended to `%LOCALAPPDATA%\Pulse\logs\Pulse_Log.txt`, size-rotated, and viewable from inside the app.

Additionally: removing Edge backs up its Preferences/Bookmarks/Favicons first; removing OneDrive offers to back up your local OneDrive folder to the Desktop; every DNS profile ships with its counterpart restore; and `-WhatIf` gives a full simulation across every module — including the external tools (`winget`, `powercfg`, `sfc`, `robocopy`) that PowerShell's own `ShouldProcess` can never reach.

**Kill-switch semantics.** Stopping a task is a *hard* process-tree termination — deliberate, immediate and honest. Interrupted work (a half-finished scan, a partial install batch) is left incomplete but recoverable: re-run the task. Nothing bypasses the snapshot layers above. The success path deliberately **disarms** kill-on-close first, because several tasks end by launching something for the user (`cleanmgr.exe`, a restarted `explorer.exe`).

**Supply-chain posture — as designed.** The updater's `verify()` treats HTTPS as authenticating the *host*, not the *artifact*: it downloads the release's `SHA256SUMS`, looks up the asset by filename, hashes the downloaded file and refuses to hand it to the installer unless the digests match. All three failure modes — no `SHA256SUMS` asset, an unreachable checksum file, an asset absent from the list — raise fatally (a loud `UpdateError`) and delete the download, rather than falling back to "verify what we can". Every *check* failure, by contrast — offline, DNS, timeout, HTTP 403 from GitHub's unauthenticated rate limit, malformed JSON — resolves silently, because Pulse routinely runs on machines that are broken, freshly imaged or deliberately offline, and an update check that demanded a dismissal would be a worse bug than never checking.

> **Wired into the GUI as of v10.3.** `src/frontend/main.py` runs a silent background check (`updater.check()`) shortly after launch, and the sidebar footer's version label is the manual "Check for updates" call site — click it to check on demand, or to reopen a result the background check already found. Either path opens `widgets.SelfUpdateDialog`, which owns `download()` and `verify()` on its own worker thread and hands a verified installer back to `main.py`, which calls `apply()` and quits. The unrelated Update Center still only audits *installed third-party apps* via `winget`, not Pulse itself.
>
> v10.4 closes that gap: the release is built by `tools\build_release.ps1`, which emits `SHA256SUMS` beside the installer, so `verify()` has something to check a download against and the dialog can install rather than erroring. Releases published before v10.4 carry no checksum file, and the updater still refuses them — correctly. See [Roadmap](#roadmap).

**Upgrading from v5.x** (*Humam Windows Architecture*): Pulse migrates your safety net automatically — legacy registry snapshots are copied to the `HKCU:\Software\Pulse` root on first run, and restores fall back to the old `HTCore_*` artifact names when the new ones do not exist yet.

---

## Roadmap

The full phased plan lives in [ROADMAP.md](ROADMAP.md), including *settled decisions* recorded so they are not re-litigated. Highlights:

**Shipped**

- [x] Data-driven tweak engine and `-WhatIf` dry-run across every module
- [x] PySide6 shell with dual themes, opaque canvas, native DWM corners and a full keyboard layer
- [x] Real-time streaming console with in-place progress and a Job-Object-backed kill switch
- [x] Read-only state probe → `APPLIED` chips; per-task history → last-run and duration captions
- [x] Structured `##PULSE##META` verdict payloads
- [x] Playbooks — declarative, validated, previewable machine baselines
- [x] Health & Drift Report with a self-contained HTML export
- [x] Ambient field deleted — the canvas is one static gradient (v10.6)
- [x] Onedir bundle and Inno Setup installer (see [Building](docs/REFERENCE.md#building) for a caveat on the current release asset)
- [x] CI: parse, lint at zero, Pester, pytest with a coverage floor
- [x] Self-updater wired into the GUI — background check on launch, sidebar-footer manual check, `SelfUpdateDialog` owning download/verify/apply (still needs `SHA256SUMS` published on a release to be usable end-to-end — see [Safety Model](#safety-model))
- [x] Elapsed time in the state pill (`RUNNING · 02:41`) and console polish — colorized `SUCCESS` / `ERROR` / `[DRY-RUN]` lines, auto-scroll that pauses while you're scrolled up *(v10.9.4)*
- [x] Sheets follow the window through every state — a minimize no longer strands an open dialog on the desktop, and a scale change re-fits and re-renders it for the display it is actually on *(v10.10.0)*
- [x] Every catalog row carries authentic brand artwork — the icon fetcher was silently pairing a full-colour manifest record with a monochrome silhouette, so eight marks shipped as black blocks *(v10.10.0)*
- [x] ~~Windows Update driver synchronization~~ — shipped in v10.10.0 and **removed in v10.11.0**. The read-only `DriverScan` card stays; the "Fetch Missing Hardware Drivers" action, its dispatcher case and the section-`action` plumbing that served only it are gone *(v10.11.0)*
- [x] Focus rings follow the keyboard, not the pointer — a clicked card no longer keeps the 2px accent ring for the rest of the session, and `Tab` / `Shift+Tab` is documented on the F1 sheet beside the arrow keys *(v10.11.0)*
- [x] Startup Manager and Update Center rows carry the application's own icon, read out of its binary at 256px through the shell's jumbo image list — the resolution Qt6 exposes no way to ask for *(v10.11.0)*
- [x] PATH Doctor became a PATH sanitizer — shadowed toolchains reported, and a "Prune Dead & Duplicate Entries" action that removes only what is provably safe, behind a restore point and a readable backup of the previous PATH *(v10.11.0)*
- [x] Windows' own *Animation effects* accessibility setting is honoured, and hover and press share one 120ms ease-out *(v10.11.0)*
- [x] Every row in the debloat catalog carries a full-colour mark — twenty-eight drawn here in each product's own palette and labelled `drawn: true`, plus the Office launcher's genuine vendor artwork that the first pass had missed. The single-colour pictogram tier is gone *(v10.12.0)*
- [x] Startup Manager resolves what a command line actually names — `.lnk` shortcuts followed to their targets through `IShellLinkW`, and Store apps answered from `AppxManifest.xml` at 256px instead of Windows' generic placeholder *(v10.12.0)*
- [x] PATH Doctor can fix the conflict it finds — "Fix Shadowed Tools" promotes the copy you pick by REORDERING the PATH, never removing an entry, and refuses the one case reordering cannot reach instead of pretending to fix it *(v10.12.0)*
- [x] Leftovers Cleaner — startup entries, scheduled tasks, dead app folders and right-click entries left behind by uninstalled software, flagged only when their target is provably absent, purged behind a restore point with every item backed up and restorable in one click *(v10.13.0)*
- [x] Startup Manager lists third-party sign-in and boot scheduled tasks, and reports the boot delay Windows actually measured instead of an estimate wherever the Diagnostics-Performance log is readable *(v10.13.0)*
- [x] A Settings surface with System Sync theming, a restore-point panel, and setup profiles that export this PC's tweaks and apps as a validated playbook *(v10.14.0)*
- [x] The bloatware purge gained quick-select pills and a live filter, and every module header reports how much of it is already applied *(v10.14.0)*
- [x] Settings gained an Updates section synced to the sidebar badge's own update-check pipeline, and the Settings nav entry — found frozen at its launch-time theme — now re-skins live and sits pinned to the very bottom of the sidebar *(v10.15.0)*
- [x] An English/Arabic display language with RTL layout mirroring, scoped to Settings, the sidebar's own chrome, and shared dialog chrome *(v10.15.0)*
- [x] A collapsible compact sidebar — a chevron toggle switches the 250px labelled rail for an 84px icons-only one, state persisted like theme/language *(v10.16.0)*
- [x] The sidebar footer stripped to just the elevation indicator — the theme toggle, update badge and version line now live exclusively in Settings rather than as synced shortcuts *(v10.16.0)*
- [x] Arabic translation extended from the v10.15.0 foundation to the dashboard, every category page, every task card's title/description, status badges, run-history timestamps ("3d ago · ~2m"), the Settings restore-point summary, the Ctrl+K command palette, and the Software Catalog dialog's 46 tool entries — see [frontend/i18n_catalog.py](src/frontend/i18n_catalog.py) for what's covered and what's still deliberately deferred *(v10.16.0)*
- [x] Arabic translation extended again to the three remaining primary interactive dialogs — Update Center, Bloatware Purge and Startup Manager translate in full, including two backend-authored data tables (the bloatware catalog's per-package `Note`, the startup audit's per-rule `Reason`) routed through the same catalog mechanism as everything else *(v10.17.0)*
- [x] Start Menu, File Explorer and Taskbar bands — fourteen per-user toggles on the same probed, revert-to-your-value tweak engine *(v10.18.0)*
- [x] Arabic completed across every inspector and action dialog, with true right-to-left mirroring of the shell *(v10.18.0)*
- [x] A new heartbeat brand mark rendered from one geometry for the app, the `.ico` and the installer, and instant per-module search on `/` *(v10.18.0)*

**Planned**

- [ ] **Code signing** via Azure Trusted Signing — the `.exe` *and* the `.ps1` modules, so `AllSigned` execution policies can run the engine. The signing *infrastructure* (`tools/build_release.ps1 -SignThumbprint`) is in place; what's missing is a certificate from a CA Microsoft's trust program recognises — see [SmartScreen and Smart App Control](#smartscreen-and-smart-app-control)
- [ ] **CI release builds** with published `SHA256SUMS`, a pre-release VirusTotal scan, and proactive AV false-positive submission
- [ ] A *remaining*-time estimate on top of the state pill's elapsed clock, derived from the duration history
- [ ] **Scheduled unattended maintenance** via Task Scheduler, summarized on the next launch
- [ ] **Persistent runspace** — one long-lived PowerShell host fed queued tasks, eliminating the ~400 ms per-step module-load cost a playbook pays today
- [ ] **The remaining English surfaces** — toast notifications, the bottom status bar, the live PowerShell console log (including any `TaskResult` message reported at runtime), playbooks, the Health Report, the Restore Point Browser, the Office setup wizard, and `ToolInstallWizardDialog`'s per-app install-option picker stay English after v10.17.0 — see [frontend/i18n.py](src/frontend/i18n.py) for the exact boundary

---

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) for the development workflow, commit conventions, and the architectural contracts you must preserve — particularly the dispatcher contract, the thread-safety rules and the rendering doctrine, which are covered by tests, though not exhaustively.

Security issues go through [SECURITY.md](SECURITY.md), not the public tracker.


---

## How it was built

**AI coding tools wrote almost all of the code in this project.** I decide what to build, direct
the tools with requirements and prompts, and refine the result. I am a third-year Artificial
Intelligence student, still building my own programming fundamentals.

## Disclaimer

Pulse is beta software that modifies registry keys, services and installed software. Keep your own backup and read the full [disclaimer](DISCLAIMER.md).

## License and legal

Code: [MIT](LICENSE) © Humam Taibeh.

| Document | What it covers |
|---|---|
| [License](LICENSE) | What you may do with the code |
| [Disclaimer](DISCLAIMER.md) | Limits, risks and your responsibility |
| [Security](SECURITY.md) | How to report a vulnerability privately |
| [Contributing](CONTRIBUTING.md) | How to propose a change |
| [Code Of Conduct](CODE_OF_CONDUCT.md) | Expected behaviour |
| [Changelog](CHANGELOG.md) | What changed, by version |

---

<div align="center">

[![Back to top](https://img.shields.io/badge/%E2%86%91%20Back%20to%20top-57606a?style=for-the-badge)](#top)
[![Back to profile](https://img.shields.io/badge/%E2%86%90%20Profile-24292f?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Humam-Taibeh)

</div>
