# CatCap

Screenshot capture, annotation and library app (images only, no video). Made for Linux desktops,
X11 and Wayland, and also released for Windows and macOS. Developed and tested on Linux Mint
(Cinnamon); other desktops such as GNOME, KDE Plasma, Xfce and MATE work too, with hotkeys bound by
hand (see below).

- [Functional Requirements Specification](docs/FRS.md)
- [What is implemented so far](docs/STATUS.md)

## Try it from this folder

```bash
./install-deps.sh      # once: installs PyQt6 and the other packages CatCap needs
./run-catcap           # opens the library and puts CatCap in the tray
```

Useful commands:

```bash
./run-catcap --region          # select a region or click a window
./run-catcap --window          # pick a window
./run-catcap --full --edit     # whole screen, open in the editor
./run-catcap --region --delay 5 --clipboard
./run-catcap --help            # all options
```

CatCap lives in the panel tray, like other screenshot tools: left-click the icon to capture a
region, middle-click to open the library, right-click for every capture type, recent captures,
“Copy last capture” and “Start at login”. Closing the library keeps it running in the tray.
It starts at login by default (untick it in the welcome dialog, the tray menu or Settings).

After you select a region, a tool column next to it lets you draw straight on the frozen screen:
pen, line, arrow, rectangle, ellipse, marker, text, numbered steps, blur, pixelate and
redact, with a colour button, undo/redo (Ctrl+Z) and the mouse wheel for thickness. What you draw is
saved as normal annotations, so you can still change it later in the editor.

Global hotkeys (Print Screen and friends) are switched on in the welcome dialog or in
**Settings › Hotkeys**. On Cinnamon they are registered as Cinnamon custom shortcuts, so they
also work in the Wayland session.

## Which Linux?

CatCap needs Python 3.10+ and Qt 6 (PyQt6), so it runs on any current Linux desktop.

- **The `.deb` package** suits Debian-based systems that ship PyQt6: Linux Mint 22+, Ubuntu 24.04+,
  Debian 13+ and their relatives.
- **Older releases** (Linux Mint 21, Ubuntu 22.04) have no PyQt6 package: run CatCap from this folder
  instead; `./install-deps.sh` then installs PyQt6 with pip for your user.
- **Other distributions** (Fedora, Arch, openSUSE…): install PyQt6 (with its SVG module) and
  python-xlib from your package manager, then run `./run-catcap`.
- **Hotkeys** are set up automatically on Cinnamon. On other desktops, bind the commands shown in
  **Settings › Hotkeys** (for example `catcap --region` to Print Screen) in your desktop's keyboard settings.

## Install as a .deb package

**Download:** get the latest `catcap_<version>_all.deb` from the
[Releases page](https://github.com/kothf/catcap/releases/latest), then install it:

```bash
cd ~/Downloads && sudo apt install ./catcap_*_all.deb   # then start “CatCap” from the app menu
```

Or build it yourself from this folder:

```bash
./packaging/build-deb.sh                          # creates dist/catcap_<version>_all.deb
sudo apt install ./dist/catcap_0.3.0_all.deb      # then start “CatCap” from the app menu
```

GitHub Actions also builds the package on every push (download it from the run's
“catcap-deb” artifact) and attaches it to releases tagged `v*`.

Uninstall with `sudo apt remove catcap`. Your captures stay in `~/Pictures/CatCap`.

### Install from the APT repository

CatCap is also available from a signed APT repository, so updates arrive with
`sudo apt upgrade`:

```bash
wget -qO- https://kothf.github.io/apt/install.sh | sh
sudo apt install catcap
```

Each GitHub release's `.deb` is published there automatically within an hour
(see [kothf/apt](https://github.com/kothf/apt)).

## Windows and macOS

Every release also has builds for Windows and macOS on the
[Releases page](https://github.com/kothf/catcap/releases/latest):

| File | For |
|---|---|
| `CatCap-<version>-windows-x64-setup.exe` | Windows 10 and 11 (installer, no admin rights needed) |
| `CatCap-<version>-windows-x64.zip` | Windows, portable: unzip and run `CatCap.exe` |
| `CatCap-<version>-macos-arm64.dmg` | Macs with Apple silicon (M1 and later), macOS 12+ |
| `CatCap-<version>-macos-x86_64.dmg` | Macs with an Intel processor, macOS 12+ |

The builds are not signed with a paid certificate yet, so the system warns on first start:

- **Windows:** SmartScreen says “Windows protected your PC”: click **More info › Run anyway**.
- **macOS:** drag CatCap to Applications, then right-click it and choose **Open** (or allow it under
  **System Settings › Privacy & Security › Open Anyway**). If macOS says the app “is damaged”, run
  `xattr -dr com.apple.quarantine /Applications/CatCap.app` once.
- **macOS needs the Screen Recording permission.** The first capture asks for it: turn CatCap on under
  **System Settings › Privacy & Security › Screen Recording**, then quit and reopen CatCap. Because the
  build isn't signed, macOS may ask again after each update.

What differs from Linux:

- **Hotkeys:** on Windows CatCap registers the shortcuts from **Settings › Hotkeys** while it runs in
  the tray. On Windows 11, Print Screen opens the Snipping Tool unless you turn off **Settings ›
  Accessibility › Keyboard › Use the Print screen key to open screen capture**. macOS has no global
  hotkeys yet: use the CatCap icon in the menu bar.
- **Window detection:** hovering over a window to capture it works on Windows. On macOS, select the
  window area by dragging.
- **Mouse pointer:** not included in Windows captures yet; on macOS it is.
- **Open with** lists apps on Linux only; elsewhere use **Show in folder**. On Windows, **Send by
  email** shows the image in File Explorer so you can attach it.
- **Storage:** settings in `%APPDATA%\CatCap` (Windows) or `~/Library/Application Support/CatCap`
  (macOS), library database in `%LOCALAPPDATA%\CatCap` or the same macOS folder; captures in
  `Pictures\CatCap` in your home folder.

To build them yourself on that system: `pip install -r packaging/desktop/requirements.txt`, then
`python packaging/desktop/build.py` (the Windows installer also needs [Inno Setup](https://jrsoftware.org/isinfo.php)).
GitHub Actions builds all of them on every pull request and attaches them to releases tagged `v*`.

## Where things are stored

On Linux:

| What | Where |
|---|---|
| Original captures (PNG, never modified) | `~/Pictures/CatCap/YYYY/MM/` |
| Annotations (JSON next to each PNG) | same folder |
| Library database | `~/.local/share/catcap/library.db` |
| Thumbnails | `~/.cache/catcap/thumbs/` |
| Settings | `~/.config/catcap/config.toml` |

Edited images are rendered on demand when you copy, export or drag them; they are not stored.
The PNGs in the image folder are always the untouched originals, so blurred or redacted areas are
still visible in them: share captures by copying, dragging or exporting them from CatCap.

**Rebuild library from disk** (library menu) re-adds PNGs that are missing from the database. Captures
whose file can't be found are kept unless you confirm removing them, so a library on an unplugged
drive doesn't lose its tags and notes.

## Development

```bash
python3 -m unittest discover -s tests -v                 # core and offscreen GUI tests
dbus-run-session -- python3 -m unittest discover -s tests  # also runs the Wayland portal tests
pipx run ruff check catcap tests                         # lint (CI runs this too)
```

The library database carries a schema version. When you change `SCHEMA` in `library.py`, bump
`SCHEMA_VERSION` and add the upgrade statements to `MIGRATIONS` so existing libraries are upgraded.

Built with Python 3 and Qt 6 (PyQt6). Code layout: `catcap/capture/` (X11, portal, Windows and macOS backends),
`overlay.py` (region selection), `editor.py` (+ `editor_tools.py`, `editor_widgets.py`),
`library_window.py` (+ `library_views.py`), `library.py` (SQLite),
`annotations.py` + `render.py` (non-destructive editing), `theme.py` (palette, stylesheet, icons),
`hotkeys.py` (+ `hotkeys_win.py`), `tray.py`, `app.py` (CLI and workflow), `paths.py` (per-system folders).
Release packaging: `packaging/build-deb.sh` (Linux) and `packaging/desktop/` (PyInstaller builds for
Windows and macOS). Keep both building: CI checks them on every pull request.

To give Print Screen back to Cinnamon (for example before uninstalling), run `catcap --release-hotkeys`.

## Credits

Created by [Andrey Dumchin](https://github.com/kothf), 4X5VA. Built on Qt 6 and PyQt6, python-xlib, xdg-desktop-portal
and SQLite, with development help from [Claude Code](https://claude.com/claude-code) by Anthropic.
The same credits are shown in the app under **About CatCap**.

## Licence

MIT, see [LICENSE](LICENSE).
