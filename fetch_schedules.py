import json
import re
import time
import urllib.request
from datetime import datetime, timezone, timedelta
from bs4 import BeautifulSoup

JST = timezone(timedelta(hours=9))
TODAY_STR = datetime.now(JST).strftime("%Y-%m-%d")

THEATER_SOURCES = [
    {"id": "toho_shinjuku", "url": "https://eiga.com/theater/13/130401/3258/"},
    {"id": "toho_shibuya", "url": "https://eiga.com/theater/13/130301/3075/"},
    {"id": "toho_ikebukuro", "url": "https://eiga.com/theater/13/130501/3311/"},
    {"id": "toho_hibiya", "url": "https://eiga.com/theater/13/130101/3284/"},
    {"id": "toho_chanter", "url": "https://eiga.com/theater/13/130101/3007/"},
    {"id": "toho_roppongi", "url": "https://eiga.com/theater/13/130201/3044/"},
    {"id": "toho_ueno", "url": "https://eiga.com/theater/13/130601/3283/"},
    {"id": "toho_nihonbashi", "url": "https://eiga.com/theater/13/130102/3248/"},
    {"id": "shinjuku_piccadilly", "url": "https://eiga.com/theater/13/130401/3078/"},
    {"id": "marunouchi_piccadilly", "url": "https://eiga.com/theater/13/130101/3004/"},
    {"id": "wald9", "url": "https://eiga.com/theater/13/130401/3079/"},
    {"id": "tjoy_shinagawa", "url": "https://eiga.com/theater/13/130202/3050/"},
    {"id": "gdcs_ikebukuro", "url": "https://eiga.com/theater/13/130501/3298/"},
    {"id": "109_premium_shinjuku", "url": "https://eiga.com/theater/13/130401/3333/"},
    {"id": "109_futako", "url": "https://eiga.com/theater/13/130901/3259/"},
    {"id": "uc_toyosu", "url": "https://eiga.com/theater/13/130801/3118/"},
    {"id": "theatre_shinjuku", "url": "https://eiga.com/theater/13/130401/3072/"},
    {"id": "htc_shibuya", "url": "https://eiga.com/theater/13/130301/3064/"},
    {"id": "htc_yurakucho", "url": "https://eiga.com/theater/13/130101/3006/"},
    {"id": "cinelibre_ikebukuro", "url": "https://eiga.com/theater/13/130501/3097/"},
    {"id": "musashinokan", "url": "https://eiga.com/theater/13/130401/3073/"},
    {"id": "cinemart_shinjuku", "url": "https://eiga.com/theater/13/130401/3076/"},
    {"id": "ks_cinema", "url": "https://eiga.com/theater/13/130401/3081/"},
    {"id": "eurospace", "url": "https://eiga.com/theater/13/130301/3066/"},
    {"id": "bunkamura", "url": "https://eiga.com/theater/13/130301/3334/"},
    {"id": "cinequinto", "url": "https://eiga.com/theater/13/130301/3299/"},
    {"id": "image_forum", "url": "https://eiga.com/theater/13/130301/3068/"},
    {"id": "ebisu_garden", "url": "https://eiga.com/theater/13/130302/3070/"},
    {"id": "humax_ikebukuro", "url": "https://eiga.com/theater/13/130501/3095/"},
    {"id": "shin_bungeiza", "url": "https://eiga.com/theater/13/130501/3099/"}
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; CineMapTokyoBot/1.0; +https://cinemap-tokyo.jitianyi872.workers.dev)"
}

TIME_PATTERN = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")

def fetch_theater_schedule(theater):
    req = urllib.request.Request(theater["url"], headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as res:
        html = res.read().decode("utf-8", errors="ignore")

    soup = BeautifulSoup(html, "html.parser")
    shows = []

    # 映画作品リンク (/movie/xxxxx/) を起点に周辺の当日上映時間を抽出
    movie_links = soup.select("a[href*='/movie/']")
    seen_pairs = set()

    for link in movie_links:
        title = link.get_text(strip=True)
        if not title or len(title) < 2 or "作品情報" in title or "レビュー" in title:
            continue

        # 親コンテナ（セクションまたはテーブル行）を遡って当日分の時刻を探す
        container = link.find_parent(["section", "div", "tr", "li"])
        for _ in range(3):
            if container and container.parent and len(container.get_text()) < 150:
                container = container.parent

        if not container:
            continue

        # 最初のスケジュールブロック（当日タブ）内の時刻のみ抽出
        first_day_block = container.select_one("td, .schedule-table, .time-list") or container
        times = TIME_PATTERN.findall(first_day_block.get_text(" "))

        for hh, mm in times:
            start_str = f"{int(hh):02d}:{mm}"
            pair = (title, start_str)
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            shows.append({
                "title": title,
                "start": start_str,
                "isLate": int(hh) >= 20
            })

    return shows

def main():
    output = {
        "updated_at": datetime.now(JST).isoformat(),
        "date": TODAY_STR,
        "schedules": {}
    }

    for theater in THEATER_SOURCES:
        try:
            shows = fetch_theater_schedule(theater)
            print(f"[OK] {theater['id']}: {len(shows)} shows")
            output["schedules"][theater["id"]] = shows
        except Exception as e:
            print(f"[WARN] Failed {theater['id']}: {e}")
            output["schedules"][theater["id"]] = []
        time.sleep(1.2)

    with open("public/schedule.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
