import json
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from bs4 import BeautifulSoup

JST = timezone(timedelta(hours=9))
NOW = datetime.now(JST)
TARGET_DATES = [(NOW + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7)]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "ja,en-US;q=0.9,en;q=0.8"
}
TIME_PATTERN = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")

TARGET_PREFS = ["13", "14", "11"]
EXCLUDE_KEYWORDS = ["小田原", "箱根", "横須賀", "平塚", "厚木", "海老名", "橋本", "熊谷", "深谷", "本庄", "久喜", "羽生", "秩父", "飯能", "狭山", "入間", "鶴ヶ島", "坂戸", "東松山", "菖蒲", "幸手", "春日部"]
TOHO_NO_LATE_KEYWORDS = ["日比谷", "シャンテ", "新宿", "池袋", "日本橋", "六本木", "渋谷", "上野"]

# 映画.comから公式URLが取れない場合の直接マッピング補完辞書
OFFICIAL_URL_FALLBACK = {
    "TOHOシネマズ新宿": "https://hlo.tohotheater.jp/net/schedule/076/TNPI2000J01.do",
    "TOHOシネマズ渋谷": "https://hlo.tohotheater.jp/net/schedule/043/TNPI2000J01.do",
    "TOHOシネマズ池袋": "https://hlo.tohotheater.jp/net/schedule/084/TNPI2000J01.do",
    "TOHOシネマズ日比谷": "https://hlo.tohotheater.jp/net/schedule/081/TNPI2000J01.do",
    "TOHOシネマズシャンテ": "https://hlo.tohotheater.jp/net/schedule/056/TNPI2000J01.do",
    "TOHOシネマズ六本木ヒルズ": "https://hlo.tohotheater.jp/net/schedule/009/TNPI2000J01.do",
    "TOHOシネマズ上野": "https://hlo.tohotheater.jp/net/schedule/080/TNPI2000J01.do",
    "TOHOシネマズ日本橋": "https://hlo.tohotheater.jp/net/schedule/073/TNPI2000J01.do",
    "TOHOシネマズ錦糸町": "https://hlo.tohotheater.jp/net/schedule/029/TNPI2000J01.do",
    "TOHOシネマズ西新井": "https://hlo.tohotheater.jp/net/schedule/040/TNPI2000J01.do",
    "TOHOシネマズ立川立飛": "https://hlo.tohotheater.jp/net/schedule/085/TNPI2000J01.do",
    "TOHOシネマズ南大沢": "https://hlo.tohotheater.jp/net/schedule/007/TNPI2000J01.do",
    "TOHOシネマズ府中": "https://hlo.tohotheater.jp/net/schedule/012/TNPI2000J01.do",
    "TOHOシネマズららぽーと横浜": "https://hlo.tohotheater.jp/net/schedule/036/TNPI2000J01.do",
    "TOHOシネマズ川崎": "https://hlo.tohotheater.jp/net/schedule/010/TNPI2000J01.do",
    "新宿ピカデリー": "https://www.smt-cinema.com/site/shinjuku/",
    "丸の内ピカデリー": "https://www.smt-cinema.com/site/marunouchi/",
    "MOVIX亀有": "https://www.smt-cinema.com/site/kameari/",
    "MOVIX昭島": "https://www.smt-cinema.com/site/akishima/",
    "MOVIXさいたま": "https://www.smt-cinema.com/site/saitama/",
    "MOVIX川口": "https://www.smt-cinema.com/site/kawaguchi/",
    "新宿バルト9": "https://tjoy.jp/shinjuku_wald9",
    "T・ジョイPRINCE品川": "https://tjoy.jp/tjoy-prince-shinagawa",
    "T・ジョイSEIBU大泉": "https://tjoy.jp/tjoy-seibu-oizumi",
    "T・ジョイ横浜": "https://tjoy.jp/t-joy_yokohama",
    "横浜ブルク13": "https://tjoy.jp/yokohama_burg13",
    "109シネマズプレミアム新宿": "https://109cinemas.net/premiumshinjuku/",
    "109シネマズ二子玉川": "https://109cinemas.net/futakotamagawa/",
    "109シネマズ木場": "https://109cinemas.net/kiba/",
    "109シネマズグランベリーパーク": "https://109cinemas.net/grandberrypark/",
    "109シネマズ川崎": "https://109cinemas.net/kawasaki/",
    "109シネマズ港北": "https://109cinemas.net/kohoku/",
    "109シネマズゆめが丘": "https://109cinemas.net/yumegaoka/",
    "グランドシネマサンシャイン池袋": "https://www.cinemasunshine.co.jp/theater/gdcs/",
    "シネマサンシャイン平和島": "https://www.cinemasunshine.co.jp/theater/heiwajima/",
    "テアトル新宿": "https://ttcg.jp/theatre_shinjuku/",
    "ヒューマントラストシネマ渋谷": "https://ttcg.jp/human_shibuya/",
    "ヒューマントラストシネマ有楽町": "https://ttcg.jp/human_yurakucho/",
    "キネカ大森": "https://ttcg.jp/kineca_omori/",
    "新宿武蔵野館": "https://shinjuku.musashino-k.jp/",
    "シネマート新宿": "https://www.cinemart.co.jp/theater/shinjuku/",
    "K'scinema": "https://www.ks-cinema.com/",
    "ユーロスペース": "http://www.eurospace.co.jp/",
    "Bunkamuraル・シネマ渋谷宮下": "https://www.bunkamura.co.jp/cinema_miyashita/",
    "シネクイント": "https://www.cinequinto.com/shibuya/",
    "ホワイトシネクイント": "https://www.cinequinto.com/white/",
    "シアター・イメージフォーラム": "https://www.imageforum.co.jp/theatre/",
    "恵比寿ガーデンシネマ": "https://www.unitedcinemas.jp/ygc/",
    "池袋HUMAXシネマズ": "https://www.humax-cinema.co.jp/ikebukuro/",
    "新文芸坐": "https://www.shin-bungeiza.com/",
    "アップリンク吉祥寺": "https://joji.uplink.co.jp/",
    "吉祥寺オデヲン": "https://cinemaodeon.jp/",
    "立川シネマシティ": "https://cinemacity.co.jp/",
    "チネチッタ": "https://cinecitta.co.jp/",
    "ポレポレ東中野": "https://pole2.co.jp/",
    "下北沢トリウッド": "https://tollywood.jp/",
    "下高井戸シネマ": "http://www.shimotakaidocinema.com/",
    "早稲田松竹": "https://wasedashochiku.co.jp/",
    "目黒シネマ": "http://www.okura-movie.co.jp/meguro_cinema/now_showing.html",
    "シネマ・チュプキ・タバタ": "https://chupki.jpn.org/",
    "K2": "https://k2-cinema.com/",
    "Stranger": "https://stranger.jp/",
    "Morc阿佐ヶ谷": "https://www.morc-asagaya.com/",
    "ジャック＆ベティ": "https://www.jackandbetty.net/",
    "シネマノヴェチェント": "https://cinema1900.wixsite.com/home"
}

def detect_chain(name):
    n = name.replace(" ", "").replace(" ", "")
    if "109シネマズプレミアム" in n: return "109_prem"
    if "TOHOシネマズ" in n:
        if any(k in n for k in TOHO_NO_LATE_KEYWORDS):
            return "toho_urban"
        return "toho"
    if "ピカデリー" in n or "MOVIX" in n or "東劇" in n: return "smt"
    if "バルト9" in n or "T・ジョイ" in n or "ブルク13" in n: return "tjoy"
    if "シネマサンシャイン" in n: return "sunshine"
    if "109シネマズ" in n: return "109"
    if "ユナイテッド・シネマ" in n or "シネプレックス" in n: return "united"
    if "イオンシネマ" in n: return "aeon"
    if any(k in n for k in ["テアトル新宿", "ヒューマントラストシネマ", "キネカ大森", "角川シネマ有楽町", "シネスイッチ銀座"]): return "tcg"
    if "シネマート" in n: return "cinemart"
    if "武蔵野館" in n or "シネマカリテ" in n: return "musashino"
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
    if "ポレポレ東中野" in n: return "polepole"
    if "トリウッド" in n: return "tollywood"
    if "K2" in n: return "k2"
    if "早稲田松竹" in n or "目黒シネマ" in n or "下高井戸シネマ" in n: return "meigaza"
    return "indie"

def extract_official_url(soup, theater_name, eiga_url):
    norm = theater_name.replace(" ", "").replace(" ", "")
    for key, val in OFFICIAL_URL_FALLBACK.items():
        if key in norm or norm in key:
            return val

    # 映画.comページ内の「公式サイト」外部リンクを探索
    for a in soup.select("a[href^='http']"):
        href = a.get("href", "")
        text = a.get_text(strip=True)
        if "eiga.com" in href or "twitter.com" in href or "x.com" in href or "facebook.com" in href or "instagram.com" in href or "google." in href:
            continue
        if "公式" in text or "ホームページ" in text or "劇場サイト" in text or a.find_parent(string=re.compile("公式|HP")):
            return href
    return eiga_url

def geocode_theater(name, address_hint=""):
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
                for item in data:
                    coords = item.get("geometry", {}).get("coordinates", [])
                    if len(coords) == 2:
                        lng, lat = float(coords[0]), float(coords[1])
                        if 35.2 <= lat <= 36.1 and 139.0 <= lng <= 140.1:
                            return lat, lng
        except Exception:
            pass
        time.sleep(0.25)
    return None, None

def discover_all_theaters():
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
                    "eiga_url": full_url
                }
        except Exception as e:
            print(f"[WARN] Pref {pref} list failed: {e}")
    return list(theaters.values())

def fetch_theater_7days(theater):
    req = urllib.request.Request(theater["eiga_url"], headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as res:
        html = res.read().decode("utf-8", errors="ignore")
    soup = BeautifulSoup(html, "html.parser")

    official_url = extract_official_url(soup, theater["name"], theater["eiga_url"])

    address = ""
    addr_el = soup.select_one("th:-soup-contains('住所') + td, .theater-address, address")
    if addr_el:
        address = addr_el.get_text(strip=True)

    by_date = {d: [] for d in TARGET_DATES}
    seen = set()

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
                    if not title or "T" not in start_dt:
                        continue
                    date_part = start_dt.split("T")[0]
                    if date_part in by_date:
                        time_part = start_dt.split("T")[1][:5]
                        key = (date_part, title, time_part)
                        if key not in seen:
                            seen.add(key)
                            by_date[date_part].append({
                                "title": title,
                                "start": time_part,
                                "isLate": int(time_part.split(":")[0]) >= 20
                            })
        except Exception:
            continue

    if sum(len(v) for v in by_date.values()) == 0:
        for heading in soup.select("h2, h3"):
            link = heading.find("a", href=re.compile(r"/movie/"))
            if not link:
                continue
            title = link.get_text(strip=True)
            if not title or len(title) < 2:
                continue
            container = heading.find_parent(["section", "div", "article"]) or heading.parent
            day_cells = container.select("td, .schedule-day")
            if not day_cells:
                day_cells = [container]
            for idx, cell in enumerate(day_cells[:7]):
                d_str = TARGET_DATES[idx]
                for hh, mm in TIME_PATTERN.findall(cell.get_text(" ")[:300]):
                    t = f"{int(hh):02d}:{mm}"
                    key = (d_str, title, t)
                    if key not in seen:
                        seen.add(key)
                        by_date[d_str].append({
                            "title": title,
                            "start": t,
                            "isLate": int(hh) >= 20
                        })

    return by_date, address, official_url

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
    output_theaters = []
    for th in theaters:
        try:
            by_date, addr, official_url = fetch_theater_7days(th)
            if th["id"] not in geo_cache:
                lat, lng = geocode_theater(th["name"], addr)
                if lat and lng:
                    geo_cache[th["id"]] = {"lat": lat, "lng": lng, "addr": addr}
            coords = geo_cache.get(th["id"])
            if not coords:
                continue

            output_theaters.append({
                "id": th["id"],
                "name": th["name"],
                "chain": th["chain"],
                "url": official_url,
                "addr": coords.get("addr", ""),
                "lat": coords["lat"],
                "lng": coords["lng"],
                "dates": by_date
            })
            print(f"[OK] {th['name']} -> {official_url}")
        except Exception as e:
            print(f"[WARN] Failed {th['name']}: {e}")
        time.sleep(0.7)

    with open(geo_cache_path, "w", encoding="utf-8") as f:
        json.dump(geo_cache, f, ensure_ascii=False, indent=2)

    output = {
        "updated_at": NOW.isoformat(),
        "available_dates": TARGET_DATES,
        "count": len(output_theaters),
        "theaters": output_theaters
    }
    with open("public/schedule.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
