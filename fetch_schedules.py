import json
import re
import time
import urllib.request
from datetime import datetime, timezone, timedelta
from bs4 import BeautifulSoup

JST = timezone(timedelta(hours=9))
TODAY = datetime.now(JST)
TODAY_STR = TODAY.strftime("%Y-%m-%d")
TODAY_MD = f"{TODAY.month}/{TODAY.day}"  # 例: "11/26"

# 全30館のIDと検索キーワード（映画.comの東京都劇場一覧から最新URLを自動解決）
THEATER_TARGETS = [
    {"id": "toho_shinjuku", "keys": ["TOHOシネマズ新宿", "TOHOシネマズ 新宿"], "fallback": "https://eiga.com/theater/13/130401/3258/"},
    {"id": "toho_shibuya", "keys": ["TOHOシネマズ渋谷", "TOHOシネマズ 渋谷"], "fallback": "https://eiga.com/theater/13/130301/3075/"},
    {"id": "toho_ikebukuro", "keys": ["TOHOシネマズ池袋", "TOHOシネマズ 池袋"], "fallback": "https://eiga.com/theater/13/130501/3311/"},
    {"id": "toho_hibiya", "keys": ["TOHOシネマズ日比谷", "TOHOシネマズ 日比谷"], "fallback": "https://eiga.com/theater/13/130101/3284/"},
    {"id": "toho_chanter", "keys": ["TOHOシネマズシャンテ", "TOHOシネマズ シャンテ"], "fallback": ""},
    {"id": "toho_roppongi", "keys": ["TOHOシネマズ六本木", "六本木ヒルズ"], "fallback": "https://eiga.com/theater/13/130201/3044/"},
    {"id": "toho_ueno", "keys": ["TOHOシネマズ上野", "TOHOシネマズ 上野"], "fallback": "https://eiga.com/theater/13/130601/3283/"},
    {"id": "toho_nihonbashi", "keys": ["TOHOシネマズ日本橋", "TOHOシネマズ 日本橋"], "fallback": "https://eiga.com/theater/13/130102/3248/"},
    {"id": "shinjuku_piccadilly", "keys": ["新宿ピカデリー"], "fallback": ""},
    {"id": "marunouchi_piccadilly", "keys": ["丸の内ピカデリー"], "fallback": "https://eiga.com/theater/13/130101/3004/"},
    {"id": "wald9", "keys": ["新宿バルト9"], "fallback": "https://eiga.com/theater/13/130401/3079/"},
    {"id": "tjoy_shinagawa", "keys": ["PRINCE品川", "T・ジョイ"], "fallback": ""},
    {"id": "gdcs_ikebukuro", "keys": ["グランドシネマサンシャイン"], "fallback": "https://eiga.com/theater/13/130501/3298/"},
    {"id": "109_premium_shinjuku", "keys": ["109シネマズプレミアム新宿"], "fallback": "https://eiga.com/theater/13/130401/3333/"},
    {"id": "109_futako", "keys": ["109シネマズ二子玉川"], "fallback": ""},
    {"id": "uc_toyosu", "keys": ["ユナイテッド・シネマ豊洲"], "fallback": ""},
    {"id": "theatre_shinjuku", "keys": ["テアトル新宿"], "fallback": "https://eiga.com/theater/13/130401/3072/"},
    {"id": "htc_shibuya", "keys": ["ヒューマントラストシネマ渋谷"], "fallback": "https://eiga.com/theater/13/130301/3064/"},
    {"id": "htc_yurakucho", "keys": ["ヒューマントラストシネマ有楽町"], "fallback": "https://eiga.com/theater/13/130101/3006/"},
    {"id": "cinelibre_ikebukuro", "keys": ["シネ・リーブル池袋"], "fallback": ""},
    {"id": "musashinokan", "keys": ["新宿武蔵野館"], "fallback": "https://eiga.com/theater/13/130401/3073/"},
    {"id": "cinemart_shinjuku", "keys": ["シネマート新宿"], "fallback": "https://eiga.com/theater/13/130401/3076/"},
    {"id": "ks_cinema", "keys": ["K's cinema", "ケイズシネマ"], "fallback": ""},
    {"id": "eurospace", "keys": ["ユーロスペース"], "fallback": ""},
    {"id": "bunkamura", "keys": ["ル・シネマ", "Bunkamura"], "fallback": ""},
    {"id": "cinequinto", "keys": ["シネクイント"], "fallback": "https://eiga.com/theater/13/130301/3299/"},
    {"id": "image_forum", "keys": ["イメージフォーラム"], "fallback": "https://eiga.com/theater/13/130301/3068/"},
    {"id": "ebisu_garden", "keys": ["恵比寿ガーデンシネマ"], "fallback": ""},
    {"id": "humax_ikebukuro", "keys": ["池袋HUMAXシネマズ"], "fallback": "https://eiga.com/theater/13/130501/3095/"},
    {"id": "shin_bungeiza", "keys": ["新文芸坐"], "fallback": ""}
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "ja,en-US;q=0.9,en;q=0.8"
}

TIME_PATTERN = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")

def resolve_tokyo_theater_urls():
    """映画.comの東京都劇場一覧から全劇場の最新URLを自動マッピング"""
    url_map = {}
    try:
        req = urllib.request.Request("https://eiga.com/theater/13/", headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as res:
            html = res.read().decode("utf-8", errors="ignore")
        soup = BeautifulSoup(html, "html.parser")
        for a in soup.select("a[href*='/theater/13/']"):
            href = a.get("href", "")
            name = a.get_text(strip=True).replace(" ", "").replace(" ", "")
            if re.search(r"/theater/13/\d+/\d+/$", href) and name:
                full_url = href if href.startswith("http") else f"https://eiga.com{href}"
                url_map[name] = full_url
    except Exception as e:
        print(f"[WARN] Directory fetch failed: {e}")
    return url_map

def find_url(target, url_map):
    for key in target["keys"]:
        norm_key = key.replace(" ", "").replace(" ", "")
        for name, url in url_map.items():
            if norm_key in name:
                return url
    return target["fallback"]

def fetch_theater_schedule(url):
    if not url:
        return []
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as res:
        html = res.read().decode("utf-8", errors="ignore")

    soup = BeautifulSoup(html, "html.parser")
    shows = []
    seen_pairs = set()

    # 1. JSON-LD構造化データから当日分のみ抽出（最も正確）
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
            items = data if isinstance(data, list) else [data]
            for item in items:
                events = item.get("event", []) if isinstance(item, dict) else []
                if isinstance(events, dict):
                    events = [events]
                for ev in events:
                    work = ev.get("workPresented", {})
                    title = work.get("name") or ev.get("name")
                    start_dt = ev.get("startDate", "")
                    if title and TODAY_STR in start_dt and "T" in start_dt:
                        time_part = start_dt.split("T")[1][:5]
                        hh = int(time_part.split(":")[0])
                        if (title, time_part) not in seen_pairs:
                            seen_pairs.add((title, time_part))
                            shows.append({"title": title, "start": time_part, "isLate": hh >= 20})
        except Exception:
            continue

    if shows:
        return shows

    # 2. DOM構造からの当日分抽出（1作品につき最初の1日分セルのみ取得）
    for heading in soup.select("h2, h3"):
        link = heading.find("a", href=re.compile(r"/movie/"))
        if not link:
            continue
        title = link.get_text(strip=True)
        if not title or len(title) < 2:
            continue

        container = heading.find_parent(["section", "div", "article"]) or heading.parent
        # 最初のスケジュールセル（当日列）に限定して時刻を抽出
        first_cell = container.select_one("td, .schedule-day:first-child, ul") or container
        times = TIME_PATTERN.findall(first_cell.get_text(" ")[:300])

        for hh, mm in times:
            start_str = f"{int(hh):02d}:{mm}"
            if (title, start_str) not in seen_pairs:
                seen_pairs.add((title, start_str))
                shows.append({"title": title, "start": start_str, "isLate": int(hh) >= 20})

    return shows

def main():
    url_map = resolve_tokyo_theater_urls()
    print(f"[INFO] Resolved {len(url_map)} theater URLs in Tokyo")

    output = {
        "updated_at": TODAY.isoformat(),
        "date": TODAY_STR,
        "schedules": {}
    }

    for target in THEATER_TARGETS:
        url = find_url(target, url_map)
        try:
            shows = fetch_theater_schedule(url)
            print(f"[OK] {target['id']}: {len(shows)} shows ({url})")
            output["schedules"][target["id"]] = shows
        except Exception as e:
            print(f"[WARN] Failed {target['id']} ({url}): {e}")
            output["schedules"][target["id"]] = []
        time.sleep(1.0)

    with open("public/schedule.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
