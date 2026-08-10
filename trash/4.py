import spotipy
from spotipy.oauth2 import SpotifyOAuth
import re

# ==========================================
# БЛОК 1: НАСТРОЙКИ
# ==========================================
CLIENT_ID = '77e03b014d0b447798d8ac2719b86140'  # <-- Вставь свой ID
CLIENT_SECRET = 'b42241d4d6ae444bb1f5ff056cf84944'  # <-- Вставь свой Secret
REDIRECT_URI = 'http://127.0.0.1:8888/callback'

# Авторизация
sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    redirect_uri=REDIRECT_URI,
    scope="user-read-playback-state user-modify-playback-state"
))


# ==========================================
# БЛОК 2: ЛОГИКА ФИЛЬТРАЦИИ
# ==========================================
def is_playlist_strict_enough(playlist_name, target_bpm):
    numbers = [int(s) for s in re.findall(r'\b\d+\b', playlist_name)]

    if len(numbers) >= 2:
        bpm_range = max(numbers) - min(numbers)
        if bpm_range > 5:
            return False

    if len(numbers) == 1:
        if abs(numbers[0] - target_bpm) > 5:
            return False

    return True


# ==========================================
# БЛОК 3: ОСНОВНАЯ ФУНКЦИЯ ПОИСКА
# ==========================================
def find_and_play_playlist_by_cadence(cadence):
    print(f"\n--- Режим VeloVibe: Каденс {cadence} RPM ---")

    raw_bpm = cadence * 2 if cadence < 100 else cadence
    target_bpm = 5 * round(raw_bpm / 5)
    print(f"Целевой темп: {target_bpm} BPM")

    queries_to_try = [
        f'"{target_bpm} BPM" rock',
        f'"{target_bpm} BPM" workout',
        f'{target_bpm} BPM'
    ]

    best_playlist = None

    for query in queries_to_try:
        print(f"Пытаюсь найти: {query}...")
        results = sp.search(q=query, type='playlist', limit=10)

        if not results['playlists']['items']:
            continue

        for playlist in results['playlists']['items']:
            # ЗАЩИТА ОТ ГРЯЗНЫХ ДАННЫХ (NULL CHECK)
            if not playlist:
                continue

            name = playlist['name']
            print(f"  Проверяю: «{name}»")

            if is_playlist_strict_enough(name, target_bpm):
                best_playlist = playlist
                print(f"  -> Идеально! Берем этот плейлист.")
                break
            else:
                print(f"  -> Отклонено: слишком широкий диапазон темпа.")

        if best_playlist:
            break

    if best_playlist:
        print(f"\nЗАПУСКАЮ: «{best_playlist['name']}»")
        devices = sp.devices()
        if not devices['devices']:
            print("Ошибка: Spotify не запущен!")
            return

        device_id = devices['devices'][0]['id']
        sp.start_playback(device_id=device_id, context_uri=best_playlist['uri'])
        print(">>> Приятной тренировки!")
    else:
        print("\nНе удалось найти подходящий плейлист.")


# ==========================================
# БЛОК 4: ЗАПУСК ТЕСТА
# ==========================================
if __name__ == "__main__":
    find_and_play_playlist_by_cadence(125)