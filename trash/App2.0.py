import spotipy
from spotipy.oauth2 import SpotifyOAuth
import re
import customtkinter as ctk
import threading
import random
import time  # Необходим для фонового опроса плеера

# =========================================================
# БЛОК 1: НАСТРОЙКИ (ВСТАВЬ СВОИ ДАННЫЕ)
# =========================================================
CLIENT_ID = '77e03b014d0b447798d8ac2719b86140'  # <-- ВСТАВЬ СВОЙ ID
CLIENT_SECRET = 'b42241d4d6ae444bb1f5ff056cf84944'  # <-- ВСТАВЬ СВОЙ SECRET
REDIRECT_URI = 'http://127.0.0.1:8888/callback'

sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    redirect_uri=REDIRECT_URI,
    scope="user-read-playback-state user-modify-playback-state user-library-modify playlist-modify-public playlist-modify-private"
))

# =========================================================
# БЛОК 2: РЕТРО ИНТЕРФЕЙС (В СТИЛЕ КЛАССИЧЕСКИХ ПЛЕЕРОВ)
# =========================================================
ctk.set_appearance_mode("dark")

# Цветовая палитра "Retro Player"
BG_COLOR = "#111111"  # Очень темный серый/черный (Корпус)
PANEL_COLOR = "#1e1e1e"  # Чуть светлее для панелей
LCD_BG = "#0a1a0a"  # Фон дисплея
TEXT_GREEN = "#00FF41"  # Матричный зеленый (как на старых дисплеях)
BTN_COLOR = "#333333"
BTN_HOVER = "#555555"


class VeloVibeApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("VeloVibe - Retro Engine")
        self.geometry("450x750")
        self.resizable(False, False)
        self.configure(fg_color=BG_COLOR)

        self.current_cadence = 85
        self.current_playlist_uri = None  # Для отслеживания смены плейлиста

        # --- ГЛАВНЫЙ ДИСПЛЕЙ (Имитация ЖК-экрана) ---
        self.display_frame = ctk.CTkFrame(self, fg_color=LCD_BG, border_width=2, border_color="#333", corner_radius=0)
        self.display_frame.pack(pady=20, padx=20, fill="x")

        self.title_label = ctk.CTkLabel(self.display_frame, text="VELOVIBE AMP",
                                        font=ctk.CTkFont(family="Courier", size=24, weight="bold"),
                                        text_color=TEXT_GREEN)
        self.title_label.pack(pady=(10, 5))

        # Инфо о треке
        self.track_label = ctk.CTkLabel(self.display_frame, text="TRACK: ---", font=ctk.CTkFont(size=18, weight="bold"),
                                        text_color=TEXT_GREEN)
        self.track_label.pack(pady=(10, 0), padx=10, anchor="w")

        self.artist_label = ctk.CTkLabel(self.display_frame, text="ARTIST: ---", font=ctk.CTkFont(size=14),
                                         text_color=TEXT_GREEN)
        self.artist_label.pack(pady=2, padx=10, anchor="w")

        self.playlist_label = ctk.CTkLabel(self.display_frame, text="PLAYLIST: ---", font=ctk.CTkFont(size=12),
                                           text_color="#00aa22")
        self.playlist_label.pack(pady=(2, 10), padx=10, anchor="w")

        # --- ПАНЕЛЬ ТЕМПА (Имитация эквалайзера) ---
        self.tempo_frame = ctk.CTkFrame(self, fg_color=PANEL_COLOR, corner_radius=0)
        self.tempo_frame.pack(pady=10, padx=20, fill="x")

        self.cadence_display = ctk.CTkLabel(self.tempo_frame, text=f"{self.current_cadence} RPM",
                                            font=ctk.CTkFont(size=48, weight="bold"), text_color="#FFFFFF")
        self.cadence_display.pack(pady=(10, 0))

        self.slider = ctk.CTkSlider(self.tempo_frame, from_=60, to=250, number_of_steps=190, command=self.slider_event,
                                    button_color="#888", progress_color=TEXT_GREEN)
        self.slider.set(self.current_cadence)
        self.slider.pack(padx=20, fill="x", pady=15)

        self.play_btn = ctk.CTkButton(self.tempo_frame, text="⚡ GENERATE/CHANGE RHYTHM", height=45, corner_radius=2,
                                      font=ctk.CTkFont(size=16, weight="bold"), fg_color="#444", hover_color=TEXT_GREEN,
                                      text_color="white", command=self.start_search_thread)
        self.play_btn.pack(pady=(0, 15), padx=20, fill="x")

        # --- ТРАНСПОРТНАЯ ПАНЕЛЬ УПРАВЛЕНИЯ ---
        self.control_frame = ctk.CTkFrame(self, fg_color=PANEL_COLOR, corner_radius=0)
        self.control_frame.pack(pady=10, padx=20, fill="x")
        self.control_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)

        # Классические кнопки плеера
        self.prev_btn = ctk.CTkButton(self.control_frame, text="|<", width=60, height=40, corner_radius=2,
                                      fg_color=BTN_COLOR, hover_color=BTN_HOVER, command=self.prev_track)
        self.prev_btn.grid(row=0, column=0, padx=5, pady=10)

        self.pause_btn = ctk.CTkButton(self.control_frame, text="|| / >", width=60, height=40, corner_radius=2,
                                       fg_color=BTN_COLOR, hover_color=BTN_HOVER, command=self.toggle_pause)
        self.pause_btn.grid(row=0, column=1, padx=5, pady=10)

        self.next_btn = ctk.CTkButton(self.control_frame, text=">|", width=60, height=40, corner_radius=2,
                                      fg_color=BTN_COLOR, hover_color=BTN_HOVER, command=self.next_track)
        self.next_btn.grid(row=0, column=2, padx=5, pady=10)

        # Кнопки действий
        self.like_song_btn = ctk.CTkButton(self.control_frame, text="❤ TRK", width=60, height=40, corner_radius=2,
                                           fg_color=BTN_COLOR, hover_color="#cc0000", command=self.like_current_track)
        self.like_song_btn.grid(row=1, column=0, columnspan=2, padx=5, pady=(0, 10), sticky="ew")

        self.save_pl_btn = ctk.CTkButton(self.control_frame, text="⭐ PLST", width=60, height=40, corner_radius=2,
                                         fg_color=BTN_COLOR, hover_color="#e6b800", command=self.save_current_playlist)
        self.save_pl_btn.grid(row=1, column=2, columnspan=2, padx=5, pady=(0, 10), sticky="ew")

        # Статус-бар в самом низу
        self.status_label = ctk.CTkLabel(self, text="SYS: READY", font=ctk.CTkFont(family="Courier", size=12),
                                         text_color="#888")
        self.status_label.pack(pady=10, side="bottom")

        # Запускаем фоновый мониторинг плеера
        self.start_monitoring_thread()

    # --- ФОНОВЫЙ МОНИТОРИНГ SPOTIFY (Polling) ---
    def start_monitoring_thread(self):
        thread = threading.Thread(target=self.monitor_playback)
        thread.daemon = True  # Поток умрет вместе с закрытием программы
        thread.start()

    def monitor_playback(self):
        while True:
            try:
                current = sp.current_playback()
                if current and current.get('item'):
                    # Обновляем трек и артиста
                    track_name = current['item']['name']
                    artist_name = current['item']['artists'][0]['name']

                    self.after(0, lambda t=track_name: self.track_label.configure(text=f"TRACK: {t[:30]}"))
                    self.after(0, lambda a=artist_name: self.artist_label.configure(text=f"ARTIST: {a[:35]}"))

                    # Обновляем плейлист (только если он изменился, чтобы не спамить API)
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
            except Exception as e:
                pass  # Игнорируем ошибки сети при мониторинге, чтобы поток не упал

            # Ждем 5 секунд перед следующим запросом (Защита от Rate Limit)
            time.sleep(5)

    # --- ЛОГИКА ИНТЕРФЕЙСА ---
    def slider_event(self, value):
        self.current_cadence = int(value)
        self.cadence_display.configure(text=f"{self.current_cadence} RPM")

    def update_status(self, text):
        self.after(0, lambda: self.status_label.configure(text=f"SYS: {text.upper()}"))

    def reset_button(self):
        self.after(0, lambda: self.play_btn.configure(state="normal", text="⚡ GENERATE RHYTHM"))

    # --- УПРАВЛЕНИЕ ПЛЕЕРОМ ---
    def prev_track(self):
        try:
            sp.previous_track(); self.update_status("PREV TRACK")
        except:
            self.update_status("ERR: PREV FAILED")

    def next_track(self):
        try:
            sp.next_track(); self.update_status("NEXT TRACK")
        except:
            self.update_status("ERR: NEXT FAILED")

    def toggle_pause(self):
        try:
            current = sp.current_playback()
            if current and current.get('is_playing'):
                sp.pause_playback()
                self.update_status("PAUSED")
            else:
                sp.start_playback()
                self.update_status("PLAYING")
        except:
            self.update_status("ERR: TRANSPORT FAILED")

    def like_current_track(self):
        try:
            current = sp.current_playback()
            if current and current.get('item'):
                sp.current_user_saved_tracks_add([current['item']['id']])
                self.update_status("TRACK SAVED")
        except:
            self.update_status("ERR: SAVE FAILED")

    def save_current_playlist(self):
        try:
            current = sp.current_playback()
            if current and current.get('context') and current['context']['type'] == 'playlist':
                pl_id = current['context']['uri'].split(':')[-1]
                sp.current_user_follow_playlist(pl_id)
                self.update_status("PLAYLIST SAVED")
        except:
            self.update_status("ERR: PL SAVE FAILED")

    # --- ЯДРО ПОИСКА ---
    def start_search_thread(self):
        self.play_btn.configure(state="disabled", text="SEARCHING...")
        thread = threading.Thread(target=self.search_and_play)
        thread.daemon = True
        thread.start()

    def search_and_play(self):
        try:
            raw_bpm = self.current_cadence * 2 if self.current_cadence < 100 else self.current_cadence
            target_bpm = 5 * round(raw_bpm / 5)

            queries = [f'"{target_bpm} BPM" rock', f'"{target_bpm} BPM" workout', f'{target_bpm} BPM']
            selected_playlist = None

            for query in queries:
                self.update_status(f"QUERY: {query}")
                results = sp.search(q=query, type='playlist', limit=10)
                items = results.get('playlists', {}).get('items', [])

                valid_pool = []
                for pl in items:
                    if not pl or not pl.get('name'): continue
                    name = pl['name']
                    nums = [int(s) for s in re.findall(r'\b\d+\b', name)]
                    is_ok = True
                    if len(nums) >= 2 and (max(nums) - min(nums) > 5): is_ok = False
                    if len(nums) == 1 and abs(nums[0] - target_bpm) > 5: is_ok = False
                    if is_ok: valid_pool.append(pl)

                if valid_pool:
                    selected_playlist = random.choice(valid_pool)
                    break

            if selected_playlist:
                devices = sp.devices().get('devices', [])
                if not devices:
                    self.update_status("ERR: NO DEVICE")
                else:
                    device_id = devices[0]['id']
                    total = selected_playlist.get('tracks', {}).get('total', 0)
                    offset = random.randint(0, min(total - 1, 99)) if total > 0 else 0

                    sp.start_playback(device_id=device_id, context_uri=selected_playlist['uri'],
                                      offset={"position": offset})
                    try:
                        sp.shuffle(state=True, device_id=device_id)
                    except:
                        pass

                    # Принудительно очищаем закэшированный URI, чтобы дисплей сразу обновил название нового плейлиста
                    self.current_playlist_uri = None
                    self.update_status("SYNC COMPLETE")
            else:
                self.update_status("NO MATCH FOUND")

        except Exception as e:
            self.update_status("API ERROR")
        finally:
            self.reset_button()


if __name__ == "__main__":
    app = VeloVibeApp()
    app.mainloop()