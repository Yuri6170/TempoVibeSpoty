# БЛОК 1: Импорты

import spotipy
from spotipy.oauth2 import SpotifyOAuth

# БЛОК 2: Настройки авторизации
CLIENT_ID = '77e03b014d0b447798d8ac2719b86140'  # <-- Вставь свой ID
CLIENT_SECRET = 'b42241d4d6ae444bb1f5ff056cf84944'  # <-- Вставь свой Secret
REDIRECT_URI = 'http://127.0.0.1:8888/callback'

sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    redirect_uri=REDIRECT_URI,
    scope="user-read-playback-state user-modify-playback-state"
))


# БЛОК 3: Наша новая функция (полностью заменяет старую)
def find_and_play_playlist_by_cadence(cadence):
    print(f"\n--- Режим VeloVibe: Каденс {cadence} RPM ---")

    raw_bpm = cadence * 2 if cadence < 100 else cadence
    target_bpm = 5 * round(raw_bpm / 5)
    print(f"Целевой темп: {target_bpm} BPM")

    # Создаем список "резервных" запросов от самого точного к самому широкому
    queries_to_try = [
        f"{target_bpm} BPM rock",
        f"{target_bpm} BPM workout",
        f"{target_bpm} BPM"
    ]

    best_playlist = None

    # Цикл поиска: пробуем запросы по очереди
    for query in queries_to_try:
        print(f"Пытаюсь найти: '{query}'...")
        results = sp.search(q=query, type='playlist', limit=1)

        if results['playlists']['items']:
            best_playlist = results['playlists']['items'][0]
            print(f"-> Успех! Нашел по запросу '{query}'")
            break  # Музыка найдена, прерываем цикл поиска!

    # Если после всех попыток мы нашли плейлист — включаем его
    if best_playlist:
        print(f"Запускаю подборку: «{best_playlist['name']}»")
        devices = sp.devices()

        if not devices['devices']:
            print("Ошибка: Плеер Spotify не активен. Включи его!")
            return

        device_id = devices['devices'][0]['id']
        sp.start_playback(device_id=device_id, context_uri=best_playlist['uri'])
        print(">>> Музыка играет!")
    else:
        print("Невероятно, но для этого темпа вообще нет плейлистов. Попробуй сбросить каденс.")


# БЛОК 4: Запуск программы
# ТЕСТ: Проверяем наш сложный темп 170
find_and_play_playlist_by_cadence(125)