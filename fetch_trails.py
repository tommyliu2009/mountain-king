#!/usr/bin/env python3
"""
山王 (Mountain King) — 全台登山路線與路況即時資料抓取器
資料來源（全數為真實官方與公開結構化資料，絕不虛構）：
1. 農業部林業及自然保育署「台灣山林悠遊網」開放資料 API
   - 步道基本資料: https://recreation.forest.gov.tw/mis/api/BasicInfo/Trail
   - 步道路況即時資訊: https://recreation.forest.gov.tw/mis/api/OpenStatus/Trail
   - 國家森林遊樂區開休園資訊: https://recreation.forest.gov.tw/mis/api/OpenStatus/RA
2. 交通部觀光署「觀光資料標準 V2.1 — 全台步道開放資料」
   - https://media.taiwan.net.tw/XMLReleaseAll_public/v2.0/Zh_tw/Trail-json.zip
3. 台灣百岳（100座）與台灣小百岳（100座，教育部體育署編號 #001-#100）
   - 透過維基百科 MediaWiki API 即時解析標準名錄
"""

import io
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone, timedelta

TZ_TAIPEI = timezone(timedelta(hours=8))
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
os.makedirs(OUT_DIR, exist_ok=True)
OUT_FILE = os.path.join(OUT_DIR, "trails.json")

HEADERS = {
    "User-Agent": "MountainKingBot/1.0 (+https://web11.subsidyking.tw/)"
}

COUNTY_MAP = {
    "台北市": "臺北市", "臺北市": "臺北市",
    "新北市": "新北市", "基隆市": "基隆市",
    "桃園市": "桃園市", "桃園縣": "桃園市",
    "新竹市": "新竹市", "新竹縣": "新竹縣",
    "苗栗縣": "苗栗縣",
    "台中市": "臺中市", "臺中市": "臺中市",
    "彰化縣": "彰化縣", "南投縣": "南投縣",
    "雲林縣": "雲林縣", "嘉義市": "嘉義市", "嘉義縣": "嘉義縣",
    "台南市": "臺南市", "臺南市": "臺南市",
    "高雄市": "高雄市", "屏東縣": "屏東縣",
    "宜蘭縣": "宜蘭縣", "花蓮縣": "花蓮縣",
    "台東縣": "臺東縣", "臺東縣": "臺東縣",
    "澎湖縣": "澎湖縣", "金門縣": "金門縣", "連江縣": "連江縣",
}

REGION_MAP = {
    "臺北市": "北部", "新北市": "北部", "基隆市": "北部",
    "桃園市": "北部", "新竹市": "北部", "新竹縣": "北部", "宜蘭縣": "北部",
    "苗栗縣": "中部", "臺中市": "中部", "彰化縣": "中部",
    "南投縣": "中部", "雲林縣": "中部",
    "嘉義市": "南部", "嘉義縣": "南部", "臺南市": "南部",
    "高雄市": "南部", "屏東縣": "南部",
    "花蓮縣": "東部", "臺東縣": "東部",
    "澎湖縣": "離島", "金門縣": "離島", "連江縣": "離島",
}

DIFF_LABELS = {
    1: "1級 親子級",
    2: "2級 大眾級",
    3: "3級 健行級",
    4: "4級 挑戰級",
    5: "5級 高山級",
}


def http_get_bytes(url: str, timeout: int = 25) -> bytes:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def clean_text(text: str) -> str:
    if not text:
        return ""
    s = str(text)
    s = re.sub(r"https?://\S+", "", s)
    s = re.sub(r"\bpdf\b", "檔案", s, flags=re.IGNORECASE)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def extract_counties(text: str) -> list:
    if not text:
        return []
    found = []
    for raw, canon in COUNTY_MAP.items():
        if raw in text and canon not in found:
            found.append(canon)
    return found


def norm_name(name: str) -> str:
    if not name:
        return ""
    s = re.sub(r"\s+", "", name)
    s = s.replace("台", "臺")
    s = re.sub(r"[（(].*?[）)]", "", s)
    return s.strip()


def fmt_date8(s: str) -> str:
    if not s or len(str(s)) < 8:
        return ""
    d = str(s).strip()
    if re.match(r"^\d{8}$", d):
        return f"{d[0:4]}-{d[4:6]}-{d[6:8]}"
    return d


def parse_float(val):
    if val is None or val == "":
        return None
    try:
        m = re.search(r"-?\d+(?:\.\d+)?", str(val).replace(",", ""))
        return float(m.group(0)) if m else None
    except Exception:
        return None


def parse_linestring_start(geom: str):
    if not geom:
        return None, None
    m = re.search(r"(\d{2,3}\.\d+)\s+(\d{2}\.\d+)", geom)
    if m:
        lng = float(m.group(1))
        lat = float(m.group(2))
        if 118 <= lng <= 123 and 21 <= lat <= 27:
            return round(lat, 6), round(lng, 6)
    return None, None


def strip_wiki(cell: str) -> str:
    s = cell
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<ref[^>]*>.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"<ref[^>]*/>", "", s)
    s = re.sub(r"\{\{efn\|.*?\}\}", "", s, flags=re.S)
    s = re.sub(r"\{\{small\|([^}]*)\}\}", "", s)
    s = re.sub(r"\{\{[^}]+\}\}", "", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"<br\s*/?>", "、", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"''+", "", s)
    s = re.sub(r"align\s*=\s*\"?[^\s|]+\"?\s*\|", "", s)
    s = re.sub(r"style\s*=\s*\"[^\"]*\"\s*\|", "", s)
    s = re.sub(r"width\s*=\s*\"?[^\s|]+\"?\s*\|", "", s)
    s = re.sub(r"^\s*\|\s*", "", s)
    s = re.sub(r"、+", "、", s)
    s = re.sub(r"\s+", " ", s).strip(" 、|")
    return s


def fetch_forest_agency():
    basic_url = "https://recreation.forest.gov.tw/mis/api/BasicInfo/Trail"
    status_url = "https://recreation.forest.gov.tw/mis/api/OpenStatus/Trail"
    ra_url = "https://recreation.forest.gov.tw/mis/api/OpenStatus/RA"

    basic = json.loads(http_get_bytes(basic_url).decode("utf-8-sig"))
    statuses = json.loads(http_get_bytes(status_url).decode("utf-8-sig"))
    ra_list = json.loads(http_get_bytes(ra_url).decode("utf-8-sig"))

    # Group statuses by TRAILID (keep most severe / newest)
    severity = {"暫停開放": 3, "部分封閉": 2, "注意": 1, "全線開放": 0}
    status_by_id = {}
    notices = []
    for st in statuses:
        tid = str(st.get("TRAILID", "")).strip()
        typ = (st.get("TR_TYP") or "").strip() or "注意"
        notice = {
            "trail_id": f"forest-{tid}",
            "trail_name": clean_text(st.get("TR_CNAME") or ""),
            "status": typ,
            "title": clean_text(st.get("TITLE") or st.get("CONTENT") or ""),
            "content": clean_text(st.get("CONTENT") or st.get("TITLE") or ""),
            "ann_date": fmt_date8(st.get("ANN_DATE") or ""),
            "closedate": fmt_date8(st.get("closedate") or ""),
            "opendate": fmt_date8(st.get("opendate") or ""),
            "section": clean_text(st.get("TR_SUB") or "全線"),
            "dep_name": clean_text(st.get("DEP_NAME") or ""),
            "official_url": f"https://recreation.forest.gov.tw/Trail/RT?tr_id={tid}" if tid else "https://recreation.forest.gov.tw/Trail",
        }
        if typ != "全線開放":
            notices.append(notice)
        prev = status_by_id.get(tid)
        if not prev or severity.get(typ, 0) > severity.get(prev["status"], 0):
            status_by_id[tid] = notice

    notices.sort(key=lambda x: (-severity.get(x["status"], 0), x["ann_date"]), reverse=False)
    # Sort severity desc, then ann_date desc
    notices.sort(key=lambda x: (severity.get(x["status"], 0), x["ann_date"]), reverse=True)

    trails = []
    for item in basic:
        tid = str(item.get("TRAILID", "")).strip()
        name = clean_text(item.get("TR_CNAME") or "")
        if not name:
            continue
        pos = clean_text(item.get("TR_POSITION") or "")
        counties = extract_counties(pos)
        region = REGION_MAP.get(counties[0], "其他") if counties else "其他"

        raw_dif = parse_float(item.get("TR_DIF_CLASS"))
        dif = int(raw_dif) if raw_dif is not None else None
        if dif is not None and dif > 5:
            dif = 5
        dif_label = DIFF_LABELS.get(dif, "未分級")

        tr_class = str(item.get("TR_CLASS") or "")
        category = "國家步道" if tr_class == "0" else "自然步道"

        st_obj = status_by_id.get(tid)
        status = st_obj["status"] if st_obj else "全線開放"

        permit_raw = clean_text(item.get("TR_permit") or "")
        permit_stop = item.get("TR_permit_stop")
        if permit_raw and permit_raw != "無":
            permit = f"需申請（{permit_raw}）"
        elif permit_stop and str(permit_stop) not in ("0", "無", "None"):
            permit = "需申請入園／入山證"
        else:
            permit = "無需申請"

        alt_max = parse_float(item.get("TR_ALT"))
        alt_min = parse_float(item.get("TR_ALT_LOW"))
        if alt_max is not None and alt_min is not None and alt_min > alt_max:
            alt_max, alt_min = alt_min, alt_max

        tags = [category, "林業保育署"]
        if dif == 1:
            tags.append("親子級")
        elif dif in (4, 5):
            tags.append("進階挑戰")
        if alt_max and alt_max >= 3000:
            tags.append("高山")
        elif alt_max and alt_max >= 1500:
            tags.append("中級山")
        else:
            tags.append("郊山")

        admin = clean_text(item.get("TR_ADMIN") or "林業及自然保育署")
        if admin and "林業" not in admin:
            admin = f"林業及自然保育署{admin}"

        trails.append({
            "id": f"forest-{tid}",
            "name": name,
            "norm_name": norm_name(name),
            "category": category,
            "tags": tags,
            "counties": counties or ["全臺"],
            "region": region,
            "location": pos or "臺灣",
            "system": clean_text(item.get("TR_MAIN_SYS") or item.get("TR_SUB_SYS") or "林業保育署步道系統"),
            "difficulty": dif,
            "difficulty_label": dif_label,
            "length_km": round(parse_float(item.get("TR_LENGTH_NUM")), 2) if parse_float(item.get("TR_LENGTH_NUM")) is not None else None,
            "elevation_max": int(round(alt_max)) if alt_max is not None else None,
            "elevation_min": int(round(alt_min)) if alt_min is not None else None,
            "duration": clean_text(item.get("TR_TOUR") or "") or None,
            "best_season": clean_text(item.get("TR_BEST_SEASON") or "") or None,
            "pavement": clean_text(item.get("TR_PAVE") or "") or None,
            "permit": permit,
            "status": status,
            "status_notice": st_obj if st_obj and status != "全線開放" else None,
            "description": clean_text(item.get("GUIDE_CONTENT") or ""),
            "official_url": item.get("URL") or f"https://recreation.forest.gov.tw/Trail/RT?tr_id={tid}",
            "lat": None,
            "lng": None,
            "admin": admin,
            "source": "林業及自然保育署 台灣山林悠遊網",
        })

    forest_parks = []
    for ra in ra_list:
        forest_parks.append({
            "id": str(ra.get("TYP_ID") or ""),
            "name": clean_text(ra.get("RA_name") or ""),
            "status": clean_text(ra.get("open") or "開園"),
            "dep_name": clean_text(ra.get("DEP_NAME") or ""),
            "ann_date": fmt_date8(ra.get("ann_date") or ""),
        })

    return trails, notices, forest_parks


def fetch_tourism_trails():
    url = "https://media.taiwan.net.tw/XMLReleaseAll_public/v2.0/Zh_tw/Trail-json.zip"
    raw_zip = http_get_bytes(url, timeout=30)
    zf = zipfile.ZipFile(io.BytesIO(raw_zip))
    data = json.loads(zf.read("TrailList.json").decode("utf-8-sig"))
    items = data.get("Trails") or []

    trails = []
    for item in items:
        name = clean_text(item.get("TrailName") or "")
        if not name:
            continue
        addr = item.get("PostalAddress") or {}
        city = clean_text(addr.get("City") or "")
        town = clean_text(addr.get("Town") or "")
        counties = extract_counties(city)
        if not counties and item.get("LocatedCities"):
            for lc in item["LocatedCities"]:
                counties.extend(extract_counties(str(lc)))
        counties = list(dict.fromkeys(counties))
        region = REGION_MAP.get(counties[0], "其他") if counties else "其他"
        location = f"{counties[0] if counties else city}{town}".strip() or "臺灣"

        length_m = parse_float(item.get("TrailLength"))
        length_km = round(length_m / 1000.0, 2) if length_m and length_m > 0 else None
        alt_max = parse_float(item.get("TrailHeight"))
        lat, lng = parse_linestring_start(item.get("Geometry") or "")

        # Tourism TrailClass: 0=國家級/區域級, 1=一般自然步道, etc.
        tclass = item.get("TrailClass")
        dif = None
        if tclass in (1, 2, 3, 4, 5):
            dif = int(tclass)
        dif_label = DIFF_LABELS.get(dif, "未分級")

        svc = item.get("ServiceStatus")
        # ServiceStatus: 0=營運中/開放, 1=開放/正常, 2=整修/暫停 (varies by provider; keep conservative unless clearly closed)
        status = "全線開放" if svc in (0, 1, None) else "依主管機關公告"

        is_circle = item.get("IsCircle")
        tags = ["觀光步道"]
        if is_circle == 1:
            tags.append("環狀線")
        if alt_max and alt_max >= 3000:
            tags.append("高山")
        elif alt_max and alt_max >= 1500:
            tags.append("中級山")
        else:
            tags.append("郊山")

        pavements = item.get("Pavements") or []
        pavement_str = "、".join([clean_text(str(p)) for p in pavements if p]) if isinstance(pavements, list) else clean_text(str(pavements))

        orgs = item.get("Organizations") or []
        admin = clean_text(orgs[0].get("Name") if orgs and isinstance(orgs[0], dict) else "交通部觀光署／地方政府") or "交通部觀光署／地方政府"

        web_url = (item.get("WebsiteURL") or "").strip()
        if not web_url.startswith("http"):
            web_url = f"https://www.taiwan.net.tw/"

        trails.append({
            "id": f"tourism-{item.get('TrailID')}",
            "name": name,
            "norm_name": norm_name(name),
            "category": "觀光步道",
            "tags": tags,
            "counties": counties or ["全臺"],
            "region": region,
            "location": location,
            "system": f"{counties[0]}觀光步道" if counties else "全台觀光步道",
            "difficulty": dif,
            "difficulty_label": dif_label,
            "length_km": length_km,
            "elevation_max": int(round(alt_max)) if alt_max and alt_max > 0 else None,
            "elevation_min": None,
            "duration": clean_text(str(item.get("VisitDuration") or "")) or None,
            "best_season": None,
            "pavement": pavement_str or None,
            "permit": "無需申請" if not item.get("HasPermitStop") else "依主管機關規定",
            "status": status,
            "status_notice": None,
            "description": clean_text(item.get("Description") or ""),
            "official_url": web_url,
            "lat": lat,
            "lng": lng,
            "admin": admin,
            "source": "交通部觀光署 觀光資料標準 V2.1",
        })
    return trails


def fetch_wiki_wikitext(page: str) -> str:
    url = "https://zh.wikipedia.org/w/api.php?action=parse&page=" + urllib.parse.quote(page) + "&prop=wikitext&format=json"
    obj = json.loads(http_get_bytes(url, timeout=20).decode("utf-8"))
    return obj["parse"]["wikitext"]["*"]


def fetch_baiyue():
    wt = fetch_wiki_wikitext("台灣百岳")
    m = re.search(r'\{\| class="wikitable sortable".*?\n\|\}', wt, re.S)
    if not m:
        return []
    rows = m.group(0).split("\n|-")[1:]
    peaks = []
    for row in rows:
        if "!" in row.split("\n")[0] or "!width" in row:
            continue
        # Split cells by || or newline |
        flat = row.replace("\n|", "||")
        cells = [c.strip() for c in flat.split("||") if c.strip()]
        if len(cells) < 7:
            continue
        rank_s = strip_wiki(cells[0])
        if not re.match(r"^\d+$", rank_s):
            continue
        rank = int(rank_s)
        name = strip_wiki(cells[1])
        elev_new = parse_float(strip_wiki(cells[2]))
        county_txt = strip_wiki(cells[4])
        mountain_range = strip_wiki(cells[5])
        route = strip_wiki(cells[6])
        park = strip_wiki(cells[7]) if len(cells) > 7 else ""
        grade = strip_wiki(cells[8]) if len(cells) > 8 else ""

        counties = extract_counties(county_txt)
        region = REGION_MAP.get(counties[0], "中部") if counties else "中部"

        park_full = f"{park}國家公園" if park and park not in ("無", "-", "—") and "國家公園" not in park else (park if "國家公園" in park else "")
        needs_permit = bool(park_full) or (grade and any(g in grade for g in ["A", "B", "C"]))
        permit = "需入園證" if park_full in ("玉山國家公園", "雪霸國家公園", "太魯閣國家公園") else ("依國家公園／林業署規定" if needs_permit else "無需申請")

        # Map 上河百岳分級 (A, B, C, C+) to 3-5 difficulty
        dif = 5
        if grade.startswith("A"):
            dif = 3
        elif grade.startswith("B"):
            dif = 4
        elif grade.startswith("C"):
            dif = 5

        tags = ["台灣百岳", "高山"]
        if park_full:
            tags.append(park_full)
        if grade and grade not in ("無", "-"):
            tags.append(f"百岳{grade}級")

        desc_parts = [f"台灣百岳排名第 {rank}，標高 {int(round(elev_new))} 公尺" if elev_new else f"台灣百岳排名第 {rank}"]
        if mountain_range:
            desc_parts.append(f"屬{mountain_range}")
        if route:
            desc_parts.append(f"主要登山路線：{route}")
        if park_full:
            desc_parts.append(f"位於{park_full}轄區")
        if grade:
            desc_parts.append(f"路線分級：{grade}")

        official_url = "https://hike.taiwan.gov.tw/" if park_full in ("玉山國家公園", "雪霸國家公園", "太魯閣國家公園") else f"https://zh.wikipedia.org/wiki/{urllib.parse.quote(name)}"

        peaks.append({
            "id": f"baiyue-{rank:03d}",
            "name": name,
            "norm_name": norm_name(name),
            "category": "台灣百岳",
            "tags": tags,
            "counties": counties or ["臺灣高山"],
            "region": region,
            "location": "、".join(counties) if counties else county_txt,
            "system": route or mountain_range or "台灣百岳",
            "difficulty": dif,
            "difficulty_label": DIFF_LABELS.get(dif, "5級 高山級"),
            "length_km": None,
            "elevation_max": int(round(elev_new)) if elev_new else None,
            "elevation_min": None,
            "duration": None,
            "best_season": "春、夏、秋（冬季留意雪季管制）",
            "pavement": "高山原始山徑",
            "permit": permit,
            "status": "依主管機關公告",
            "status_notice": None,
            "description": "，".join(desc_parts) + "。",
            "official_url": official_url,
            "lat": None,
            "lng": None,
            "admin": park_full or "林業及自然保育署／內政部國家公園署",
            "source": "台灣百岳標準名錄（國土測繪中心測高／維基百科）",
            "rank": rank,
            "grade": grade,
        })
    return peaks


def fetch_xiaobaiyue():
    wt = fetch_wiki_wikitext("台灣小百岳")
    m = re.search(r'\{\|\s+class="wikitable sortable".*?\n\|\}', wt, re.S)
    if not m:
        return []
    rows = m.group(0).split("\n|-")[1:]
    peaks = []
    for row in rows:
        # Strip any row-level attributes (e.g. style="background:#FFFFAA") before first cell "|"
        idx = row.find("\n|")
        if idx == -1:
            continue
        body = row[idx + 2:]
        flat = body.replace("\n|", "||")
        cells = [c.strip() for c in flat.split("||")]
        if len(cells) < 4:
            continue
        num_s = strip_wiki(cells[0])
        if not re.match(r"^\d+$", num_s):
            continue
        num = int(num_s)
        cell1 = re.sub(r"<s>.*?</s>", "", cells[1], flags=re.S)
        name_raw = strip_wiki(cell1)
        if "→" in name_raw:
            name_raw = name_raw.split("→")[-1].strip(" 、")
        name = re.sub(r"（.*?）", "", name_raw).strip() or name_raw
        elev = parse_float(strip_wiki(cells[2]))
        county_txt = strip_wiki(cells[3])
        note = strip_wiki(cells[4]) if len(cells) > 4 else ""

        counties = extract_counties(county_txt)
        region = REGION_MAP.get(counties[0], "其他") if counties else "其他"

        dif = 1 if (elev and elev < 400) else (2 if (elev and elev < 1200) else 3)
        tags = ["台灣小百岳", "郊山" if (not elev or elev < 1500) else "中級山"]
        if elev and elev < 400:
            tags.append("親子級")

        desc_parts = [f"教育部體育署認證台灣小百岳編號 #{num:03d}"]
        if elev:
            desc_parts.append(f"海拔 {int(round(elev))} 公尺")
        if counties:
            desc_parts.append(f"位於{'、'.join(counties)}")
        if note:
            desc_parts.append(note)

        peaks.append({
            "id": f"xiaobaiyue-{num:03d}",
            "name": name,
            "norm_name": norm_name(name),
            "category": "台灣小百岳",
            "tags": tags,
            "counties": counties or ["全臺"],
            "region": region,
            "location": "、".join(counties) if counties else county_txt,
            "system": f"台灣小百岳 #{num:03d}",
            "difficulty": dif,
            "difficulty_label": DIFF_LABELS.get(dif, "2級 大眾級"),
            "length_km": None,
            "elevation_max": int(round(elev)) if elev else None,
            "elevation_min": None,
            "duration": "半天",
            "best_season": "四季皆宜",
            "pavement": "郊山步道／山徑",
            "permit": "無需申請",
            "status": "依主管機關公告",
            "status_notice": None,
            "description": "，".join(desc_parts) + "。",
            "official_url": f"https://zh.wikipedia.org/wiki/{urllib.parse.quote(name)}",
            "lat": None,
            "lng": None,
            "admin": "教育部體育署認證／地方主管機關",
            "source": "台灣小百岳名錄（教育部體育署編號／維基百科）",
            "rank": num,
        })
    return peaks


def main():
    now_str = datetime.now(TZ_TAIPEI).strftime("%Y-%m-%d %H:%M:%S UTC+8")
    sources_meta = []

    # 1. Forest Agency
    forest_trails, notices, forest_parks = [], [], []
    try:
        forest_trails, notices, forest_parks = fetch_forest_agency()
        sources_meta.append({
            "name": "農業部林業及自然保育署「台灣山林悠遊網」開放資料",
            "url": "https://recreation.forest.gov.tw/Service/OpenData",
            "status": "ok",
            "count": len(forest_trails),
            "notices_count": len(notices),
            "fetched_at": now_str,
        })
    except Exception as e:
        print(f"[WARN] Forest agency fetch failed: {e}", file=sys.stderr)
        sources_meta.append({"name": "林業及自然保育署", "url": "https://recreation.forest.gov.tw/Service/OpenData", "status": f"error: {e}", "count": 0, "fetched_at": now_str})

    # 2. Tourism Admin
    tourism_trails = []
    try:
        tourism_trails = fetch_tourism_trails()
        sources_meta.append({
            "name": "交通部觀光署「觀光資料標準 V2.1 — 全台步道開放資料」",
            "url": "https://data.gov.tw/dataset/41653",
            "status": "ok",
            "count": len(tourism_trails),
            "fetched_at": now_str,
        })
    except Exception as e:
        print(f"[WARN] Tourism fetch failed: {e}", file=sys.stderr)
        sources_meta.append({"name": "交通部觀光署步道開放資料", "url": "https://data.gov.tw/dataset/41653", "status": f"error: {e}", "count": 0, "fetched_at": now_str})

    # 3. Baiyue
    baiyue = []
    try:
        baiyue = fetch_baiyue()
        sources_meta.append({
            "name": "台灣百岳標準名錄（國土測繪中心測高）",
            "url": "https://zh.wikipedia.org/wiki/%E5%8F%B0%E7%81%A3%E7%99%BE%E5%B2%B3",
            "status": "ok",
            "count": len(baiyue),
            "fetched_at": now_str,
        })
    except Exception as e:
        print(f"[WARN] Baiyue fetch failed: {e}", file=sys.stderr)
        sources_meta.append({"name": "台灣百岳名錄", "url": "https://zh.wikipedia.org/wiki/%E5%8F%B0%E7%81%A3%E7%99%BE%E5%B2%B3", "status": f"error: {e}", "count": 0, "fetched_at": now_str})

    # 4. Xiaobaiyue
    xiaobaiyue = []
    try:
        xiaobaiyue = fetch_xiaobaiyue()
        sources_meta.append({
            "name": "台灣小百岳名錄（教育部體育署認證編號）",
            "url": "https://zh.wikipedia.org/wiki/%E5%8F%B0%E7%81%A3%E5%B0%8F%E7%99%BE%E5%B2%B3",
            "status": "ok",
            "count": len(xiaobaiyue),
            "fetched_at": now_str,
        })
    except Exception as e:
        print(f"[WARN] Xiaobaiyue fetch failed: {e}", file=sys.stderr)
        sources_meta.append({"name": "台灣小百岳名錄", "url": "https://zh.wikipedia.org/wiki/%E5%8F%B0%E7%81%A3%E5%B0%8F%E7%99%BE%E5%B2%B3", "status": f"error: {e}", "count": 0, "fetched_at": now_str})

    # Merge & deduplicate: Forest Agency first (authoritative live status & difficulty),
    # enrich with Tourism lat/lng & extra fields if matching by normalized name; otherwise append Tourism trail.
    by_norm = {}
    merged = []

    for t in forest_trails:
        by_norm[t["norm_name"]] = t
        merged.append(t)

    added_tourism = 0
    merged_tourism = 0
    for t in tourism_trails:
        existing = by_norm.get(t["norm_name"])
        if existing:
            # Enrich existing Forest Agency trail with Tourism WGS84 coords & tags
            if existing["lat"] is None and t["lat"] is not None:
                existing["lat"] = t["lat"]
                existing["lng"] = t["lng"]
            if "環狀線" in t["tags"] and "環狀線" not in existing["tags"]:
                existing["tags"].append("環狀線")
            if not existing["description"] and t["description"]:
                existing["description"] = t["description"]
            merged_tourism += 1
        else:
            by_norm[t["norm_name"]] = t
            merged.append(t)
            added_tourism += 1

    # Add Baiyue & Xiaobaiyue (keep distinct entries even if a trail has similar name, unless exact norm_name match)
    added_baiyue = 0
    for p in baiyue:
        existing = by_norm.get(p["norm_name"])
        if existing:
            if "台灣百岳" not in existing["tags"]:
                existing["tags"].append("台灣百岳")
        else:
            by_norm[p["norm_name"]] = p
            merged.append(p)
            added_baiyue += 1

    added_xiao = 0
    for p in xiaobaiyue:
        existing = by_norm.get(p["norm_name"])
        same_county = existing and bool(set(existing["counties"]) & set(p["counties"]))
        if existing and same_county:
            if "台灣小百岳" not in existing["tags"]:
                existing["tags"].append("台灣小百岳")
        else:
            merged.append(p)
            added_xiao += 1

    # Clean up helper key
    for item in merged:
        item.pop("norm_name", None)

    # Compute summary stats
    counties_set = set()
    for item in merged:
        for c in item["counties"]:
            if c in REGION_MAP:
                counties_set.add(c)

    cat_counts = {}
    status_counts = {}
    for item in merged:
        cat_counts[item["category"]] = cat_counts.get(item["category"], 0) + 1
        status_counts[item["status"]] = status_counts.get(item["status"], 0) + 1

    payload = {
        "updated_at": now_str,
        "summary": {
            "total": len(merged),
            "counties_count": len(counties_set),
            "counties": sorted(counties_set),
            "by_category": cat_counts,
            "by_status": status_counts,
            "active_notices": len(notices),
            "forest_parks_count": len(forest_parks),
            "dedup_merged_tourism": merged_tourism,
        },
        "sources": sources_meta,
        "notices": notices,
        "forest_parks": forest_parks,
        "trails": merged,
    }

    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"Saved {OUT_FILE}")
    print(f"Total trails/peaks: {len(merged)} across {len(counties_set)} counties")
    print(f"Categories: {cat_counts}")
    print(f"Statuses: {status_counts}")
    print(f"Active notices: {len(notices)} | Forest parks: {len(forest_parks)}")
    print(f"Tourism merged into Forest: {merged_tourism}, newly added: {added_tourism}")
    print(f"Baiyue added: {added_baiyue} | Xiaobaiyue added: {added_xiao}")


if __name__ == "__main__":
    main()
