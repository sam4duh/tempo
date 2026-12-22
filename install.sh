#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
if command -v pacman >/dev/null; then
  sudo pacman -S --needed python pyside6 qt6-wayland libnotify playerctl
else
  echo "Not Arch-based: install PySide6, playerctl and libnotify with your package manager first."
fi
python3 -c "import PySide6"
data="$HOME/.local/share"
mkdir -p "$HOME/.local/bin" "$data/applications" "$data/icons"
install -m755 tempo.py "$HOME/.local/bin/tempo"
"$HOME/.local/bin/tempo" --icon "$data/icons/tempo.png"
cat > "$data/applications/tempo.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Tempo
Comment=Pomodoro timer with music controls
Exec="$HOME/.local/bin/tempo"
Icon=$data/icons/tempo.png
StartupWMClass=tempo
Categories=Utility;
DESK
echo "Done. Open Tempo from your app menu."
