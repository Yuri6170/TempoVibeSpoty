import os
import sys
import spotipy
from spotipy.oauth2 import SpotifyOAuth
import re
import customtkinter as ctk
import threading
import random
import time
from dotenv import load_dotenv


# --- ФУНКЦИЯ ДЛЯ КОРРЕКТНЫХ ПУТЕЙ В EXE ---
def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath("")
    return os.path.join(base_path, relative_path)


# =========================================================
# БЛОК 1: АВТОРИЗАЦИЯ
# =========================================================
env_path = resource_path("../.env")
load_dotenv(env_path)

sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
    scope="user-read-playback-state user-modify-playback-state user-library-modify playlist-modify-public playlist-modify-private"
))

# =========================================================
# БЛОК 2: ИНТЕРФЕЙС
# =========================================================
ctk.set_appearance_mode("dark")
BG_COLOR, PANEL_COLOR, LCD_BG = "#0F0F0F", "#1A1A1A", "#051205"
TEXT_GREEN, DIM_GREEN, BTN_OFF = "#00FF41", "#004411", "#2A2A2A"


class VeloVibeApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("VeloVibe v3.7.1 - Safe Chaos")
        self.geometry("620x880")
        self.resizable(False, False)
        self.configure(fg_color=BG_COLOR)

        try:
            icon_file = resource_path("../logo.ico")
            if os.path.exists(icon_file): self.iconbitmap(icon_file)
        except:
            pass

        self.current_cadence = 85
        self.current_playlist_uri = None
        self.genre_states = {
            "Rock": 0, "Metal": 0, "Phonk": 0, "Hardstyle": 0, "Techno": 0,
            "Industrial": 0, "D&B": 0, "Electronic": 0, "Synthwave": 0, "Hip-Hop": 0
        }
        self.genre_buttons = {}

        # Дисплей
        self.display_frame = ctk.CTkFrame(self, fg_color=LCD_BG, border_width=2, border_color="#333", corner_radius=0)
        self.display_frame.pack(pady=20, padx=20, fill="x")
        self.title_label = ctk.CTkLabel(self.display_frame, text="VELOVIBE PRECISION AMP",
                                        font=ctk.CTkFont(family="Courier", size=20, weight="bold"),
                                        text_color=TEXT_GREEN)
        self.title_label.pack(pady=(10, 5))
        self.track_label = ctk.CTkLabel(self.display_frame, text="TRK: ---", font=ctk.CTkFont(size=16, weight="bold"),
                                        text_color=TEXT_GREEN)
        self.track_label.pack(pady=2, padx=15, anchor="w")
        self.artist_label = ctk.CTkLabel(self.display_frame, text="ART: ---", font=ctk.CTkFont(size=13),
                                         text_color=TEXT_GREEN)
        self.artist_label.pack(pady=2, padx=15, anchor="w")
        self.playlist_label = ctk.CTkLabel(self.display_frame, text="PL: ---", font=ctk.CTkFont(size=11),
                                           text_color="#008822")
        self.playlist_label.pack(pady=(2, 10), padx=15, anchor="w")

        # Матрица
        self.genre_frame = ctk.CTkFrame(self, fg_color=PANEL_COLOR, corner_radius=0, border_width=1,
                                        border_color="#222")
        self.genre_frame.pack(pady=10, padx=20, fill="x")
        self.grid_frame = ctk.CTkFrame(self.genre_frame, fg_color="transparent")
        self.grid_frame.pack(pady=15, padx=10)
        for i, genre in enumerate(self.genre_states.keys()):
            row, col = i // 5, i % 5
            btn = ctk.CTkButton(self.grid_frame, text=genre.upper(), width=110, height=35, corner_radius=0,
                                fg_color=BTN_OFF, text_color="#666", font=ctk.CTkFont(size=9, weight="bold"),
                                command=lambda g=genre: self.toggle_genre(g))
            btn.grid(row=row, column=col, padx=3, pady=3)
            self.genre_buttons[genre] = btn

        # Управление
        self.tempo_frame = ctk.CTkFrame(self, fg_color=PANEL_COLOR, corner_radius=0)
        self.tempo_frame.pack(pady=10, padx=20, fill="x")
        self.cadence_display = ctk.CTkLabel(self.tempo_frame, text=f"{self.current_cadence} RPM",
                                            font=ctk.CTkFont(size=52, weight="bold"), text_color="#FFF")
        self.cadence_display.pack(pady=(10, 0))
        self.slider = ctk.CTkSlider(self.tempo_frame, from_=60, to=250, number_of_steps=190, command=self.slider_event,
                                    button_color="#777", progress_color=TEXT_GREEN)
        self.slider.set(self.current_cadence)
        self.slider.pack(padx=30, fill="x", pady=15)
        self.play_btn = ctk.CTkButton(self.tempo_frame, text="⚡ SYNC RHYTHM", height=50, corner_radius=0,
                                      font=ctk.CTkFont(size=18, weight="bold"), fg_color="#333", hover_color=TEXT_GREEN,
                                      text_color="white", command=self.start_search_thread)
        self.play_btn.pack(pady=(0, 20), padx=30, fill="x")

        # Кнопки
        self.control_panel = ctk.CTkFrame(self, fg_color="transparent")
        self.control_panel.pack(pady=10, padx=20, fill="x")
        self.control_panel.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)
        self.prev_btn = ctk.CTkButton(self.control_panel, text="|<", width=70, height=45, corner_radius=0,
                                      fg_color=BTN_OFF, command=self.prev_track)
        self.prev_btn.grid(row=0, column=0, padx=2)
        self.pause_btn = ctk.CTkButton(self.control_panel, text="|| / >", width=100, height=45, corner_radius=0,
                                       fg_color=BTN_OFF, command=self.toggle_pause)
        self.pause_btn.grid(row=0, column=1, padx=2, columnspan=2, sticky="ew")
        self.next_btn = ctk.CTkButton(self.control_panel, text=">|", width=70, height=45, corner_radius=0,
                                      fg_color=BTN_OFF, command=self.next_track)
        self.next_btn.grid(row=0, column=3, padx=2)
        self.like_btn = ctk.CTkButton(self.control_panel, text="❤", width=45, height=45, corner_radius=0,
                                      fg_color=BTN_OFF, hover_color="#cc0000", command=self.like_current_track)
        self.like_btn.grid(row=0, column=4, padx=(10, 0))

        self.save_pl_btn = ctk.CTkButton(self, text="⭐ SAVE PLAYLIST TO LIBRARY", height=40, corner_radius=0,
                                         fg_color=BTN_OFF, hover_color="#e6b800",
                                         font=ctk.CTkFont(size=11, weight="bold"), command=self.save_current_playlist)
        self.save_pl_btn.pack(pady=(10, 0), padx=25, fill="x")

        self.status_label = ctk.CTkLabel(self, text="SYS: READY", font=ctk.CTkFont(family="Courier", size=11),
                                         text_color="#555")
        self.status_label.pack(pady=10, side="bottom")
        self.start_monitoring_thread()

    def toggle_genre(self, genre):
        self.genre_states[genre] = 1 if self.genre_states[genre] == 0 else 0
        self.genre_buttons[genre].configure(fg_color=DIM_GREEN if self.genre_states[genre] == 1 else BTN_OFF,
                                            text_color=TEXT_GREEN if self.genre_states[genre] == 1 else "#666")
        self.update_status("RANDOM" if not [g for g, s in self.genre_states.items() if s == 1] else "FILTER ACTIVE")

    def start_monitoring_thread(self):
        threading.Thread(target=self.monitor_playback, daemon=True).start()

    def monitor_playback(self):
        while True:
            try:
                current = sp.current_playback()
                if current and current.get('item'):
                    track, artist = current['item']['name'], current['item']['artists'][0]['name']
                    self.after(0, lambda: self.track_label.configure(text=f"TRK: {track[:30]}"))
                    self.after(0, lambda: self.artist_label.configure(text=f"ART: {artist[:35]}"))
                    ctx = current.get('context')
                    if ctx and ctx['type'] == 'playlist':
                        info = sp.playlist(ctx['uri'].split(':')[-1], fields="name")
                        self.after(0, lambda: self.playlist_label.configure(text=f"PL: {info['name'][:40]}"))
            except:
                pass
            time.sleep(5)

    def update_status(self, text):
        self.after(0, lambda: self.status_label.configure(text=f"SYS: {text.upper()}"))

    def slider_event(self, value):
        self.current_cadence = int(value)
        self.cadence_display.configure(text=f"{self.current_cadence} RPM")

    def prev_track(self):
        try:
            sp.previous_track()
        except:
            self.update_status("ERR: PREV DENIED")

    def next_track(self):
        try:
            sp.next_track()
        except:
            self.update_status("ERR: NEXT FAILED")

    def toggle_pause(self):
        try:
            cur = sp.current_playback()
            if cur and cur.get('is_playing'):
                sp.pause_playback()
            else:
                sp.start_playback()
        except:
            self.update_status("ERR: TRANSPORT FAIL")

    def like_current_track(self):
        try:
            cur = sp.current_playback()
            if cur and cur.get('item'):
                sp.current_user_saved_tracks_add([cur['item']['id']])
                self.update_status("ADDED TO LIKED")
        except:
            pass

    def save_current_playlist(self):
        try:
            cur = sp.current_playback()
            if cur and cur.get('context'):
                sp.current_user_follow_playlist(cur['context']['uri'].split(':')[-1])
                self.update_status("PLAYLIST SAVED")
        except:
            pass

    def start_search_thread(self):
        self.play_btn.configure(state="disabled", text="SCANNING...")
        threading.Thread(target=self.search_and_play, daemon=True).start()

    def search_and_play(self):
        try:
            raw_bpm = self.current_cadence * 2 if self.current_cadence < 100 else self.current_cadence
            target_bpm = 5 * round(raw_bpm / 5)
            includes = [g for g, s in self.genre_states.items() if s == 1]

            if not includes:
                all_tags = ["workout", "training", "gym", "energy", "power", "fast", "fitness",
                            "running", "cycling", "cardio", "pump", "aggressive", "motivation"]
                # 3 случайных тега для разнообразия
                random_tags = random.sample(all_tags, 3)
                queries = [f"{target_bpm} BPM {tag}" for tag in random_tags]
            else:
                queries = [f"{target_bpm} BPM {g.lower()}" for g in includes]

            pool = []
            for q in queries:
                self.update_status(f"QUERY: {q}")
                try:
                    # БЕЗОПАСНЫЙ ЛИМИТ И БЕЗОПАСНЫЙ СДВИГ (10)
                    res = sp.search(q=q, type='playlist', limit=10, offset=random.randint(0, 10))
                    items = res.get('playlists', {}).get('items', [])
                    for pl in items:
                        if not pl: continue
                        nums = [int(s) for s in re.findall(r'\b\d+\b', pl['name'])]
                        if (len(nums) >= 2 and max(nums) - min(nums) > 4) or (
                                len(nums) == 1 and abs(nums[0] - target_bpm) > 4): continue
                        if pl not in pool: pool.append(pl)
                except:
                    pass

            if pool:
                random.shuffle(pool)
                sel = random.choice(pool)
                devs = sp.devices().get('devices', [])
                if devs:
                    did = devs[0]['id']
                    total = sel.get('tracks', {}).get('total', 0)
                    sp.start_playback(device_id=did, context_uri=sel['uri'],
                                      offset={"position": random.randint(0, min(total - 1, 30)) if total > 0 else 0})
                    time.sleep(1.5)
                    try:
                        sp.shuffle(state=True, device_id=did)
                    except:
                        pass
                    self.update_status(f"SYNC: {sel['name'][:20]}")
                else:
                    self.update_status("ERR: NO DEVICE")
            else:
                self.update_status("NO MATCH FOUND")
        except:
            self.update_status("API ERROR")
        finally:
            self.after(0, lambda: self.play_btn.configure(state="normal", text="⚡ SYNC RHYTHM"))


if __name__ == "__main__":
    app = VeloVibeApp()
    app.mainloop()