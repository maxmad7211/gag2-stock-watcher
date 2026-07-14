# -*- coding: utf-8 -*-
"""
GAG2 Stock Watcher — Local GUI transulucid for public APIs of gag2.gg
"""
import ctypes
import io
import json
import math
import re
import struct
import threading
import wave
import urllib.error
import urllib.request
import winsound
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse
import tkinter as tk

API_URL = "https://api.gag2.gg/api/live/stock"
WEATHER_URL = "https://api.gag2.gg/api/live/weather"
ALLOWED_SCHEME = "https"
ALLOWED_HOST = "api.gag2.gg"
MAX_BYTES = 512 * 1024
TIMEOUT_S = 10
POST_RESTOCK_LAG_S = 5  
RETRY_STALE_S = 10       
RETRY_ERROR_S = 30      
FALLBACK_S = 60          
WEATHER_POLL_S = 30     
MOON_ALERT_BEFORE_S = 60 
MAX_STR = 60
MAX_ITEMS_PER_CAT = 100
MAX_CATEGORIES = 20

BASE_DIR = Path(__file__).resolve().parent
WATCHLIST_FILE = BASE_DIR / "watchlist.json"
CUSTOM_SOUND = BASE_DIR / "alert.wav"


BG = "#000000"         
CARD = "#101016"
CARD_HI = "#0e2416"    
TEXT = "#ececf1"
DIM = "#62626e"
GREEN = "#4ade80"
GOLD = "#fbbf24"
RARITY_COLORS = {
    "common": "#9ca3af", "uncommon": "#4ade80", "rare": "#60a5fa",
    "epic": "#c084fc", "legendary": "#fb923c", "mythic": "#ef4444",
    "super": "#38bdf8",
}


CAT_TINT = {"seed": "#7ee787", "gear": "#79c0ff", "crate": "#ffab70",
            "weather": "#d2a8ff"}
FONT = "Segoe UI"


CATALOG = {
    "seed": [
        ("Carrot", "🥕", "Common"), ("Strawberry", "🍓", "Common"),
        ("Blueberry", "🫐", "Common"), ("Apple", "🍎", "Uncommon"),
        ("Tomato", "🍅", "Uncommon"), ("Tulip", "🌷", "Uncommon"),
        ("Bamboo", "🎋", "Rare"), ("Cactus", "🌵", "Rare"),
        ("Corn", "🌽", "Rare"), ("Pineapple", "🍍", "Rare"),
        ("Banana", "🍌", "Epic"), ("Coconut", "🥥", "Epic"),
        ("Grape", "🍇", "Epic"), ("Green Bean", "🫛", "Epic"),
        ("Mango", "🥭", "Epic"), ("Mushroom", "🍄", "Epic"),
        ("Acorn", "🌰", "Legendary"), ("Cherry", "🍒", "Legendary"),
        ("Dragon Fruit", "🐉", "Legendary"), ("Fire Fern", "🌿", "Legendary"),
        ("Sunflower", "🌻", "Legendary"), ("Poison Apple", "🍏", "Mythic"),
        ("Pomegranate", "🔴", "Mythic"), ("Venom Spitter", "🕷️", "Mythic"),
        ("Venus Fly Trap", "🪰", "Mythic"), ("Dragon's Breath", "🔥", "Super"),
        ("Hypno Bloom", "🌀", "Super"), ("Moon Bloom", "🌙", "Super"),
        ("Star Fruit", "⭐", "Super"), ("Sun Bloom", "🌞", "Super"),
    ],
    "gear": [
        ("Common Watering Can", "🪣", "Common"), ("Common Sprinkler", "💦", "Common"),
        ("Jump Mushroom", "🍄", ""), ("Uncommon Sprinkler", "💦", ""),
        ("Rare Sprinkler", "💦", ""), ("Trowel", "⛏️", ""),
        ("Speed Mushroom", "🍄", ""), ("Invisibility Mushroom", "🍄", ""),
        ("Flashbang", "💥", ""), ("Gnome", "🧙", ""),
        ("Shrink Mushroom", "🍄", ""), ("Supersize Mushroom", "🍄", ""),
        ("Basic Pot", "🪴", "Epic"), ("Legendary Sprinkler", "💦", ""),
        ("Super Sprinkler", "💦", ""), ("Super Watering Can", "🪣", ""),
    ],
    "crate": [
        ("Bench Crate", "📦", "Uncommon"), ("Bridge Crate", "📦", "Epic"),
        ("Ladder Crate", "📦", "Common"), ("Conveyor Crate", "📦", "Epic"),
        ("Fourth Of July Crate", "📦", ""), ("Light Crate", "📦", "Uncommon"),
        ("Seesaw Crate", "📦", ""), ("Roleplay Crate", "📦", "Rare"),
        ("Sign Crate", "📦", "Rare"), ("Fence Crate", "📦", "Legendary"),
        ("Spring Crate", "📦", ""), ("Arch Crate", "📦", ""),
        ("Owner Door Crate", "📦", ""), ("Picture Frame Crate", "📦", ""),
        ("Teleporter Pad Crate", "📦", ""), ("Bear Trap Crate", "📦", ""),
        ("Boombox Crate", "📦", ""),
    ],
}
TAB_LABELS = {"seed": "🌱 Seeds", "gear": "⚙ Gear", "crate": "📦 Crates",
              "weather": "🌦 Weather"}

#Weather Durations From WIki"
WEATHER_DURATION_S = {
    "rain": 300, "lightning": 300, "rainbow": 300, "snowfall": 150,
    "starfall": 120, "aurora": 120, "sunburst": 300,
    "goldmoon": 120, "bloodmoon": 120, "rainbowmoon": 120, "megamoon": 120,
}
WEATHER_GRACE_S = 90  # margen antes de dar un evento por terminado

# Weather and Moons Known "Learns new weather and moons from the API, even if they are not in the catalog"
WEATHER_TYPES = [
    ("Rain", "🌧️"), ("Lightning", "⛈️"), ("Snowfall", "❄️"),
    ("Rainbow", "🌈"), ("Aurora", "🌌"), ("Starfall", "🌟"),
    ("Sunburst", "☀️"), ("Goldmoon", "🌕"), ("Bloodmoon", "🩸"),
    ("Rainbow Moon", "🌙"), ("Mega Moon", "🌝"),
]


def slug(name):
    s = "".join(ch for ch in name.lower() if ch.isalnum() or ch == " ")
    return "_".join(s.split())


def norm(name):
    return "".join(ch for ch in name.lower() if ch.isalnum())


# Safe HTTP redirect handler that raises an error instead of following redirects.

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code,
                                     "redirección rechazada por seguridad",
                                     headers, fp)


def _sanitize(value, max_len=MAX_STR):
    if not isinstance(value, str):
        return ""
    return "".join(ch for ch in value if ch.isprintable())[:max_len]


def _sanitize_int(value, lo=0, hi=999_999):
    if isinstance(value, bool) or not isinstance(value, int):
        return 0
    return max(lo, min(hi, value))


def _parse_iso(value):
    try:
        return datetime.fromisoformat(_sanitize(value, 40).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


def _sanitize_color(value):
    s = _sanitize(value, 7)
    return s if re.fullmatch(r"#[0-9a-fA-F]{6}", s) else None


def _weather_end(cur):
    """End of Event: endsAt from API or startsAt + duration from wiki."""
    if cur.get("endsAt"):
        return cur["endsAt"]
    dur = (WEATHER_DURATION_S.get(norm(cur.get("type") or ""))
           or WEATHER_DURATION_S.get(norm(cur.get("name") or "")))
    if dur and cur.get("startsAt"):
        return cur["startsAt"] + timedelta(seconds=dur)
    return None


def _weather_expired(cur, now):
    end = _weather_end(cur)
    return end is not None and now > end + timedelta(seconds=WEATHER_GRACE_S)


def _rel(delta):
    """timedelta → '5s ago' / '2h ago' / '3d ago'."""
    s = max(0, int(delta.total_seconds()))
    if s < 60:
        return f"{s}s ago"
    if s < 3600:
        return f"{s // 60}m ago"
    if s < 86400:
        return f"{s // 3600}h ago"
    return f"{s // 86400}d ago"


def _http_json(url):
    parsed = urlparse(url)
    if parsed.scheme != ALLOWED_SCHEME or parsed.hostname != ALLOWED_HOST:
        raise ValueError("URL de API no permitida")
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "gag2-stock-gui/2.0", "Accept": "application/json"},
        method="GET")
    opener = urllib.request.build_opener(_NoRedirect)
    with opener.open(req, timeout=TIMEOUT_S) as resp:
        ctype = (resp.headers.get("Content-Type") or "").lower()
        if "json" not in ctype:
            raise ValueError(f"Content-Type inesperado: {ctype[:60]!r}")
        raw = resp.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("respuesta demasiado grande, descartada")
    return json.loads(raw.decode("utf-8", errors="strict"))


def fetch_stock():
    return _validate(_http_json(API_URL))


def fetch_weather():
    data = _http_json(WEATHER_URL)
    if not isinstance(data, dict) or not isinstance(data.get("weather"), dict):
        raise ValueError("JSON structure unexpected")
    w = data["weather"]

    cur = None
    cur_in = w.get("current")
    if isinstance(cur_in, dict):
        cur = {
            "type": _sanitize(cur_in.get("type"), 40),
            "name": _sanitize(cur_in.get("name")) or "(unknown)",
            "emoji": _sanitize(cur_in.get("emoji"), 8),
            "color": _sanitize_color(cur_in.get("color")),
            "startsAt": _parse_iso(cur_in.get("startsAt")),
            "startsAtRaw": _sanitize(cur_in.get("startsAt"), 40),
            "endsAt": _parse_iso(cur_in.get("endsAt")),
        }

    moons = []
    raw_moons = w.get("upcomingMoons")
    for m in (raw_moons if isinstance(raw_moons, list) else [])[:20]:
        if not isinstance(m, dict):
            continue
        b = m.get("boundary")
        if isinstance(b, bool) or not isinstance(b, int) \
                or not 1_500_000_000 < b < 4_100_000_000:
            continue
        moons.append((_sanitize(m.get("name"), 40) or "Moon",
                      datetime.fromtimestamp(b, timezone.utc)))
    moons.sort(key=lambda x: x[1])

    recent = {}
    raw_recent = w.get("recent")
    for r in (raw_recent if isinstance(raw_recent, list) else [])[:40]:
        if not isinstance(r, dict):
            continue
        dt = _parse_iso(r.get("lastSeenAt"))
        nm = _sanitize(r.get("name"), 40) or _sanitize(r.get("key"), 40)
        if dt and nm:
            recent[norm(nm)] = dt
    return {"current": cur, "moons": moons, "recent": recent}


def _validate(data):
    if not isinstance(data, dict) or not isinstance(data.get("stock"), list):
        raise ValueError("JSON structure unexpected")
    categories = []
    for cat in data["stock"][:MAX_CATEGORIES]:
        if not isinstance(cat, dict):
            continue
        items = []
        raw_items = cat.get("items") if isinstance(cat.get("items"), list) else []
        for it in raw_items[:MAX_ITEMS_PER_CAT]:
            if not isinstance(it, dict):
                continue
            items.append({
                "key": _sanitize(it.get("key")),
                "name": _sanitize(it.get("name")) or "(unnamed)",
                "rarity": _sanitize(it.get("rarity"), 20),
                "emoji": _sanitize(it.get("emoji"), 8),
                "quantity": _sanitize_int(it.get("quantity")),
            })
        categories.append({
            "category": _sanitize(cat.get("category"), 20) or "otros",
            "items": items,
            "restockedAt": _sanitize(cat.get("restockedAt"), 40),
            "nextRestockAt": _parse_iso(cat.get("nextRestockAt")),
        })
    return {"categories": categories}



_CHIME_WAV = None


def _chime():
    """One time alert"""
    global _CHIME_WAV
    if _CHIME_WAV is not None:
        return _CHIME_WAV
    rate = 22050
    notes = [(659.25, 0.00), (880.00, 0.14), (1108.73, 0.28)]
    dur, total = 0.9, 0.28 + 0.9
    mix = [0.0] * int(rate * total)
    for freq, start in notes:
        off = int(rate * start)
        for i in range(int(rate * dur)):
            t = i / rate
            env = math.exp(-4.0 * t)          
            mix[off + i] += env * (math.sin(2 * math.pi * freq * t)
                                   + 0.3 * math.sin(4 * math.pi * freq * t))
    peak = max(abs(s) for s in mix) or 1.0
    frames = b"".join(struct.pack("<h", int(s / peak * 0.55 * 32767))
                      for s in mix)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(frames)
    _CHIME_WAV = buf.getvalue()
    return _CHIME_WAV


def play_alert():
    def _run():
        try:
            if CUSTOM_SOUND.is_file():
                winsound.PlaySound(str(CUSTOM_SOUND),
                                   winsound.SND_FILENAME | winsound.SND_ASYNC)
            else:
                winsound.PlaySound(_chime(), winsound.SND_MEMORY)
        except RuntimeError:
            pass
    threading.Thread(target=_run, daemon=True).start()


def app_icon():
    img = tk.PhotoImage(width=32, height=32)
    cx, cy, r = 15.5, 15.5, 15.0
    for y in range(32):
        for x in range(32):
            d = math.hypot(x - cx, y - cy)
            if d > r:
                img.transparency_set(x, y, True)
                continue
            t = d / r
            hl = max(0.0, 1 - math.hypot(x - 10, y - 9) / 12) 
            rr = min(255, int(30 + 60 * (1 - t) + 140 * hl))
            gg = min(255, int(130 + 100 * (1 - t) + 90 * hl))
            bb = min(255, int(70 + 50 * (1 - t) + 110 * hl))
            img.put(f"#{rr:02x}{gg:02x}{bb:02x}", (x, y))
    return img



def enable_glass(root):
    """Glass-type background."""
    try:
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())

        class AccentPolicy(ctypes.Structure):
            _fields_ = [("AccentState", ctypes.c_uint),
                        ("AccentFlags", ctypes.c_uint),
                        ("GradientColor", ctypes.c_uint),
                        ("AnimationId", ctypes.c_uint)]

        class CompositionData(ctypes.Structure):
            _fields_ = [("Attribute", ctypes.c_int),
                        ("Data", ctypes.c_void_p),
                        ("SizeOfData", ctypes.c_size_t)]

        try:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
        except OSError:
            pass

        accent = AccentPolicy()
        accent.AccentFlags = 2
        accent.GradientColor = 0x99000000 
        data = CompositionData(
            19,  # WCA_ACCENT_POLICY
            ctypes.cast(ctypes.pointer(accent), ctypes.c_void_p),
            ctypes.sizeof(accent))

        for state in (4, 3): 
            accent.AccentState = state
            if ctypes.windll.user32.SetWindowCompositionAttribute(
                    hwnd, ctypes.byref(data)):
                return
        raise OSError("SetWindowCompositionAttribute falló")
    except (OSError, AttributeError):
        try:
            root.attributes("-alpha", 0.94) 
        except tk.TclError:
            pass


class Row:
    def __init__(self, app, parent, cat, key, name, emoji, rarity):
        self.app, self.cat, self.key, self.name = app, cat, key, name
        self.qty = 0
        self.searchtext = name.lower()

        f = self.frame = tk.Frame(parent, bg=CARD)
        self.bar = tk.Frame(f, bg=CARD, width=3)
        self.bar.pack(side="left", fill="y")
        self.emoji_lbl = tk.Label(f, text=emoji, bg=CARD,
                                  fg=CAT_TINT.get(cat, TEXT),
                                  font=("Segoe UI Emoji", 11))
        self.emoji_lbl.pack(side="left", padx=(8, 6), pady=5)
        self.name_lbl = tk.Label(f, text=name, bg=CARD, fg=DIM, anchor="w",
                                 font=(FONT, 10, "bold"))
        self.name_lbl.pack(side="left", fill="x", expand=True)
        self.bell = tk.Label(f, text="🔕", bg=CARD, fg=DIM, cursor="hand2",
                             font=("Segoe UI Emoji", 11))
        self.bell.pack(side="right", padx=(4, 10))
        self.qty_lbl = tk.Label(f, text="—", bg=CARD, fg=DIM, width=5,
                                font=(FONT, 10, "bold"))
        self.qty_lbl.pack(side="right")
        self.rar_lbl = tk.Label(f, text=rarity, bg=CARD, width=10, anchor="e",
                                fg=RARITY_COLORS.get(rarity.lower(), DIM),
                                font=(FONT, 8))
        self.rar_lbl.pack(side="right", padx=4)
        self.bell.bind("<Button-1>", lambda e: app.toggle_watch(self.key))

    def _bg(self, color):
        for w in (self.frame, self.bar, self.emoji_lbl, self.name_lbl,
                  self.bell, self.qty_lbl, self.rar_lbl):
            w.configure(bg=color)
        if self.qty > 0:
            self.bar.configure(bg=GREEN)

    def set_watch(self, on):
        self.bell.configure(text="🔔" if on else "🔕", fg=GOLD if on else DIM)

    def set_weather(self, active, sub):
        self.qty = 1 if active else 0
        self.rar_lbl.configure(text=sub, fg=DIM)
        if active:
            self._bg(CARD_HI)
            self.name_lbl.configure(fg=TEXT)
            self.qty_lbl.configure(text="NOW", fg=GREEN)
        else:
            self._bg(CARD)
            self.bar.configure(bg=CARD)
            self.name_lbl.configure(fg=DIM)
            self.qty_lbl.configure(text="—", fg=DIM)

    def set_stock(self, qty, emoji=None, rarity=None):
        self.qty = qty
        if emoji:
            self.emoji_lbl.configure(text=emoji)
        if rarity:
            self.rar_lbl.configure(
                text=rarity, fg=RARITY_COLORS.get(rarity.lower(), DIM))
        if qty > 0:
            self._bg(CARD_HI)
            self.name_lbl.configure(fg=TEXT)
            self.qty_lbl.configure(text=f"x{qty}", fg=GREEN)
        else:
            self._bg(CARD)
            self.bar.configure(bg=CARD)
            self.name_lbl.configure(fg=DIM)
            self.qty_lbl.configure(text="—", fg=DIM)


# ---------------------------------------------------------------------- app

class App:
    def __init__(self, root):
        self.root = root
        root.title("GAG2 Stock")
        root.geometry("560x680")
        root.minsize(460, 420)
        root.configure(bg=BG)

        self.watched = set()
        self.learned = {}          
        self.alerted = set()
        self.next_restock = None
        self.active_cat = "seed"
        self.filter = ""
        self.rows = {}            
        self.rows_by_cat = {c: [] for c in TAB_LABELS}
        self.byname = {}           
        self.wbyname = {}         
        self.current_weather = None
        self.upcoming_moons = []    
        self._weather_ok = False    

        self._fetch_after_id = None
        self._last_sig = None       
        self._stale_tries = 0

        self._load_watchlist()
        self._build_ui()
        self._build_rows()
        self._show_tab("seed")
        self._tick_countdown()
        self._start_fetch()
        self._weather_loop()


    def _load_watchlist(self):
        try:
            raw = json.loads(WATCHLIST_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(raw.get("watched"), list):
            self.watched = {_sanitize(k) for k in raw["watched"]
                            if isinstance(k, str)}
        if isinstance(raw.get("learned"), dict):
            for k, v in raw["learned"].items():
                if isinstance(k, str) and isinstance(v, dict):
                    self.learned[_sanitize(k)] = {
                        "name": _sanitize(v.get("name")),
                        "emoji": _sanitize(v.get("emoji"), 8),
                        "rarity": _sanitize(v.get("rarity"), 20),
                        "cat": _sanitize(v.get("cat"), 20),
                    }

    def _save_watchlist(self):
        try:
            WATCHLIST_FILE.write_text(
                json.dumps({"watched": sorted(self.watched),
                            "learned": self.learned},
                           ensure_ascii=False, indent=2),
                encoding="utf-8")
        except OSError:
            pass

    # ------------------------------------------------------------------- UI
    def _button(self, parent, text, cmd):
        b = tk.Label(parent, text=text, bg=CARD, fg=TEXT, cursor="hand2",
                     font=(FONT, 9), padx=10, pady=3)
        b.bind("<Button-1>", lambda e: cmd())
        b.bind("<Enter>", lambda e: b.configure(bg="#1c1c26"))
        b.bind("<Leave>", lambda e: b.configure(bg=CARD))
        return b

    def _build_ui(self):
        head = tk.Frame(self.root, bg=BG)
        head.pack(fill="x", padx=12, pady=(10, 4))
        tk.Label(head, text="GAG2 Stock", bg=BG, fg=TEXT,
                 font=(FONT, 13, "bold")).pack(side="left")
        self._button(head, "🔊 Test", play_alert).pack(side="right", padx=(6, 0))
        self._button(head, "↻ Refresh", self._start_fetch).pack(side="right")
        self.status_var = tk.StringVar(value="Loading…")
        tk.Label(head, textvariable=self.status_var, bg=BG, fg=DIM,
                 font=(FONT, 9)).pack(side="left", padx=12)

        strip = tk.Frame(self.root, bg=BG)
        strip.pack(fill="x", padx=12, pady=(2, 0))
        self.weather_var = tk.StringVar(value="Weather: loading…")
        self.weather_lbl = tk.Label(strip, textvariable=self.weather_var,
                                    bg=BG, fg=TEXT, anchor="w",
                                    font=(FONT, 10, "bold"))
        self.weather_lbl.pack(fill="x")
        self.moon_var = tk.StringVar(value="")
        tk.Label(strip, textvariable=self.moon_var, bg=BG, fg=DIM,
                 anchor="w", font=(FONT, 9)).pack(fill="x")

        bar = tk.Frame(self.root, bg=BG)
        bar.pack(fill="x", padx=12, pady=(4, 6))
        self.tab_btns = {}
        for cat in TAB_LABELS:
            b = tk.Label(bar, text=TAB_LABELS[cat], bg=CARD, fg=DIM,
                         cursor="hand2", font=(FONT, 10, "bold"),
                         padx=12, pady=4)
            b.pack(side="left", padx=(0, 6))
            b.bind("<Button-1>", lambda e, c=cat: self._show_tab(c))
            self.tab_btns[cat] = b

        self.search_var = tk.StringVar()
        search = tk.Entry(bar, textvariable=self.search_var, bg=CARD, fg=TEXT,
                          insertbackground=TEXT, relief="flat",
                          font=(FONT, 10), width=16)
        search.pack(side="right", ipady=4, padx=(6, 0))
        search.insert(0, "")
        self.search_var.trace_add("write", lambda *a: self._on_filter())

        # Scrollable canvases for each category
        self.canvases = {}
        self.inner = {}
        self.body = tk.Frame(self.root, bg=BG)
        self.body.pack(fill="both", expand=True, padx=12)
        for cat in TAB_LABELS:
            cv = tk.Canvas(self.body, bg=BG, highlightthickness=0, bd=0)
            inner = tk.Frame(cv, bg=BG)
            win = cv.create_window((0, 0), window=inner, anchor="nw")
            inner.bind("<Configure>",
                       lambda e, c=cv: c.configure(scrollregion=c.bbox("all")))
            cv.bind("<Configure>",
                    lambda e, c=cv, w=win: c.itemconfigure(w, width=e.width))
            self.canvases[cat] = cv
            self.inner[cat] = inner
        self.root.bind_all("<MouseWheel>", self._on_wheel)

        foot = tk.Frame(self.root, bg=BG)
        foot.pack(fill="x", padx=12, pady=(4, 10))
        self.alert_var = tk.StringVar(
            value="No alerts yet — turn on 🔔 for the items you care about")
        tk.Label(foot, textvariable=self.alert_var, bg=BG, fg=GOLD,
                 font=(FONT, 9), anchor="w").pack(fill="x")
        tk.Label(foot, text="Using gag2.gg APIs & website data  ·  "
                            "made by Maxmad7211  ·  open source",
                 bg=BG, fg=DIM, font=(FONT, 8), anchor="w").pack(side="left")

    def _build_rows(self):
        for cat, entries in CATALOG.items():
            for name, emoji, rarity in entries:
                self._add_row(cat, slug(name), name, emoji, rarity)
        for name, emoji in WEATHER_TYPES:
            self._add_row("weather", "w:" + slug(name), name, emoji, "")
        # ítems aprendidos que no están en el catálogo base
        for key, v in self.learned.items():
            if key not in self.rows and v.get("name"):
                self._add_row(v.get("cat") or "seed", key, v["name"],
                              v.get("emoji") or "❔", v.get("rarity") or "")
        for key, row in self.rows.items():
            lv = self.learned.get(key)
            if lv:
                row.set_stock(0, emoji=lv.get("emoji") or None,
                              rarity=lv.get("rarity") or None)
            row.set_watch(key in self.watched)

    def _add_row(self, cat, key, name, emoji, rarity):
        cat = cat if cat in self.rows_by_cat else "seed"
        row = Row(self, self.inner[cat], cat, key, name, emoji, rarity)
        self.rows[key] = row
        self.rows_by_cat[cat].append(row)
        if cat == "weather":
            self.wbyname[norm(name)] = key
        else:
            self.byname[norm(name)] = key
        return row

    # ------------------------------------------------------------- Interaction
    def _show_tab(self, cat):
        self.active_cat = cat
        for c, b in self.tab_btns.items():
            b.configure(bg="#22222e" if c == cat else CARD,
                        fg=TEXT if c == cat else DIM)
        for c, cv in self.canvases.items():
            cv.pack_forget()
        self.canvases[cat].pack(fill="both", expand=True)
        self._repack(cat)

    def _on_filter(self):
        self.filter = _sanitize(self.search_var.get(), 40).lower()
        self._repack(self.active_cat)

    def _on_wheel(self, event):
        cv = self.canvases.get(self.active_cat)
        if cv:
            cv.yview_scroll(-int(event.delta / 120), "units")

    def _repack(self, cat):
        rows = self.rows_by_cat[cat]
        for r in rows:
            r.frame.pack_forget()
        visible = [r for r in rows if self.filter in r.searchtext]
        visible.sort(key=lambda r: (r.qty == 0, r.name.lower()))
        for r in visible:
            r.frame.pack(fill="x", pady=2)

    def toggle_watch(self, key):
        if key in self.watched:
            self.watched.discard(key)
        else:
            self.watched.add(key)
        row = self.rows.get(key)
        if row:
            row.set_watch(key in self.watched)
        self._save_watchlist()

    # ------------------------------------------------------------------ fetch

    def _schedule_next(self, seconds):
        if self._fetch_after_id is not None:
            self.root.after_cancel(self._fetch_after_id)
        self._fetch_after_id = self.root.after(
            max(1000, int(seconds * 1000)), self._start_fetch)

    def _start_fetch(self):
        if self._fetch_after_id is not None:
            self.root.after_cancel(self._fetch_after_id)
            self._fetch_after_id = None

        def worker():
            try:
                result = fetch_stock()
            except Exception as exc:
                msg = _sanitize(str(exc), 100) or type(exc).__name__
                def fail():
                    self.status_var.set(
                        f"⚠ {msg} — retrying in {RETRY_ERROR_S}s")
                    self._schedule_next(RETRY_ERROR_S)
                self.root.after(0, fail)
                return
            self.root.after(0, lambda: self._apply(result))
        threading.Thread(target=worker, daemon=True).start()

    def _delay_after(self, fresh):
        """Segundos hasta la próxima consulta según lo que respondió la API."""
        delta = None
        if self.next_restock:
            delta = (self.next_restock
                     - datetime.now(timezone.utc)).total_seconds()

        if not fresh:
            if delta is not None and delta > POST_RESTOCK_LAG_S:
                self._stale_tries = 0
                return min(delta + POST_RESTOCK_LAG_S, 600)
            self._stale_tries += 1
            return RETRY_STALE_S if self._stale_tries <= 5 else RETRY_ERROR_S

        self._stale_tries = 0
        if delta is not None and delta > -60: 
            return min(max(delta + POST_RESTOCK_LAG_S, POST_RESTOCK_LAG_S), 600)
        return FALLBACK_S

    # ----------------------------------------------------------------- render
    def _apply(self, data):
        sig = tuple(sorted((c["category"], c["restockedAt"])
                           for c in data["categories"]))
        fresh = sig != self._last_sig
        hits = []
        learned_changed = False
        self.next_restock = None

        for cat_data in data["categories"]:
            cat = cat_data["category"] if cat_data["category"] in CATALOG else None
            if cat_data["nextRestockAt"] and (
                    self.next_restock is None
                    or cat_data["nextRestockAt"] < self.next_restock):
                self.next_restock = cat_data["nextRestockAt"]

            present = {}
            for it in cat_data["items"]:
                key = it["key"] if it["key"] in self.rows else \
                    self.byname.get(norm(it["name"]))
                if key is None:
                    key = it["key"] or slug(it["name"])
                    self._add_row(cat or "seed", key, it["name"],
                                  it["emoji"] or "❔", it["rarity"])
                present[key] = it
                prev = self.learned.get(key, {})
                if (prev.get("emoji"), prev.get("rarity")) != (it["emoji"], it["rarity"]):
                    self.learned[key] = {"name": it["name"], "emoji": it["emoji"],
                                         "rarity": it["rarity"],
                                         "cat": cat or "seed"}
                    learned_changed = True

            rows_in_cat = self.rows_by_cat.get(cat) if cat else None
            targets = rows_in_cat if rows_in_cat is not None else \
                [self.rows[k] for k in present]
            for row in targets:
                it = present.get(row.key)
                if it:
                    row.set_stock(it["quantity"], emoji=it["emoji"] or None,
                                  rarity=it["rarity"] or None)
                    if (row.key in self.watched and it["quantity"] > 0):
                        akey = (cat_data["restockedAt"], row.key)
                        if akey not in self.alerted:
                            self.alerted.add(akey)
                            hits.append(f'{it["emoji"]} {it["name"]} x{it["quantity"]}')
                else:
                    row.set_stock(0)

        if learned_changed:
            self._save_watchlist()
        for cat in CATALOG:
            count = sum(1 for r in self.rows_by_cat[cat] if r.qty > 0)
            self.tab_btns[cat].configure(
                text=f"{TAB_LABELS[cat]} · {count}" if count else TAB_LABELS[cat])
        self._repack(self.active_cat)

        self.status_var.set(f"Updated {datetime.now().strftime('%H:%M:%S')}")
        self._schedule_next(self._delay_after(fresh))
        self._last_sig = sig
        if len(self.alerted) > 500:
            self.alerted = set(list(self.alerted)[-200:])

        if hits:
            self._notify("In stock! " + "  ·  ".join(hits))

    def _notify(self, text):
        play_alert()
        when = datetime.now().strftime("%H:%M")
        self.alert_var.set(f"[{when}] {text}")
        self.root.attributes("-topmost", True)
        self.root.after(1500, lambda: self.root.attributes("-topmost", False))

    # ------------------------------------------------------------------ weather
    def _weather_loop(self):
        def worker():
            try:
                result = fetch_weather()
            except Exception as exc:
                msg = _sanitize(str(exc), 80) or type(exc).__name__
                self.root.after(
                    0, lambda: self.weather_var.set(f"⚠ weather: {msg}"))
                return
            self.root.after(0, lambda: self._apply_weather(result))
        threading.Thread(target=worker, daemon=True).start()
        self.root.after(WEATHER_POLL_S * 1000, self._weather_loop)

    def _apply_weather(self, data):
        self._weather_ok = True
        cur = data["current"]
        if cur and _weather_expired(cur, datetime.now(timezone.utc)):
            cur = None 
        self.current_weather = cur
        self.upcoming_moons = data["moons"]

        active_key = None
        if cur:
            active_key = (self.wbyname.get(norm(cur["type"]))
                          or self.wbyname.get(norm(cur["name"])))
            if active_key is None: 
                active_key = "w:" + (slug(cur["name"]) or "unknown")
                self._add_row("weather", active_key, cur["name"],
                              cur["emoji"] or "🌦", "")
                self.rows[active_key].set_watch(False)
            row = self.rows[active_key]
            if cur["emoji"] and row.emoji_lbl.cget("text") != cur["emoji"]:
                row.emoji_lbl.configure(text=cur["emoji"])
                self.learned[active_key] = {"name": cur["name"],
                                            "emoji": cur["emoji"],
                                            "rarity": "", "cat": "weather"}
                self._save_watchlist()
            self.weather_lbl.configure(fg=cur["color"] or TEXT)

            if active_key in self.watched:
                akey = ("weather", cur["type"], cur["startsAtRaw"])
                if akey not in self.alerted:
                    self.alerted.add(akey)
                    self._notify(f'{cur["emoji"]} {cur["name"]} weather is active!')

        now = datetime.now(timezone.utc)
        for r in self.rows_by_cat["weather"]:
            seen = data["recent"].get(norm(r.name))
            r.set_weather(r.key == active_key,
                          _rel(now - seen) if seen else "")
        if self.active_cat == "weather":
            self._repack("weather")
        self._update_weather_strip()

    def _update_weather_strip(self):
        now = datetime.now(timezone.utc)
        cur = self.current_weather
        if cur and _weather_expired(cur, now):
            cur = None 
        if cur:
            parts = [f'{cur["emoji"]} {cur["name"]}'.strip()]
            if cur["startsAt"]:
                local = cur["startsAt"].astimezone().strftime("%H:%M")
                parts.append(f'started {local} ({_rel(now - cur["startsAt"])})')
            end = _weather_end(cur)
            if end:
                left = (end - now).total_seconds()
                if left > 0:
                    m, s = divmod(int(left), 60)
                    parts.append(f"ends in {m}:{s:02d}")
                else:
                    parts.append("ending…")
            self.weather_var.set("  ·  ".join(parts))
        else:
            self.weather_var.set("No active weather")
            self.weather_lbl.configure(fg=DIM)

        moon = next((m for m in self.upcoming_moons if m[1] > now), None)
        if moon:
            name, when = moon
            left = int((when - now).total_seconds())
            m, s = divmod(left, 60)
            txt = f"{m // 60}h {m % 60}m" if m >= 60 else f"{m}:{s:02d}"
            local = when.astimezone().strftime("%H:%M")
            self.moon_var.set(f"🌙 Next moon: {name} in {txt} ({local})")
            wkey = self.wbyname.get(norm(name))
            if wkey in self.watched and 0 < left <= MOON_ALERT_BEFORE_S:
                akey = ("moon", name, int(when.timestamp()))
                if akey not in self.alerted:
                    self.alerted.add(akey)
                    self._notify(f"🌙 {name}!")
        else:
            self.moon_var.set("")

    # ------------------------------------------------------------------- tick
    def _tick_countdown(self):
        base = self.status_var.get().split(" — ")[0]
        if self.next_restock:
            delta = (self.next_restock
                     - datetime.now(timezone.utc)).total_seconds()
            if delta > 0:
                m, s = divmod(int(delta), 60)
                self.status_var.set(f"{base} — restock in {m}:{s:02d}")
            else:
                self.status_var.set(f"{base} — restock imminent…")
        if self._weather_ok:
            self._update_weather_strip()
        self.root.after(1000, self._tick_countdown)


def main():
    root = tk.Tk()
    root.update_idletasks()
    enable_glass(root)
    icon = app_icon()
    root.iconphoto(True, icon)
    root._icon_ref = icon 
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
