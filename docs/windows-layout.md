# Windows-style desktop: prototype

Status: **prototype**. It isn't part of the image build yet: neither `late-install` nor `prepare-ubuntu-image` calls it.
Run it by hand on a test VM. Fold it into the image only after the checklist below passes.

| Desktop | Start menu | Login screen | Ctrl+Alt+Shift+P |
|---|---|---|---|
| ![desktop](images/windows-layout-desktop.png) | ![start](images/windows-layout-start-menu.png) | ![login](images/windows-layout-login-screen.png) | ![penguin](images/windows-layout-penguin.png) |

The screenshots are from the 4K preview (3840×2160 at 100%, so the UI looks small). To preview the current layout in 4K, run `bash scripts/preview-windows-layout.sh build/preview-4k 3840x2160`. The screenshots come from `scripts/preview-windows-layout.sh`, which runs a headless GNOME Shell 50 with the real extensions and settings.
The pinned apps on a real image also include Chrome, Teams, Outlook, OneDrive and Remmina.
The login screenshot shows the background and logo only. The preview has no GDM daemon, so the sign-in box isn't drawn.

## What it does
- **Taskbar:** Dash to Panel v74, bottom, 48 logical pixels, left-aligned. The Start button sits beside the app icons. The tray, Wi-Fi, sound and battery, the clock, and show-desktop are at the bottom right.
- **Start menu:** ArcMenu v74 with its `windows` layout. It has search, an app list, frequent apps, pinned apps and power controls. Super opens it.
- **Ubuntu Dock:** disabled through `disabled-extensions`, never uninstalled. It's part of `gnome-shell-ubuntu-extensions`.
- **Look:**
  - Yaru blue (dark), blue accent, Inter font.
  - The 3840 × 2160 SVG wallpaper uses blue data streams with a centered NextDesk wordmark. Login uses a separate background without the center lettering.
  - The Start button uses nine blue tiles. Nextlink Blue adds a yellow Files launcher and folder icon and inherits the other icons from Yaru blue. The login screen shows the full Nextlink logo.
  - All artwork is drawn in code from the company's own logo paths. Nothing comes from Microsoft or stock libraries.
- **Taskbar polish:**
  - a short dash under the focused app and dots under the others
  - rounded hover
  - a translucent charcoal panel
  - a tight tray, with about one icon-width between the battery and the clock
- **Desktop icons:** Trash at the top left. No Home icon.
- **Snap popup:** on, from Tiling Assistant.
- **Easter eggs:**
  - The penguin stays hidden until the shortcut is pressed.
  - **Ctrl+Alt+Shift+P** plays an 11-second scene:
    1. A scarfed penguin waddles to the middle of the screen above the taskbar (3.7 s).
    2. It faces you, waves and blinks. A bubble says "Built by **Patrick Hurd**", with the name in gold, while blue and gold fireworks go off behind it.
    3. It walks off to the right (7.3 s to 11 s).
    - It's silent.
    - It's our own extension, `imaging/extensions/nextlink-penguin@nextlink`, user session only.
    - The six 512×512 poses ship in `frames/`. They're cut from the handoff's `penguin.png`.
    - It's cancelled on lock, on disable and when monitors change.
    - It only draws a picture that clicks pass through, and the installer checks its imports.
    - It's skipped when "Reduce animation" is on.
    - Clear `walk-shortcut` to turn it off.
- **Lock screen:** GNOME blurs the desktop background, so it shows the same wallpaper.
- **Login screen:** the wallpaper and a logo, set through Ubuntu's supported keys `com.ubuntu.login-screen background-picture-uri` and `org.gnome.login-screen logo`. No gresource or CSS patch.
- **Shortcuts:**
  - Super opens the Start menu.
  - Super+E opens Files.
  - Super+D shows the desktop (already the default).
  - Super+L locks.
  - Alt+Tab switches windows (already the default).
  - Super+arrow keys tile windows (Tiling Assistant).
  - Super+V stays GNOME's notification list.
- **Clipboard history:** none, by design. It would keep copied passwords and MFA codes.
- **Locked:** only `enabled-extensions`, so the taskbar can't disappear. Wallpaper, theme, pins and dark mode stay with the user.

## Why Entra sign-in is unaffected
- No extension runs on the login or lock screen. The installer refuses any extension whose `session-modes` isn't just `user`.
- Nothing writes to PAM, nsswitch, `/etc/authd`, the broker config, sshd, sudoers, polkit, `/etc/gdm3` or the dconf profiles.
  - `--install` snapshots all of them (content, mode, owner, symlinks, added and removed files) first and compares afterwards.
  - Any difference fails the run.
- GDM isn't restarted, so the change shows at the next login.
- `apt-get -s` runs first. If apt plans to remove any package, the install stops.
- Nothing is downloaded on the laptop. The extension zips are in `imaging/extensions/`, pinned by SHA-256 in `windows_layout.py`.

## Try it on a VM or the test laptop
Step-by-step for the test laptop, including the NextPass bundle: [windows-layout-test-laptop.md](windows-layout-test-laptop.md).
```bash
sudo bash scripts/windows-layout.sh --install    # then log out and back in
sudo bash scripts/windows-layout.sh --verify     # guardrail + files present
sudo bash scripts/windows-layout.sh --rollback   # back to the image's dock
```
The log is `/var/log/nextlink-windows-layout.log`. State lives in `/var/lib/nextlink-windows-layout/`.

## Recovery
- **Normal:** `--rollback` removes only the files listed in `installed.json`, runs `dconf update`, and re-checks the guardrail. It needs no desktop, so a TTY (Ctrl+Alt+F3) or SSH works.
- **One user's desktop is broken:** run `gsettings set org.gnome.shell disable-user-extensions true` as that user, or from a TTY. This disables the taskbar and menu, and the stock Ubuntu shell comes back.
- **Desktop won't start:** sign in as `nextadmin` on a TTY and run `--rollback`.
- Sign-in itself never depends on this package.

## SSO and regression checklist (all must pass before it goes in the image)
Authentication:
- [ ] New Entra user's first login at GDM: password, MFA, home directory created, taskbar and menu appear
- [ ] Existing Entra user login. `nextadmin` local login.
- [ ] MFA deny or cancel, then retry. Wrong password, then right password.
- [ ] Offline login with the local password, as the image sets it up
- [ ] Super+L, then unlock with Entra. 20 lock/unlock cycles. Idle lock.
- [ ] Suspend and resume, lid close, overnight suspend, unlock with Wi-Fi off
- [ ] sudo allowed and denied. polkit prompt (Settings › Users) allowed and denied.
- [ ] SSH behaviour unchanged (masked on the image)
- [ ] GNOME Keyring unlocks. Saved Wi-Fi and VPN still work. OneDrive account still signs in.
- [ ] Switch user between two Entra accounts. Log out, then another user logs in.

Desktop:
- [ ] Super opens the menu and typing searches straight away. Super+E, Super+D, Alt+Tab, Super+arrow keys, Print Screen.
- [ ] Laptop screen plus an external monitor, dock and undock while locked, 125% and 150% scaling, 1366×768
- [ ] The tray shows Wi-Fi, sound, battery, Bluetooth and VPN, and clicking it opens Quick Settings
- [ ] Light/dark switch in Settings. Large text and high contrast. Keyboard-only use of the menu.

Lifecycle:
- [ ] `--install` run three times in a row (idempotent). `--verify` passes. `--rollback` brings back Ubuntu Dock.
- [ ] apt upgrade of gnome-shell, gdm3 and gnome-shell-ubuntu-extensions, a refresh of the authd-msentraid snap, reboot, checklist again
- [ ] Break an extension on purpose (rename its folder). The desktop falls back to stock GNOME and sign-in still works.

Evidence: screenshots, `--verify` output, `gnome-extensions list --enabled` for the test user, and `journalctl --user -b | grep -i 'JS ERROR'`.

## Open before the fleet
- A real company logo for the login screen. `LOGIN_LOGO` is a placeholder.
- Fluent or Colloid icons: try them only if Yaru blue isn't Windows-like enough.
- Packaging as a signed .deb. Wiring into `late-install` behind a flag.
- Extension upgrade policy. A new version means a new zip, a new SHA-256 and this checklist again.
