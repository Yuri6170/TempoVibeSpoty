import csv
import os
import random
import re
import threading
import customtkinter as ctk
import joblib
import spotipy
from dotenv import load_dotenv
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from spotipy.oauth2 import SpotifyOAuth

load_dotenv()

DATASET_FILE = "dataset.csv"
MODEL_FILE = "tempo_model.pkl"

GENRES = [
    "Rock", "Metal", "Phonk", "Hardstyle", "Techno",
    "Industrial", "D&B", "Electronic", "Synthwave", "Hip-Hop"
]
BPMS = list(range(60, 255, 5))

ctk.set_appearance_mode("dark")
BG_COLOR = "#0F0F0F"
PANEL_COLOR = "#1A1A1A"
LCD_BG = "#051205"
TEXT_GREEN = "#00FF41"
TEXT_RED = "#FF3131"
DIM_GREEN = "#004411"
BTN_OFF = "#2A2A2A"


class PlaylistNameTrainer(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("TempoVibe — Fast Playlist Title Trainer")
        self.geometry("620x460")
        self.resizable(False, False)
        self.configure(fg_color=BG_COLOR)

        self.sp = None
        self.queue = []
        self.current_item = None
        self.seen_features = set()
        self.total_samples = 0
        self.is_fetching = False

        self.load_existing_stats()
        self.setup_ui()
        self.bind_shortcuts()
        self.after(150, self.init_spotify_async)

    def build_feature_string(self, target_bpm, genre, playlist_name):
        return f"TARGET_{target_bpm} GENRE_{genre.lower()} | {playlist_name}"

    def load_existing_stats(self):
        if not os.path.exists(DATASET_FILE):
            return
        try:
            with open(DATASET_FILE, mode="r", encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if row.get("features") and row.get("label") in ("0", "1"):
                        self.seen_features.add(row["features"])
                        self.total_samples += 1
        except Exception:
            pass

    def setup_ui(self):
        container = ctk.CTkFrame(self, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=24, pady=24)

        # Верхняя панель параметров запроса
        meta_frame = ctk.CTkFrame(container, fg_color=PANEL_COLOR, corner_radius=0, border_width=1, border_color="#333")
        meta_frame.pack(fill="x", pady=(0, 14))

        self.bpm_label = ctk.CTkLabel(
            meta_frame, text="TARGET: --- BPM",
            font=ctk.CTkFont(family="Courier", size=18, weight="bold"), text_color=TEXT_GREEN
        )
        self.bpm_label.pack(side="left", padx=18, pady=12)

        self.genre_label = ctk.CTkLabel(
            meta_frame, text="GENRE: ---",
            font=ctk.CTkFont(family="Courier", size=18, weight="bold"), text_color="#FFFFFF"
        )
        self.genre_label.pack(side="right", padx=18, pady=12)

        # LCD-экран с названием плейлиста
        lcd_frame = ctk.CTkFrame(container, fg_color=LCD_BG, corner_radius=0, border_width=2, border_color="#333")
        lcd_frame.pack(fill="both", expand=True, pady=(0, 16))

        hint_lbl = ctk.CTkLabel(
            lcd_frame, text="НАЗВАНИЕ ПЛЕЙЛИСТА В SPOTIFY:",
            font=ctk.CTkFont(family="Courier", size=11), text_color="#008822"
        )
        hint_lbl.pack(pady=(16, 4), padx=18, anchor="w")

        self.title_label = ctk.CTkLabel(
            lcd_frame, text="Загрузка кандидатов...",
            font=ctk.CTkFont(size=22, weight="bold"), text_color=TEXT_GREEN,
            wraplength=530, justify="left"
        )
        self.title_label.pack(pady=(4, 16), padx=18, anchor="w", expand=True)

        # Кнопки быстрой оценки
        btn_row = ctk.CTkFrame(container, fg_color="transparent")
        btn_row.pack(fill="x", pady=(0, 12))
        btn_row.grid_columnconfigure((0, 1, 2), weight=1)

        self.bad_btn = ctk.CTkButton(
            btn_row, text="👎 МИМО [← / N]", height=56, corner_radius=0,
            fg_color=BTN_OFF, hover_color="#441111", text_color=TEXT_RED,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=lambda: self.rate_current(0)
        )
        self.bad_btn.grid(row=0, column=0, padx=(0, 6), sticky="ew")

        self.skip_btn = ctk.CTkButton(
            btn_row, text="⏭ ПРОПУСТИТЬ [SPACE]", height=56, corner_radius=0,
            fg_color=BTN_OFF, hover_color="#3A3A3A", text_color="#AAAAAA",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.next_card
        )
        self.skip_btn.grid(row=0, column=1, padx=6, sticky="ew")

        self.good_btn = ctk.CTkButton(
            btn_row, text="👍 ПОДХОДИТ [→ / Y]", height=56, corner_radius=0,
            fg_color=DIM_GREEN, hover_color="#00661A", text_color=TEXT_GREEN,
            border_width=1, border_color=TEXT_GREEN,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=lambda: self.rate_current(1)
        )
        self.good_btn.grid(row=0, column=2, padx=(6, 0), sticky="ew")

        # Статус-бар
        self.status_label = ctk.CTkLabel(
            container, text=f"SYS: БАЗА = {self.total_samples} ПРИМЕРОВ | ПОДКЛЮЧЕНИЕ...",
            font=ctk.CTkFont(family="Courier", size=11), text_color="#777777"
        )
        self.status_label.pack(anchor="w")

    def bind_shortcuts(self):
        self.bind("<Right>", lambda e: self.rate_current(1))
        self.bind("<Key-y>", lambda e: self.rate_current(1))
        self.bind("<Key-Y>", lambda e: self.rate_current(1))
        self.bind("<Key-1>", lambda e: self.rate_current(1))

        self.bind("<Left>", lambda e: self.rate_current(0))
        self.bind("<Key-n>", lambda e: self.rate_current(0))
        self.bind("<Key-N>", lambda e: self.rate_current(0))
        self.bind("<Key-0>", lambda e: self.rate_current(0))

        self.bind("<space>", lambda e: self.next_card())

    def init_spotify_async(self):
        def worker():
            try:
                if not os.getenv("SPOTIPY_CLIENT_ID") or not os.getenv("SPOTIPY_CLIENT_SECRET"):
                    self.set_status("ERR: НЕТ КЛЮЧЕЙ В .ENV")
                    return
                self.sp = spotipy.Spotify(auth_manager=SpotifyOAuth(scope="user-read-private"))
                self.sp.me()
                self.refill_queue_sync()
                self.after(0, self.next_card)
            except Exception as e:
                self.set_status(f"ERR: {str(e)[:40]}")

        threading.Thread(target=worker, daemon=True).start()

    def refill_queue_sync(self):
        if not self.sp or self.is_fetching:
            return
        self.is_fetching = True
        try:
            for _ in range(4):
                target_bpm = random.choice(BPMS)
                genre = random.choice(GENRES)
                query = f"{target_bpm} BPM {genre.lower()}"
                res = self.sp.search(q=query, type="playlist", limit=10, offset=random.randint(0, 10))
                items = res.get("playlists", {}).get("items", [])
                for pl in items:
                    if not pl or not pl.get("name"):
                        continue
                    name = pl["name"].strip()

                    # Отсеиваем очевидный брак (например, 170 BPM при запросе 225 BPM)
                    bpm_nums = [int(s) for s in re.findall(r"\d+", name) if 60 <= int(s) <= 250]
                    if bpm_nums and not any(abs(n - target_bpm) <= 4 for n in bpm_nums):
                        continue

                    feat = self.build_feature_string(target_bpm, genre, name)
                    if feat not in self.seen_features:
                        self.queue.append((target_bpm, genre, name, feat))
            random.shuffle(self.queue)
        except Exception:
            pass
        finally:
            self.is_fetching = False

    def next_card(self):
        if len(self.queue) < 5 and not self.is_fetching:
            threading.Thread(target=self.refill_queue_sync, daemon=True).start()

        if not self.queue:
            self.current_item = None
            self.title_label.configure(text="Подгружаю названия из Spotify...")
            self.after(600, self.next_card)
            return

        self.current_item = self.queue.pop(0)
        bpm, genre, name, _ = self.current_item
        self.bpm_label.configure(text=f"TARGET: {bpm} BPM")
        self.genre_label.configure(text=f"GENRE: {genre.upper()}")
        self.title_label.configure(text=name)
        self.set_status(f"БАЗА: {self.total_samples} ПРИМЕРОВ | КЛАВИШИ: ← (МИМО) / → (ПОДХОДИТ)")

    def rate_current(self, label):
        if not self.current_item:
            return

        _, _, _, feat = self.current_item
        self.seen_features.add(feat)
        self.total_samples += 1

        # Сразу показываем следующую карточку без задержек
        self.next_card()

        def save_and_train():
            file_exists = os.path.exists(DATASET_FILE) and os.path.getsize(DATASET_FILE) > 0
            with open(DATASET_FILE, mode="a", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                if not file_exists:
                    writer.writerow(["features", "label"])
                writer.writerow([feat, label])

            rows = []
            with open(DATASET_FILE, mode="r", encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if row.get("features") and row.get("label") in ("0", "1"):
                        rows.append((row["features"], int(row["label"])))

            labels = [y for _, y in rows]
            if len(rows) >= 6 and len(set(labels)) >= 2:
                pipeline = Pipeline([
                    ("tfidf", TfidfVectorizer(
                        ngram_range=(1, 2),
                        token_pattern=r"(?u)\b\w+\b",
                        lowercase=True
                    )),
                    ("clf", LogisticRegression(max_iter=1000, class_weight="balanced"))
                ])
                pipeline.fit([x for x, _ in rows], labels)
                joblib.dump(pipeline, MODEL_FILE)
                self.set_status(f"БАЗА: {len(rows)} | МОДЕЛЬ ОБУЧЕНА И СОХРАНЕНА В {MODEL_FILE}")

        threading.Thread(target=save_and_train, daemon=True).start()

    def set_status(self, text):
        self.after(0, lambda: self.status_label.configure(text=f"SYS: {text}"))


if __name__ == "__main__":
    app = PlaylistNameTrainer()
    app.mainloop()