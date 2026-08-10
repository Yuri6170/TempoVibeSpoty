import spotipy
from spotipy.oauth2 import SpotifyOAuth
import re
import customtkinter as ctk
import threading
import random

# =========================================================
# БЛОК 1: НАСТРОЙКИ SPOTIFY (ВСТАВЬ СВОИ ДАННЫЕ)
# =========================================================
CLIENT_ID = '77e03b014d0b447798d8ac2719b86140'  # <-- ТВОЙ CLIENT ID
CLIENT_SECRET = 'b42241d4d6ae444bb1f5ff056cf84944'  # <-- ТВОЙ CLIENT SECRET
REDIRECT_URI = 'http://127.0.0.1:8888/callback'

# Инициализация Spotify (авторизация через браузер при первом запуске)
sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    redirect_uri=REDIRECT_URI,
    scope="user-read-playback-state user-modify-playback-state"
))

# =========================================================
# БЛОК 2: ИНТЕРФЕЙС И ЛОГИКА ПРИЛОЖЕНИЯ
# =========================================================
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class VeloVibeApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Настройки окна
        self.title("VeloVibe - Global Rhythm Engine")
        self.geometry("400x600")
        self.resizable(False, False)

        # Начальное состояние
        self.current_cadence = 85

        # --- ЭЛЕМЕНТЫ ИНТЕРФЕЙСА ---

        # Логотип
        self.title_label = ctk.CTkLabel(self, text="VELOVIBE", font=ctk.CTkFont(size=42, weight="bold"))
        self.title_label.pack(pady=(40, 5))

        self.subtitle_label = ctk.CTkLabel(self, text="BIKE • RUN • CROSSFIT", text_color="#1DB954",
                                           font=ctk.CTkFont(size=12, weight="bold"))
        self.subtitle_label.pack(pady=(0, 20))

        # Дисплей Каденса
        self.cadence_display = ctk.CTkLabel(self, text=f"{self.current_cadence} RPM",
                                            font=ctk.CTkFont(size=70, weight="bold"), text_color="white")
        self.cadence_display.pack(pady=10)

        # Дисплей Целевого BPM
        self.bpm_display = ctk.CTkLabel(self, text=f"Целевая музыка: 170 BPM", font=ctk.CTkFont(size=18),
                                        text_color="gray")
        self.bpm_display.pack(pady=(0, 30))

        # Слайдер (от 60 до 250)
        self.slider = ctk.CTkSlider(self, from_=60, to=250, number_of_steps=190, command=self.slider_event,
                                    button_color="#1DB954", button_hover_color="#1ed760")
        self.slider.set(self.current_cadence)
        self.slider.pack(padx=40, fill="x", pady=10)

        # Кнопка запуска
        self.play_btn = ctk.CTkButton(self, text="🎵 ПОДОБРАТЬ РИТМ", height=60,
                                      font=ctk.CTkFont(size=18, weight="bold"), fg_color="#1DB954",
                                      hover_color="#1ed760", text_color="black", command=self.start_search_thread)
        self.play_btn.pack(pady=40, padx=40, fill="x")

        # Статус-бар
        self.status_label = ctk.CTkLabel(self, text="Готов к тренировке", font=ctk.CTkFont(size=13), text_color="gray",
                                         wraplength=350)
        self.status_label.pack(pady=(10, 20), side="bottom")

    # --- ОБРАБОТКА СОБЫТИЙ ---

    def slider_event(self, value):
        self.current_cadence = int(value)
        self.cadence_display.configure(text=f"{self.current_cadence} RPM")

        # Расчет BPM для отображения
        raw_bpm = self.current_cadence * 2 if self.current_cadence < 100 else self.current_cadence
        target_bpm = 5 * round(raw_bpm / 5)
        self.bpm_display.configure(text=f"Целевая музыка: {target_bpm} BPM")

    def update_status(self, text):
        self.status_label.configure(text=text)
        self.update()

    def start_search_thread(self):
        # Запуск в отдельном потоке, чтобы GUI не "замерзал"
        self.play_btn.configure(state="disabled", text="ПОИСК...")
        thread = threading.Thread(target=self.search_and_play)
        thread.daemon = True
        thread.start()

    # --- ЯДРО АЛГОРИТМА ---

    def search_and_play(self):
        # 1. Расчет темпа
        raw_bpm = self.current_cadence * 2 if self.current_cadence < 100 else self.current_cadence
        target_bpm = 5 * round(raw_bpm / 5)

        # 2. Стратегия поиска (от точного к общему)
        queries = [f'"{target_bpm} BPM" rock', f'"{target_bpm} BPM" workout', f'{target_bpm} BPM']

        selected_playlist = None

        for query in queries:
            self.update_status(f"Ищу в Spotify: {query}...")
            try:
                # Берем сразу 50 результатов для случайного выбора
                results = sp.search(q=query, type='playlist', limit=10)
                items = results.get('playlists', {}).get('items', [])

                if not items:
                    continue

                valid_pool = []  # Бассейн подходящих плейлистов

                for pl in items:
                    if not pl or not pl.get('name'): continue

                    name = pl['name']
                    # Строгий фильтр через регулярные выражения
                    nums = [int(s) for s in re.findall(r'\b\d+\b', name)]

                    is_ok = True
                    if len(nums) >= 2 and (max(nums) - min(nums) > 5): is_ok = False
                    if len(nums) == 1 and abs(nums[0] - target_bpm) > 5: is_ok = False

                    if is_ok:
                        valid_pool.append(pl)

                if valid_pool:
                    # ВЫБИРАЕМ СЛУЧАЙНЫЙ ИЗ ПОДХОДЯЩИХ
                    selected_playlist = random.choice(valid_pool)
                    break
            except Exception as e:
                self.update_status(f"Ошибка сети: {str(e)}")
                break

        # 3. Запуск музыки
        if selected_playlist:
            self.update_status(f"Нашел! Запускаю:\n{selected_playlist['name']}")
            try:
                devices = sp.devices().get('devices', [])
                if not devices:
                    self.update_status("ОШИБКА: Запусти Spotify на устройстве!")
                else:
                    sp.start_playback(device_id=devices[0]['id'], context_uri=selected_playlist['uri'])
                    self.update_status(f"🎶 Сейчас играет: {selected_playlist['name']}")
            except Exception as e:
                self.update_status("Нужен Spotify Premium для управления плеером.")
        else:
            self.update_status("Ничего не нашлось. Попробуй другой каденс.")

        self.play_btn.configure(state="normal", text="🎵 ПОДОБРАТЬ РИТМ")


# Запуск программы
if __name__ == "__main__":
    app = VeloVibeApp()
    app.mainloop()