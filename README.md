# Tempo

A Pomodoro timer with music controls for Linux, Windows and macOS.

![Tempo](screenshot.png)

## Install

Run the line for your system. Run it again to update. Python 3.10 or newer is required.

### Arch, CachyOS, Manjaro, EndeavourOS
    sudo pacman -S --needed curl python playerctl && curl -fsSL https://codeload.github.com/sam4duh/tempo/tar.gz/refs/heads/main | tar xz -C /tmp && python3 /tmp/tempo-main/install.py

### Ubuntu, Debian, Mint, Pop!_OS
    sudo apt update && sudo apt install -y curl python3 python3-venv playerctl libxcb-cursor0 && curl -fsSL https://codeload.github.com/sam4duh/tempo/tar.gz/refs/heads/main | tar xz -C /tmp && python3 /tmp/tempo-main/install.py

### Fedora
    sudo dnf install -y curl python3 playerctl xcb-util-cursor && curl -fsSL https://codeload.github.com/sam4duh/tempo/tar.gz/refs/heads/main | tar xz -C /tmp && python3 /tmp/tempo-main/install.py

### openSUSE
    sudo zypper install -y curl python3 playerctl libxcb-cursor0 && curl -fsSL https://codeload.github.com/sam4duh/tempo/tar.gz/refs/heads/main | tar xz -C /tmp && python3 /tmp/tempo-main/install.py

### macOS (untested)
Install Python first, for example with `brew install python`.

    curl -fsSL https://codeload.github.com/sam4duh/tempo/tar.gz/refs/heads/main | tar xz -C /tmp && python3 /tmp/tempo-main/install.py

Then open `Tempo.command` in your home `Applications` folder.

### Windows (untested)
Install Python from python.org first, then run in PowerShell:

    curl.exe -fsSL -o "$env:TEMP\tempo.zip" https://codeload.github.com/sam4duh/tempo/zip/refs/heads/main; Expand-Archive -Force "$env:TEMP\tempo.zip" $env:TEMP; py "$env:TEMP\tempo-main\install.py"

Then open Tempo from the Start menu.

## Uninstall
Quit Tempo, then:

- Linux: `rm -rf ~/.local/share/tempo ~/.local/share/applications/tempo.desktop`
- macOS: `rm -rf ~/.local/share/tempo ~/Applications/Tempo.command`
- Windows: delete the `.local\share\tempo` folder in your user folder and the Tempo Start menu shortcut.

## Platform notes
- Linux: works with MPRIS players. The pinned pop-up uses XWayland. GNOME needs a tray extension for the tray icon.
- Windows: controls the current system media session.
- macOS: music controls cover Spotify and Music, without repeat.

## Shortcuts
Space start/pause, N skip, R reset (twice for the whole cycle), P pop-up, M music, S settings, C mini, Esc back
