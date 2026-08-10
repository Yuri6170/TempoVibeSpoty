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
    scope="user-read-playback-state user-modify-playback-state user-library-modify playlist-modify-public playlist-modify-private user-library-read"
))

# =========================================================
# БЛОК 2: ИНТЕРФЕЙС И ПАЛИТРА
# =========================================================
ctk.set_appearance_mode("dark")
BG_COLOR, PANEL_COLOR, LCD_BG = "#0F0F0F", "#1A1A1A", "#051205"
TEXT_GREEN, TEXT_RED, BTN_OFF = "#00FF41", "#FF3131", "#2A2A2A"


class VeloVibeApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("VeloVibe v3.9 - Visual Feedback")
        self.geometry("620x880")
        self.resizable(True, True)  # Адаптивное окно включено
        self.configure(fg_color=BG_COLOR)

        self.bind("<F11>", self.toggle_fullscreen)
        self.bind("<Escape>", self.exit_fullscreen)

        self.current_cadence = 85
        self.last_track_id = None
        self.genre_states = {
            "Rock": 0, "Metal": 0, "Phonk": 0, "Hardstyle": 0, "Techno": 0,
            "Industrial": 0, "D&B": 0, "Electronic": 0, "Synthwave": 0, "Hip-Hop": 0
        }
        self.genre_buttons = {}

        # Главный контейнер
        self.main_container = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.pack(fill="both", expand=True, padx=20, pady=20)

        # Дисплей
        self.display_frame = ctk.CTkFrame(self.main_container, fg_color=LCD_BG, border_width=2, border_color="#333",
                                          corner_radius=0)
        self.display_frame.pack(pady=(0, 10), fill="x")

        self.track_label = ctk.CTkLabel(self.display_frame, text="TRK: ---", font=ctk.CTkFont(size=16, weight="bold"),
                                        text_color=TEXT_GREEN)
        self.track_label.pack(pady=(15, 2), padx=15, anchor="w")
        self.artist_label = ctk.CTkLabel(self.display_frame, text="ART: ---", font=ctk.CTkFont(size=13),
                                         text_color=TEXT_GREEN)
        self.artist_label.pack(pady=2, padx=15, anchor="w")
        self.playlist_label = ctk.CTkLabel(self.display_frame, text="PL: ---", font=ctk.CTkFont(size=11),
                                           text_color="#008822")
        self.playlist_label.pack(pady=(2, 15), padx=15, anchor="w")

        # Матрица жанров
        self.genre_frame = ctk.CTkFrame(self.main_container, fg_color=PANEL_COLOR, corner_radius=0, border_width=1,
                                        border_color="#222")
        self.genre_frame.pack(pady=10, fill="both", expand=True)
        self.grid_frame = ctk.CTkFrame(self.genre_frame, fg_color="transparent")
        self.grid_frame.place(relx=0.5, rely=0.5, anchor="center")

        for i, genre in enumerate(self.genre_states.keys()):
            row, col = i // 5, i % 5
            btn = ctk.CTkButton(self.grid_frame, text=genre.upper(), width=100, height=35, corner_radius=0,
                                fg_color=BTN_OFF, text_color="#666", font=ctk.CTkFont(size=9, weight="bold"),
                                command=lambda g=genre: self.toggle_genre(g))
            btn.grid(row=row, column=col, padx=3, pady=3)
            self.genre_buttons[genre] = btn

        # Управление
        self.tempo_frame = ctk.CTkFrame(self.main_container, fg_color=PANEL_COLOR, corner_radius=0)
        self.tempo_frame.pack(pady=10, fill="x")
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

        # Кнопки Плеера
        self.control_panel = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.control_panel.pack(pady=10, fill="x")
        self.control_panel.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)

        self.prev_btn = ctk.CTkButton(self.control_panel, text="|<", width=60, height=45, corner_radius=0,
                                      fg_color=BTN_OFF, command=self.prev_track)
        self.prev_btn.grid(row=0, column=0, padx=2, sticky="ew")
        self.pause_btn = ctk.CTkButton(self.control_panel, text="|| / >", width=80, height=45, corner_radius=0,
                                       fg_color=BTN_OFF, command=self.toggle_pause)
        self.pause_btn.grid(row=0, column=1, padx=2, columnspan=2, sticky="ew")
        self.next_btn = ctk.CTkButton(self.control_panel, text=">|", width=60, height=45, corner_radius=0,
                                      fg_color=BTN_OFF, command=self.next_track)
        self.next_btn.grid(row=0, column=3, padx=2, sticky="ew")

        # Кнопка ЛАЙК с индикацией
        self.like_btn = ctk.CTkButton(self.control_panel, text="❤", width=45, height=45, corner_radius=0,
                                      fg_color=BTN_OFF, text_color="#666", hover_color="#cc0000",
                                      command=self.like_current_track)
        self.like_btn.grid(row=0, column=4, padx=(5, 0), sticky="ew")

        self.save_pl_btn = ctk.CTkButton(self.main_container, text="⭐ SAVE PLAYLIST TO LIBRARY", height=40,
                                         corner_radius=0, fg_color=BTN_OFF, hover_color="#e6b800",
                                         font=ctk.CTkFont(size=11, weight="bold"), command=self.save_current_playlist)
        self.save_pl_btn.pack(pady=(10, 0), fill="x")

        self.status_label = ctk.CTkLabel(self, text="SYS: READY | F11: FULLSCREEN",
                                         font=ctk.CTkFont(family="Courier", size=11), text_color="#555")
        self.status_label.pack(pady=5, side="bottom")

        self.start_monitoring_thread()

    def toggle_fullscreen(self, event=None):
        is_full = self.attributes("-fullscreen")
        self.attributes("-fullscreen", not is_full)

    def exit_fullscreen(self, event=None):
        self.attributes("-fullscreen", False)

    def start_monitoring_thread(self):
        threading.Thread(target=self.monitor_playback, daemon=True).start()

    def monitor_playback(self):
        while True:
            try:
                current = sp.current_playback()
                if current and current.get('item'):
                    track_id = current['item']['id']
                    track_name = current['item']['name']
                    artist_name = current['item']['artists'][0]['name']

                    # Если трек сменился — обновляем тексты и проверяем лайк
                    if track_id != self.last_track_id:
                        is_liked = sp.current_user_saved_tracks_contains([track_id])[0]
                        self.after(0, lambda: self.update_ui_track_info(track_name, artist_name, is_liked))
                        self.last_track_id = track_id

                    ctx = current.get('context')
                    if ctx and ctx['type'] == 'playlist':
                        info = sp.playlist(ctx['uri'].split(':')[-1], fields="name")
                        self.after(0, lambda: self.playlist_label.configure(text=f"PL: {info['name'][:45]}"))
            except:
                pass
            time.sleep(5)

    def update_ui_track_info(self, track, artist, liked):
        self.track_label.configure(text=f"TRK: {track[:35]}")
        self.artist_label.configure(text=f"ART: {artist[:40]}")
        # Красный "светодиод" лайка
        self.like_btn.configure(fg_color=TEXT_RED if liked else BTN_OFF, text_color="white" if liked else "#666")

    def like_current_track(self):
        try:
            cur = sp.current_playback()
            if cur and cur.get('item'):
                track_id = cur['item']['id']
                # Проверяем, не лайкнут ли уже (защита от лишних действий)
                if not sp.current_user_saved_tracks_contains([track_id])[0]:
                    sp.current_user_saved_tracks_add([track_id])
                    self.like_btn.configure(fg_color=TEXT_RED, text_color="white")
                    self.update_status("ADDED TO LIKED")
                else:
                    self.update_status("ALREADY IN LIKED")
        except:
            self.update_status("LIKE FAILED")

    def toggle_genre(self, genre):
        self.genre_states[genre] = 1 if self.genre_states[genre] == 0 else 0
        self.genre_buttons[genre].configure(fg_color="#004411" if self.genre_states[genre] == 1 else BTN_OFF,
                                            text_color=TEXT_GREEN if self.genre_states[genre] == 1 else "#666")

    def slider_event(self, value):
        self.current_cadence = int(value)
        self.cadence_display.configure(text=f"{self.current_cadence} RPM")

    def update_status(self, text):
        self.after(0, lambda: self.status_label.configure(text=f"SYS: {text.upper()}"))

    def toggle_pause(self):
        try:
            cur = sp.current_playback()
            if cur and cur.get('is_playing'):
                sp.pause_playback()
            else:
                sp.start_playback()
        except:
            pass

    def prev_track(self):
        try:
            sp.previous_track()
        except:
            pass

    def next_track(self):
        try:
            sp.next_track()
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
            # Математическая логика субдивизии для музыкантов:
            # При каденсе < 100 RPM мы удваиваем BPM музыки для попадания в каждый импульс ноги.
            raw_bpm = self.current_cadence * 2 if self.current_cadence < 100 else self.current_cadence
            target_bpm = 5 * round(raw_bpm / 5)

            includes = [g for g, s in self.genre_states.items() if s == 1]
            queries = [f"{target_bpm} BPM {g.lower()}" for g in includes] if includes else [f"{target_bpm} BPM workout"]

            pool = []
            for q in queries:
                res = sp.search(q=q, type='playlist', limit=10, offset=random.randint(0, 10))
                items = res.get('playlists', {}).get('items', [])
                for pl in items:
                    if pl and pl not in pool: pool.append(pl)

            if pool:
                sel = random.choice(pool)
                devs = sp.devices().get('devices', [])
                if devs:
                    sp.start_playback(device_id=devs[0]['id'], context_uri=sel['uri'],
                                      offset={"position": random.randint(0, 10)})
                    time.sleep(1.5)
                    try:
                        sp.shuffle(state=True)
                    except:
                        pass
                    self.update_status(f"SYNC: {sel['name'][:20]}")
                else:
                    self.update_status("ERR: NO DEVICE")
        except:
            self.update_status("API ERROR")
        finally:
            self.after(0, lambda: self.play_btn.configure(state="normal", text="⚡ SYNC RHYTHM"))


if __name__ == "__main__":
    VeloVibeApp().mainloop()