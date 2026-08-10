"""
VeloVibe 5.0 — Spotify-версия
==============================
Что делает: подбирает плейлисты Spotify, у которых нужный BPM указан в
названии (например "Running 140 BPM"), и запускает их воспроизведение через
Spotify Connect.

Режимы:
  * MANUAL    — слайдер задаёт целевой BPM напрямую
  * ADAPTIVE  — слайдер задаёт каденс (×2 для вело, ×1 для бега)
                + Tap Tempo (стучишь по кнопке/пробелу в такт)

При переключении режимов последнее значение фактического BPM сохраняется,
поэтому переход adaptive → manual не сбрасывает темп на дефолт.

Зависимости:
    pip install spotipy python-dotenv

В корне рядом со скриптом нужен файл .env со строками:
    SPOTIPY_CLIENT_ID=...
    SPOTIPY_CLIENT_SECRET=...
    SPOTIPY_REDIRECT_URI=http://localhost:8888/callback
"""

import os
import re
import sys
import time
import random
import threading
import tkinter as tk
from tkinter import ttk

import spotipy
from spotipy.oauth2 import SpotifyOAuth
from dotenv import load_dotenv


# ============== Утилиты =================

def resource_path(relative_path):
    """Корректный путь к ресурсу — работает и при запуске из exe (PyInstaller)."""
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath("")
    return os.path.join(base_path, relative_path)


# подгружаем .env с креденшелами Spotify
load_dotenv(resource_path("../.env"))


# ============== Константы ==============

# Цвета (тёмная тема, насколько позволяет tkinter)
BG = "#0F0F0F"
PANEL = "#1A1A1A"
LCD = "#051205"
TEXT_GREEN = "#00FF41"
TEXT_RED = "#FF3131"
DIM_GREEN = "#004411"
BTN_OFF = "#2A2A2A"
TEXT_DIM = "#666666"

# Tap Tempo
TAP_RESET_TIMEOUT = 2.0   # сек паузы — серия сбрасывается
TAP_MIN_COUNT = 4         # сколько ударов нужно для определения темпа

# Жанры — оригинальный список из VeloVibe 4.1.6
GENRES = ["Rock", "Metal", "Phonk", "Hardstyle", "Techno",
          "Industrial", "D&B", "Electronic", "Synthwave", "Hip-Hop"]


# ============== Tap Tempo ==============

class TapTempo:
    """Считает темп по интервалам между нажатиями."""
    def __init__(self):
        self.taps = []

    def tap(self):
        """Регистрирует удар. Возвращает (count, bpm or None)."""
        now = time.time()
        # длинная пауза → новая серия
        if self.taps and now - self.taps[-1] > TAP_RESET_TIMEOUT:
            self.taps = []
        self.taps.append(now)

        if len(self.taps) < 2:
            return len(self.taps), None

        # берём последние 5 интервалов — чтобы быстро адаптироваться
        intervals = [self.taps[i+1] - self.taps[i] for i in range(len(self.taps) - 1)]
        recent = intervals[-5:]
        avg = sum(recent) / len(recent)
        bpm = 60.0 / avg if avg > 0 else 0
        return len(self.taps), bpm

    def reset(self):
        self.taps = []


# ============== Главное приложение ==============

class VeloVibeApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("VeloVibe 5.0 — Spotify Edition")
        self.geometry("640x920")
        self.minsize(560, 860)
        self.configure(bg=BG)

        # ---- состояние ----
        self.sp = None
        self.last_track_id = None
        self.tap_tempo = TapTempo()

        self.mode = tk.StringVar(value="manual")          # manual | adaptive
        self.activity = tk.StringVar(value="cycling")     # cycling | running
        self.target_bpm = tk.IntVar(value=140)            # manual mode
        self.cadence = tk.IntVar(value=85)                # adaptive mode
        self.last_actual_bpm = 140                        # сохраняется между режимами

        self.genre_states = {g: 0 for g in GENRES}
        self.genre_buttons = {}

        # горячие клавиши
        self.bind("<F11>", self.toggle_fullscreen)
        self.bind("<Escape>", self.exit_fullscreen)
        self.bind("<space>", lambda e: self.on_tap())  # tap tempo по пробелу

        try:
            icon = resource_path("../logo.ico")
            if os.path.exists(icon):
                self.iconbitmap(icon)
        except Exception:
            pass

        self._setup_ui()
        self._on_mode_change()
        self.after(200, self._delayed_startup)

    def _delayed_startup(self):
        self._init_spotify()
        threading.Thread(target=self._monitor_playback, daemon=True).start()

    # ============== ПОСТРОЕНИЕ UI ==============

    def _setup_ui(self):
        root = tk.Frame(self, bg=BG)
        root.pack(fill="both", expand=True, padx=15, pady=15)

        # --- LCD-дисплей ---
        lcd = tk.Frame(root, bg=LCD, highlightbackground="#333",
                       highlightthickness=2)
        lcd.pack(fill="x", pady=(0, 10))
        self.track_label = tk.Label(lcd, text="TRK: ---",
                                    font=("Courier", 13, "bold"),
                                    fg=TEXT_GREEN, bg=LCD, anchor="w")
        self.track_label.pack(fill="x", padx=12, pady=(10, 2))
        self.artist_label = tk.Label(lcd, text="ART: ---",
                                     font=("Courier", 11),
                                     fg=TEXT_GREEN, bg=LCD, anchor="w")
        self.artist_label.pack(fill="x", padx=12, pady=2)
        self.playlist_label = tk.Label(lcd, text="PL: ---",
                                       font=("Courier", 9),
                                       fg="#008822", bg=LCD, anchor="w")
        self.playlist_label.pack(fill="x", padx=12, pady=(2, 10))

        # --- Переключатель режима ---
        mode_frame = tk.Frame(root, bg=PANEL)
        mode_frame.pack(fill="x", pady=5)
        tk.Label(mode_frame, text="MODE", fg=TEXT_DIM, bg=PANEL,
                 font=("Courier", 9, "bold")).pack(side="left", padx=(10, 5))
        tk.Radiobutton(mode_frame, text="MANUAL", variable=self.mode,
                       value="manual", command=self._on_mode_change,
                       bg=PANEL, fg=TEXT_GREEN, selectcolor=BG,
                       activebackground=PANEL, activeforeground=TEXT_GREEN,
                       font=("Courier", 10, "bold")
                       ).pack(side="left", padx=5)
        tk.Radiobutton(mode_frame, text="ADAPTIVE", variable=self.mode,
                       value="adaptive", command=self._on_mode_change,
                       bg=PANEL, fg=TEXT_GREEN, selectcolor=BG,
                       activebackground=PANEL, activeforeground=TEXT_GREEN,
                       font=("Courier", 10, "bold")
                       ).pack(side="left", padx=5)

        # --- Жанровая матрица ---
        gframe = tk.Frame(root, bg=PANEL,
                          highlightbackground="#222", highlightthickness=1)
        gframe.pack(fill="x", pady=10)
        tk.Label(gframe, text="GENRES", fg=TEXT_DIM, bg=PANEL,
                 font=("Courier", 9, "bold")).pack(pady=(8, 4))
        grid = tk.Frame(gframe, bg=PANEL)
        grid.pack(pady=(0, 8))
        for i, g in enumerate(GENRES):
            row, col = i // 5, i % 5
            btn = tk.Button(grid, text=g.upper(), width=10, height=1,
                            bg=BTN_OFF, fg=TEXT_DIM,
                            activebackground=DIM_GREEN, activeforeground=TEXT_GREEN,
                            font=("Courier", 8, "bold"), relief="flat",
                            command=lambda gg=g: self._toggle_genre(gg))
            btn.grid(row=row, column=col, padx=2, pady=2)
            self.genre_buttons[g] = btn

        # --- Главная панель режима (содержимое меняется) ---
        self.mode_panel = tk.Frame(root, bg=PANEL)
        self.mode_panel.pack(fill="x", pady=10)

        # === Содержимое для MANUAL ===
        self.manual_frame = tk.Frame(self.mode_panel, bg=PANEL)
        self.bpm_display = tk.Label(self.manual_frame, text="140 BPM",
                                    font=("Courier", 36, "bold"),
                                    fg="white", bg=PANEL)
        self.bpm_display.pack(pady=(15, 5))
        tk.Scale(self.manual_frame, from_=60, to=200, orient="horizontal",
                 variable=self.target_bpm, command=self._on_target_bpm_change,
                 bg=PANEL, fg=TEXT_GREEN, troughcolor=BG,
                 highlightthickness=0, sliderlength=25,
                 font=("Courier", 8)
                 ).pack(fill="x", padx=25, pady=5)
        tk.Button(self.manual_frame, text="⚡ SYNC RHYTHM",
                  bg="#333", fg="white",
                  activebackground=TEXT_GREEN, activeforeground=BG,
                  font=("Courier", 14, "bold"), relief="flat", height=2,
                  command=self._start_search_thread
                  ).pack(fill="x", padx=25, pady=(10, 15))

        # === Содержимое для ADAPTIVE ===
        self.adaptive_frame = tk.Frame(self.mode_panel, bg=PANEL)

        # Активность
        actf = tk.Frame(self.adaptive_frame, bg=PANEL)
        actf.pack(fill="x", padx=15, pady=(15, 5))
        tk.Label(actf, text="ACTIVITY:", fg=TEXT_DIM, bg=PANEL,
                 font=("Courier", 9, "bold")).pack(side="left", padx=(0, 10))
        for label, val in [("CYCLING (×2)", "cycling"), ("RUNNING (×1)", "running")]:
            tk.Radiobutton(actf, text=label, variable=self.activity, value=val,
                           command=self._update_cad_label,
                           bg=PANEL, fg=TEXT_GREEN, selectcolor=BG,
                           activebackground=PANEL, activeforeground=TEXT_GREEN,
                           font=("Courier", 9)).pack(side="left", padx=5)

        # Tap Tempo
        tap_label = tk.Label(self.adaptive_frame,
                             text="🥁 TAP TEMPO  (или нажимай пробел в такт)",
                             fg=TEXT_DIM, bg=PANEL, font=("Courier", 9))
        tap_label.pack(pady=(15, 4))
        tk.Button(self.adaptive_frame, text="🥁  TAP",
                  bg="#552200", fg="white",
                  activebackground="#AA4400", activeforeground="white",
                  font=("Courier", 14, "bold"), relief="flat", height=2,
                  command=self.on_tap
                  ).pack(fill="x", padx=25, pady=4)
        self.tap_status = tk.Label(self.adaptive_frame,
                                   text="Жду первого удара...",
                                   fg="#AA6622", bg=PANEL, font=("Courier", 9))
        self.tap_status.pack(pady=2)

        # Слайдер каденса
        tk.Label(self.adaptive_frame,
                 text="── ИЛИ ВВЕДИ КАДЕНС ВРУЧНУЮ ──",
                 fg=TEXT_DIM, bg=PANEL, font=("Courier", 8)
                 ).pack(pady=(15, 4))
        self.cadence_display = tk.Label(self.adaptive_frame, text="85 RPM",
                                        font=("Courier", 28, "bold"),
                                        fg="white", bg=PANEL)
        self.cadence_display.pack(pady=2)
        tk.Scale(self.adaptive_frame, from_=40, to=200, orient="horizontal",
                 variable=self.cadence, command=self._update_cad_label,
                 bg=PANEL, fg=TEXT_GREEN, troughcolor=BG,
                 highlightthickness=0, sliderlength=25,
                 font=("Courier", 8)
                 ).pack(fill="x", padx=25, pady=4)
        tk.Button(self.adaptive_frame, text="⚡ SYNC FROM CADENCE",
                  bg="#333", fg="white",
                  activebackground=TEXT_GREEN, activeforeground=BG,
                  font=("Courier", 12, "bold"), relief="flat", height=2,
                  command=self._start_search_thread
                  ).pack(fill="x", padx=25, pady=(10, 15))

        # --- Контролы плеера ---
        ctrl = tk.Frame(root, bg=BG)
        ctrl.pack(fill="x", pady=10)
        for i in range(5):
            ctrl.grid_columnconfigure(i, weight=1)
        btn_kw = dict(bg=BTN_OFF, fg="white", relief="flat",
                      activebackground="#444", font=("Courier", 11, "bold"),
                      height=2)
        tk.Button(ctrl, text="|<", command=self._prev_track, **btn_kw
                  ).grid(row=0, column=0, padx=2, sticky="ew")
        tk.Button(ctrl, text="|| / ▶", command=self._toggle_pause, **btn_kw
                  ).grid(row=0, column=1, padx=2, columnspan=2, sticky="ew")
        tk.Button(ctrl, text=">|", command=self._next_track, **btn_kw
                  ).grid(row=0, column=3, padx=2, sticky="ew")
        self.like_btn = tk.Button(ctrl, text="♥", command=self._like_track,
                                  bg=BTN_OFF, fg=TEXT_DIM, relief="flat",
                                  activebackground="#cc0000",
                                  font=("Courier", 14, "bold"), height=2)
        self.like_btn.grid(row=0, column=4, padx=2, sticky="ew")

        # --- Кнопка save playlist ---
        tk.Button(root, text="⭐ SAVE PLAYLIST TO LIBRARY",
                  bg=BTN_OFF, fg="white", relief="flat",
                  activebackground="#e6b800",
                  font=("Courier", 10, "bold"),
                  command=self._save_playlist
                  ).pack(fill="x", pady=(8, 0))

        # --- Статус-строка ---
        self.status = tk.Label(self, text="SYS: INITIALIZING...",
                               fg="#555", bg=BG,
                               font=("Courier", 9))
        self.status.pack(side="bottom", pady=4)

    # ============== ЛОГИКА ==============

    def _on_target_bpm_change(self, _val):
        self.bpm_display.config(text=f"{self.target_bpm.get()} BPM")

    def _update_cad_label(self, _val=None):
        unit = "RPM" if self.activity.get() == "cycling" else "SPM"
        self.cadence_display.config(text=f"{self.cadence.get()} {unit}")

    def _on_mode_change(self):
        """Переключение между manual и adaptive."""
        self.manual_frame.pack_forget()
        self.adaptive_frame.pack_forget()
        if self.mode.get() == "manual":
            # стартовое значение слайдера = последний фактический BPM
            self.target_bpm.set(int(round(self.last_actual_bpm)))
            self.bpm_display.config(text=f"{self.target_bpm.get()} BPM")
            self.manual_frame.pack(fill="x")
        else:
            self.adaptive_frame.pack(fill="x")
            self._update_cad_label()
            self.tap_tempo.reset()
            self.tap_status.config(text="Жду первого удара...")

    def _toggle_genre(self, genre):
        self.genre_states[genre] = 1 - self.genre_states[genre]
        on = self.genre_states[genre] == 1
        self.genre_buttons[genre].config(
            bg=DIM_GREEN if on else BTN_OFF,
            fg=TEXT_GREEN if on else TEXT_DIM,
        )

    # ----- Tap Tempo -----

    def on_tap(self):
        """Обработчик нажатия TAP / пробела."""
        # Tap Tempo работает только в Adaptive
        if self.mode.get() != "adaptive":
            return
        count, tempo = self.tap_tempo.tap()
        if count == 1:
            self.tap_status.config(text="Удар 1 — стучи дальше...")
            return
        unit = "RPM" if self.activity.get() == "cycling" else "SPM"
        self.tap_status.config(text=f"Ударов: {count}  |  темп: {tempo:.0f} {unit}")
        if count >= TAP_MIN_COUNT:
            # синхронизируем слайдер каденса с тапом
            self.cadence.set(int(round(tempo)))
            self._update_cad_label()
            self.tap_status.config(
                text=f"✓ {tempo:.0f} {unit} зафиксировано — ищу плейлист..."
            )
            self._start_search_thread()

    # ----- Целевой BPM по текущему режиму -----

    def _compute_target_bpm(self):
        if self.mode.get() == "manual":
            return self.target_bpm.get()
        # adaptive
        cad = self.cadence.get()
        multiplier = 2 if self.activity.get() == "cycling" else 1
        return cad * multiplier

    # ============== SPOTIFY ==============

    def _init_spotify(self):
        try:
            scope = ("user-read-playback-state user-modify-playback-state "
                     "user-library-modify user-library-read "
                     "playlist-modify-public playlist-modify-private")
            self.sp = spotipy.Spotify(auth_manager=SpotifyOAuth(scope=scope))
            self.sp.me()  # проверка авторизации
            self._set_status("READY  |  F11: FULLSCREEN  |  SPACE: TAP")
        except Exception:
            self.sp = None
            self._set_status("ERR: AUTH FAIL — CHECK .ENV / NETWORK")

    def _is_playlist_strict_enough(self, name, target_bpm):
        """Фильтр (сохранён из v4.1.6): в названии должна быть цифра близкая к target."""
        nums = [int(s) for s in re.findall(r"\d+", name)]
        if not nums:
            return False
        # большой разброс в названии (например 130-180) — игнорируем
        if len(nums) >= 2 and max(nums) - min(nums) > 4:
            return False
        return any(abs(n - target_bpm) <= 4 for n in nums)

    def _search_and_play(self):
        """Ищет плейлист с нужным BPM и запускает воспроизведение."""
        if not self.sp:
            self._set_status("ERR: SPOTIFY NOT CONNECTED")
            self.after(0, self._reset_buttons)
            return

        try:
            raw = self._compute_target_bpm()
            target_bpm = 5 * round(raw / 5)  # округляем до 5

            includes = [g for g, s in self.genre_states.items() if s == 1]
            if not includes:
                tags = random.sample(
                    ["workout", "training", "gym", "energy", "power", "cycling"], 3)
                queries = [f"{target_bpm} BPM {t}" for t in tags]
            else:
                queries = [f"{target_bpm} BPM {g.lower()}" for g in includes]

            pool = []
            for q in queries:
                # Spotify теперь ограничивает limit=10. Делаем 2 страницы.
                for offset_page in (0, 10):
                    try:
                        res = self.sp.search(
                            q=q, type="playlist", limit=10,
                            offset=random.randint(0, 5) + offset_page,
                        )
                        items = res.get("playlists", {}).get("items", [])
                        for pl in items:
                            if pl and self._is_playlist_strict_enough(
                                    pl["name"], target_bpm):
                                if pl not in pool:
                                    pool.append(pl)
                    except spotipy.SpotifyException:
                        pass  # одиночный сбой — идём дальше

            if not pool:
                self._set_status(f"NO MATCH FOUND @ {target_bpm} BPM")
                return

            sel = random.choice(pool)
            devs = self.sp.devices().get("devices", [])
            if not devs:
                self._set_status("ERR: NO DEVICE — ОТКРОЙ SPOTIFY")
                return
            did = devs[0]["id"]

            # случайная стартовая позиция в плейлисте
            try:
                pl_info = self.sp.playlist(sel["id"], fields="tracks.total")
                total = pl_info["tracks"]["total"]
            except Exception:
                total = 20
            start_pos = random.randint(0, min(total - 1, 99)) if total > 0 else 0

            try:
                self.sp.shuffle(state=True, device_id=did)
                time.sleep(0.4)
            except Exception:
                pass

            self.sp.start_playback(device_id=did,
                                   context_uri=sel["uri"],
                                   offset={"position": start_pos})
            time.sleep(0.8)
            try:
                self.sp.shuffle(state=True, device_id=did)
            except Exception:
                pass

            # запоминаем фактический BPM для перехода между режимами
            self.last_actual_bpm = target_bpm
            self._set_status(f"SYNC: {target_bpm} BPM | {sel['name'][:25]}")

        except Exception as e:
            self._set_status(f"ERR: SEARCH FAILED ({type(e).__name__})")
        finally:
            self.after(0, self._reset_buttons)

    def _reset_buttons(self):
        # никаких особых действий — search_button сам не выключается в v5
        pass

    # ============== Мониторинг текущего трека ==============

    def _monitor_playback(self):
        while True:
            if self.sp:
                try:
                    cur = self.sp.current_playback()
                    if cur and cur.get("item"):
                        tid = cur["item"]["id"]
                        if tid != self.last_track_id:
                            liked = self.sp.current_user_saved_tracks_contains([tid])[0]
                            self.after(0, self._update_track_info, cur, liked)
                            self.last_track_id = tid
                except Exception:
                    pass
            time.sleep(5)

    def _update_track_info(self, cur, liked):
        track = cur["item"]["name"]
        artist = cur["item"]["artists"][0]["name"]
        self.track_label.config(text=f"TRK: {track[:38]}")
        self.artist_label.config(text=f"ART: {artist[:42]}")
        self.like_btn.config(
            bg=TEXT_RED if liked else BTN_OFF,
            fg="white" if liked else TEXT_DIM,
        )
        ctx = cur.get("context")
        if ctx and ctx.get("type") == "playlist":
            try:
                info = self.sp.playlist(ctx["uri"].split(":")[-1], fields="name")
                self.playlist_label.config(text=f"PL: {info['name'][:46]}")
            except Exception:
                pass

    # ============== Контролы плеера ==============

    def _toggle_pause(self):
        if not self.sp:
            return
        try:
            cur = self.sp.current_playback()
            if cur and cur.get("is_playing"):
                self.sp.pause_playback()
            else:
                self.sp.start_playback()
        except Exception:
            self._set_status("ERR: NO DEVICE")

    def _prev_track(self):
        if self.sp:
            try:
                self.sp.previous_track()
            except Exception:
                pass

    def _next_track(self):
        if self.sp:
            try:
                self.sp.next_track()
            except Exception:
                pass

    def _like_track(self):
        if not self.sp:
            return
        try:
            cur = self.sp.current_playback()
            if not (cur and cur.get("item")):
                return
            tid = cur["item"]["id"]
            if not self.sp.current_user_saved_tracks_contains([tid])[0]:
                self.sp.current_user_saved_tracks_add([tid])
                self.like_btn.config(bg=TEXT_RED, fg="white")
                self._set_status("ADDED TO LIKED")
            else:
                self._set_status("ALREADY LIKED")
        except Exception:
            pass

    def _save_playlist(self):
        if not self.sp:
            return
        try:
            cur = self.sp.current_playback()
            if cur and cur.get("context"):
                pid = cur["context"]["uri"].split(":")[-1]
                self.sp.current_user_follow_playlist(pid)
                self._set_status("PLAYLIST SAVED")
        except Exception:
            self._set_status("ERR: SAVE FAILED")

    # ============== Прочее ==============

    def _start_search_thread(self):
        threading.Thread(target=self._search_and_play, daemon=True).start()

    def _set_status(self, text):
        self.after(0, lambda: self.status.config(text=f"SYS: {text.upper()}"))

    def toggle_fullscreen(self, _event=None):
        self.attributes("-fullscreen", not self.attributes("-fullscreen"))

    def exit_fullscreen(self, _event=None):
        self.attributes("-fullscreen", False)


if __name__ == "__main__":
    app = VeloVibeApp()
    app.mainloop()