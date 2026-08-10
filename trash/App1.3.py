import spotipy
from spotipy.oauth2 import SpotifyOAuth
import re
import customtkinter as ctk
import threading
import random

# =========================================================
# БЛОК 1: НАСТРОЙКИ (ВСТАВЬ СВОИ ДАННЫЕ)
# =========================================================
CLIENT_ID = '77e03b014d0b447798d8ac2719b86140'  # <-- ВСТАВЬ СВОЙ ID
CLIENT_SECRET = 'b42241d4d6ae444bb1f5ff056cf84944'  # <-- ВСТАВЬ СВОЙ SECRET
REDIRECT_URI = 'http://127.0.0.1:8888/callback'

# ВАЖНО: Добавлены права для сохранения плейлистов (playlist-modify)
sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    redirect_uri=REDIRECT_URI,
    scope="user-read-playback-state user-modify-playback-state user-library-modify playlist-modify-public playlist-modify-private"
))

# =========================================================
# БЛОК 2: ИНТЕРФЕЙС
# =========================================================
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class VeloVibeApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("VeloVibe - Ultimate Control")
        self.geometry("420x720")  # Увеличили высоту для новых кнопок
        self.resizable(False, False)

        self.current_cadence = 85

        # Заголовки
        self.title_label = ctk.CTkLabel(self, text="VELOVIBE", font=ctk.CTkFont(size=42, weight="bold"))
        self.title_label.pack(pady=(30, 5))

        self.cadence_display = ctk.CTkLabel(self, text=f"{self.current_cadence} RPM",
                                            font=ctk.CTkFont(size=70, weight="bold"))
        self.cadence_display.pack(pady=10)

        # Слайдер
        self.slider = ctk.CTkSlider(self, from_=60, to=250, number_of_steps=190, command=self.slider_event,
                                    button_color="#1DB954")
        self.slider.set(self.current_cadence)
        self.slider.pack(padx=40, fill="x", pady=10)

        # Главная кнопка ПОИСК
        self.play_btn = ctk.CTkButton(self, text="🔥 СМЕНИТЬ ПЛЕЙЛИСТ", height=55,
                                      font=ctk.CTkFont(size=18, weight="bold"), fg_color="#1DB954", text_color="black",
                                      command=self.start_search_thread)
        self.play_btn.pack(pady=20, padx=40, fill="x")

        # --- ПОЛНАЯ ПАНЕЛЬ УПРАВЛЕНИЯ ПЛЕЕРОМ ---
        self.control_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.control_frame.pack(pady=5, padx=20, fill="x")
        self.control_frame.grid_columnconfigure((0, 1, 2), weight=1)  # Центрируем кнопки

        # Ряд 1: Навигация (Предыдущий, Пауза/Плей, Следующий)
        self.prev_btn = ctk.CTkButton(self.control_frame, text="⏮", width=60, height=45, fg_color="#333333",
                                      command=self.prev_track)
        self.prev_btn.grid(row=0, column=0, padx=5, pady=5)

        self.pause_btn = ctk.CTkButton(self.control_frame, text="⏯ ПАУЗА", width=120, height=45, fg_color="#333333",
                                       command=self.toggle_pause)
        self.pause_btn.grid(row=0, column=1, padx=5, pady=5)

        self.next_btn = ctk.CTkButton(self.control_frame, text="⏭", width=60, height=45, fg_color="#333333",
                                      command=self.next_track)
        self.next_btn.grid(row=0, column=2, padx=5, pady=5)

        # Ряд 2: Сохранение (Песня, Плейлист)
        self.like_song_btn = ctk.CTkButton(self.control_frame, text="❤ ПЕСНЮ", height=45, fg_color="#333333",
                                           hover_color="#cc0000", command=self.like_current_track)
        self.like_song_btn.grid(row=1, column=0, columnspan=2, padx=5, pady=5, sticky="ew")

        self.save_pl_btn = ctk.CTkButton(self.control_frame, text="⭐ ПЛЕЙЛИСТ", height=45, fg_color="#333333",
                                         hover_color="#e6b800", command=self.save_current_playlist)
        self.save_pl_btn.grid(row=1, column=2, columnspan=2, padx=5, pady=5, sticky="ew")

        # Статус-бар
        self.status_label = ctk.CTkLabel(self, text="Готов к работе", font=ctk.CTkFont(size=13), text_color="gray",
                                         wraplength=350)
        self.status_label.pack(pady=(15, 10), side="bottom")

    # --- ЛОГИКА ИНТЕРФЕЙСА ---

    def slider_event(self, value):
        self.current_cadence = int(value)
        self.cadence_display.configure(text=f"{self.current_cadence} RPM")

    def update_status(self, text):
        self.after(0, lambda: self.status_label.configure(text=text))

    def reset_button(self):
        self.after(0, lambda: self.play_btn.configure(state="normal", text="🔥 СМЕНИТЬ ПЛЕЙЛИСТ"))

    # --- УПРАВЛЕНИЕ ПЛЕЕРОМ И СОХРАНЕНИЕМ ---

    def prev_track(self):
        try:
            sp.previous_track()
            self.update_status("⏮ В начало / Предыдущий трек")
        except Exception:
            self.update_status("Ошибка: Не удалось переключить назад")

    def next_track(self):
        try:
            sp.next_track()
            self.update_status("⏭ Следующий трек")
        except Exception:
            self.update_status("Ошибка: Не удалось переключить вперед")

    def toggle_pause(self):
        try:
            current = sp.current_playback()
            if current and current.get('is_playing'):
                sp.pause_playback()
                self.update_status("⏸ Музыка на паузе")
            else:
                sp.start_playback()
                self.update_status("▶ Воспроизведение продолжено")
        except Exception:
            self.update_status("Ошибка: Не удалось изменить статус паузы")

    def like_current_track(self):
        try:
            current = sp.current_playback()
            if current and current.get('item'):
                track_id = current['item']['id']
                track_name = current['item']['name']
                sp.current_user_saved_tracks_add([track_id])
                self.update_status(f"❤ Сохранено: {track_name}")
            else:
                self.update_status("Ошибка: Сначала включи музыку!")
        except Exception:
            self.update_status("Ошибка при добавлении песни в любимое")

    def save_current_playlist(self):
        try:
            current = sp.current_playback()
            # Проверяем, играет ли сейчас именно плейлист (а не альбом или отдельный трек)
            if current and current.get('context') and current['context']['type'] == 'playlist':
                playlist_uri = current['context']['uri']
                # Извлекаем ID плейлиста из URI (формат spotify:playlist:id)
                playlist_id = playlist_uri.split(':')[-1]

                # Команда "подписаться" на плейлист сохраняет его в медиатеку
                sp.current_user_follow_playlist(playlist_id)
                self.update_status("⭐ Плейлист успешно сохранен в твою библиотеку!")
            else:
                self.update_status("Ошибка: Сейчас играет не плейлист")
        except Exception as e:
            self.update_status("Ошибка при сохранении плейлиста")
            print(f"Ошибка: {e}")

    # --- ЯДРО ПОИСКА ---

    def start_search_thread(self):
        self.play_btn.configure(state="disabled", text="СИНХРОНИЗАЦИЯ...")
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
                self.update_status(f"Поиск ритма: {query}...")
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
                    self.update_status("ОШИБКА: Запусти Spotify!")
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

                    self.update_status(f"🎶 Новый плейлист:\n{selected_playlist['name']}")
            else:
                self.update_status("Ничего не нашлось для этого темпа.")

        except Exception as e:
            print(f"Критическая ошибка: {e}")
            self.update_status("Сбой API. Попробуй еще раз.")

        finally:
            self.reset_button()


if __name__ == "__main__":
    app = VeloVibeApp()
    app.mainloop()