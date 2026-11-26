import json
import time
import urllib.request
from datetime import datetime, timezone, timedelta
from bs4 import BeautifulSoup

JST = timezone(timedelta(hours=9))
TODAY_STR = datetime.now(JST).strftime("%Y-%m-%d")

THEATER_SOURCES = [
    {"id": "toho_shinjuku", "url": "https://eiga.com/theater/13/130401/3258/"},
    {"id": "shinjuku_piccadilly", "url": "https://eiga.com/theater/13/130401/3078/"},
    {"id": "wald9", "url": "https://eiga.com/theater/13/130401/3079/"},
    {"id": "theatre_shinjuku", "url": "https://eiga.com/theater/13/130401/3072/"},
    {"id": "musashinokan", "url": "https://eiga.com/theater/13/130401/3073/"}
]

HEADERS = {
    "User-Agent": "CineMapTokyoBot/1.0 (+https://cinemap-tokyo.pages.dev)"
}

def fetch_theater_schedule(theater):
    req = urllib.request.Request(theater["url"], headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as res:
        html = res.read().decode("utf-8", errors="ignore")
    
    soup = BeautifulSoup(html, "html.parser")
    shows = []

    for movie_block in soup.select(".theater-movie-item"):
        title_el = movie_block.select_one(".movie-title")
        if not title_el:
            continue
        title = title_el.get_text(strip=True)

        for time_el in movie_block.select(".showtime-start"):
            start_str = time_el.get_text(strip=True)
            try:
                hour = int(start_str.split(":")[0])
                is_late = hour >= 20
            except ValueError:
                is_late = False

            shows.append({
                "title": title,
                "start": start_str,
                "isLate": is_late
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
            output["schedules"][theater["id"]] = fetch_theater_schedule(theater)
        except Exception as e:
            print(f"[WARN] Failed {theater['id']}: {e}")
            output["schedules"][theater["id"]] = []
        time.sleep(1.5)

    with open("public/schedule.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()