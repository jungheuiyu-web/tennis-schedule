#!/usr/bin/env python3
"""Refresh 2027 KATO/KTA public schedule facts into data.json.

Polite identified fetches of publicly posted tournament lists and요강 only.
kato.kr robots.txt allows all user-agents. The site agreement has no
explicit anti-crawl clause; copyright stays with KATO, so this script
stores only schedule facts and keeps official links. kortennis.or.kr
robots.txt is not a disallow file (it returns an HTML error page).
Do not fetch member-only or personal data. 2026 snapshots stay in-repo
and are not re-crawled daily.

Icheon (이천시 관내) events live only in data/local_events.json.
Global/pro events live only in data/global_events.json. This script
never reads or writes those files, and it will not copy regional or
global events into data.json. National events are tagged scope=전국.
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.request
from copy import deepcopy
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

UA = (
    "KorandSlam/1.0 "
    "(+https://github.com/jungheuiyu-web/tennis-schedule; "
    "public tennis schedule refresher)"
)
KATO_LIST_2027 = "https://kato.kr/openList/2027"
KATO_GAME = "https://kato.kr/openGame/{id}"
KTA_LIST = "https://www.kortennis.or.kr/cmpt/92/cmptList.do"
TZ = ZoneInfo("Asia/Seoul")
SLEEP_S = 1.5

REGION_ORDER = [
    "서울특별시",
    "부산광역시",
    "대구광역시",
    "인천광역시",
    "광주광역시",
    "대전광역시",
    "울산광역시",
    "세종특별자치시",
    "경기도",
    "강원특별자치도",
    "충청북도",
    "충청남도",
    "전북특별자치도",
    "전라남도",
    "경상북도",
    "경상남도",
    "제주특별자치도",
]

# Venue aliases used only when the official 장소 text contains them.
# Bare "광주" is not mapped (광주광역시 vs 경기 광주시).
VENUE_ALIASES = [
    ("경북대학교", "대구광역시"),
    ("경북대", "대구광역시"),
    ("충남대학교", "대전광역시"),
    ("충남대", "대전광역시"),
    ("양벌", "경기도"),
    ("만석공원", "경기도"),
    ("열우물", "인천광역시"),
    ("가좌", "인천광역시"),
    ("송도", "인천광역시"),
    ("금오테니스", "경상북도"),
    ("홍주종합", "충청남도"),
    ("두류", "대구광역시"),
    ("군위", "대구광역시"),
]

# Longer names first. "경기" must not match 경기장.
PLACE_TERMS = [
    ("제주특별자치도", "제주특별자치도"),
    ("서울특별시", "서울특별시"),
    ("부산광역시", "부산광역시"),
    ("대구광역시", "대구광역시"),
    ("인천광역시", "인천광역시"),
    ("광주광역시", "광주광역시"),
    ("대전광역시", "대전광역시"),
    ("울산광역시", "울산광역시"),
    ("세종특별자치시", "세종특별자치시"),
    ("강원특별자치도", "강원특별자치도"),
    ("전북특별자치도", "전북특별자치도"),
    ("충청북도", "충청북도"),
    ("충청남도", "충청남도"),
    ("전라북도", "전북특별자치도"),
    ("전라남도", "전라남도"),
    ("경상북도", "경상북도"),
    ("경상남도", "경상남도"),
    ("경기도", "경기도"),
    ("강원도", "강원특별자치도"),
    ("광주시", "경기도"),
    ("서귀포", "제주특별자치도"),
    ("제주시", "제주특별자치도"),
    ("서울시", "서울특별시"),
    ("서울", "서울특별시"),
    ("부산", "부산광역시"),
    ("대구", "대구광역시"),
    ("인천", "인천광역시"),
    ("대전", "대전광역시"),
    ("울산", "울산광역시"),
    ("세종", "세종특별자치시"),
    ("제주", "제주특별자치도"),
    ("강원", "강원특별자치도"),
    ("충북", "충청북도"),
    ("충남", "충청남도"),
    ("전북", "전북특별자치도"),
    ("전남", "전라남도"),
    ("경북", "경상북도"),
    ("경남", "경상남도"),
    ("경기", "경기도"),
    # cities / counties appearing in official 장소 text
    ("수원", "경기도"),
    ("성남", "경기도"),
    ("파주", "경기도"),
    ("이천", "경기도"),
    ("안성", "경기도"),
    ("화성", "경기도"),
    ("안산", "경기도"),
    ("김포", "경기도"),
    ("오산", "경기도"),
    ("춘천", "강원특별자치도"),
    ("홍천", "강원특별자치도"),
    ("원주", "강원특별자치도"),
    ("양구", "강원특별자치도"),
    ("음성", "충청북도"),
    ("충주", "충청북도"),
    ("청주", "충청북도"),
    ("영동", "충청북도"),
    ("진천", "충청북도"),
    ("천안", "충청남도"),
    ("부여", "충청남도"),
    ("아산", "충청남도"),
    ("예산", "충청남도"),
    ("보령", "충청남도"),
    ("서천", "충청남도"),
    ("청양", "충청남도"),
    ("공주", "충청남도"),
    ("논산", "충청남도"),
    ("서산", "충청남도"),
    ("태안", "충청남도"),
    ("당진", "충청남도"),
    ("홍성", "충청남도"),
    ("임실", "전북특별자치도"),
    ("전주", "전북특별자치도"),
    ("군산", "전북특별자치도"),
    ("순창", "전북특별자치도"),
    ("순천", "전라남도"),
    ("상주", "경상북도"),
    ("문경", "경상북도"),
    ("안동", "경상북도"),
    ("구미", "경상북도"),
    ("김천", "경상북도"),
    ("창원", "경상남도"),
    ("마산", "경상남도"),
]

SKIP_AFTER_UNIVERSITY = {
    "대구광역시": {"경상북도", "경북"},
    "대전광역시": {"충청남도", "충남"},
}

WEEKDAY = "월화수목금토일"


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def today_kst() -> date:
    return datetime.now(TZ).date()


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    with urllib.request.urlopen(req, timeout=30) as res:
        raw = res.read()
        ctype = res.headers.get_content_charset() or "utf-8"
    try:
        return raw.decode(ctype)
    except UnicodeDecodeError:
        return raw.decode("utf-8", errors="replace")


def strip_tags(html: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", html, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("&nbsp;", " ").replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def map_regions(venue: str | None) -> list[str]:
    if not venue:
        return []
    text = venue
    found: set[str] = set()
    # Strip university names after recording their city, so 경북/충남 in the
    # university name are not treated as provinces.
    for needle, region in VENUE_ALIASES:
        if needle in text:
            found.add(region)
            if needle in ("경북대학교", "경북대", "충남대학교", "충남대"):
                text = text.replace(needle, " ")
    for needle, region in PLACE_TERMS:
        start = 0
        while True:
            i = text.find(needle, start)
            if i < 0:
                break
            # Do not treat 경기장 as 경기도
            if needle == "경기" and text[i : i + 3] == "경기장":
                start = i + 3
                continue
            if needle == "경기" and text[i : i + 3] == "경기도":
                start = i + 1
                continue
            found.add(region)
            start = i + len(needle)
    # University city wins over the province implied by the school name
    if "대구광역시" in found:
        found.discard("경상북도")
    if "대전광역시" in found:
        found.discard("충청남도")
    return [r for r in REGION_ORDER if r in found]


def parse_open_list(html: str, year: int) -> list[dict]:
    games = []
    for m in re.finditer(
        r'<div class="title">\s*<a href="/openGame/(\d+)"[^>]*>\s*([^<]+?)\s*</a>'
        r'[\s\S]*?<span class="parts">([^<]*)</span>'
        r'[\s\S]*?<div class="date">([^<]*)</div>'
        r'[\s\S]*?<span class="[^"]*">([^<]*)</span>',
        html,
    ):
        gid, title, parts, date_range, status = (x.strip() for x in m.groups())
        games.append(
            {
                "id": gid,
                "year": year,
                "title": title,
                "parts": [p.strip() for p in parts.split(",") if p.strip()],
                "date_range": date_range,
                "status": status,
            }
        )
    # de-dupe by id, keep first
    seen = set()
    out = []
    for g in games:
        if g["id"] in seen:
            continue
        seen.add(g["id"])
        out.append(g)
    return out


def _row_cells(row_html: str) -> list[str]:
    return [strip_tags(c) for c in re.findall(r"<td[^>]*>([\s\S]*?)</td>", row_html)]


def _label_key(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def _part_from_name_date(name: str, date_cell: str) -> dict | None:
    if not name or "년" in name:
        return None
    pm = re.search(
        r"(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일(?:.*?(\d{1,2})\s*:\s*(\d{2}))?",
        date_cell or "",
    )
    if not pm:
        return None
    item = {
        "part": name.strip(),
        "date": f"{int(pm.group(1)):04d}-{int(pm.group(2)):02d}-{int(pm.group(3)):02d}",
    }
    if pm.group(4):
        item["time"] = f"{int(pm.group(4)):02d}:{pm.group(5)}"
    return item


def parse_open_game(html: str) -> dict:
    rows = [_row_cells(r) for r in re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", html)]
    fields: dict[str, str] = {}
    part_dates = []
    in_times = False
    for cells in rows:
        if not cells:
            continue
        key = _label_key(cells[0])
        if key in ("일시",) or cells[0].startswith("일") and "시" in cells[0] and len(key) <= 3:
            in_times = True
            # rowspan row: ["일 시", "개나리부", "2027년 ..."] or similar
            rest = cells[1:]
            if len(rest) >= 2:
                item = _part_from_name_date(rest[0], rest[1])
                if item:
                    part_dates.append(item)
            continue
        if in_times:
            if key in ("대회안내", "장소", "주최"):
                in_times = False
            else:
                date_cell = cells[-1] if cells else ""
                name = cells[0] if len(cells) == 1 else (cells[-2] if len(cells) >= 2 else cells[0])
                item = _part_from_name_date(name, date_cell)
                if item:
                    part_dates.append(item)
                    continue
        if len(cells) >= 2:
            fields[key] = cells[-1]

    venue = fields.get("장소") or ""
    host = fields.get("주최") or ""
    entry_refund = fields.get("접수개시및환불마감") or fields.get("접수개시및환불마감일") or ""
    entry_raw = None
    refund_raw = None
    def _clean(s: str) -> str:
        return " ".join(s.split()).strip(" .*")

    em = re.search(r"접수\s*개시일\s*[:：]?\s*([\s\S]+?)(?=▣|취소|환불|$)", entry_refund)
    if em:
        entry_raw = _clean(em.group(1))
    rm = re.search(r"(?:취소\s*및\s*)?환불\s*마감일\s*[:：]?\s*([\s\S]+?)(?=▣|\*|마감이후|$)", entry_refund)
    if rm:
        refund_raw = _clean(rm.group(1))
    return {
        "venue": venue,
        "host": host,
        "entry_raw": entry_raw,
        "refund_raw": refund_raw,
        "part_dates": part_dates,
        "regions": map_regions(venue),
    }


def parse_entry_date(raw: str | None) -> tuple[str | None, str | None]:
    if not raw:
        return None, None
    m = re.search(r"(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일", raw)
    if not m:
        return None, raw.strip()
    iso = f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    note = raw[m.end() :].strip(" ()")
    note = re.sub(r"^[가-힣]\)\s*", "", note).strip()
    return iso, (note or raw.strip())


def parse_refund(raw: str | None) -> tuple[str | None, str | None]:
    if not raw:
        return None, None
    m = re.search(
        r"(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일(?:.*?(\d{1,2})\s*:\s*(\d{2}))?",
        raw,
    )
    if not m:
        return None, None
    d = f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    if m.group(4):
        return f"{d}T{int(m.group(4)):02d}:{m.group(5)}:00+09:00", d
    return d, d


def parse_date_range(s: str | None) -> tuple[str | None, str | None]:
    if not s:
        return None, None
    m = re.search(r"(\d{4})\.(\d{2})\.(\d{2})\s*[~～-]\s*(\d{4})\.(\d{2})\.(\d{2})", s)
    if m:
        a = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
        b = f"{m.group(4)}-{m.group(5)}-{m.group(6)}"
        return a, b
    m = re.search(r"(\d{4})\.(\d{2})\.(\d{2})", s)
    if m:
        a = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
        return a, a
    return None, None


def weekday_ko(iso: str) -> str:
    y, m, d = (int(x) for x in iso.split("-"))
    return WEEKDAY[date(y, m, d).weekday()]


def format_when(iso: str, time_note: str | None = None) -> str:
    y, m, d = (int(x) for x in iso.split("-"))
    base = f"{m}월 {d}일({weekday_ko(iso)})"
    if time_note:
        return f"{base} {time_note}"
    return base


def norm_name(s: str) -> str:
    s = s or ""
    s = re.sub(r"20\d{2}\s*년?", "", s)
    s = re.sub(r"제\s*\d+\s*회", "", s)
    s = re.sub(r"[^0-9A-Za-z가-힣]", "", s)
    for w in ("전국동호인테니스대회", "전국어머니테니스대회", "전국동호인", "테니스대회", "테니스"):
        s = s.replace(w, "")
    return s


def name_score(a: str, b: str) -> int:
    na, nb = norm_name(a), norm_name(b)
    if not na or not nb:
        return 0
    if na == nb or na in nb or nb in na:
        return max(len(na), len(nb))
    # longest common substring
    best = 0
    for i in range(len(na)):
        for j in range(i + 4, len(na) + 1):
            if na[i:j] in nb:
                best = max(best, j - i)
    return best


def parse_kta_2027(html: str) -> list[dict]:
    rows = re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", html)
    out = []
    for r in rows:
        cells = [strip_tags(c) for c in re.findall(r"<t[hd][^>]*>([\s\S]*?)</t[hd]>", r)]
        if len(cells) < 4:
            continue
        blob = " ".join(cells)
        if "2027" not in blob:
            continue
        # typical: no, date range, days, title, place
        date_cell = next((c for c in cells if re.search(r"2027\.\d{2}\.\d{2}", c)), "")
        title = ""
        place = ""
        for c in cells:
            if c == date_cell or re.fullmatch(r"\d+", c) or "일간" in c:
                continue
            if not title and len(c) >= 4:
                title = c
                continue
            if title and not place:
                place = c
        start, end = parse_date_range(date_cell.replace(" ", ""))
        if not title or not start:
            continue
        out.append(
            {
                "title": title,
                "place": place,
                "date_range": date_cell,
                "start": start,
                "end": end,
                "regions": map_regions(place),
            }
        )
    return out


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def dump_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def canon(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def enrich_2027(existing_snap: list[dict], listed: list[dict]) -> list[dict]:
    by_id = {g["id"]: g for g in existing_snap}
    out = []
    for item in listed:
        prev = by_id.get(item["id"], {})
        game = dict(item)
        # Re-fetch each 2027 요강 (typically few pages). 2026 pages stay in-repo.
        print(f"fetch openGame/{item['id']}", flush=True)
        time.sleep(SLEEP_S)
        try:
            detail = parse_open_game(fetch(KATO_GAME.format(id=item["id"])))
            game.update(detail)
        except Exception as exc:
            print(f"openGame/{item['id']} failed ({exc}); keeping previous snapshot", flush=True)
            for k in ("venue", "host", "entry_raw", "refund_raw", "regions", "part_dates"):
                if k in prev:
                    game[k] = prev[k]
            if not game.get("regions"):
                game["regions"] = map_regions(game.get("venue"))
        out.append(game)
    return out


def is_regional(ev: dict) -> bool:
    if (ev.get("localArea") or "") in ("이천", "이천시"):
        return True
    return ev.get("scope") in ("지역", "이천")


def is_global(ev: dict) -> bool:
    return ev.get("scope") in ("글로벌", "글로벌·프로")


def is_manual(ev: dict) -> bool:
    return is_regional(ev) or is_global(ev)


def mark_national(ev: dict) -> dict:
    ev["scope"] = "전국"
    ev["localArea"] = None
    return ev


def next_id(events: list[dict]) -> str:

    n = 0
    for e in events:
        m = re.fullmatch(r"e(\d+)", e.get("id") or "")
        if m:
            n = max(n, int(m.group(1)))
    return f"e{n+1:03d}"


def short_title(title: str) -> str:
    s = re.sub(r"^2027\s*", "", title)
    s = re.sub(r"제\s*\d+\s*회\s*", "", s)
    s = s.replace("전국동호인테니스대회", "").replace("전국 동호인 테니스대회", "")
    s = re.sub(r"\s+", " ", s).strip()
    return s or title


def update_from_kato(data: dict, games: list[dict]) -> None:
    events = data["events"]
    notes = data.setdefault("notes", {})
    official = [g for g in games if g.get("year") == 2027]
    official_ids = {g["id"] for g in official}
    existing_ids = {e.get("katoId") for e in events if e.get("status") == "confirmed" and e.get("katoId")}
    if official_ids != existing_ids:
        if official:
            notes["kato2027Official"] = (
                f"{today_kst().isoformat()} 기준 KATO 2027 확정 대회는 "
                + ", ".join(g["title"] for g in official)
                + " 입니다."
            )
        else:
            notes["kato2027Official"] = (
                f"{today_kst().isoformat()} 기준 KATO 2027 확정 대회는 아직 없습니다."
            )

    for g in official:
        apply_kato_game(data, g)

    # keep sources: make sure each official game요강 is listed
    sources = data.setdefault("sources", [])
    urls = {s.get("url") for s in sources}
    for g in official:
        url = KATO_GAME.format(id=g["id"])
        if url not in urls:
            sources.append({"title": f"KATO {g['title']} 요강", "url": url})
            urls.add(url)


def find_existing_for_game(events: list[dict], game: dict) -> list[dict]:
    hits = [e for e in events if e.get("katoId") == game["id"] and not is_regional(e)]
    if hits:
        return hits
    # match expected amateurs by name, uniquely
    cands = []
    for e in events:
        if is_regional(e):
            continue
        if e.get("kind") not in ("amateur", "admin"):
            continue
        score = name_score(e.get("name", ""), game["title"])
        if score >= 6:
            cands.append((score, e))
    if not cands:
        return []
    cands.sort(key=lambda x: -x[0])
    best = cands[0][0]
    top = [e for s, e in cands if s == best]
    # if several share the same tournament kato from earlier grouping, ok
    names = {e["name"] for e in top}
    # only auto-bind when one expected tournament name wins clearly
    if len({norm_name(n) for n in names}) > 1 and len(top) > 3:
        return []
    return top


def apply_kato_game(data: dict, game: dict) -> None:
    events = data["events"]
    existing = find_existing_for_game(events, game)
    start, end = parse_date_range(game.get("date_range"))
    entry_iso, entry_note = parse_entry_date(game.get("entry_raw"))
    refund_full, refund_day = parse_refund(game.get("refund_raw"))
    regions = game.get("regions") or map_regions(game.get("venue"))
    divisions = game.get("parts") or []
    venue = game.get("venue") or ""
    host = game.get("host") or None
    url = KATO_GAME.format(id=game["id"])
    part_dates = game.get("part_dates") or []

    def fill(ev: dict, **extra):
        ev["katoId"] = game["id"]
        ev["sourceUrl"] = url
        ev["venueOfficial"] = venue or ev.get("venueOfficial")
        ev["host"] = host
        ev["regions"] = regions
        if "divisions" not in ev or ev.get("divisions") is None:
            ev["divisions"] = divisions
        ev["regionNote"] = None
        ev["status"] = "confirmed"
        ev["entryStart"] = entry_iso
        ev["entryStartNote"] = entry_note
        ev["refundDeadline"] = refund_full
        mark_national(ev)
        if venue and (not ev.get("place") or ev.get("place") == "—"):
            ev["place"] = venue
        ev.update(extra)

    if existing:
        for ev in existing:
            # do not invent new dates; only write official ones
            extras = {}
            if ev.get("kind") == "admin" and "환불" in ev.get("name", "") and refund_day:
                extras["date"] = refund_day
                extras["month"] = refund_day[5:7]
                tm = ""
                if refund_full and "T" in refund_full:
                    tm = refund_full.split("T")[1][:5]
                extras["when"] = format_when(refund_day, tm)
                extras["place"] = venue or ev.get("place")
            elif ev.get("date") and part_dates:
                # keep matching division date if still listed
                matched = None
                for p in part_dates:
                    if p["part"] and p["part"] in ev.get("name", ""):
                        matched = p
                        break
                if matched:
                    extras["date"] = matched["date"]
                    extras["month"] = matched["date"][5:7]
                    extras["when"] = format_when(matched["date"], matched.get("time"))
                    if not ev.get("divisions"):
                        extras["divisions"] = [matched["part"]]
            elif start and ev.get("kind") == "amateur":
                if not ev.get("date"):
                    extras["date"] = start
                    extras["month"] = start[5:7]
                    if start and end and start != end:
                        extras["when"] = f"{start.replace('-', '.')}–{end[5:].replace('-', '.')}"
                    else:
                        extras["when"] = format_when(start)
            fill(ev, **extras)
        # If official entry exists and there is no entry event yet, add one
        if entry_iso and not any(
            e.get("katoId") == game["id"] and "접수" in (e.get("name") or "") for e in events
        ):
            # optional: we already represent entry only in ICS; skip adding a 2026-12 card
            # unless the month is 2027. Keep previous behaviour (no 접수 event in the 2027 list).
            pass
        return

    # Brand-new official 2027 tournament: add confirmed cards from official dates only
    if part_dates:
        for p in part_dates:
            ev = {
                "month": p["date"][5:7],
                "kind": "amateur",
                "when": format_when(p["date"]),
                "name": f"{short_title(game['title'])} {p['part']}",
                "place": venue or "—",
                "status": "confirmed",
                "date": p["date"],
                "chip": p["part"],
                "id": next_id(events),
                "divisions": [p["part"]],
                "regions": regions,
                "regionNote": None,
                "sourceUrl": url,
                "katoId": game["id"],
                "venueOfficial": venue,
                "entryStart": entry_iso,
                "entryStartNote": entry_note,
                "refundDeadline": refund_full,
                "host": host,
            }
            events.append(mark_national(ev))
    elif start:
        when = (
            f"{start.replace('-', '.')}–{end[5:].replace('-', '.')}"
            if end and end != start
            else format_when(start)
        )
        events.append(
            {
                "month": start[5:7],
                "kind": "amateur",
                "when": when,
                "name": game["title"],
                "place": venue or "—",
                "status": "confirmed",
                "date": start,
                "chip": short_title(game["title"])[:8],
                "id": next_id(events),
                "divisions": divisions,
                "regions": regions,
                "regionNote": None,
                "sourceUrl": url,
                "katoId": game["id"],
                "venueOfficial": venue,
                "entryStart": entry_iso,
                "entryStartNote": entry_note,
                "refundDeadline": refund_full,
                "host": host,
            }
        )
        mark_national(events[-1])
    if refund_day and not any(
        e.get("katoId") == game["id"] and "환불" in (e.get("name") or "") for e in events
    ):
        tm = refund_full.split("T")[1][:5] if refund_full and "T" in str(refund_full) else ""
        events.append(
            {
                "month": refund_day[5:7] if refund_day.startswith("2027") else refund_day[5:7],
                "kind": "admin",
                "when": format_when(refund_day, tm),
                "name": f"{short_title(game['title'])} 환불 마감",
                "place": venue or "—",
                "status": "confirmed",
                "date": refund_day,
                "chip": "환불 마감",
                "id": next_id(events),
                "divisions": [],
                "regions": regions,
                "regionNote": None,
                "sourceUrl": url,
                "katoId": game["id"],
                "venueOfficial": venue,
                "entryStart": entry_iso,
                "entryStartNote": entry_note,
                "refundDeadline": refund_full,
                "host": host,
            }
        )
        mark_national(events[-1])


def update_from_kta(data: dict, kta_events: list[dict]) -> None:
    notes = data.setdefault("notes", {})
    had_kta = any(e.get("kind") == "pro" and e.get("status") == "confirmed" and e.get("date", "").startswith("2027") for e in data["events"])
    if not kta_events:
        if had_kta:
            notes["kta2027"] = f"{today_kst().isoformat()} 기준 KTA 국내대회 목록에는 2027년 대회가 없습니다."
        return
    notes["kta2027"] = (
        f"{today_kst().isoformat()} 기준 KTA 국내대회 목록에 2027년 대회 "
        f"{len(kta_events)}개가 확인되었습니다."
    )
    events = data["events"]
    for item in kta_events:
        cands = []
        for e in events:
            if e.get("kind") != "pro":
                continue
            score = name_score(e.get("name", ""), item["title"])
            if score >= 6:
                cands.append((score, e))
        targets = []
        if cands:
            cands.sort(key=lambda x: -x[0])
            best = cands[0][0]
            targets = [e for s, e in cands if s == best]
        if targets:
            for ev in targets:
                ev["status"] = "confirmed"
                ev["date"] = item["start"]
                ev["month"] = item["start"][5:7]
                if item.get("end") and item["end"] != item["start"]:
                    ev["when"] = (
                        f"{item['start'].replace('-', '.')}–{item['end'][5:].replace('-', '.')}"
                    )
                else:
                    ev["when"] = format_when(item["start"])
                ev["place"] = item.get("place") or ev.get("place")
                ev["regions"] = item.get("regions") or ev.get("regions") or []
                ev["regionNote"] = None
                ev["sourceUrl"] = KTA_LIST
                mark_national(ev)
        else:
            ev = {
                "month": item["start"][5:7],
                "kind": "pro",
                "when": (
                    f"{item['start'].replace('-', '.')}–{item['end'][5:].replace('-', '.')}"
                    if item.get("end") and item["end"] != item["start"]
                    else format_when(item["start"])
                ),
                "name": item["title"],
                "place": item.get("place") or "—",
                "status": "confirmed",
                "date": item["start"],
                "chip": (item.get("place") or item["title"])[:8],
                "id": next_id(events),
                "divisions": [],
                "regions": item.get("regions") or [],
                "regionNote": None,
                "sourceUrl": KTA_LIST,
                "katoId": None,
                "venueOfficial": item.get("place"),
                "entryStart": None,
                "entryStartNote": None,
                "refundDeadline": None,
                "host": None,
            }
            events.append(mark_national(ev))


def self_test_regions(root: Path) -> None:
    snap = load_json(root / "data" / "kato_2026_snapshot.json")
    mismatches = []
    for g in snap:
        got = map_regions(g.get("venue"))
        exp = g.get("regions") or []
        if set(got) != set(exp):
            mismatches.append((g["id"], g.get("venue"), exp, got))
    g7 = load_json(root / "data" / "kato_2027_snapshot.json")[0]
    got = map_regions(g7.get("venue"))
    if set(got) != set(g7.get("regions") or []):
        mismatches.append((g7["id"], g7.get("venue"), g7.get("regions"), got))
    if mismatches:
        for row in mismatches:
            print("REGION MISMATCH", row, file=sys.stderr)
        raise SystemExit("region mapper does not match saved snapshots")


def snapshot_public(game: dict) -> dict:
    return {
        "id": game["id"],
        "year": game["year"],
        "title": game["title"],
        "parts": game.get("parts") or [],
        "date_range": game.get("date_range"),
        "status": game.get("status"),
        "venue": game.get("venue") or "",
        "host": game.get("host") or "",
        "entry_raw": game.get("entry_raw"),
        "refund_raw": game.get("refund_raw"),
        "regions": game.get("regions") or [],
    }


def main() -> int:
    root = repo_root()
    self_test_regions(root)
    data_path = root / "data.json"
    snap_path = root / "data" / "kato_2027_snapshot.json"
    data = load_json(data_path)
    # Regional (이천) and global/pro entries are stored in data/local_events.json
    # and data/global_events.json only. Drop any that slipped into data.json
    # so this scraper cannot overwrite them.
    data["events"] = [e for e in data.get("events") or [] if not is_manual(e)]
    for e in data["events"]:
        mark_national(e)
    old_data = deepcopy(data)
    old_snap = load_json(snap_path)
    local_path = root / "data" / "local_events.json"
    global_path = root / "data" / "global_events.json"
    print(f"Leaving {local_path.name} untouched (manual Icheon events).", flush=True)
    print(f"Leaving {global_path.name} untouched (manual global/pro events).", flush=True)

    print("fetch", KATO_LIST_2027, flush=True)
    list_html = fetch(KATO_LIST_2027)
    listed = parse_open_list(list_html, 2027)
    print(f"KATO 2027 list: {len(listed)} games", flush=True)
    games = enrich_2027(old_snap, listed)

    print("fetch", KTA_LIST, flush=True)
    time.sleep(SLEEP_S)
    kta_html = fetch(KTA_LIST)
    kta_events = parse_kta_2027(kta_html)
    print(f"KTA 2027 events: {len(kta_events)}", flush=True)

    update_from_kato(data, games)
    update_from_kta(data, kta_events)
    data["events"] = [e for e in data.get("events") or [] if not is_manual(e)]
    for e in data["events"]:
        mark_national(e)

    new_snap = [snapshot_public(g) for g in games]

    def _raw_key(s):
        return " ".join((s or "").split()).strip(" .*")

    old_by_id = {g["id"]: g for g in old_snap}
    for g in new_snap:
        prev = old_by_id.get(g["id"]) or {}
        for field in ("entry_raw", "refund_raw"):
            if _raw_key(g.get(field)) == _raw_key(prev.get(field)) and prev.get(field) is not None:
                g[field] = prev.get(field)


    def data_core(d):
        c = deepcopy(d)
        c.pop("updatedAt", None)
        return c

    changed = canon(data_core(data)) != canon(data_core(old_data)) or canon(new_snap) != canon(old_snap)
    if not changed:
        print("No schedule changes.")
        return 0
    data["updatedAt"] = today_kst().isoformat()
    dump_json(data_path, data)
    dump_json(snap_path, new_snap)
    print(f"Wrote {data_path} and {snap_path}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except urllib.error.URLError as exc:
        print(f"fetch failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
