#!/usr/bin/env python3
import datetime, json, math, os, subprocess, sys, time
from pathlib import Path
from PySide6.QtCore import *
from PySide6.QtGui import *
from PySide6.QtWidgets import *
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest
from media import ctl

SOUND = {"win32": r"C:\Windows\Media\Alarm01.wav", "darwin": "/System/Library/Sounds/Glass.aiff"}.get(
    sys.platform, "/usr/share/sounds/freedesktop/stereo/complete.oga")

def chime(f):
    if sys.platform == "win32":
        import winsound
        winsound.PlaySound(f, winsound.SND_FILENAME | winsound.SND_ASYNC)
    elif sys.platform == "darwin": run("afplay", f)
    else:
        import shutil
        run(shutil.which("pw-play") or "paplay", f)

CFG, STATS = Path.home()/".config/pomodoro.json", Path.home()/".config/tempo-stats.json"
D = {"Focus (min)":25,"Short break (min)":5,"Long break (min)":15,"Rounds before long":4,"Daily goal":8,
 "Auto-start next":0,"Sound":1,"Notifications":1,"Pause media on breaks":1,
 "Sound file":SOUND,"Keep in tray":1,"Theme":"Dark","Focus color":"#f38ba8",
 "Short break color":"#a6e3a1","Long break color":"#89b4fa","Ring width":10,"Album cover":"Color",
 "Cover shape":"Rounded","Cover size":200,"Music button":"Top right","Panel side":"Right","Music panel":1,
 "Auto-hide panel":1,"Animate panel":1,"Seekbar":1,"Show volume bar":0,"Shuffle and repeat":1,
 "Tooltips":1,"Always on top":0,"Opacity (%)":100}
BOOL = {k for k,v in D.items() if v in (0,1)}
CHOICES = {"Theme":["Dark","Black","Light"],"Album cover":["Color","Monochrome","Accent tint","Blur","Hide"],
 "Cover shape":["Rounded","Circle","Square"],"Music button":["Top right","Top left","Bottom row","Hidden"],
 "Panel side":["Right","Left"]}
RANGE = {"Cover size":(100,220),"Ring width":(3,20),"Opacity (%)":(40,100)}
THEMES = {"Dark":("#11111b","#1e1e2e","#cdd6f4","#7f849c","#313244"),
 "Black":("#000000","#0c0c0c","#eeeeee","#808080","#1e1e1e"),
 "Light":("#f3e9d5","#fcf6e9","#4a4036","#8c7e69","#eadfc6")}

def load(p, d):
    try: return json.loads(p.read_text())
    except (OSError, ValueError): return d
def save(p, v):
    p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(v))
def run(*a):
    try: subprocess.Popen(a)
    except OSError: pass

def icon(name, color, s=64):
    pm = QPixmap(s,s); pm.fill(Qt.transparent); p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing); p.scale(s/24, s/24)
    pen = QPen(QColor(color), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    def line(*pts): p.setPen(pen); p.setBrush(Qt.NoBrush); p.drawPolyline([QPointF(*q) for q in pts])
    def fill(*pts): p.setPen(pen); p.setBrush(QColor(color)); p.drawPolygon([QPointF(*q) for q in pts])
    if name=="play": fill((8,5),(19,12),(8,19))
    elif name=="pause": fill((7,5),(9,5),(9,19),(7,19)); fill((15,5),(17,5),(17,19),(15,19))
    elif name in ("next","prev"):
        if name=="prev": p.translate(24,0); p.scale(-1,1)
        fill((5,6),(14,12),(5,18)); line((18,6),(18,18))
    elif name=="reset":
        line(); p.drawArc(QRectF(5,5,14,14), 90*16, 290*16); line((8,3),(12,5),(9,9))
    elif name=="popup": line((4,5),(20,5),(20,19),(4,19),(4,5)); fill((12,12),(17,12),(17,16),(12,16))
    elif name=="stats": line((6,19),(6,12)); line((12,19),(12,5)); line((18,19),(18,9))
    elif name=="settings":
        for y,x in ((7,15),(12,8),(17,14)): line((4,y),(20,y)); p.setBrush(QColor(color)); p.drawEllipse(QPointF(x,y),2,2)
    elif name=="music": line((9,17),(9,6),(19,4),(19,15)); p.setBrush(QColor(color)); p.drawEllipse(QPointF(7,17),2,2); p.drawEllipse(QPointF(17,15),2,2)
    elif name=="shuffle": line((4,7),(8,7),(16,17),(20,17),(17,14)); line((4,17),(8,17),(16,7),(20,7),(17,4))
    elif name=="repeat": line((5,12),(5,7),(19,7),(16,4)); line((19,12),(19,17),(5,17),(8,20))
    p.end(); return QIcon(pm)

class Ring(QWidget):
    def __init__(s, app): super().__init__(); s.app=app; s.setFixedSize(240,240)
    def paintEvent(s, e):
        a, p = s.app, QPainter(s); p.setRenderHint(QPainter.Antialiasing)
        w = a.c["Ring width"]; r = QRectF(14,14,212,212); col = QColor(a.c[a.mode+" color"])
        p.setPen(QPen(QColor(a.btn), w)); p.drawEllipse(r)
        p.setPen(QPen(col, w, Qt.SolidLine, Qt.RoundCap)); p.drawArc(r, 90*16, int(360*16*a.left/a.total))
        m, sec = divmod(math.ceil(a.left), 60)
        for text, y, size, c in ((a.mode.upper(),62,10,col.darker(160) if a.c["Theme"]=="Light" else col), (f"{m:02}:{sec:02}",92,40,QColor(a.fg)),
                (f"{a.today()} / {a.c['Daily goal']} today",160,9,QColor(a.dim))):
            f = QFont(); f.setPointSize(size); f.setBold(size>9); p.setFont(f); p.setPen(c)
            p.drawText(QRectF(0,y,240,size*2+4), Qt.AlignCenter, text)

class Seek(QSlider):
    def mousePressEvent(s, e):
        s.setValue(int(s.maximum()*e.position().x()/s.width())); super().mousePressEvent(e)

class Switch(QCheckBox):
    def __init__(s, on, acc, off):
        super().__init__(); s.setChecked(on); s.acc, s.off = acc, off; s.setFixedSize(46,26); s.setCursor(Qt.PointingHandCursor)
    def hitButton(s, pos): return s.rect().contains(pos)
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); p.setPen(Qt.NoPen)
        p.setBrush(QColor(s.acc if s.isChecked() else s.off)); p.drawRoundedRect(s.rect(),13,13)
        p.setBrush(QColor("white")); p.drawEllipse(23 if s.isChecked() else 3, 3, 20, 20)

class Wheel(QWidget):
    picked = Signal(str)
    def __init__(s, color):
        super().__init__(); s.setFixedSize(180,180); s.col = QColor(color); s.setCursor(Qt.CrossCursor)
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); p.setPen(Qt.NoPen)
        g = QConicalGradient(90,90,0)
        for i in range(7): g.setColorAt(i/6, QColor.fromHsvF((i%6)/6,1,1))
        p.setBrush(g); p.drawEllipse(0,0,180,180)
        w = QRadialGradient(90,90,90); w.setColorAt(0,QColor(255,255,255,255)); w.setColorAt(1,QColor(255,255,255,0))
        p.setBrush(w); p.drawEllipse(0,0,180,180)
        h, sat = max(0,s.col.hsvHueF()), s.col.hsvSaturationF()
        pt = QPointF(90+math.cos(h*math.tau)*sat*82, 90-math.sin(h*math.tau)*sat*82)
        p.setPen(QPen(QColor("black"),2)); p.setBrush(s.col); p.drawEllipse(pt,8,8)
    def mousePressEvent(s, e):
        dx, dy = e.position().x()-90, 90-e.position().y()
        s.col = QColor.fromHsvF((math.atan2(dy,dx)/math.tau)%1, min(1,math.hypot(dx,dy)/90), 1); s.update()
    mouseMoveEvent = mousePressEvent
    def mouseReleaseEvent(s, e): s.picked.emit(s.col.name())

class App(QWidget):
    def __init__(s):
        super().__init__(); s.c = {**D, **load(CFG,{})}
        s.mode, s.done, s.end, s.name, s.url, s.paused = "Focus", 0, None, "", None, None
        s.art_img, s.mini, s.task, s.body = QImage(), False, s.c.get("Task",""), None
        s.pop = s.tray = None
        s.net = QNetworkAccessManager(s); s.page = None
        outer = QHBoxLayout(s); outer.setContentsMargins(0,0,0,0); outer.setSizeConstraint(QLayout.SetNoConstraint)
        s.anim = QVariantAnimation(s); s.anim.valueChanged.connect(s.set_width)
        s.total = s.left = s.c["Focus (min)"]*60
        s.build()
        if QSystemTrayIcon.isSystemTrayAvailable():
            s.tray = QSystemTrayIcon(QIcon(logo()), s); menu = QMenu()
            for text, f in (("Show Tempo",s.restore),("Start / pause",s.toggle),("Pop-up",s.popup),("Quit",QApplication.quit)):
                menu.addAction(text).triggered.connect(lambda _=0, f=f: f())
            s.tray.setContextMenu(menu); s.menu = menu; s.tray.show()
            s.tray.activated.connect(lambda r: s.restore() if r == QSystemTrayIcon.Trigger else None)
        QApplication.instance().installEventFilter(s)
        for k, f in (("Space",s.toggle),("N",lambda: s.advance(False)),("R",s.reset),("M",s.music),("S",s.settings),("C",s.compact),("P",s.popup)):
            QShortcut(QKeySequence(k), s, lambda f=f: f() if s.page is None else None)
        QShortcut(QKeySequence("Escape"), s, lambda: s.entry.clearFocus() if s.entry.hasFocus() else s.back())
        for ms, f in ((200,s.tick),(1000,s.refresh)):
            t = QTimer(s); t.timeout.connect(f); t.start(ms)
        s.refresh()

    def eventFilter(s, obj, e):
        # a click anywhere outside the task box ends typing, so hotkeys work again
        if e.type() == QEvent.MouseButtonPress and s.entry.hasFocus():
            if not s.entry.rect().contains(s.entry.mapFromGlobal(e.globalPosition().toPoint())):
                s.entry.clearFocus()
        return False

    def button(s, lay, name, tip, fn, primary=False):
        b = QPushButton(); b.setIcon(icon(name, s.card if primary else s.fg)); b.setIconSize(QSize(20,20))
        b.setFixedSize(52 if primary else 40, 52 if primary else 40); b.setToolTip(tip if s.c["Tooltips"] else "")
        b.setObjectName("primary" if primary else ""); b.clicked.connect(lambda: fn())
        b.setFocusPolicy(Qt.TabFocus); b.setAccessibleName(tip); b.setCursor(Qt.PointingHandCursor); lay.addWidget(b); return b

    def build(s):
        c = s.c; s.bg, s.card, s.fg, s.dim, s.btn = THEMES[c["Theme"]]; acc = c[s.mode+" color"]
        QApplication.instance().setStyleSheet(f"""
          QWidget {{ background:{s.bg}; color:{s.fg}; }}
          #card, #card QLabel, #card QSlider, Ring {{ background:{s.card}; }}
          #card {{ border-radius:18px; }}
          QPushButton {{ background:{s.btn}; border:none; border-radius:20px; padding:6px; }}
          QPushButton:hover {{ border:2px solid {acc}; }}
          QPushButton#primary {{ background:{acc}; border-radius:26px; }}
          QLineEdit, QSpinBox, QComboBox {{ background:{s.btn}; border:none; border-radius:8px; padding:5px; }}
          QSlider::groove:horizontal {{ height:4px; background:{s.btn}; border-radius:2px; }}
          QSlider::sub-page:horizontal {{ background:{acc}; border-radius:2px; }}
          QSlider::handle:horizontal {{ width:12px; height:12px; margin:-4px 0; border-radius:6px; background:{s.fg}; }}
          QTabWidget::pane {{ border:none; }}
          QTabBar::tab {{ background:transparent; color:{s.dim}; padding:6px 16px; border-bottom:2px solid transparent; }}
          QTabBar::tab:selected {{ color:{s.fg}; border-bottom:2px solid {acc}; }}
          QPushButton#text {{ border-radius:10px; padding:8px 16px; }}
          QProgressBar {{ background:{s.btn}; border:none; border-radius:4px; max-height:8px; }}
          QProgressBar::chunk {{ background:{acc}; border-radius:4px; }}
          QCheckBox::indicator {{ width:18px; height:18px; border-radius:6px; background:{s.btn}; }}
          QCheckBox::indicator:checked {{ background:{acc}; }}
          QScrollArea {{ border:none; }}
          QToolTip {{ background:{s.btn}; color:{s.fg}; border:none; padding:4px; }}""")
        if s.body: s.body.hide(); s.body.deleteLater()
        s.body = QWidget(); s.layout().addWidget(s.body); s.body.setVisible(s.page is None)
        row = QHBoxLayout(s.body); row.setContentsMargins(14,14,14,14); row.setSpacing(0)
        card = QFrame(objectName="card"); v = QVBoxLayout(card); v.setContentsMargins(18,14,18,18); v.setSpacing(10)
        top = QHBoxLayout(); v.addLayout(top); buttons = QHBoxLayout(); buttons.setSpacing(8)
        where = c["Music button"]
        if where != "Bottom row":
            if where == "Top right": top.addStretch()
            if where != "Hidden": s.button(top,"music","Show or hide music (M)",s.music)
            if where != "Top right": top.addStretch()
        if where == "Bottom row": top.addStretch()
        s.button(top,"popup","Pinned pop-up (P)",s.popup)
        v.addStretch(); s.ring = Ring(s); v.addWidget(s.ring, 0, Qt.AlignCenter)
        s.entry = QLineEdit(s.task, placeholderText="What are you working on?", alignment=Qt.AlignCenter)
        s.entry.setFocusPolicy(Qt.ClickFocus); s.entry.textChanged.connect(lambda t: setattr(s,"task",t)); s.entry.editingFinished.connect(s.keep_task)
        s.entry.returnPressed.connect(s.entry.clearFocus); v.addWidget(s.entry); v.addLayout(buttons); v.addStretch()
        buttons.addStretch()
        s.button(buttons,"reset","Reset (R)",s.reset)
        s.start = s.button(buttons,"pause" if s.end else "play","Start or pause (Space)",s.toggle,True)
        s.button(buttons,"next","Skip (N)",lambda: s.advance(False))
        s.button(buttons,"stats","Stats",s.stats); s.button(buttons,"settings","Settings (S)",s.settings)
        if where == "Bottom row": s.button(buttons,"music","Show or hide music (M)",s.music)
        buttons.addStretch()
        s.holder = QWidget(); h = QHBoxLayout(s.holder); h.setContentsMargins(0,0,0,0)
        left = c["Panel side"] == "Left"
        panel = QFrame(objectName="card"); panel.setFixedWidth(276); m = QVBoxLayout(panel); m.setContentsMargins(20,20,20,20); m.addStretch()
        h.addSpacing(0 if left else 12); h.addWidget(panel); h.addSpacing(12 if left else 0); h.addStretch()
        s.art = QLabel(alignment=Qt.AlignCenter); m.addWidget(s.art); s.art.setVisible(c["Album cover"]!="Hide"); s.draw_art()
        s.song, s.artist = QLabel(alignment=Qt.AlignCenter), QLabel(alignment=Qt.AlignCenter)
        s.song.setStyleSheet("font-weight:bold; font-size:12pt"); s.artist.setStyleSheet(f"color:{s.dim}")
        m.addWidget(s.song); m.addWidget(s.artist)
        s.seek = Seek(Qt.Horizontal); s.times = QLabel(alignment=Qt.AlignCenter); s.times.setStyleSheet(f"color:{s.dim}; font-size:8pt")
        s.seek.sliderReleased.connect(lambda: s.media("position", str(s.seek.value())))
        for w in (s.seek, s.times): m.addWidget(w); w.setVisible(bool(c["Seekbar"]))
        r = QHBoxLayout(); m.addLayout(r)
        s.shuf = s.rep = None
        if c["Shuffle and repeat"]: s.shuf = s.button(r,"shuffle","Shuffle",lambda: s.media("shuffle","Toggle"))
        s.button(r,"prev","Previous",lambda: s.media("previous"))
        s.play = s.button(r,"play","Play or pause music",lambda: s.media("play-pause"),True)
        s.button(r,"next","Next",lambda: s.media("next"))
        if c["Shuffle and repeat"]: s.rep = s.button(r,"repeat","Repeat",s.repeat)
        r.setSpacing(6)
        s.vol = QSlider(Qt.Horizontal); s.vol.setRange(0,100); s.vol.setValue(100); s.vol.setToolTip("Volume" if c["Tooltips"] else "")
        s.vol.sliderReleased.connect(lambda: s.media("volume", str(s.vol.value()/100)))
        m.addWidget(s.vol); s.vol.setVisible(bool(c["Show volume bar"])); m.addStretch()
        for w in ((s.holder, card) if left else (card, s.holder)): row.addWidget(w)
        card.setMinimumWidth(330); card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding); s.body.setMinimumSize(360, 440); s.body.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding); s.wanted = 0; s.set_width(0); s.apply_window(); s.panel()

    def apply_window(s):
        s.setWindowOpacity(s.c["Opacity (%)"]/100)
        s.setWindowFlag(Qt.WindowStaysOnTopHint, bool(s.c["Always on top"]))

    def set_width(s, w): s.holder.setFixedWidth(int(w)); s.holder.setVisible(w > 0)
    def panel(s):
        show = s.c["Music panel"] and not s.mini and (s.name or not s.c["Auto-hide panel"])
        w = 288 if show else 0
        if w == s.wanted: return
        s.wanted = w; s.anim.stop(); s.anim.setDuration(250 if s.c["Animate panel"] else 1)
        s.anim.setEasingCurve(QEasingCurve.OutCubic)
        s.anim.setStartValue(s.holder.width() if s.holder.isVisible() else 0); s.anim.setEndValue(w); s.anim.start()
    def music(s): s.c["Music panel"] = int(not s.c["Music panel"]); save(CFG,s.c); s.panel()
    def compact(s): s.mini = not s.mini; s.entry.setVisible(not s.mini); s.panel()
    def media(s, *a):
        if s.name: ctl("-p", s.name, *a); QTimer.singleShot(200, s.refresh)
    def repeat(s):
        s.media("loop", {"None":"Playlist","Playlist":"Track"}.get(ctl("-p",s.name,"loop"),"None"))

    def refresh(s):
        keys = ("playerInstance","status","title","artist","mpris:artUrl","mpris:length","position","volume")
        out = ctl("-a","metadata","--format","\x1f".join("{{%s}}"%k for k in keys))
        rows = [x for x in (l.split("\x1f") for l in out.split("\n")) if len(x)==len(keys)]
        x = next((x for x in rows if x[1]=="Playing"), None) or next((x for x in rows if x[0]==s.name), rows[0] if rows else [""]*8)
        s.name, status, title, artist, url, length, pos, vol = x
        for lab, t in ((s.song, title or "Nothing playing"), (s.artist, artist)):
            lab.setText(lab.fontMetrics().elidedText(t, Qt.ElideRight, 205))
        s.play.setIcon(icon("pause" if status=="Playing" else "play", s.card))
        n, at = int(float(length or 0)/1e6), int(float(pos or 0)/1e6)
        if not s.seek.isSliderDown(): s.seek.setRange(0,n); s.seek.setValue(at)
        s.times.setText(f"{at//60}:{at%60:02} / {n//60}:{n%60:02}")
        if vol and not s.vol.isSliderDown(): s.vol.setValue(int(float(vol)*100))
        if url != s.url:
            s.url, s.art_img = url, QImage(); s.draw_art()
            if url:
                reply = s.net.get(QNetworkRequest(QUrl(url)))
                def got(reply=reply, url=url):
                    if url == s.url: s.art_img = QImage.fromData(reply.readAll()); s.draw_art()
                    reply.deleteLater()
                reply.finished.connect(got)
        s.modes()
        s.panel()

    def modes(s):
        if not s.shuf: return
        for b, prop, name in ((s.shuf,"shuffle","Shuffle"), (s.rep,"loop","Repeat")):
            state = ctl("-p",s.name,prop) if s.name else ""
            on = state in ("On","Track","Playlist")
            b.setEnabled(bool(state))
            b.setIcon(icon(prop.replace("loop","repeat"), s.card if on else s.fg if state else s.dim))
            b.setStyleSheet(f"background:{s.c[s.mode+' color']}" if on else "")
            b.setText("1" if state=="Track" else "")
            tip = f"{name}: {state}" if state else f"{name}: not supported by this player"
            b.setToolTip(tip if s.c["Tooltips"] else "")

    def draw_art(s):
        n, style = min(s.c["Cover size"],216), s.c["Album cover"]
        out = QPixmap(n,n); out.fill(Qt.transparent); p = QPainter(out)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        rad = {"Circle":n/2,"Square":0}.get(s.c["Cover shape"],16)
        path = QPainterPath(); path.addRoundedRect(0,0,n,n,rad,rad); p.setClipPath(path); p.fillRect(out.rect(), QColor(s.btn))
        img = s.art_img
        if img.isNull(): p.drawPixmap(n//3, n//3, icon("music", s.dim).pixmap(n//3,n//3))
        else:
            if style=="Blur": img = img.scaled(24,24,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
            if style in ("Monochrome","Accent tint"): img = img.convertToFormat(QImage.Format_Grayscale8)
            img = img.scaled(n,n,Qt.KeepAspectRatioByExpanding,Qt.SmoothTransformation)
            p.drawImage(0,0,img,(img.width()-n)//2,(img.height()-n)//2)
            if style=="Accent tint":
                p.setCompositionMode(QPainter.CompositionMode_Multiply); p.fillRect(out.rect(), QColor(s.c[s.mode+" color"]))
        p.end(); s.art.setPixmap(out)

    def today(s): return load(STATS,{}).get(str(datetime.date.today()),[0])[0]
    def toggle(s):
        if s.end: s.left, s.end = max(0, s.end-time.monotonic()), None
        else: s.end = time.monotonic()+s.left
        s.start.setIcon(icon("pause" if s.end else "play", s.card)); s.ring.update()
    def switch(s, mode):
        s.mode, s.end = mode, None; s.total = s.left = s.c[mode+" (min)"]*60
        s.build(); s.url = None; s.refresh()
        if mode!="Focus" and s.c["Pause media on breaks"] and s.name and ctl("-p",s.name,"status")=="Playing":
            s.paused = s.name; ctl("-p",s.name,"pause")
        elif mode=="Focus" and s.paused: ctl("-p",s.paused,"play"); s.paused = None
    def reset(s):
        if s.end or s.left < s.total:  # first press: only this timer
            s.end = None; s.left = s.total
            s.start.setIcon(icon("play", s.card)); s.ring.update()
        else:  # pressed again: the whole cycle
            s.done = 0; s.switch("Focus")
    def keep_task(s): s.c["Task"] = s.task; save(CFG,s.c)
    def advance(s, finished=True):
        mode = "Focus"
        if s.mode=="Focus":
            if finished:
                s.done += 1; data = load(STATS,{}); d = data.setdefault(str(datetime.date.today()),[0,0])
                d[0] += 1; d[1] += s.total//60
                if s.task.strip():
                    t = data.setdefault("tasks",{}).setdefault(str(datetime.date.today()),{})
                    t[s.task.strip()] = t.get(s.task.strip(),0) + s.total//60
                save(STATS,data); s.keep_task()
            mode = "Long break" if finished and s.done % s.c["Rounds before long"]==0 else "Short break"
        s.switch(mode)
        if finished:
            if s.c["Notifications"]:
                if s.tray: s.tray.showMessage("Time's up", f"Next: {mode} {s.task}")
                else: run("notify-send","-a","Tempo","Time's up",f"Next: {mode}")
            if s.c["Sound"]: chime(s.c["Sound file"])
            if s.c["Auto-start next"]: s.toggle()
    def tick(s):
        t = ""
        if s.end:
            s.left = max(0, s.end-time.monotonic())
            if not s.left: s.advance()
            s.ring.update()
        m, sec = divmod(math.ceil(s.left),60); s.setWindowTitle(f"{m:02}:{sec:02} {s.mode}")
        if s.tray: s.tray.setToolTip(f"{m:02}:{sec:02} {s.mode}")
        if s.pop and s.pop.isVisible():
            s.pop_time.setText(f"{m:02}:{sec:02}"); s.pop_time.setStyleSheet(f"font-size:30pt; font-weight:bold; color:{QColor(s.c[s.mode+' color']).darker(160 if s.c['Theme']=='Light' else 100).name()}")
            s.pop_song.setText(s.song.text())
            s.pop_start.setIcon(icon("pause" if s.end else "play", s.card))

    def popup(s):
        if s.pop: s.pop.close(); s.pop.deleteLater()
        w = s.pop = QWidget(None, Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        w.setWindowTitle("Tempo pop-up")
        def drag(e):
            if w.windowHandle(): w.windowHandle().startSystemMove()
        w.mousePressEvent = drag
        v = QVBoxLayout(w); s.pop_time = QLabel(alignment=Qt.AlignCenter); s.pop_song = QLabel(alignment=Qt.AlignCenter)
        v.addWidget(s.pop_time)
        r = QHBoxLayout(); v.addLayout(r)
        s.pop_start = s.button(r,"play","Start or pause",s.toggle,True)
        s.button(r,"next","Skip",lambda: s.advance(False))
        s.button(r,"popup","Back to full window",s.restore)
        v.addWidget(s.pop_song); r = QHBoxLayout(); v.addLayout(r)
        for name, cmd in (("prev","previous"),("play","play-pause"),("next","next")):
            s.button(r,name,cmd,lambda cmd=cmd: s.media(cmd))
        w.setFixedWidth(230); s.hide(); w.show(); s.tick()

    def restore(s):
        if s.pop: s.pop.hide()
        s.show(); s.raise_(); s.activateWindow()

    def closeEvent(s, e):
        s.keep_task()
        if s.tray and s.c["Keep in tray"]: e.ignore(); s.hide()
        else: QApplication.quit()

    def open_page(s, title):
        s.back()
        s.page = QWidget(); s.page.setMinimumSize(360, 400); s.page.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        v = QVBoxLayout(s.page); v.setContentsMargins(20,16,20,16); v.setSpacing(12)
        head = QHBoxLayout(); v.addLayout(head)
        back = s.text_button("\u2190 Back", s.back); back.setToolTip("Esc"); head.addWidget(back)
        label = QLabel(title); label.setStyleSheet("font-size:15pt; font-weight:bold")
        head.addSpacing(8); head.addWidget(label); head.addStretch()
        s.layout().addWidget(s.page); s.page.show(); s.body.hide()
        return v

    def text_button(s, text, fn):
        b = QPushButton(text, objectName="text"); b.setAutoDefault(False); b.clicked.connect(lambda: fn()); return b

    def back(s):
        if s.page:
            s.page.hide(); s.page.deleteLater(); s.page = None; s.body.show()

    def stats(s):
        v = s.open_page("Last 7 days"); data = load(STATS,{}); today = datetime.date.today()
        days = [(today-datetime.timedelta(days=i)) for i in range(7)]
        total = [sum(data.get(str(d),[0,0])[i] for d in days) for i in (0,1)]
        v.addWidget(QLabel(f"{total[0]} sessions, {total[1]} minutes of focus"))
        g = QGridLayout(); g.setVerticalSpacing(18); g.setHorizontalSpacing(14); v.addLayout(g)
        for r, day in enumerate(days):
            n = data.get(str(day),[0,0])[0]
            bar = QProgressBar(); bar.setRange(0, max(1,s.c["Daily goal"])); bar.setValue(min(n, bar.maximum())); bar.setTextVisible(False)
            for col, w in enumerate((QLabel("Today" if r==0 else f"{day:%a %d}"), bar, QLabel(str(n)))): g.addWidget(w, r, col)
        tasks = {}
        for d in days:
            for name, mins in data.get("tasks",{}).get(str(d),{}).items(): tasks[name] = tasks.get(name,0)+mins
        if tasks: v.addWidget(QLabel("Top tasks"))
        for name, mins in sorted(tasks.items(), key=lambda x: -x[1])[:4]:
            lab = QLabel(f"{name[:40]}  \u00b7  {mins} min"); lab.setTextFormat(Qt.PlainText); v.addWidget(lab)
        v.addStretch()

    def change(s, key, value):
        if s.c.get(key) == value: return
        s.c[key] = value; save(CFG,s.c)
        if key == s.mode+" (min)" and not s.end: s.total = s.left = value*60
        s.build(); s.url = None; s.refresh()
        if key in ("Always on top","Opacity (%)"): s.show()

    def control(s, key):
        v, acc = s.c[key], s.c[s.mode+" color"]
        if key in BOOL:
            w = Switch(bool(v), acc, s.btn); w.clicked.connect(lambda on: s.change(key,int(on)))
        elif key in CHOICES:
            w = QComboBox(); w.addItems(CHOICES[key]); w.setCurrentText(v); w.setFixedWidth(160)
            w.textActivated.connect(lambda t: s.change(key,t))
        elif key in RANGE:
            w = QSlider(Qt.Horizontal); w.setRange(*RANGE[key]); w.setValue(v); w.setFixedWidth(160)
            w.sliderReleased.connect(lambda: s.change(key,w.value()))
        else:
            w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(0,0,0,0)
            num = QLabel(str(v), alignment=Qt.AlignCenter); num.setFixedWidth(44)
            def step(d):
                n = min(180, max(1, s.c[key]+d)); num.setText(str(n)); s.change(key,n)
            for text, d in (("\u2212",-1),(None,0),("+",1)):
                if not text: h.addWidget(num); continue
                b = s.text_button(text, lambda d=d: step(d)); b.setAutoRepeat(True); h.addWidget(b)
        w.setAccessibleName(key); return w

    def settings(s, tab=0):
        v = s.open_page("Settings")
        tabs = QTabWidget(); v.addWidget(tabs)
        def page(name):
            area = QScrollArea(widgetResizable=True); inner = QWidget(); area.setWidget(inner)
            tabs.addTab(area, name); return inner
        def rows(name, items):
            form = QFormLayout(page(name)); form.setVerticalSpacing(10); form.setHorizontalSpacing(30)
            form.setFieldGrowthPolicy(QFormLayout.FieldsStayAtSizeHint); form.setFormAlignment(Qt.AlignHCenter|Qt.AlignTop)
            for key, label in items: form.addRow(label, s.control(key))
            return form
        form = rows("Timer", [("Focus (min)","Focus minutes"),("Short break (min)","Short break minutes"),
            ("Long break (min)","Long break minutes"),("Rounds before long","Sessions before a long break"),
            ("Daily goal","Sessions per day goal"),("Auto-start next","Start the next one automatically"),
            ("Sound","Play a sound"),("Notifications","Show a notification"),("Keep in tray","Keep running when closed")])
        def sound():
            f = QFileDialog.getOpenFileName(s,"Pick a sound")[0]
            if f: s.change("Sound file",f)
        form.addRow("Alert sound", s.text_button("Choose file", sound))
        box = QVBoxLayout(page("Colors")); box.setAlignment(Qt.AlignHCenter|Qt.AlignTop); box.setSpacing(12)
        which = QComboBox(); which.addItems(["Focus","Short break","Long break"]); box.addWidget(which)
        wheel = Wheel(s.c["Focus color"]); box.addWidget(wheel, 0, Qt.AlignHCenter)
        def paint(col):
            s.change(which.currentText()+" color", col); wheel.col = QColor(col); wheel.update()
        wheel.picked.connect(paint)
        which.currentTextChanged.connect(lambda m: (setattr(wheel,"col",QColor(s.c[m+" color"])), wheel.update()))
        sw = QHBoxLayout(); box.addLayout(sw)
        for col in ("#f38ba8","#fab387","#f9e2af","#a6e3a1","#89b4fa","#cba6f7"):
            b = s.text_button("", lambda col=col: paint(col)); b.setFixedSize(28,28)
            b.setStyleSheet(f"background:{col}; border-radius:14px"); b.setAccessibleName("Color "+col); sw.addWidget(b)
        rows("Look", [("Theme","Theme"),("Ring width","Ring thickness"),("Album cover","Album cover style"),
            ("Cover shape","Cover shape"),("Cover size","Cover size"),("Opacity (%)","Window opacity"),
            ("Always on top","Keep window on top"),("Tooltips","Show hover hints")])
        rows("Music", [("Music panel","Show music panel"),("Music button","Music button position"),
            ("Panel side","Panel side"),("Auto-hide panel","Hide when nothing plays"),("Animate panel","Slide animation"),
            ("Pause media on breaks","Pause music on breaks"),("Seekbar","Show seekbar"),
            ("Shuffle and repeat","Show shuffle and repeat"),("Show volume bar","Show volume bar")])
        tabs.setCurrentIndex(tab)
        foot = QHBoxLayout(); v.addLayout(foot)
        def reset():
            if QMessageBox.question(s,"Reset","Reset all settings to default?") != QMessageBox.Yes: return
            s.c = dict(D); save(CFG,s.c); s.build(); s.url = None; s.refresh(); s.settings()
        foot.addWidget(s.text_button("Reset to defaults", reset)); foot.addStretch()
        foot.addWidget(QLabel("Changes save automatically"))

def logo():
    pm = QPixmap(256,256); pm.fill(Qt.transparent); p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen); p.setBrush(QColor("#1e1e2e")); p.drawRoundedRect(0,0,256,256,60,60)
    p.setPen(QPen(QColor("#f38ba8"),24,Qt.SolidLine,Qt.RoundCap)); p.drawArc(40,40,176,176,90*16,-290*16)
    p.drawPixmap(64,64,icon("play","#cdd6f4",136).pixmap(136,136)); p.end(); return pm

if sys.platform == "linux" and os.environ.get("DISPLAY"):
    os.environ.setdefault("QT_QPA_PLATFORM","xcb;wayland")  # native Wayland can't pin windows
qa = QApplication(sys.argv); qa.setApplicationName("tempo"); qa.setDesktopFileName("tempo")
if sys.argv[1:2] == ["--icon"]:
    logo().save(sys.argv[2]); sys.exit()
qa.setQuitOnLastWindowClosed(False); qa.setWindowIcon(QIcon(logo())); win = App(); win.show(); sys.exit(qa.exec())
