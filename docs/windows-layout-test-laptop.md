# Windows-style desktop: running it on the test laptop

Everything you need to install, test and remove the prototype on one Ubuntu 26.04 test laptop. The laptop should already sign in with Entra.

- **What it changes:**
  - a bottom taskbar with Start and apps on the left and a Windows 10-style menu
  - Wi-Fi, sound, battery and the clock at the bottom right
  - our own wallpaper on the desktop, the lock screen and the login screen
- **What it never touches:** Entra sign-in (authd), PAM, GDM's config, sudo, polkit and SSH. The installer checks those files before and after, and it stops if anything differs.
- **Undo:** one command (step 5).

---

## 1. Get the files: pick one

### Option A: GitHub (the laptop needs internet)
The repo is public, so no login is needed.
```bash
sudo apt install -y git                      # only if git is missing
git clone -b task/windows-layout-prototype https://github.com/phurd-nl/LinuxImage.git
cd LinuxImage
```
In this layout the installer is `scripts/windows-layout.sh`.

### Option B: the NextPass file (no git needed)
Download `windows-layout-prototype.tar.gz` from NextPass into `~/Downloads`, then:
```bash
cd ~/Downloads
sha256sum windows-layout-prototype.tar.gz    # compare with the hash sent with the file
tar -xzf windows-layout-prototype.tar.gz
cd windows-layout
```
In this layout the installer is `./windows-layout.sh`. The folder contains:

| File | What it is |
|---|---|
| `windows-layout.sh` | installer: `--install`, `--verify`, `--rollback` |
| `windows_layout.py` | the settings and the guardrail check |
| `desktop_art.py` | the Nextlink wallpaper, the Start button, the login logo and the penguin, drawn in code |
| `ubuntu_desktop.py` | the image's app list (Chrome, Teams, Outlook, OneDrive) |
| `extensions/*.zip` | Dash to Panel v74 and ArcMenu v74, pinned by SHA-256 |
| `extensions/nextlink-penguin@nextlink/` | our easter-egg extension (Ctrl+Alt+Shift+P), including its six PNG frames |
| `README.md` | this file |

Below, `INSTALLER` means `scripts/windows-layout.sh` for option A or `./windows-layout.sh` for option B.

## 2. Install
Run it from an account that can use sudo (`nextadmin`). It's fine to run it while someone is signed in.
```bash
sudo bash INSTALLER --install
```
A good run ends with these lines:
```
[windows-layout] guardrail: login, PAM, authd, sshd, sudo and polkit files unchanged
[windows-layout] done. Log out and back in to see the new desktop. GDM was not restarted.
```
- **If you see `STOP:`**, stop and send the output. Nothing that affects sign-in was changed.
- **Log:** `/var/log/nextlink-windows-layout.log`

## 3. See it
1. Log out.
2. The login screen should show the blue wallpaper, not grey.
3. Sign in with your Entra account (user@domain, password, MFA), as usual.
4. You should see the bottom taskbar. Press **Super** to open the Start menu.

## 4. Test checklist
Sign-in first. These are the ones that matter.
- [ ] Entra sign-in at the login screen works: password, then MFA
- [ ] A **new** Entra user who has never used this laptop can sign in, and gets the taskbar
- [ ] `nextadmin` local sign-in works
- [ ] Super+L locks, and unlocking with Entra works. Repeat about 20 times.
- [ ] Close the lid, wait, open it and unlock. Overnight suspend, then unlock.
- [ ] Unlock with Wi-Fi turned off
- [ ] `sudo -v` in a terminal works for an admin. Settings › Users › Unlock (the polkit prompt) works.
- [ ] Wrong password then right password. Cancel MFA, then retry.
- [ ] Saved Wi-Fi and VPN still connect. OneDrive still opens in Files.

Desktop:
- [ ] Super opens the menu, and typing searches straight away
- [ ] Super+E opens Files, Super+D shows the desktop, Alt+Tab switches windows, Super+arrow keys snap windows
- [ ] Clicking the tray (bottom right) opens Wi-Fi, sound and battery. Clicking the clock opens the calendar and notifications.
- [ ] An external monitor and a dock work, including unplugging while locked
- [ ] Settings › Appearance light/dark switch, and larger text
- [ ] Teams, Outlook, Chrome and OneDrive are pinned in the menu and work. All 8 pins show on a provisioned laptop.
- [ ] Ctrl+Alt+Shift+P: the penguin walks to the middle, waves under "Built by Patrick Hurd" with fireworks behind it, then leaves (about 11 s). Clicking "through" it still works, and pressing it twice gives one penguin.
- [ ] Lock the screen mid-walk: the penguin is gone when you unlock
- [ ] Check the centered NextDesk logo, left Start button and yellow Files icon. No penguin should be visible when idle.

Lifecycle:
- [ ] `sudo bash INSTALLER --install` a second time changes nothing and still ends "done"
- [ ] `sudo bash INSTALLER --verify` ends "guardrail … unchanged"
- [ ] `sudo apt update && sudo apt upgrade`, reboot, sign in again: the taskbar is still there
- [ ] Rollback (step 5) brings back the normal Ubuntu dock at the next login

## 5. Undo
```bash
sudo bash INSTALLER --rollback
```
Then log out and back in to get the stock Ubuntu desktop. This only removes what `--install` added. It works from a text console as well: press Ctrl+Alt+F3 and sign in as `nextadmin`.

If one person's desktop looks broken and you can't reach a terminal, sign in as `nextadmin` on Ctrl+Alt+F3 and run the rollback. To switch the taskbar and menu off for just that user, run this as that user:
`gsettings set org.gnome.shell disable-user-extensions true`

## 6. What to send back
```bash
sudo bash INSTALLER --verify
gnome-extensions list --enabled              # as the Entra user, in their session
journalctl --user -b | grep -iE 'JS ERROR|dash-to-panel|arcmenu' | tail -40
```
Add the ticked checklist and a photo or screenshot of the login screen, the desktop and the open Start menu. Print Screen saves to `~/Pictures/Screenshots`.

## 7. Optional: let Claude check it over SSH
The image masks SSH, so turn it on only for the test:
```bash
sudo systemctl unmask ssh && sudo systemctl enable --now ssh
mkdir -p ~/.ssh && chmod 700 ~/.ssh
nano ~/.ssh/authorized_keys                  # paste Patrick's workstation public key, save
chmod 600 ~/.ssh/authorized_keys
ip -4 addr show | grep inet                  # send this IP
```
For `sudo` over SSH, either run the `sudo` commands yourself, or temporarily allow passwordless sudo for `nextadmin`. Remove that again afterwards.

When finished, turn SSH back off:
```bash
sudo systemctl disable --now ssh && sudo systemctl mask ssh
```
