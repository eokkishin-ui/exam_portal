"""
common.py — 여러 파일이 함께 쓰는 작은 도구 모음
(app.py, posts.py, scores.py, favorites.py 가 같이 써요)
"""
from datetime import datetime

from flask import url_for


def now_str():
    """지금 시각을 'YYYY-MM-DD HH:MM:SS' 글자로 (한국 시간, db.py 참고)."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def when_label(at):
    """'2026-12-23 10:00:00' 같은 시각을 '10분 전', '어제' 처럼 읽기 쉽게 바꿔요."""
    now, then = datetime.now(), datetime.strptime(at, "%Y-%m-%d %H:%M:%S")
    minutes, days = int((now - then).total_seconds() // 60), (now.date() - then.date()).days
    if minutes < 1:
        return "방금"
    if minutes < 60:
        return f"{minutes}분 전"
    if days == 0:
        return f"{minutes // 60}시간 전"
    if days == 1:
        return "어제"
    return f"{days}일 전" if days < 7 else f"{then.month}/{then.day}"


def card_label(c):
    """카드를 한 줄로 요약 (목록용)."""
    if c["k"] in ("조문", "이론"):
        return f'{c["no"]} {c["t"]}'
    return c["q"]


def card_url(subject, card_id):
    """카드 한 장을 앞면부터 바로 여는 주소."""
    return url_for("study", subject=subject, id=card_id, stay=1)


def safe_next(nxt, fallback):
    """돌아갈 주소가 우리 사이트 안('/...')일 때만 그대로 쓰고, 아니면 fallback으로 보내요."""
    inside = nxt and nxt.startswith("/") and not nxt.startswith("//") and "\\" not in nxt
    return nxt if inside else fallback


def clean_text(value, limit):
    """입력 칸의 글을 다듬어요: 브라우저 줄바꿈(CRLF)을 하나로 맞추고, 앞뒤 빈칸을 떼고, 길이를 제한."""
    return (value or "").replace("\r\n", "\n").strip()[:limit]
