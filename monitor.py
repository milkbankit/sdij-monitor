"""시대인재 재수종합반(시대인재N) 모집 공지·팝업 감시.

사용법
  python monitor.py              # 점검 1회 (GitHub Actions가 5분마다 실행)
  python monitor.py --dry-run    # 카톡을 보내지 않고 화면에만 출력
  python monitor.py --test       # 카톡 테스트 메시지 1통 발송
  python monitor.py --daily      # 시간과 관계없이 일일 보고를 지금 발송
  python monitor.py --local      # PC용(Claude 예약 작업): 카톡 없이 별도 기록으로 점검,
                                 #   변경이 있으면 "ALERT:" 로 시작하는 줄을 출력
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from kakao import Kakao

KST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parent
STATE_FILE = ROOT / "state" / "state.json"
DAILY_REPORT_HOUR = 17  # 오후 5시

API = "https://user-api.sdij.com/v1"
IMG = "https://file.sdij.com/sdij/banner/"
UA_PC = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"
UA_M = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")

# 캠퍼스별 팝업 위치 코드 (홈페이지 스크립트에서 확인)
POPUP_LOCATIONS = {
    "911001": "대치", "911002": "분당", "911003": "목동", "911004": "재종 대치·목동",
    "911005": "재종 기숙", "911006": "반포", "911007": "대전",
}
NOTICE_CAMPUSES = {"103": "재종 대치·목동", "108": "재종 기숙", "101": "대치"}
PAGES = {
    "sdn_main": ("재종 모집요강 페이지", "https://sdn.sdij.com/"),
    "sdn_entrance": ("재종 원서접수 페이지", "https://sdn.sdij.com/entrance"),
}
MENU_CAMPUSES = {"101": "대치", "103": "재종 대치·목동", "108": "재종 기숙"}

KEYWORDS = ["종합반", "재수", "재종", "N수", "n수", "시대인재N", "시대N", "반수",
            "모집", "원서", "접수", "신청", "입학", "2028"]
LINK_SDN = "https://www.sdij.com/sdn/"


# ───────────────────────── 수집 ─────────────────────────
def _get(url: str, ua: str = UA_PC, **params) -> requests.Response:
    r = requests.get(url, params=params or None, timeout=25,
                     headers={"User-Agent": ua, "Referer": "https://www.sdij.com/",
                              "Origin": "https://www.sdij.com"})
    r.raise_for_status()
    return r


def fetch_popups() -> dict:
    """팝업 목록. PC 이미지(bannerImageUrl1)와 모바일 이미지(bannerImageUrl2)를 함께 기록."""
    lines = []
    for code, campus in POPUP_LOCATIONS.items():
        data = _get(f"{API}/banner", bannerUnit="P", bannerLocationCode=code).json()
        if data.get("code") != "R20000":
            raise RuntimeError(f"팝업 API 오류({campus}): {data}")
        items = data.get("data") or []
        if not items:
            lines.append(f"[{campus}] (팝업 없음)")
        for b in items:
            lines.append(
                f"[{campus}] {b.get('bannerName')} | PC={b.get('bannerImageUrl1')} | "
                f"모바일={b.get('bannerImageUrl2')} | 링크={b.get('bannerLinkUrl1')}"
            )
    return {"title": "팝업(PC·모바일)", "url": LINK_SDN, "lines": lines}


def fetch_notices() -> dict:
    lines = []
    for code, campus in NOTICE_CAMPUSES.items():
        data = _get(f"{API}/notices", campusCode=code).json()
        for n in (data.get("content") or [])[:20]:
            lines.append(f"[{campus}] {n.get('title', '').strip()} ({n.get('regDt')}) #{n.get('bdSeq')}")
    if not lines:
        raise RuntimeError("공지사항 목록이 비어 있음")
    return {"title": "공지사항", "url": "https://www.sdij.com/sdn/notice/list", "lines": lines}


def fetch_menu() -> dict:
    lines = []
    for code, campus in MENU_CAMPUSES.items():
        data = _get(f"{API}/gnb-menu", campusCode=code).json()
        for m in data.get("data") or []:
            lines.append(f"[{campus}] {m.get('group')} {m.get('label')} → {m.get('href')}")
    return {"title": "상단 메뉴", "url": "https://www.sdij.com/", "lines": lines}


def page_text(html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "head"]):
        tag.decompose()
    lines = []
    for raw in soup.get_text("\n").splitlines():
        s = re.sub(r"\s+", " ", raw).strip()
        if s and (not lines or lines[-1] != s):
            lines.append(s)
    # 이미지 파일이 바뀌는 것도 감지 (모집요강이 이미지로 올라오는 경우)
    for img in soup.find_all("img"):
        src = (img.get("src") or "").split("?")[0]
        if src and not src.endswith(".svg"):
            lines.append(f"[이미지] {img.get('alt', '').strip()} {src}")
    return lines


def fetch_page(key: str, ua: str) -> dict:
    title, url = PAGES[key]
    return {"title": title, "url": url, "lines": page_text(_get(url, ua=ua).text)}


def collect() -> tuple[dict, dict]:
    """(스냅샷, 오류) 반환. 하나가 실패해도 나머지는 계속 점검."""
    snaps, errors = {}, {}
    jobs = {
        "popups": fetch_popups,
        "notices": fetch_notices,
        "menu": fetch_menu,
        "sdn_main_pc": lambda: fetch_page("sdn_main", UA_PC),
        "sdn_main_mobile": lambda: fetch_page("sdn_main", UA_M),
        "sdn_entrance_pc": lambda: fetch_page("sdn_entrance", UA_PC),
        "sdn_entrance_mobile": lambda: fetch_page("sdn_entrance", UA_M),
    }
    for key, fn in jobs.items():
        try:
            snap = fn()
            if key.endswith("_mobile"):
                snap["title"] += "(모바일)"
            elif key.endswith("_pc"):
                snap["title"] += "(PC)"
            snap["hash"] = hashlib.sha256("\n".join(snap["lines"]).encode()).hexdigest()
            snaps[key] = snap
        except Exception as e:  # noqa: BLE001
            errors[key] = f"{type(e).__name__}: {e}"[:200]
    return snaps, errors


# ───────────────────────── 비교 ─────────────────────────
def diff_lines(old: list[str], new: list[str]) -> tuple[list[str], list[str]]:
    added, removed = [], []
    for d in difflib.ndiff(old, new):
        if d.startswith("+ "):
            added.append(d[2:])
        elif d.startswith("- "):
            removed.append(d[2:])
    return added, removed


def is_important(lines: list[str]) -> bool:
    return any(k in line for line in lines for k in KEYWORDS)


def build_change_message(key: str, snap: dict, added: list[str], removed: list[str]) -> tuple[str, bool]:
    important = is_important(added)
    head = "🚨 [중요] 재수종합반 관련 변경!" if important else "🔔 시대인재 홈페이지 변경 감지"
    now = datetime.now(KST).strftime("%m/%d %H:%M")
    parts = [head, f"{snap['title']} ({now})"]
    if added:
        parts.append("➕ " + "\n➕ ".join(a[:80] for a in added[:6]))
        if len(added) > 6:
            parts.append(f"…외 {len(added) - 6}줄 추가")
    if removed:
        parts.append("➖ " + "\n➖ ".join(r[:80] for r in removed[:3]))
    parts.append(snap["url"])
    return "\n".join(parts), important


# ───────────────────────── 상태 ─────────────────────────
def use_local_state() -> None:
    global STATE_FILE
    STATE_FILE = ROOT / "state" / "state_local.json"


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def count_runs_today() -> str:
    """GitHub Actions에서 오늘 실행된 점검 횟수 (로컬 실행이면 '-')."""
    repo, token = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not repo or not token:
        return "-"
    start = datetime.now(KST).replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        r = requests.get(
            f"https://api.github.com/repos/{repo}/actions/workflows/monitor.yml/runs",
            params={"created": f">={start.isoformat()}", "per_page": 1},
            headers={"Authorization": f"Bearer {token}"}, timeout=20)
        r.raise_for_status()
        return f"{r.json().get('total_count', '?')}회"
    except Exception:  # noqa: BLE001
        return "?"


def popup_summary(state: dict) -> list[str]:
    lines = state.get("snapshots", {}).get("popups", {}).get("lines", [])
    seen, out = set(), []
    for line in lines:
        name = line.split(" | ")[0]
        title = name.split("] ", 1)[-1]
        if title not in seen:
            seen.add(title)
            out.append("· " + title)
    return out


# ───────────────────────── 실행 ─────────────────────────
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--daily", action="store_true")
    ap.add_argument("--local", action="store_true")
    args = ap.parse_args()
    if args.local:
        use_local_state()
        args.dry_run = True  # 카톡은 GitHub 쪽이 담당

    kakao = Kakao()
    outbox: list[tuple[str, str]] = []  # (메시지, 링크)

    def notify(text: str, url: str = LINK_SDN) -> None:
        outbox.append((text, url))

    if args.test:
        notify("✅ 시대인재 모집 알림 테스트 메시지입니다.\n이 메시지가 보이면 카톡 연결 성공!")
        return flush(outbox, kakao, args.dry_run)

    now = datetime.now(KST)
    today = now.strftime("%Y-%m-%d")
    state = load_state()
    first_run = not state.get("snapshots")
    state.setdefault("snapshots", {})
    state.setdefault("events", [])
    snaps, errors = collect()

    changed_keys = []
    for key, snap in snaps.items():
        old = state["snapshots"].get(key)
        if old and old.get("hash") == snap["hash"]:
            continue
        if old:
            added, removed = diff_lines(old.get("lines", []), snap["lines"])
            msg, important = build_change_message(key, snap, added, removed)
            notify(msg, snap["url"])
            state["events"].append({"time": now.isoformat(timespec="minutes"), "what": snap["title"],
                                    "important": important, "added": added[:10]})
        changed_keys.append(key)
        state["snapshots"][key] = {k: snap[k] for k in ("title", "url", "hash", "lines")}

    # 오래된 기록 정리 (14일 보관)
    cutoff = (now - timedelta(days=14)).isoformat()
    state["events"] = [e for e in state["events"] if e["time"] >= cutoff[:16]]

    if first_run:
        notify("📡 시대인재 모집 감시를 시작했습니다.\n지금 떠 있는 팝업:\n"
               + "\n".join(popup_summary(state)) + "\n5분마다 점검, 매일 오후 5시 보고")

    # 일일 보고 (오후 5시 이후 첫 실행 때 1회)
    if args.local:
        for text, _ in outbox:
            print("ALERT: " + text.replace("\n", " / "))
        if not outbox:
            print("NO_CHANGE")
        if errors:
            print("ERRORS: " + "; ".join(f"{k}={v}" for k, v in errors.items()))
        save_state(state)
        return 0

    if args.daily or (now.hour >= DAILY_REPORT_HOUR and state.get("last_daily_report") != today):
        todays = [e for e in state["events"] if e["time"].startswith(today)]
        important = [e for e in todays if e["important"]]
        lines = [f"📋 시대인재 일일 보고 ({now.strftime('%m/%d')})",
                 f"오늘 변경: {len(todays)}건" + (f" (🚨중요 {len(important)}건)" if important else ""),
                 f"오늘 점검 횟수: {count_runs_today()}",
                 "점검 상태: " + ("정상 ✅" if not errors else f"일부 실패 ⚠️ {', '.join(errors)}")]
        for e in todays[-5:]:
            lines.append(f"· {e['time'][11:16]} {e['what']}")
        lines.append("현재 팝업:")
        lines += popup_summary(state)
        lines += kakao.notes
        notify("\n".join(lines))
        state["last_daily_report"] = today

    if errors:
        print("점검 실패 항목:", json.dumps(errors, ensure_ascii=False, indent=1))
    print(f"[{now:%Y-%m-%d %H:%M}] 점검 {len(snaps)}개 성공, 실패 {len(errors)}개, 변경 {len(changed_keys)}개")

    rc = flush(outbox, kakao, args.dry_run)
    if not args.dry_run and rc == 0:
        save_state(state)  # 알림을 보낸 뒤에만 저장 → 전송 실패 시 다음 회차에 다시 알림
    elif args.dry_run:
        save_state(state)
    if not snaps:
        return 1  # 전부 실패 → GitHub가 실패 메일 발송
    return rc


def flush(outbox: list[tuple[str, str]], kakao: Kakao, dry_run: bool) -> int:
    for text, url in outbox:
        print("─" * 40 + "\n" + text)
        if dry_run:
            continue
        if not kakao.configured:
            print("⚠️ 카카오 설정(KAKAO_REST_API_KEY, KAKAO_REFRESH_TOKEN)이 없어 출력만 했습니다.")
            continue
        try:
            kakao.send(text, url)
        except Exception as e:  # noqa: BLE001
            print(f"❌ 카톡 전송 실패: {e}", file=sys.stderr)
            return 2
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary and outbox:
        with open(summary, "a", encoding="utf-8") as f:
            for text, _ in outbox:
                f.write("```\n" + text + "\n```\n")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows 콘솔에서 이모지 출력 오류 방지
    sys.exit(main())
