<a name="top"></a>

<div align="center">

<img src="assets/brand/pulse-icon.svg" width="96" alt="Pulse logo">

# Pulse

**A Windows toolkit to install apps, apply tweaks and maintain a PC: a PowerShell engine with a PySide6 interface.**

[![Back to profile](https://img.shields.io/badge/%E2%86%90%20Profile-24292f?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Humam-Taibeh)
[![Quick start](https://img.shields.io/badge/Quick%20start-0969da?style=for-the-badge)](#getting-started)
[![Download release](https://img.shields.io/badge/Download-2ea44f?style=for-the-badge)](https://github.com/Humam-Taibeh/Pulse/releases/latest)
[![Full reference](https://img.shields.io/badge/Reference-6f42c1?style=for-the-badge)](docs/REFERENCE.md)
[![Report a bug](https://img.shields.io/badge/Report%20a%20bug-b35900?style=for-the-badge)](https://github.com/Humam-Taibeh/Pulse/issues/new/choose)

[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D6?logo=windows&logoColor=white)](#prerequisites)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](#prerequisites)
[![PowerShell](https://img.shields.io/badge/powershell-5.1%2B-5391FE?logo=powershell&logoColor=white)](#prerequisites)
[![Release](https://img.shields.io/github/v/release/Humam-Taibeh/Pulse?label=release&color=blueviolet&logo=github)](https://github.com/Humam-Taibeh/Pulse/releases/latest)
[![CI](https://github.com/Humam-Taibeh/Pulse/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/Humam-Taibeh/Pulse/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

</div>

> **Beta software.** It is unsigned, has had no third-party security review, and modifies the registry, services and installed software on the machine it runs on. The safety layers described below are real and tested, but they are not a substitute for your own backup. Run it on a machine you can afford to restore.

## Screenshots

<table>
<tr>
<td align="center" valign="top" width="50%"><img src="docs/screenshots/01-home.jpg" alt="Home: system health and quick actions" width="100%"><br><sub>Home: system health and quick actions</sub></td>
<td align="center" valign="top" width="50%"><img src="docs/screenshots/02-software.jpg" alt="Software management" width="100%"><br><sub>Software management</sub></td>
</tr>
<tr>
<td align="center" valign="top" width="50%"><img src="docs/screenshots/05-system-tweaks.jpg" alt="System and tweaks" width="100%"><br><sub>System and tweaks</sub></td>
<td align="center" valign="top" width="50%"><img src="docs/screenshots/06-maintenance.jpg" alt="Maintenance and security" width="100%"><br><sub>Maintenance and security</sub></td>
</tr>
<tr>
<td align="center" valign="top" width="50%"><img src="docs/screenshots/03-utilities.jpg" alt="Utilities and reports" width="100%"><br><sub>Utilities and reports</sub></td>
<td align="center" valign="top" width="50%"><img src="docs/screenshots/04-settings.jpg" alt="Settings" width="100%"><br><sub>Settings</sub></td>
</tr>
</table>

<sub>The real application, captured on a Windows test machine (a GitHub Actions runner).</sub>

## Overview

Setting up or rescuing a Windows machine is a long tail of manual work: install twenty apps one at a time, hunt registry keys for the same five tweaks, run `sfc`/`DISM` and watch a console, strip telemetry, purge Edge and OneDrive, back up drivers — then do it all again on the next machine, with no record of what changed and no reliable way back.

**Pulse** collapses that into one application. It pairs two layers bound by a single strict contract (see [Tech stack](#tech-stack)).

**The GUI never touches the system itself.** Every card dispatches a *named task* to `core.ps1` on a background `QThread`; the engine executes it, streams progress to the UI as it happens, and closes with exactly one machine-parseable verdict line. The same engine also runs **fully standalone** as a self-elevating terminal application with a hierarchical menu — no Python required.

Every module follows the same lifecycle:

> **preview → confirm → snapshot → apply → log**

### Why it's different

- **Little is guessed.** Card state (`APPLIED` chips, the Health & Drift report) comes from a strictly read-only probe that queries the live system — not a cache the GUI could disagree with reality about.
- **Designed to be recoverable.** A restore point, per-tweak registry snapshots and per-service state snapshots are captured *before* the first mutation of a session. *Reset All Tweaks* restores **your** prior values, not Microsoft's defaults.
- **Nothing is opaque.** Every action streams live, ends with a verdict plus a structured metrics envelope, and is appended to a rotated session log you can open from inside the app.
- **Nothing downloaded is trusted.** The self-updater refuses to execute any installer whose SHA-256 is not published in the release's `SHA256SUMS` — which also means it declines a release that ships without one — as every release before v10.4 did. See [Safety Model](#safety-model).

Built for power users, IT technicians and developers who need a repeatable, auditable way to deploy, tune, repair and report on a Windows machine.

## Features

| Area | What you can do |
|---|---|
| **Software management** | Install from curated `winget` catalogs, update only what you tick, deploy Microsoft Office, manage startup entries, clean leftovers of uninstalled apps, diagnose and fix the PATH |
| **System and tweaks** | Data-driven tweaks that can be reverted to your previous values, a high-performance power plan, DNS profiles, right-click menu cleanup, Edge and OneDrive removal with backups |
| **Maintenance and security** | SFC and DISM repair, cache cleaning, drive optimisation, storage analysis, driver backup, a restore point browser |
| **Privacy** | Remove bloatware, switch off telemetry, advertising ID and activity history, each as a separate action |
| **Reporting and automation** | Health and drift report (HTML or JSON), JSON playbooks with dry-run, a `Ctrl+K` command palette, session logs |
| **Interface** | Dark, light and system themes, English and partial Arabic, keyboard navigation, a self-updater that verifies SHA-256 |

Every behaviour is described in [Features in detail](docs/REFERENCE.md#features-in-detail).

## Tech stack

| Layer | Technology | Role |
|---|---|---|
| **Frontend** | Python 3.10+ · PySide6 (Qt 6) | Frameless glass shell, dual themes, static obsidian canvas, real-time streaming console with live phase reporting, global kill switch, command palette, toasts |
| **Backend** | PowerShell 5.1+ — 20 modules, ~10k lines | Data-driven engine for deployment, tweaks, maintenance, privacy, recovery and read-only reporting |

## Getting started

### Prerequisites

| Requirement | Minimum | Notes |
|---|---|---|
| **Windows** | 10 / 11, 64-bit | The app and the engine are both Windows-only by design |
| **PowerShell** | 5.1 | Ships with Windows; nothing to install |
| **Python** | 3.10+ | GUI / development mode only — not needed for the installed `.exe` |
| **Administrator** | every launch | The manifest requests `requireAdministrator`, so Windows prompts before Pulse starts; ~24 tasks touch HKLM, services or machine state |
| **Inno Setup 6** | build only | Required by `tools\build_release.ps1` unless `-SkipInstaller` |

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
(see [Option A](#getting-started) above); it is the trust anchor Pulse can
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

## Safety model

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

## Testing

```powershell
python -m pytest tests -v          # interface, engine contract and packaging
Invoke-Pester -Path tests\backend  # PowerShell engine
```

Continuous integration runs on Windows: a PowerShell parse check, PSScriptAnalyzer, Pester and pytest. See [Testing and continuous integration](docs/REFERENCE.md#testing--continuous-integration).

## Roadmap

The full plan, including settled decisions, is in [ROADMAP.md](ROADMAP.md). Planned next:

- Code signing for the installer and the PowerShell modules
- CI release builds with published `SHA256SUMS` and a pre-release antivirus scan
- Scheduled unattended maintenance
- Arabic for the remaining English screens

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) for the development workflow, commit conventions, and the architectural contracts you must preserve — particularly the dispatcher contract, the thread-safety rules and the rendering doctrine, which are covered by tests, though not exhaustively.

Security issues go through [SECURITY.md](SECURITY.md), not the public tracker.

## Disclaimer

Pulse is beta software that modifies registry keys, services and installed software. Keep your own backup and read the full [disclaimer](DISCLAIMER.md).

## How it was built

**AI coding tools wrote almost all of the code in this project.** I decide what to build, direct
the tools with requirements and prompts, and refine the result. I am a third-year Artificial
Intelligence student, still building my own programming fundamentals.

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
