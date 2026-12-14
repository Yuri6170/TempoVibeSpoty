import csv
import os
import random
import joblib
import spotipy
from dotenv import load_dotenv
from spotipy.oauth2 import SpotifyOAuth
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

load_dotenv()

DATASET_FILE = "dataset.csv"
MODEL_FILE = "tempo_model.pkl"

GENRES = [
    "Rock", "Metal", "Phonk", "Hardstyle", "Techno",
    "Industrial", "D&B", "Electronic", "Synthwave", "Hip-Hop"
]
BPMS = list(range(60, 255, 5))


def init_spotify():
    if not os.getenv("SPOTIPY_CLIENT_ID") or not os.getenv("SPOTIPY_CLIENT_SECRET"):
        raise RuntimeError("В файле .env не найдены SPOTIPY_CLIENT_ID или SPOTIPY_CLIENT_SECRET")

    return spotipy.Spotify(auth_manager=SpotifyOAuth(
        scope="user-read-private"
    ))


def load_dataset():
    rows = []
    if not os.path.exists(DATASET_FILE):
        return rows
    with open(DATASET_FILE, mode="r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("features") and row.get("label") in ("0", "1"):
                rows.append((row["features"], int(row["label"])))
    return rows


def append_sample(features_text, label):
    file_exists = os.path.exists(DATASET_FILE) and os.path.getsize(DATASET_FILE) > 0
    with open(DATASET_FILE, mode="a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["features", "label"])
        writer.writerow([features_text, label])


def build_feature_string(target_bpm, genre, playlist_name):
    return f"TARGET_{target_bpm} GENRE_{genre.lower()} | {playlist_name}"


def train_and_save_model():
    data = load_dataset()
    if len(data) < 10:
        print(f"\n[!] Пока собрано только {len(data)} примеров. Нужно минимум 10 (лучше 40+) для обучения.")
        return

    labels = [y for _, y in data]
    if len(set(labels)) < 2:
        print("\n[!] В выборке должны быть И подходящие (y), И неподходящие (n) примеры.")
        return

    X = [x for x, _ in data]
    y = labels

    pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(
            ngram_range=(1, 2),
            token_pattern=r"(?u)\b\w+\b",
            lowercase=True
        )),
        ("clf", LogisticRegression(max_iter=1000, class_weight="balanced"))
    ])

    pipeline.fit(X, y)
    joblib.dump(pipeline, MODEL_FILE)
    print(f"\n[OK] Модель обучена на {len(data)} примерах и сохранена в '{MODEL_FILE}'!")


def run_trainer():
    sp = init_spotify()
    existing = load_dataset()
    seen_features = {x for x, _ in existing}
    print(f"=== TEMPOVIBE ML TRAINER (уже в базе: {len(existing)} примеров) ===")
    print("Управление: [y] подходит | [n] не подходит | [s] пропустить | [q] сохранить и выйти\n")

    session_added = 0
    while True:
        target_bpm = random.choice(BPMS)
        genre = random.choice(GENRES)
        query = f"{target_bpm} BPM {genre.lower()}"

        try:
            res = sp.search(q=query, type="playlist", limit=10, offset=random.randint(0, 10))
            items = res.get("playlists", {}).get("items", [])
        except Exception as e:
            print(f"[ERR] Ошибка запроса к Spotify: {e}")
            break

        random.shuffle(items)
        stop_all = False

        for pl in items:
            if not pl or not pl.get("name"):
                continue
            name = pl["name"].strip()
            feat = build_feature_string(target_bpm, genre, name)
            if feat in seen_features:
                continue

            print(f"Темп: {target_bpm} BPM | Жанр: {genre:<10} | Плейлист: \"{name}\"")
            while True:
                ans = input("Подходит? (y/n/s/q): ").strip().lower()
                if ans in ("y", "n", "s", "q"):
                    break

            if ans == "q":
                stop_all = True
                break
            if ans == "s":
                continue

            label = 1 if ans == "y" else 0
            append_sample(feat, label)
            seen_features.add(feat)
            session_added += 1

        if stop_all:
            break

    print(f"\nЗа сессию добавлено новых примеров: {session_added}")
    train_and_save_model()


if __name__ == "__main__":
    run_trainer()