import spotipy
from spotipy.oauth2 import SpotifyOAuth
import re
import customtkinter as ctk
import threading
import random

# =========================================================
# БЛОК 1: НАСТРОЙКИ (ВСТАВЬ СВОИ ДАННЫЕ)
# =========================================================
CLIENT_ID = '77e03b014d0b447798d8ac2719b86140'
CLIENT_SECRET = 'b42241d4d6ae444bb1f5ff056cf84944'
REDIRECT_URI = 'http://127.0.0.1:8888/callback'

# ВАЖНО: Добавили scope user-library-modify
sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    redirect_uri=REDIRECT_URI,
    scope="user-read-playback-state user-modify-playback-state user-library-modify"
))

# =========================================================
# БЛОК 2: ИНТЕРФЕЙС
# =========================================================
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class VeloVibeApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("VeloVibe - Precision Control")
        self.geometry("420x650")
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

        # --- НОВАЯ ПАНЕЛЬ КНОПОК ---
        self.control_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.control_frame.pack(pady=10, padx=40, fill="x")

        # Кнопка СЛЕДУЮЩИЙ ТРЕК
        self.next_btn = ctk.CTkButton(self.control_frame, text="▶▶", width=100, height=45, fg_color="#333333",
                                      command=self.next_track)
        self.next_btn.grid(row=0, column=0, padx=5)

        # Кнопка МНЕ НРАВИТСЯ (Лайк)
        self.like_btn = ctk.CTkButton(self.control_frame, text="❤ LIKE", width=100, height=45, fg_color="#333333",
                                      hover_color="#cc0000", command=self.like_current_track)
        self.like_btn.grid(row=0, column=1, padx=5)

        # Статус-бар
        self.status_label = ctk.CTkLabel(self, text="Готов к работе", font=ctk.CTkFont(size=13), text_color="gray",
                                         wraplength=350)
        self.status_label.pack(pady=(20, 10), side="bottom")

    # --- ЛОГИКА ИНТЕРФЕЙСА ---

    def slider_event(self, value):
        self.current_cadence = int(value)
        self.cadence_display.configure(text=f"{self.current_cadence} RPM")

    def update_status(self, text):
        self.after(0, lambda: self.status_label.configure(text=text))

    def reset_button(self):
        self.after(0, lambda: self.play_btn.configure(state="normal", text="🔥 СМЕНИТЬ ПЛЕЙЛИСТ"))

    # --- УПРАВЛЕНИЕ ПЛЕЕРОМ ---

    def next_track(self):
        try:
            sp.next_track()
            self.update_status("Переход к следующему треку...")
        except Exception as e:
            self.update_status("Ошибка: Не удалось переключить трек")

    def like_current_track(self):
        try:
            current = sp.current_playback()
            if current and current['item']:
                track_id = current['item']['id']
                track_name = current['item']['name']
                sp.current_user_saved_tracks_add([track_id])
                self.update_status(f"Добавлено в Любимое:\n{track_name}")
            else:
                self.update_status("Сначала включи музыку!")
        except Exception:
            self.update_status("Ошибка при добавлении лайка")

    def start_search_thread(self):
        self.play_btn.configure(state="disabled", text="СИНХРОНИЗАЦИЯ...")
        thread = threading.Thread(target=self.search_and_play)
        thread.daemon = True
        thread.start()

    # --- ЯДРО ПОИСКА ---

    def search_and_play(self):
        # Используем блок try...finally для защиты от "замерзания" кнопки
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
            # Этот блок сработает ВСЕГДА, разморозив кнопку
            self.reset_button()


if __name__ == "__main__":
    app = VeloVibeApp()
    app.mainloop()