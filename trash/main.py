import os
import spotipy
from spotipy.oauth2 import SpotifyOAuth
import re
import random
import time
from dotenv import load_dotenv

# Загрузка ключей из файла .env
load_dotenv()

# Авторизация
sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
    scope="user-read-playback-state user-modify-playback-state user-library-modify playlist-modify-public playlist-modify-private"
))


def run_velo_vibe(cadence):
    try:
        # Логика BPM (наша проверенная формула)
        raw_bpm = cadence * 2 if cadence < 100 else cadence
        target_bpm = 5 * round(raw_bpm / 5)

        # Chaos Engine: список спортивных тегов
        all_tags = ["workout", "training", "gym", "energy", "power", "fast", "fitness",
                    "cycling", "cardio", "pump", "aggressive", "motivation"]

        # Берем 3 случайных тега
        random_tags = random.sample(all_tags, 3)
        queries = [f"{target_bpm} BPM {tag}" for tag in random_tags]

        pool = []
        print(f"\n[SYS] Ищу ритм для {target_bpm} BPM...")

        for q in queries:
            try:
                # Безопасные лимиты для мобильного API
                res = sp.search(q=q, type='playlist', limit=10, offset=random.randint(0, 10))
                items = res.get('playlists', {}).get('items', [])
                for pl in items:
                    if not pl: continue
                    # Проверка BPM в названии (строгость 4 удара)
                    nums = [int(s) for s in re.findall(r'\b\d+\b', pl['name'])]
                    if (len(nums) >= 2 and max(nums) - min(nums) > 4) or (
                            len(nums) == 1 and abs(nums[0] - target_bpm) > 4):
                        continue
                    if pl not in pool: pool.append(pl)
            except:
                pass

        if pool:
            random.shuffle(pool)
            sel = random.choice(pool)

            # Поиск активного устройства (твоего iPhone)
            devs = sp.devices().get('devices', [])
            if devs:
                did = devs[0]['id']
                total = sel.get('tracks', {}).get('total', 0)

                # Старт со случайной позиции
                start_pos = random.randint(0, min(total - 1, 30)) if total > 0 else 0
                sp.start_playback(device_id=did, context_uri=sel['uri'], offset={"position": start_pos})

                # Принудительный Shuffle
                time.sleep(1.5)
                try:
                    sp.shuffle(state=True, device_id=did)
                except:
                    pass

                print(f"[OK] СИНХРОНИЗАЦИЯ: {sel['name'][:30]}")
            else:
                print("[!] ОШИБКА: Не найдено активное устройство. Открой Spotify на iPhone!")
        else:
            print("[?] Совпадений не найдено. Попробуй еще раз.")

    except Exception as e:
        print(f"[!] ОШИБКА API: {e}")


if __name__ == "__main__":
    print("=== VELOVIBE MOBILE v3.7 ===")
    while True:
        user_input = input("\nВведи каденс (RPM) или 'exit' для выхода: ")
        if user_input.lower() == 'exit':
            break
        try:
            val = int(user_input)
            run_velo_vibe(val)
        except ValueError:
            print("Введите числовое значение!")