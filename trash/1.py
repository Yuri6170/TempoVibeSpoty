import spotipy
from spotipy.oauth2 import SpotifyOAuth

CLIENT_ID = '77e03b014d0b447798d8ac2719b86140'
CLIENT_SECRET = 'b42241d4d6ae444bb1f5ff056cf84944'
REDIRECT_URI = 'http://127.0.0.1:8888/callback'

sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    redirect_uri=REDIRECT_URI,
    scope="user-read-playback-state user-modify-playback-state"
))


def find_and_play_playlist_by_cadence(cadence):
    print(f"\n--- Режим VeloVibe: Каденс {cadence} RPM ---")

    # 1. Вычисляем темп (умножаем на 2, если крутим медленно)
    raw_bpm = cadence * 2 if cadence < 100 else cadence

    # 2. Округляем до ближайших 5 ударов (164 -> 165, 162 -> 160)
    # Люди обычно называют плейлисты круглыми числами
    target_bpm = 5 * round(raw_bpm / 5)
    print(f"Целевой темп для поиска: {target_bpm} BPM")

    # 3. Формируем запрос для Spotify (Ищем плейлисты)
    genre = "rock"  # Можно поменять на workout, techno и т.д.
    search_query = f"{target_bpm} BPM {genre}"
    print(f"Ищу подборки по запросу: '{search_query}'...")

    results = sp.search(q=search_query, type='playlist', limit=3)

    # Проверяем, нашлись ли плейлисты
    if results['playlists']['items']:
        # Берем самый популярный/первый плейлист из списка
        best_playlist = results['playlists']['items'][0]
        print(f"Успех! Нашел плейлист: «{best_playlist['name']}»")

        # Запрашиваем активные устройства
        devices = sp.devices()
        if not devices['devices']:
            print("Ошибка: Открой Spotify и включи любую песню для старта!")
            return

        device_id = devices['devices'][0]['id']

        # 4. Даем команду плееру запустить этот плейлист!
        # context_uri используется специально для запуска альбомов и плейлистов
        sp.start_playback(device_id=device_id, context_uri=best_playlist['uri'])
        print(">>> Плейлист успешно запущен!")
    else:
        print("К сожалению, подборки с таким названием не найдено.")


# ТЕСТ: Задаем каденс
find_and_play_playlist_by_cadence(100)