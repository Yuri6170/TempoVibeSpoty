import os
import sys
import re
import threading
import random
import time

import joblib
import spotipy
from spotipy.oauth2 import SpotifyOAuth
import customtkinter as ctk
from dotenv import load_dotenv


# --- ФУНКЦИЯ ДЛЯ КОРРЕКТНЫХ ПУТЕЙ В EXE ---
def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


# =========================================================
# БЛОК 1: ПОДГРУЗКА ПЕРЕМЕННЫХ И МОДЕЛИ
# =========================================================
env_path = resource_path(".env")
load_dotenv(env_path)

MODEL_FILE = "tempo_model.pkl"

# =========================================================
# БЛОК 2: ИНТЕРФЕЙС И ПАЛИТРА
# =========================================================
ctk.set_appearance_mode("dark")
BG_COLOR, PANEL_COLOR, LCD_BG = "#0F0F0F", "#1A1A1A", "#051205"
TEXT_GREEN, TEXT_RED, DIM_GREEN, BTN_OFF = "#00FF41", "#FF3131", "#004411", "#2A2A2A"


class VeloVibeApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("VeloVibe 4.3 - Hybrid Strict (±4 BPM) + AI Rhythm")
        self.geometry("620x880")
        self.resizable(True, True)
        self.configure(fg_color=BG_COLOR)

        # Горячие клавиши
        self.bind("<F11>", self.toggle_fullscreen)
        self.bind("<Escape>", self.exit_fullscreen)

        try:
            icon_file = resource_path("logo.ico")
            if os.path.exists(icon_file):
                self.iconbitmap(icon_file)
        except Exception:
            pass

        self.current_cadence = 85
        self.last_track_id = None
        self.audio_features_allowed = True  # Автоматически отключится, если Spotify вернёт 403

        # ОРИГИНАЛЬНЫЕ ЖАНРЫ
        self.genre_states = {
            "Rock": 0, "Metal": 0, "Phonk": 0, "Hardstyle": 0, "Techno": 0,
            "Industrial": 0, "D&B": 0, "Electronic": 0, "Synthwave": 0, "Hip-Hop": 0
        }
        self.genre_buttons = {}

        self.sp = None
        self.ml_model = self.load_ml_model()

        self.setup_ui()
        self.after(200, self.delayed_startup)

    def get_target_bpm(self):
        raw_bpm = self.current_cadence * 2 if self.current_cadence < 100 else self.current_cadence
        return 5 * round(raw_bpm / 5)

    def load_ml_model(self):
        for path in [MODEL_FILE, resource_path(MODEL_FILE)]:
            if os.path.exists(path):
                try:
                    return joblib.load(path)
                except Exception:
                    pass
        return None

    def build_feature_string(self, target_bpm, genres, playlist_name):
        genre_part = " ".join(f"GENRE_{g.lower()}" for g in genres) if genres else "GENRE_any"
        return f"TARGET_{target_bpm} {genre_part} | {playlist_name}"

    def delayed_startup(self):
        self.init_spotify()
        self.start_monitoring_thread()

    def setup_ui(self):
        self.main_container = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.pack(fill="both", expand=True, padx=20, pady=20)

        # ДИСПЛЕЙ
        self.display_frame = ctk.CTkFrame(
            self.main_container, fg_color=LCD_BG, border_width=2, border_color="#333", corner_radius=0
        )
        self.display_frame.pack(pady=(0, 10), fill="x")

        self.track_label = ctk.CTkLabel(
            self.display_frame, text="TRK: ---", font=ctk.CTkFont(size=16, weight="bold"), text_color=TEXT_GREEN
        )
        self.track_label.pack(pady=(15, 2), padx=15, anchor="w")

        self.artist_label = ctk.CTkLabel(
            self.display_frame, text="ART: ---", font=ctk.CTkFont(size=13), text_color=TEXT_GREEN
        )
        self.artist_label.pack(pady=2, padx=15, anchor="w")

        self.playlist_label = ctk.CTkLabel(
            self.display_frame, text="PL: ---", font=ctk.CTkFont(size=11), text_color="#008822"
        )
        self.playlist_label.pack(pady=(2, 15), padx=15, anchor="w")

        # МАТРИЦА ЖАНРОВ
        self.genre_frame = ctk.CTkFrame(
            self.main_container, fg_color=PANEL_COLOR, corner_radius=0, border_width=1, border_color="#222"
        )
        self.genre_frame.pack(pady=10, fill="both", expand=True)
        self.grid_frame = ctk.CTkFrame(self.genre_frame, fg_color="transparent")
        self.grid_frame.place(relx=0.5, rely=0.5, anchor="center")

        for i, genre in enumerate(self.genre_states.keys()):
            row, col = i // 5, i % 5
            btn = ctk.CTkButton(
                self.grid_frame, text=genre.upper(), width=105, height=35, corner_radius=0,
                fg_color=BTN_OFF, text_color="#666", font=ctk.CTkFont(size=9, weight="bold"),
                command=lambda g=genre: self.toggle_genre(g)
            )
            btn.grid(row=row, column=col, padx=3, pady=3)
            self.genre_buttons[genre] = btn

        # УПРАВЛЕНИЕ ТЕМПОМ
        self.tempo_frame = ctk.CTkFrame(self.main_container, fg_color=PANEL_COLOR, corner_radius=0)
        self.tempo_frame.pack(pady=10, fill="x")

        self.cadence_display = ctk.CTkLabel(
            self.tempo_frame, text=f"{self.current_cadence} RPM",
            font=ctk.CTkFont(size=52, weight="bold"), text_color="#FFF"
        )
        self.cadence_display.pack(pady=(10, 0))

        self.target_bpm_label = ctk.CTkLabel(
            self.tempo_frame, text=f"TARGET: {self.get_target_bpm()} BPM (±4)",
            font=ctk.CTkFont(family="Courier", size=12, weight="bold"), text_color=TEXT_GREEN
        )
        self.target_bpm_label.pack(pady=(0, 4))

        self.slider = ctk.CTkSlider(
            self.tempo_frame, from_=60, to=250, number_of_steps=190, command=self.slider_event,
            button_color="#777", progress_color=TEXT_GREEN
        )
        self.slider.set(self.current_cadence)
        self.slider.pack(padx=30, fill="x", pady=12)

        # Кнопка СИНТЕЗ / РЕЗЕТ
        self.play_btn = ctk.CTkButton(
            self.tempo_frame, text="⚡ SYNC/RES RHYTHM", height=50, corner_radius=0,
            font=ctk.CTkFont(size=18, weight="bold"), fg_color="#333", hover_color=TEXT_GREEN,
            text_color="white", command=self.start_search_thread
        )
        self.play_btn.pack(pady=(0, 20), padx=30, fill="x")

        # ПАНЕЛЬ ПЛЕЕРА
        self.control_panel = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.control_panel.pack(pady=10, fill="x")
        self.control_panel.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)

        self.prev_btn = ctk.CTkButton(
            self.control_panel, text="|<", width=60, height=45, corner_radius=0,
            fg_color=BTN_OFF, command=self.prev_track
        )
        self.prev_btn.grid(row=0, column=0, padx=2, sticky="ew")

        self.pause_btn = ctk.CTkButton(
            self.control_panel, text="|| / >", width=80, height=45, corner_radius=0,
            fg_color=BTN_OFF, command=self.toggle_pause
        )
        self.pause_btn.grid(row=0, column=1, padx=2, columnspan=2, sticky="ew")

        self.next_btn = ctk.CTkButton(
            self.control_panel, text=">|", width=60, height=45, corner_radius=0,
            fg_color=BTN_OFF, command=self.next_track
        )
        self.next_btn.grid(row=0, column=3, padx=2, sticky="ew")

        self.like_btn = ctk.CTkButton(
            self.control_panel, text="❤", width=45, height=45, corner_radius=0,
            fg_color=BTN_OFF, text_color="#666", hover_color="#cc0000",
            command=self.like_current_track
        )
        self.like_btn.grid(row=0, column=4, padx=(5, 0), sticky="ew")

        self.save_pl_btn = ctk.CTkButton(
            self.main_container, text="⭐ SAVE PLAYLIST TO LIBRARY", height=40,
            corner_radius=0, fg_color=BTN_OFF, hover_color="#e6b800",
            font=ctk.CTkFont(size=11, weight="bold"), command=self.save_current_playlist
        )
        self.save_pl_btn.pack(pady=(10, 0), fill="x")

        self.status_label = ctk.CTkLabel(
            self, text="SYS: INITIALIZING...", font=ctk.CTkFont(family="Courier", size=11), text_color="#555"
        )
        self.status_label.pack(pady=5, side="bottom")

    def init_spotify(self):
        try:
            self.sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
                scope="user-read-playback-state user-modify-playback-state user-library-modify playlist-modify-public playlist-modify-private user-library-read"
            ))
            self.sp.me()
            ai_tag = "HYBRID AI: ON" if self.ml_model is not None else "STRICT MODE"
            self.update_status(f"READY | {ai_tag} | F11")
        except Exception:
            self.sp = None
            self.update_status("ERR: AUTH FAIL - CHECK .ENV OR NETWORK")

    def is_playlist_strict_enough(self, name, target_bpm):
        # 1. Жёсткий отсев стоп-слов
        name_lower = name.lower()
        stop_words = ["sleep", "meditation", "relax", "yoga", "study", "ambient", "podcast", "slowed"]
        if any(w in name_lower for w in stop_words):
            return False

        # 2. Берем ТОЛЬКО числа в диапазоне реального BPM (60-250), игнорируя годы (2026) и Vol. 2
        nums = [int(s) for s in re.findall(r'\d+', name) if 60 <= int(s) <= 250]

        # Обязательно должна быть явная цифра BPM в названии
        if not nums:
            return False

        # Запрещаем солянки с широким разбросом (например, 150-190 BPM)
        if len(nums) >= 2 and max(nums) - min(nums) > 4:
            return False

        # Хотя бы одно число должно попадать в target_bpm ± 4
        return any(abs(n - target_bpm) <= 4 for n in nums)

    def check_track_real_tempo(self, track_id, target_bpm):
        if not self.audio_features_allowed:
            return None
        try:
            feats = self.sp.audio_features([track_id])
            if feats and feats[0] and feats[0].get("tempo"):
                real_bpm = round(feats[0]["tempo"])
                diffs = [
                    abs(real_bpm - target_bpm),
                    abs(real_bpm * 2 - target_bpm),
                    abs(real_bpm / 2 - target_bpm)
                ]
                return real_bpm, min(diffs) <= 4
        except spotipy.SpotifyException as e:
            if e.http_status == 403:
                self.audio_features_allowed = False
        except Exception:
            pass
        return None

    def monitor_playback(self):
        while True:
            if self.sp:
                try:
                    current = self.sp.current_playback()
                    if current and current.get('item'):
                        track_id = current['item']['id']
                        if track_id != self.last_track_id:
                            self.last_track_id = track_id
                            target_bpm = self.get_target_bpm()

                            # Проверяем реальный темп трека (±4 BPM), если Spotify разрешает audio_features
                            tempo_check = self.check_track_real_tempo(track_id, target_bpm)
                            if tempo_check is not None:
                                real_bpm, is_ok = tempo_check
                                if not is_ok and current.get('is_playing'):
                                    self.update_status(f"SKIP {real_bpm} BPM (NEED {target_bpm})")
                                    self.sp.next_track()
                                    time.sleep(2)
                                    continue

                            is_liked = self.sp.current_user_saved_tracks_contains([track_id])[0]
                            pl_name = None
                            ctx = current.get('context')
                            if ctx and ctx.get('type') == 'playlist':
                                info = self.sp.playlist(ctx['uri'].split(':')[-1], fields="name")
                                pl_name = info.get('name')

                            real_bpm_val = tempo_check[0] if tempo_check else None
                            self.after(
                                0,
                                lambda c=current, l=is_liked, pn=pl_name, rb=real_bpm_val: self.update_ui_info(c, l, pn, rb)
                            )
                except Exception:
                    pass
            time.sleep(4)

    def update_ui_info(self, current, is_liked, pl_name, real_bpm=None):
        track = current['item']['name']
        artist = current['item']['artists'][0]['name']
        bpm_suffix = f" [{real_bpm} BPM]" if real_bpm else ""
        self.track_label.configure(text=f"TRK: {track[:32]}{bpm_suffix}")
        self.artist_label.configure(text=f"ART: {artist[:40]}")
        self.like_btn.configure(fg_color=TEXT_RED if is_liked else BTN_OFF, text_color="white" if is_liked else "#666")
        if pl_name:
            self.playlist_label.configure(text=f"PL: {pl_name[:45]}")

    def search_and_play(self):
        if not self.sp:
            self.update_status("ERR: SPOTIFY NOT CONNECTED")
            self.after(0, lambda: self.play_btn.configure(state="normal", text="⚡ SYNC/RES RHYTHM"))
            return

        try:
            target_bpm = self.get_target_bpm()
            includes = [g for g, s in self.genre_states.items() if s == 1]

            if not includes:
                tags = random.sample(["workout", "running", "gym", "cycling", "power", "sprint"], 3)
                queries = [f"{target_bpm} BPM {t}" for t in tags]
            else:
                queries = [f"{target_bpm} BPM {g.lower()}" for g in includes]

            # ЭТАП 1: Жёсткий математический отсев по цифрам BPM (±4)
            strict_candidates = []
            seen_ids = set()

            for q in queries:
                for offset_page in [0, 10]:
                    try:
                        res = self.sp.search(q=q, type='playlist', limit=10, offset=random.randint(0, 5) + offset_page)
                        items = res.get('playlists', {}).get('items', [])
                        for pl in items:
                            if not pl or not pl.get('id') or not pl.get('name') or pl['id'] in seen_ids:
                                continue
                            seen_ids.add(pl['id'])
                            if self.is_playlist_strict_enough(pl['name'], target_bpm):
                                strict_candidates.append(pl)
                    except spotipy.SpotifyException:
                        pass

            # ЭТАП 2: Ранжирование прошедших кандидатов через ML-модель (tempo_model.pkl)
            pool = []
            mode_label = "STRICT SYNC"

            if self.ml_model is not None and strict_candidates:
                features = [self.build_feature_string(target_bpm, includes, pl['name']) for pl in strict_candidates]
                try:
                    probs = self.ml_model.predict_proba(features)[:, 1]
                    scored = [(pl, prob) for pl, prob in zip(strict_candidates, probs) if prob >= 0.5]
                    if scored:
                        scored.sort(key=lambda item: item[1], reverse=True)
                        pool = [pl for pl, _ in scored[:5]]
                        mode_label = "AI+STRICT"
                except Exception:
                    pool = []

            if not pool:
                pool = strict_candidates
                mode_label = "STRICT SYNC"

            if pool:
                sel = random.choice(pool)
                devs = self.sp.devices().get('devices', [])
                if devs:
                    active_devs = [d for d in devs if d.get('is_active')]
                    did = active_devs[0]['id'] if active_devs else devs[0]['id']

                    try:
                        pl_info = self.sp.playlist(sel['id'], fields="tracks.total")
                        total_tracks = pl_info['tracks']['total']
                    except Exception:
                        total_tracks = 20

                    start_pos = random.randint(0, min(total_tracks - 1, 99)) if total_tracks > 0 else 0

                    try:
                        self.sp.shuffle(state=True, device_id=did)
                        time.sleep(0.5)
                    except Exception:
                        pass

                    self.sp.start_playback(device_id=did, context_uri=sel['uri'], offset={"position": start_pos})
                    time.sleep(1.0)

                    try:
                        self.sp.shuffle(state=True, device_id=did)
                    except Exception:
                        pass

                    self.update_status(f"{mode_label}: {sel['name'][:20]}")
                else:
                    self.update_status("ERR: NO DEVICE FOUND")
            else:
                self.update_status(f"NO {target_bpm} BPM MATCH FOUND")
        except Exception:
            self.update_status("ERR: SEARCH FAILED")
        finally:
            self.after(0, lambda: self.play_btn.configure(state="normal", text="⚡ SYNC/RES RHYTHM"))

    def toggle_fullscreen(self, event=None):
        self.attributes("-fullscreen", not self.attributes("-fullscreen"))

    def exit_fullscreen(self, event=None):
        self.attributes("-fullscreen", False)

    def slider_event(self, value):
        self.current_cadence = int(value)
        self.cadence_display.configure(text=f"{self.current_cadence} RPM")
        self.target_bpm_label.configure(text=f"TARGET: {self.get_target_bpm()} BPM (±4)")

    def update_status(self, text):
        self.after(0, lambda: self.status_label.configure(text=f"SYS: {text.upper()}"))

    def start_search_thread(self):
        self.play_btn.configure(state="disabled", text="SCANNING...")
        threading.Thread(target=self.search_and_play, daemon=True).start()

    def start_monitoring_thread(self):
        threading.Thread(target=self.monitor_playback, daemon=True).start()

    def toggle_genre(self, genre):
        self.genre_states[genre] = 1 if self.genre_states[genre] == 0 else 0
        self.genre_buttons[genre].configure(
            fg_color=DIM_GREEN if self.genre_states[genre] == 1 else BTN_OFF,
            text_color=TEXT_GREEN if self.genre_states[genre] == 1 else "#666"
        )

    def toggle_pause(self):
        if not self.sp:
            return
        try:
            c = self.sp.current_playback()
            self.sp.pause_playback() if c and c.get('is_playing') else self.sp.start_playback()
        except Exception:
            self.update_status("ERR: NO DEVICE")

    def prev_track(self):
        if self.sp:
            try:
                self.sp.previous_track()
            except Exception:
                pass

    def next_track(self):
        if self.sp:
            try:
                self.sp.next_track()
            except Exception:
                pass

    def like_current_track(self):
        if not self.sp:
            return
        try:
            c = self.sp.current_playback()
            if c and c.get('item'):
                tid = c['item']['id']
                if not self.sp.current_user_saved_tracks_contains([tid])[0]:
                    self.sp.current_user_saved_tracks_add([tid])
                    self.like_btn.configure(fg_color=TEXT_RED, text_color="white")
                    self.update_status("ADDED TO LIKED")
                else:
                    self.update_status("ALREADY LIKED")
        except Exception:
            pass

    def save_current_playlist(self):
        if not self.sp:
            return
        try:
            c = self.sp.current_playback()
            if c and c.get('context'):
                self.sp.current_user_follow_playlist(c['context']['uri'].split(':')[-1])
                self.update_status("PLAYLIST SAVED")
        except Exception:
            self.update_status("ERR: SAVE FAILED")


if __name__ == "__main__":
    app = VeloVibeApp()
    app.mainloop()