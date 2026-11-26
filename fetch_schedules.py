import json
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from bs4 import BeautifulSoup

JST = timezone(timedelta(hours=9))
TODAY = datetime.now(JST)
TODAY_STR = TODAY.strftime("%Y-%m-%d")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "ja,en-US;q=0.9,en;q=0.8"
}
TIME_PATTERN = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")

# 対象エリア判定（東京都全域、横浜・川崎・湘南近辺、埼玉南部）
TARGET_PREFS = ["13", "14", "11"]
EXCLUDE_KEYWORDS = ["小田原", "箱根", "横須賀", "平塚", "厚木", "海老名", "橋本", "熊谷", "深谷", "本庄", "久喜", "羽生", "秩父", "飯能", "狭山", "入間", "鶴ヶ島", "坂戸", "東松山", "菖蒲", "幸手", "春日部"]

def detect_chain(name):
    n = name.replace(" ", "").replace(" ", "")
    if "109シネマズプレミアム" in n: return "109_prem"
    if "TOHOシネマズ" in n: return "toho"
    if "ピカデリー" in n or "MOVIX" in n or "東劇" in n: return "smt"
    if "バルト9" in n or "T・ジョイ" in n or "ブルク13" in n: return "tjoy"
    if "シネマサンシャイン" in n: return "sunshine"
    if "109シネマズ" in n: return "109"
    if "ユナイテッド・シネマ" in n or "シネプレックス" in n: return "united"
    if "イオンシネマ" in n: return "aeon"
    if any(k in n for k in ["テアトル新宿", "ヒューマントラストシネマ", "シネ・リーブル", "キネカ大森", "新所沢レッツシネパーク"]): return "tcg"
    if "武蔵野館" in n or "シネマカリテ" in n: return "musashino"
    if "シネマート" in n: return "cinemart"
    if "K's" in n or "ケイズシネマ" in n: return "ks"
    if "ユーロスペース" in n: return "euro"
    if "ル・シネマ" in n or "Bunkamura" in n: return "bunkamura"
    if "シネクイント" in n: return "parco"
    if "イメージフォーラム" in n: return "imgforum"
    if "恵比寿ガーデンシネマ" in n: return "ebisu"
    if "HUMAX" in n: return "humax"
    if "新文芸坐" in n: return "bungeiza"
    if "シネマシティ" in n or "シネマ・ツー" in n: return "cinemacity"
    if "アップリンク" in n: return "uplink"
    if "チネチッタ" in n: return "citta"
    if "オデヲン" in n: return "odeza"
    return "indie"  # その他独立系ミニシアター全般

def geocode_theater(name, address_hint=""):
    """国土地理院API（無料・キー不要）で劇場名/住所から緯度経度を取得"""
    queries = [name, address_hint] if address_hint else [name]
    for q in queries:
        if not q:
            continue
        try:
            encoded = urllib.parse.quote(q)
            url = f"https://msearch.gsi.go.jp/address-search/AddressSearch?q={encoded}"
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=10) as res:
                data = json.loads(res.read().decode("utf-8"))
            if data and isinstance(data, list):
                # 関東圏内の座標（緯度35.2〜36.1, 経度139.0〜140.1）を優先
                for item in data:
                    coords = item.get("geometry", {}).get("coordinates", [])
                    if len(coords) == 2:
                        lng, lat = float(coords[0]), float(coords[1])
                        if 35.2 <= lat <= 36.1 and 139.0 <= lng <= 140.1:
                            return lat, lng
        except Exception:
            pass
        time.sleep(0.3)
    return None, None

def discover_all_theaters():
    """東京・神奈川・埼玉の映画.com劇場一覧から該当地域の全館を取得"""
    theaters = {}
    for pref in TARGET_PREFS:
        try:
            req = urllib.request.Request(f"https://eiga.com/theater/{pref}/", headers=HEADERS)
            with urllib.request.urlopen(req, timeout=15) as res:
                html = res.read().decode("utf-8", errors="ignore")
            soup = BeautifulSoup(html, "html.parser")
            for a in soup.select(f"a[href*='/theater/{pref}/']"):
                href = a.get("href", "")
                m = re.search(rf"/theater/{pref}/(\d+)/(\d+)/$", href)
                name = a.get_text(strip=True)
                if not m or not name or len(name) < 2:
                    continue
                if any(ex in name for ex in EXCLUDE_KEYWORDS):
                    continue
                tid = f"t_{pref}_{m.group(2)}"
                full_url = href if href.startswith("http") else f"https://eiga.com{href}"
                theaters[tid] = {
                    "id": tid,
                    "name": name,
                    "pref": pref,
                    "chain": detect_chain(name),
                    "url": full_url
                }
        except Exception as e:
            print(f"[WARN] Pref {pref} list failed: {e}")
    return list(theaters.values())

def fetch_theater_page(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as res:
        html = res.read().decode("utf-8", errors="ignore")
    soup = BeautifulSoup(html, "html.parser")

    # 住所・エリアヒント取得（ジオコーディング補助用）
    address = ""
    addr_el = soup.select_one("th:-soup-contains('住所') + td, .theater-address, address")
    if addr_el:
        address = addr_el.get_text(strip=True)

    shows = []
    seen = set()

    # 1. JSON-LD構造化データから当日分を抽出
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
            items = data if isinstance(data, list) else [data]
            for item in items:
                events = item.get("event", []) if isinstance(item, dict) else []
                if isinstance(events, dict):
                    events = [events]
                for ev in events:
                    title = (ev.get("workPresented") or {}).get("name") or ev.get("name")
                    start_dt = ev.get("startDate", "")
                    if title and TODAY_STR in start_dt and "T" in start_dt:
                        t = start_dt.split("T")[1][:5]
                        if (title, t) not in seen:
                            seen.add((title, t))
                            shows.append({"title": title, "start": t, "isLate": int(t.split(":")[0]) >= 20})
        except Exception:
            continue

    # 2. DOM構造からの当日分抽出（フォールバック）
    if not shows:
        for heading in soup.select("h2, h3"):
            link = heading.find("a", href=re.compile(r"/movie/"))
            if not link:
                continue
            title = link.get_text(strip=True)
            if not title or len(title) < 2:
                continue
            container = heading.find_parent(["section", "div", "article"]) or heading.parent
            first_cell = container.select_one("td, .schedule-day:first-child, ul") or container
            for hh, mm in TIME_PATTERN.findall(first_cell.get_text(" ")[:300]):
                t = f"{int(hh):02d}:{mm}"
                if (title, t) not in seen:
                    seen.add((title, t))
                    shows.append({"title": title, "start": t, "isLate": int(hh) >= 20})

    return shows, address

def main():
    os.makedirs("public", exist_ok=True)
    geo_cache_path = "public/theaters_geo.json"
    geo_cache = {}
    if os.path.exists(geo_cache_path):
        try:
            with open(geo_cache_path, "r", encoding="utf-8") as f:
                geo_cache = json.load(f)
        except Exception:
            geo_cache = {}

    theaters = discover_all_theaters()
    print(f"[INFO] Discovered {len(theaters)} theaters across Tokyo/Kanagawa/Saitama")

    output_theaters = []
    for th in theaters:
        try:
            shows, addr = fetch_theater_page(th["url"])
            # 座標がキャッシュにない場合のみジオコーディング実行
            if th["id"] not in geo_cache:
                lat, lng = geocode_theater(th["name"], addr)
                if lat and lng:
                    geo_cache[th["id"]] = {"lat": lat, "lng": lng, "addr": addr}
            coords = geo_cache.get(th["id"])
            if not coords:
                print(f"[SKIP] No coords for {th['name']}")
                continue

            output_theaters.append({
                "id": th["id"],
                "name": th["name"],
                "chain": th["chain"],
                "url": th["url"],
                "addr": coords.get("addr", ""),
                "lat": coords["lat"],
                "lng": coords["lng"],
                "shows": shows
            })
            print(f"[OK] {th['name']} ({th['chain']}): {len(shows)} shows")
        except Exception as e:
            print(f"[WARN] Failed {th['name']}: {e}")
        time.sleep(0.7)

    with open(geo_cache_path, "w", encoding="utf-8") as f:
        json.dump(geo_cache, f, ensure_ascii=False, indent=2)

    output = {
        "updated_at": TODAY.isoformat(),
        "date": TODAY_STR,
        "count": len(output_theaters),
        "theaters": output_theaters
    }
    with open("public/schedule.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
