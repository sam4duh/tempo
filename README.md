# Tempo

A Pomodoro timer for Linux with built-in music controls (MPRIS), made with Python and Qt.

![Tempo](screenshot.png)

## Features
- Focus and break timer with a progress ring, task label, daily goal and 7-day stats
- Music panel with album art, seekbar, shuffle, repeat and optional volume
- Color wheel, three themes, mini mode; settings save automatically

## Install
Arch / CachyOS:

    bash install.sh

Other distros: install PySide6, playerctl and libnotify, then run the same command.
To try it without installing: `python3 tempo.py`

## Shortcuts
Space start/pause · N skip · R reset · M music · S settings · C mini mode · Esc back

## Uninstall

    rm ~/.local/bin/tempo ~/.local/share/applications/tempo.desktop ~/.local/share/icons/tempo.png

## Notes
Shuffle and repeat are greyed out when a player does not support them.
