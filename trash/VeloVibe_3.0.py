import os
import spotipy
from spotipy.oauth2 import SpotifyOAuth
import re
import customtkinter as ctk
import threading
import random
import time
from dotenv import load_dotenv

# =========================================================
# БЛОК 1: АВТОРИЗАЦИЯ И НАСТРОЙКИ
# =========================================================
load_dotenv()

sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
    scope="user-read-playback-state user-modify-playback-state user-library-modify playlist-modify-public playlist-modify-private"
))

# Палитра Winamp / Retro
BG_COLOR = "#0F0F0F"
PANEL_COLOR = "#1A1A1A"
LCD_BG = "#051205"
TEXT_GREEN = "#00FF41"
DIM_GREEN = "#004411"
BTN_OFF = "#2A2A2A"


class VeloVibeApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("VeloVibe Pro Max v2.8")
        self.geometry("620x820")  # Расширили под 5 колонок
        self.resizable(False, False)
        self.configure(fg_color=BG_COLOR)

        self.current_cadence = 85
        self.current_playlist_uri = None

        # Настройка жанров (2 ряда по 5 штук)
        self.selected_genres = set()
        self.genre_list = [
            "Rock", "Metal", "Phonk", "Hardstyle", "Techno",
            "Industrial", "D&B", "Electronic", "Synthwave", "Hip-Hop"
        ]
        self.genre_buttons = {}

        # --- ГЛАВНЫЙ ЖК-ДИСПЛЕЙ ---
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

        # --- МАТРИЦА ЖАНРОВ (2x5) ---
        self.genre_frame = ctk.CTkFrame(self, fg_color=PANEL_COLOR, corner_radius=0, border_width=1,
                                        border_color="#222")
        self.genre_frame.pack(pady=10, padx=20, fill="x")

        self.genre_title = ctk.CTkLabel(self.genre_frame, text="GENRE MATRIX SELECTION",
                                        font=ctk.CTkFont(size=10, weight="bold"), text_color="#555")
        self.genre_title.pack(pady=(8, 4))

        self.grid_frame = ctk.CTkFrame(self.genre_frame, fg_color="transparent")
        self.grid_frame.pack(pady=5, padx=10)

        for i, genre in enumerate(self.genre_list):
            row = i // 5
            col = i % 5
            btn = ctk.CTkButton(
                self.grid_frame,
                text=genre.upper(),
                width=110,
                height=35,
                corner_radius=0,
                fg_color=BTN_OFF,
                text_color="#666",
                font=ctk.CTkFont(size=9, weight="bold"),
                command=lambda g=genre: self.toggle_genre(g)
            )
            btn.grid(row=row, column=col, padx=3, pady=3)
            self.genre_buttons[genre] = btn

        # --- ПАНЕЛЬ ТЕМПА ---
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

        # --- ТРАНСПОРТНАЯ ПАНЕЛЬ ---
        self.control_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.control_frame.pack(pady=5, padx=20, fill="x")
        self.control_frame.grid_columnconfigure((0, 1, 2), weight=1)

        self.prev_btn = ctk.CTkButton(self.control_frame, text="|<", width=80, height=45, corner_radius=0,
                                      fg_color=BTN_OFF, command=self.prev_track)
        self.prev_btn.grid(row=0, column=0, padx=5)

        self.pause_btn = ctk.CTkButton(self.control_frame, text="|| / >", width=120, height=45, corner_radius=0,
                                       fg_color=BTN_OFF, command=self.toggle_pause)
        self.pause_btn.grid(row=0, column=1, padx=5)

        self.next_btn = ctk.CTkButton(self.control_frame, text=">|", width=80, height=45, corner_radius=0,
                                      fg_color=BTN_OFF, command=self.next_track)
        self.next_btn.grid(row=0, column=2, padx=5)

        self.status_label = ctk.CTkLabel(self, text="SYS: READY", font=ctk.CTkFont(family="Courier", size=11),
                                         text_color="#555")
        self.status_label.pack(pady=10, side="bottom")

        self.start_monitoring_thread()

    # --- ЛОГИКА МАТРИЦЫ ---
    def toggle_genre(self, genre):
        if genre in self.selected_genres:
            self.selected_genres.remove(genre)
            self.genre_buttons[genre].configure(fg_color=BTN_OFF, text_color="#666")
        else:
            self.selected_genres.add(genre)
            self.genre_buttons[genre].configure(fg_color=DIM_GREEN, text_color=TEXT_GREEN)

        status = "ALL GENRES" if not self.selected_genres else f"FILTER: {', '.join(self.selected_genres)}"
        self.update_status(status)

    # --- МОНИТОРИНГ ---
    def start_monitoring_thread(self):
        thread = threading.Thread(target=self.monitor_playback)
        thread.daemon = True
        thread.start()

    def monitor_playback(self):
        while True:
            try:
                current = sp.current_playback()
                if current and current.get('item'):
                    track = current['item']['name']
                    artist = current['item']['artists'][0]['name']
                    self.after(0, lambda t=track: self.track_label.configure(text=f"TRK: {t[:30]}"))
                    self.after(0, lambda a=artist: self.artist_label.configure(text=f"ART: {a[:35]}"))

                    ctx = current.get('context')
                    if ctx and ctx['type'] == 'playlist':
                        pl_uri = ctx['uri']
                        if pl_uri != self.current_playlist_uri:
                            self.current_playlist_uri = pl_uri
                            info = sp.playlist(pl_uri.split(':')[-1], fields="name")
                            self.after(0, lambda p=info['name']: self.playlist_label.configure(text=f"PL: {p[:40]}"))
                    else:
                        self.after(0, lambda: self.playlist_label.configure(text="PL: USER LIBRARY"))
                else:
                    self.after(0, lambda: self.track_label.configure(text="TRK: PAUSED / STANDBY"))
            except:
                pass
            time.sleep(5)

    # --- УПРАВЛЕНИЕ ---
    def slider_event(self, value):
        self.current_cadence = int(value)
        self.cadence_display.configure(text=f"{self.current_cadence} RPM")

    def update_status(self, text):
        self.after(0, lambda: self.status_label.configure(text=f"SYS: {text.upper()[:50]}"))

    def reset_button(self):
        self.after(0, lambda: self.play_btn.configure(state="normal", text="⚡ SYNC RHYTHM"))

    def prev_track(self):
        try:
            sp.previous_track(); self.update_status("REWINDING")
        except:
            self.update_status("ERR: PREV DENIED")

    def next_track(self):
        try:
            sp.next_track(); self.update_status("SKIPPING")
        except:
            self.update_status("ERR: NEXT FAILED")

    def toggle_pause(self):
        try:
            cur = sp.current_playback()
            if cur and cur.get('is_playing'):
                sp.pause_playback();
                self.update_status("PAUSED")
            else:
                sp.start_playback();
                self.update_status("PLAYING")
        except:
            self.update_status("ERR: TRANSPORT FAIL")

    # --- ЯДРО ПОИСКА ---
    def start_search_thread(self):
        self.play_btn.configure(state="disabled", text="SCANNING...")
        thread = threading.Thread(target=self.search_and_play)
        thread.daemon = True
        thread.start()

    def search_and_play(self):
        try:
            raw_bpm = self.current_cadence * 2 if self.current_cadence < 100 else self.current_cadence
            target_bpm = 5 * round(raw_bpm / 5)

            # Генерация запросов на основе матрицы
            if not self.selected_genres:
                queries = [f'"{target_bpm} BPM" workout', f'"{target_bpm} BPM" training', f'{target_bpm} BPM']
            else:
                queries = [f'"{target_bpm} BPM" {g.lower()}' for g in self.selected_genres]

            valid_pool = []
            for query in queries:
                self.update_status(f"FINDING: {query}")
                try:
                    res = sp.search(q=query, type='playlist', limit=8, offset=random.randint(0, 10))
                    items = res.get('playlists', {}).get('items', [])
                    for pl in items:
                        if not pl or not pl.get('name'): continue
                        nums = [int(s) for s in re.findall(r'\b\d+\b', pl['name'])]
                        # СТРОГОСТЬ 4 BPM
                        if len(nums) >= 2 and (max(nums) - min(nums) > 4): continue
                        if len(nums) == 1 and abs(nums[0] - target_bpm) > 4: continue
                        if pl not in valid_pool: valid_pool.append(pl)
                except:
                    pass

            if valid_pool:
                sel = random.choice(valid_pool)
                devs = sp.devices().get('devices', [])
                if devs:
                    did = devs[0]['id']
                    # Умный старт
                    t_data = sel.get('tracks')
                    total = t_data.get('total', 0) if t_data else 0
                    sp.start_playback(device_id=did, context_uri=sel['uri'],
                                      offset={"position": random.randint(0, min(total - 1, 99)) if total > 0 else 0})
                    time.sleep(1.5)
                    try:
                        sp.shuffle(state=True, device_id=did)
                    except:
                        pass
                    self.current_playlist_uri = None
                    self.update_status(f"MATCH: {sel['name']}")
                else:
                    self.update_status("ERR: NO ACTIVE DEVICE")
            else:
                self.update_status("NO MATCH IN MATRIX")

        except Exception as e:
            print(f"Error: {e}")
            self.update_status("API ERROR")
        finally:
            self.reset_button()


if __name__ == "__main__":
    app = VeloVibeApp()
    app.mainloop()