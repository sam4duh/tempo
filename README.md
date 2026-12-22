# Tempo

A Pomodoro timer with music controls for Linux, Windows and macOS.

![Tempo](screenshot.png)

## Install
    python3 install.py      # Windows: py install.py

Needs Python 3.10 or newer. Linux also needs `playerctl` for music (Debian/Ubuntu may need `python3-venv` and `libxcb-cursor0`).

## Platform notes
- Linux: any MPRIS player. The pinned pop-up uses XWayland.
- Windows: the current system media session. Untested.
- macOS: Spotify and Music, no repeat. Untested.

## Shortcuts
Space start/pause, N skip, R reset (twice for the whole cycle), P pop-up, M music, S settings, C mini, Esc back
