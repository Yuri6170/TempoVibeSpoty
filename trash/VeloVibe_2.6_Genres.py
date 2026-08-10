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
# БЛОК 1: АВТОРИЗАЦИЯ
# =========================================================
load_dotenv()

sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
    scope="user-read-playback-state user-modify-playback-state user-library-modify playlist-modify-public playlist-modify-private"
))

# =========================================================
# БЛОК 2: РЕТРО-ДИЗАЙН И ЦВЕТА
# =========================================================
ctk.set_appearance_mode("dark")

BG_COLOR = "#111111"
PANEL_COLOR = "#1e1e1e"
LCD_BG = "#0a1a0a"
TEXT_GREEN = "#00FF41"  # Яркий неон
DIM_GREEN = "#004411"  # Потухший неон для выключенных кнопок
BTN_COLOR = "#333333"
BTN_HOVER = "#555555"


class VeloVibeApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("VeloVibe - Pro Edition v2.7")
        self.geometry("480x850")  # Увеличили высоту для панели жанров
        self.resizable(False, False)
        self.configure(fg_color=BG_COLOR)

        self.current_cadence = 85
        self.current_playlist_uri = None

        # Хранилище выбранных жанров
        self.selected_genres = set()
        self.genre_list = ["Rock", "Metal", "Electronic", "Pop", "Hip-Hop", "Synthwave"]
        self.genre_buttons = {}

        # --- ГЛАВНЫЙ ДИСПЛЕЙ ---
        self.display_frame = ctk.CTkFrame(self, fg_color=LCD_BG, border_width=2, border_color="#333", corner_radius=0)
        self.display_frame.pack(pady=20, padx=20, fill="x")

        self.title_label = ctk.CTkLabel(self.display_frame, text="VELOVIBE AMP",
                                        font=ctk.CTkFont(family="Courier", size=24, weight="bold"),
                                        text_color=TEXT_GREEN)
        self.title_label.pack(pady=(10, 5))

        self.track_label = ctk.CTkLabel(self.display_frame, text="TRACK: ---", font=ctk.CTkFont(size=18, weight="bold"),
                                        text_color=TEXT_GREEN)
        self.track_label.pack(pady=(10, 0), padx=10, anchor="w")

        self.artist_label = ctk.CTkLabel(self.display_frame, text="ARTIST: ---", font=ctk.CTkFont(size=14),
                                         text_color=TEXT_GREEN)
        self.artist_label.pack(pady=2, padx=10, anchor="w")

        self.playlist_label = ctk.CTkLabel(self.display_frame, text="PLAYLIST: ---", font=ctk.CTkFont(size=12),
                                           text_color="#00aa22")
        self.playlist_label.pack(pady=(2, 10), padx=10, anchor="w")

        # --- ПАНЕЛЬ ВЫБОРА ЖАНРОВ (GENRE SELECTOR) ---
        self.genre_frame = ctk.CTkFrame(self, fg_color=PANEL_COLOR, corner_radius=0)
        self.genre_frame.pack(pady=10, padx=20, fill="x")

        self.genre_title = ctk.CTkLabel(self.genre_frame, text="GENRE FILTERS (OPTIONAL)",
                                        font=ctk.CTkFont(size=11, weight="bold"), text_color="#777")
        self.genre_title.pack(pady=(10, 5))

        # Сетка кнопок жанров 2x3
        self.grid_frame = ctk.CTkFrame(self.genre_frame, fg_color="transparent")
        self.grid_frame.pack(pady=5, padx=10)

        for i, genre in enumerate(self.genre_list):
            row = i // 3
            col = i % 3
            btn = ctk.CTkButton(
                self.grid_frame,
                text=genre.upper(),
                width=120,
                height=35,
                corner_radius=2,
                fg_color=BTN_COLOR,
                text_color="#888",
                font=ctk.CTkFont(size=10, weight="bold"),
                command=lambda g=genre: self.toggle_genre(g)
            )
            btn.grid(row=row, column=col, padx=4, pady=4)
            self.genre_buttons[genre] = btn

        # --- ПАНЕЛЬ ТЕМПА ---
        self.tempo_frame = ctk.CTkFrame(self, fg_color=PANEL_COLOR, corner_radius=0)
        self.tempo_frame.pack(pady=10, padx=20, fill="x")

        self.cadence_display = ctk.CTkLabel(self.tempo_frame, text=f"{self.current_cadence} RPM",
                                            font=ctk.CTkFont(size=48, weight="bold"), text_color="#FFFFFF")
        self.cadence_display.pack(pady=(10, 0))

        self.slider = ctk.CTkSlider(self.tempo_frame, from_=60, to=250, number_of_steps=190, command=self.slider_event,
                                    button_color="#888", progress_color=TEXT_GREEN)
        self.slider.set(self.current_cadence)
        self.slider.pack(padx=20, fill="x", pady=15)

        self.play_btn = ctk.CTkButton(self.tempo_frame, text="⚡ GENERATE RHYTHM", height=45, corner_radius=2,
                                      font=ctk.CTkFont(size=16, weight="bold"), fg_color="#444", hover_color=TEXT_GREEN,
                                      text_color="white", command=self.start_search_thread)
        self.play_btn.pack(pady=(0, 15), padx=20, fill="x")

        # --- КНОПКИ УПРАВЛЕНИЯ ---
        self.control_frame = ctk.CTkFrame(self, fg_color=PANEL_COLOR, corner_radius=0)
        self.control_frame.pack(pady=10, padx=20, fill="x")
        self.control_frame.grid_columnconfigure((0, 1, 2), weight=1)

        self.prev_btn = ctk.CTkButton(self.control_frame, text="|<", width=60, height=40, corner_radius=2,
                                      fg_color=BTN_COLOR, command=self.prev_track)
        self.prev_btn.grid(row=0, column=0, padx=5, pady=10)

        self.pause_btn = ctk.CTkButton(self.control_frame, text="|| / >", width=60, height=40, corner_radius=2,
                                       fg_color=BTN_COLOR, command=self.toggle_pause)
        self.pause_btn.grid(row=0, column=1, padx=5, pady=10)

        self.next_btn = ctk.CTkButton(self.control_frame, text=">|", width=60, height=40, corner_radius=2,
                                      fg_color=BTN_COLOR, command=self.next_track)
        self.next_btn.grid(row=0, column=2, padx=5, pady=10)

        self.status_label = ctk.CTkLabel(self, text="SYS: READY", font=ctk.CTkFont(family="Courier", size=12),
                                         text_color="#888")
        self.status_label.pack(pady=10, side="bottom")

        self.start_monitoring_thread()

    # --- ЛОГИКА ТЕГОВ/ЖАНРОВ ---
    def toggle_genre(self, genre):
        if genre in self.selected_genres:
            self.selected_genres.remove(genre)
            self.genre_buttons[genre].configure(fg_color=BTN_COLOR, text_color="#888")
        else:
            self.selected_genres.add(genre)
            self.genre_buttons[genre].configure(fg_color=DIM_GREEN, text_color=TEXT_GREEN)

        mode = "RANDOM" if not self.selected_genres else f"GENRES: {len(self.selected_genres)}"
        self.update_status(f"MODE: {mode}")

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
                    track_name = current['item']['name']
                    artist_name = current['item']['artists'][0]['name']
                    self.after(0, lambda t=track_name: self.track_label.configure(text=f"TRACK: {t[:30]}"))
                    self.after(0, lambda a=artist_name: self.artist_label.configure(text=f"ARTIST: {a[:35]}"))

                    context = current.get('context')
                    if context and context['type'] == 'playlist':
                        pl_uri = context['uri']
                        if pl_uri != self.current_playlist_uri:
                            self.current_playlist_uri = pl_uri
                            pl_id = pl_uri.split(':')[-1]
                            pl_info = sp.playlist(pl_id, fields="name")
                            pl_name = pl_info['name']
                            self.after(0, lambda p=pl_name: self.playlist_label.configure(text=f"PLAYLIST: {p[:40]}"))
                    else:
                        self.after(0, lambda: self.playlist_label.configure(text="PLAYLIST: --- (User Library)"))
                else:
                    self.after(0, lambda: self.track_label.configure(text="TRACK: PAUSED / OFFLINE"))
            except Exception:
                pass
            time.sleep(5)

    # --- УПРАВЛЕНИЕ ---
    def slider_event(self, value):
        self.current_cadence = int(value)
        self.cadence_display.configure(text=f"{self.current_cadence} RPM")

    def update_status(self, text):
        self.after(0, lambda: self.status_label.configure(text=f"SYS: {text.upper()}"))

    def reset_button(self):
        self.after(0, lambda: self.play_btn.configure(state="normal", text="⚡ GENERATE RHYTHM"))

    def prev_track(self):
        try:
            sp.previous_track(); self.update_status("REWIND")
        except:
            self.update_status("ERR: PREV RESTRICTED")

    def next_track(self):
        try:
            sp.next_track(); self.update_status("NEXT")
        except:
            self.update_status("ERR: NEXT FAILED")

    def toggle_pause(self):
        try:
            current = sp.current_playback()
            if current and current.get('is_playing'):
                sp.pause_playback();
                self.update_status("PAUSED")
            else:
                sp.start_playback();
                self.update_status("PLAYING")
        except:
            self.update_status("ERR: TRANSPORT FAILED")

    # --- ЯДРО ПОИСКА (ФИЛЬТРАЦИЯ ПО ЖАНРАМ) ---
    def start_search_thread(self):
        self.play_btn.configure(state="disabled", text="SEARCHING...")
        thread = threading.Thread(target=self.search_and_play)
        thread.daemon = True
        thread.start()

    def search_and_play(self):
        try:
            # Расчет BPM на основе каденса
            raw_bpm = self.current_cadence * 2 if self.current_cadence < 100 else self.current_cadence
            target_bpm = 5 * round(raw_bpm / 5)

            # ФОРМИРОВАНИЕ ЗАПРОСОВ
            if not self.selected_genres:
                # ВЕЛИКИЙ РАНДОМ (если ничего не выбрано)
                queries = [f'"{target_bpm} BPM" rock', f'"{target_bpm} BPM" workout', f'{target_bpm} BPM']
            else:
                # СТРОГИЙ ПОИСК ПО ЖАНРАМ
                queries = [f'"{target_bpm} BPM" {genre.lower()}' for genre in self.selected_genres]

            valid_pool = []

            for query in queries:
                self.update_status(f"SCANNING: {query}")
                try:
                    search_offset = random.choice([0, 5, 10])
                    results = sp.search(q=query, type='playlist', limit=10, offset=search_offset)
                    items = results.get('playlists', {}).get('items', [])

                    for pl in items:
                        if not pl or not pl.get('name'): continue
                        name = pl['name']
                        nums = [int(s) for s in re.findall(r'\b\d+\b', name)]
                        is_ok = True

                        # ТОЧНОСТЬ 4 BPM (Как ты и просил)
                        if len(nums) >= 2 and (max(nums) - min(nums) > 4): is_ok = False
                        if len(nums) == 1 and abs(nums[0] - target_bpm) > 4: is_ok = False

                        if is_ok and pl not in valid_pool:
                            valid_pool.append(pl)
                except:
                    pass

            if valid_pool:
                selected_playlist = random.choice(valid_pool)
                devices = sp.devices().get('devices', [])
                if not devices:
                    self.update_status("ERR: NO DEVICE")
                else:
                    device_id = devices[0]['id']
                    tracks_data = selected_playlist.get('tracks')
                    total = tracks_data.get('total', 0) if tracks_data else 0
                    offset = random.randint(0, min(total - 1, 99)) if total > 0 else 0

                    sp.start_playback(device_id=device_id, context_uri=selected_playlist['uri'],
                                      offset={"position": offset})
                    time.sleep(1.5)
                    try:
                        sp.shuffle(state=True, device_id=device_id)
                        self.update_status(f"POOL: {len(valid_pool)} | SYNC OK")
                    except:
                        self.update_status(f"POOL: {len(valid_pool)}")

                    self.current_playlist_uri = None
            else:
                self.update_status("NO MATCH FOUND")

        except Exception as e:
            print(f"Error: {e}")
            self.update_status("API ERROR")
        finally:
            self.reset_button()


if __name__ == "__main__":
    app = VeloVibeApp()
    app.mainloop()