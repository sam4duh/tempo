"""Speaks a small subset of playerctl's arguments on Linux, macOS and Windows."""
import asyncio, subprocess, sys, tempfile
from pathlib import Path

def sh(args):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=1)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""

def parse(a):
    """-> (player, command, argument)"""
    if a[0] == "-a": return "", "all", None
    name, rest = a[1], a[2:]
    return name, rest[0], rest[1] if len(rest) > 1 else None

def linux(*a): return sh(["playerctl", *a])

def mac(*a):
    name, cmd, arg = parse(a)
    def osa(app, body):
        return sh(["osascript", "-e", f'if application "{app}" is running then tell application "{app}" to {body}'])
    if cmd == "all":
        rows = []
        for app in ("Spotify", "Music"):
            art = "artwork url of current track" if app == "Spotify" else '""'
            length = "(duration of current track) / 1000" if app == "Spotify" else "duration of current track"
            out = osa(app, '{player state as string, name of current track, artist of current track, ' + art +
                      f', {length}, player position, sound volume}} as list')
            p = out.split(", ")
            if len(p) >= 7:
                state, *mid, url, ln, pos, vol = p
                title, artist = mid[0], ", ".join(mid[1:])
                num = lambda x: float(x.replace(",", ".") or 0)
                rows.append("\x1f".join([app, state.capitalize(), title, artist, url, str(num(ln)*1e6),
                                         str(num(pos)*1e6), str(num(vol)/100)]))
        return "\n".join(rows)
    simple = {"play-pause": "playpause", "next": "next track", "previous": "previous track", "play": "play", "pause": "pause"}
    if cmd in simple: return osa(name, simple[cmd])
    if cmd == "status": return osa(name, "player state as string").capitalize()
    if cmd == "position": return osa(name, f"set player position to {float(arg)}")
    if cmd == "volume": return osa(name, f"set sound volume to {int(float(arg)*100)}")
    if cmd == "shuffle":
        prop = "shuffling" if name == "Spotify" else "shuffle enabled"
        if arg: return osa(name, f"set {prop} to not {prop}")
        return {"true": "On", "false": "Off"}.get(osa(name, prop), "")
    return ""  # repeat is not offered on macOS

async def _win(cmd, arg):
    from winrt.windows.media import MediaPlaybackAutoRepeatMode as Mode
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager
    from winrt.windows.storage.streams import DataReader
    s = (await Manager.request_async()).get_current_session()
    if not s: return ""
    info = s.get_playback_info()
    status = "Playing" if int(info.playback_status) == 4 else "Paused"
    if cmd == "all":
        m, t = await s.try_get_media_properties_async(), s.get_timeline_properties()
        url = ""
        if m.thumbnail:
            stream = await m.thumbnail.open_read_async()
            reader = DataReader(stream.get_input_stream_at(0))
            await reader.load_async(stream.size)
            data = bytearray(stream.size); reader.read_bytes(data)
            art = Path(tempfile.gettempdir()) / f"tempo-art-{abs(hash((m.title, m.artist)))}"
            art.write_bytes(data); url = art.as_uri()
        return "\x1f".join([s.source_app_user_model_id, status, m.title, m.artist, url,
            str(t.end_time.total_seconds()*1e6), str(t.position.total_seconds()*1e6), ""])
    if cmd == "status": return status
    if cmd == "shuffle":
        on = info.is_shuffle_active
        if arg: await s.try_change_shuffle_active_async(not on)
        return "" if on is None else "On" if on else "Off"
    if cmd == "loop":
        if arg:
            await s.try_change_auto_repeat_mode_async({"None": Mode.NONE, "Track": Mode.TRACK, "Playlist": Mode.LIST}[arg])
        now = info.auto_repeat_mode
        return "" if now is None else ["None", "Track", "Playlist"][int(now)]
    if cmd == "position": await s.try_change_playback_position_async(int(float(arg)*10_000_000))
    elif cmd == "play-pause": await s.try_toggle_play_pause_async()
    elif cmd == "next": await s.try_skip_next_async()
    elif cmd == "previous": await s.try_skip_previous_async()
    elif cmd == "play": await s.try_play_async()
    elif cmd == "pause": await s.try_pause_async()
    return ""

def windows(*a):
    _, cmd, arg = parse(a)
    try: return asyncio.run(_win(cmd, arg))
    except Exception: return ""  # missing winrt package or a player that refuses

ctl = {"win32": windows, "darwin": mac}.get(sys.platform, linux)
