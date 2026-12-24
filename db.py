"""
db.py — 데이터베이스(SQLite) 담당 파일

SQLite는 파이썬에 기본으로 들어 있는 '파일 하나짜리' 데이터베이스예요.
portal.db 라는 파일이 자동으로 만들어지고, 거기에 모든 기록이 저장됩니다.

테이블(표):
  exams       : 시험 이름과 시험일 (D-day 계산용)
  cards       : 암기카드 내용
  card_state  : 카드별 최근 결과(외움/헷갈림)와 횟수
  card_notes  : 카드마다 내가 적은 메모
  study_log   : 카드를 볼 때마다 한 줄씩 쌓이는 학습 기록 (날짜별 통계용)
  app_config  : 프로그램 설정 (로그인 비밀번호의 '해시', 세션 암호 키)
  folders, files        : 좋은 자료의 폴더와 내가 올린 파일 목록
  posts                 : 좋은 자료의 글 (독후감, 요약 정리, 참고 자료)
  scores, score_files   : 악보의 곡 정보와 악보 파일
  score_practice        : 곡마다 연습한 날짜
  favorites             : 즐겨찾기
  search_log            : 검색어와 찾은 횟수 (자주 찾는 검색어용)
  questions             : 예상문제
  quiz_state, quiz_log  : 문제 풀이 결과 (문제별 최근 결과 / 풀 때마다 한 줄)
"""
import json
import os
import secrets
import sqlite3
import time
from pathlib import Path

# 서버(PythonAnywhere)는 세계 표준시를 써서 한국보다 9시간 늦어요. 한국 시간으로 맞춰야
# D-day와 '오늘 본 카드'가 아침 9시가 아니라 밤 12시에 바뀌어요.
# (Windows에는 tzset이 없지만, 내 PC는 이미 한국 시간이라 괜찮아요)
if hasattr(time, "tzset"):
    os.environ["TZ"] = "KST-9"            # 'KST-9' = 세계 표준시보다 9시간 빠른 한국 시간
    time.tzset()

BASE_DIR = Path(__file__).parent          # 이 파일이 있는 폴더
DB_PATH = BASE_DIR / "portal.db"          # 데이터베이스 파일 위치
DATA_DIR = BASE_DIR / "data"              # 카드·문제 원본(JSON) 폴더
UPLOAD_DIR = BASE_DIR / "uploads"         # 올린 자료와 악보 파일이 실제로 저장되는 폴더

# 과목 목록: (과목 코드, 화면에 보일 이름, 시험 코드, 카드 파일 이름)
# 나중에 농어업재해보험법령 카드를 만들면 여기에 한 줄만 추가하면 돼요.
SUBJECTS = [
    ("sangbeop", "상법 보험편", "loss_adjuster", "sangbeop_cards.json"),
    ("nongup", "농어업재해보험법령", "loss_adjuster", "nongup_cards.json"),
    ("nonghak", "재배학 및 원예작물학", "loss_adjuster", "nonghak_cards.json"),
    ("loss2", "손해평가사 2차 용어", "loss_adjuster_2", "loss2_cards.json"),   # 카드 파일은 GitHub에 없어요 (README 참고)
    ("gtelp", "G-TELP 문법", "gtelp", "gtelp_cards.json"),
]

# 예상문제 과목: (과목 코드, 화면 이름, 문제 파일 이름)
QUIZ_SUBJECTS = [
    ("sangbeop", "상법 보험편", "questions_sangbeop.json"),
    ("nongup", "농어업재해보험법령", "questions_nongup.json"),
    ("nonghak", "재배학 및 원예작물학", "questions_nonghak.json"),
    ("gtelp", "G-TELP 문법", "questions_gtelp.json"),
]

# 시험 정리본: (파일 이름(확장자 빼고), 화면 제목, 과목 코드, 과목 안 범위)
# docs 폴더에 같은 이름의 .docx(원본)와 .html(포털에서 보기용)이 있어요.
DOCS = [
    ("sangbeop", "상법 제4편 보험 — 원문·핵심포인트", "sangbeop", ""),
    ("nongup_law", "농어업재해보험법 — 원문·핵심포인트", "nongup", "법"),
    ("nongup_decree", "농어업재해보험법 시행령 — 원문·핵심포인트", "nongup", "시행령"),
    ("nongup_guide", "농업재해보험 손해평가요령 — 원문·핵심포인트", "nongup", "손해평가요령"),
    ("nonghak", "재배학 및 원예작물학 — 핵심이론·핵심포인트", "nonghak", ""),
    ("gtelp_grammar", "G-TELP Level 2 문법 — 핵심포인트", "gtelp", ""),
]

# 처음 실행할 때 넣을 시험 정보. 날짜는 설정 화면에서 바꿀 수 있어요.
DEFAULT_EXAMS = [
    ("loss_adjuster", "손해평가사 1차", "2027-04-01"),
    ("loss_adjuster_2", "손해평가사 2차", "2027-08-28"),   # 임시 날짜: 공고가 나오면 설정 화면에서 바꾸세요
    ("consultant", "경영지도사 2차 (마케팅)", "2027-04-01"),
    ("gtelp", "G-TELP Level 2", "2027-04-01"),
]


def get_conn():
    """DB에 연결해서 연결 객체를 돌려줘요. row_factory 덕분에 row["열이름"]으로 값을 꺼낼 수 있어요."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """테이블이 없으면 만들고, 카드와 시험 정보를 채워 넣어요. 프로그램 시작 때 한 번 실행돼요."""
    with get_conn() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS exams (
            code TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            exam_date TEXT NOT NULL          -- 'YYYY-MM-DD' 형식
        );
        CREATE TABLE IF NOT EXISTS cards (
            id TEXT PRIMARY KEY,             -- 예: a650, ox3, m12
            subject TEXT NOT NULL,           -- 과목 코드 (sangbeop)
            kind TEXT NOT NULL,              -- 조문 / OX / 숫자·기간 / 주체 / 효과 / 양도
            grp TEXT,                        -- 조문 범위 (통칙, 화재보험 ...)
            stars INTEGER DEFAULT 0,         -- 출제 빈도 ★ 개수
            data TEXT NOT NULL,              -- 카드 내용 전체 (JSON 문자열)
            seq INTEGER DEFAULT 0            -- 원래 순서 (정리본 순서대로 보기용)
        );
        CREATE TABLE IF NOT EXISTS card_state (
            card_id TEXT PRIMARY KEY,
            last_result TEXT,                -- 'know' 또는 'miss'
            know_count INTEGER DEFAULT 0,
            miss_count INTEGER DEFAULT 0,
            updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS card_notes (
            card_id TEXT PRIMARY KEY,
            body TEXT NOT NULL,              -- 내가 적은 메모 (비우면 줄 자체를 지워요)
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS app_config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS folders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            folder_id INTEGER NOT NULL,
            name TEXT NOT NULL,              -- 올린 파일의 원래 이름 (화면 표시용)
            stored_name TEXT NOT NULL,       -- uploads 폴더에 실제 저장된 이름 (겹치지 않게 무작위)
            size INTEGER NOT NULL,
            uploaded_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS questions (
            id TEXT PRIMARY KEY,             -- 예: sb-001
            subject TEXT NOT NULL,
            topic TEXT,
            seq INTEGER DEFAULT 0,
            data TEXT NOT NULL               -- 문제·보기·정답·해설 (JSON 문자열)
        );
        CREATE TABLE IF NOT EXISTS quiz_state (
            qid TEXT PRIMARY KEY,
            last_correct INTEGER,            -- 1 = 맞음, 0 = 틀림
            tries INTEGER DEFAULT 0,
            wrong_count INTEGER DEFAULT 0,
            updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS quiz_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            qid TEXT NOT NULL,
            chosen INTEGER NOT NULL,
            correct INTEGER NOT NULL,
            answered_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS study_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            card_id TEXT NOT NULL,
            result TEXT NOT NULL,
            studied_at TEXT NOT NULL         -- 'YYYY-MM-DD HH:MM:SS' (한국 시간)
        );
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,          -- 독후감 / 요약 정리 / 참고 자료
            title TEXT NOT NULL,
            source TEXT NOT NULL,            -- 책 이름·지은이 또는 출처 (비워도 돼요)
            body TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            artist TEXT NOT NULL,            -- 작곡가 또는 가수
            instrument TEXT NOT NULL,
            status TEXT NOT NULL,            -- 연습 전 / 연습 중 / 완성
            link TEXT NOT NULL,              -- 참고 영상 주소
            memo TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS score_files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            score_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            stored_name TEXT NOT NULL,
            size INTEGER NOT NULL,
            uploaded_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS score_practice (
            score_id INTEGER NOT NULL,
            day TEXT NOT NULL,               -- 'YYYY-MM-DD'
            PRIMARY KEY (score_id, day)
        );
        CREATE TABLE IF NOT EXISTS favorites (
            kind TEXT NOT NULL,              -- card / question / doc / file / post / score
            ref TEXT NOT NULL,               -- 그 항목의 번호
            created_at TEXT NOT NULL,
            PRIMARY KEY (kind, ref)
        );
        CREATE TABLE IF NOT EXISTS search_log (
            q TEXT PRIMARY KEY,
            n INTEGER NOT NULL,              -- 검색한 횟수
            last_at TEXT NOT NULL
        );
        """)

        # 예전 버전에서 만든 portal.db 에는 seq 열이 없어요 → 있으면 그대로, 없으면 추가
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(cards)")]
        if "seq" not in columns:
            conn.execute("ALTER TABLE cards ADD COLUMN seq INTEGER DEFAULT 0")

        # 세션(로그인 상태)을 암호화할 비밀 키: 처음 한 번 무작위로 만들어 저장
        conn.execute("INSERT OR IGNORE INTO app_config (key, value) VALUES ('secret_key', ?)",
                     (secrets.token_hex(32),))

        # 시험 정보: 이미 있으면 건드리지 않아요 (사용자가 바꾼 날짜 보존)
        for code, name, date in DEFAULT_EXAMS:
            conn.execute(
                "INSERT OR IGNORE INTO exams (code, name, exam_date) VALUES (?, ?, ?)",
                (code, name, date),
            )

        # 예상문제: 카드와 같은 방식으로 JSON 파일에서 읽어 넣어요.
        for subject, _name, filename in QUIZ_SUBJECTS:
            path = DATA_DIR / filename
            if not path.exists():
                continue
            for number, q in enumerate(json.loads(path.read_text(encoding="utf-8"))):
                conn.execute(
                    """INSERT INTO questions (id, subject, topic, seq, data) VALUES (?, ?, ?, ?, ?)
                       ON CONFLICT(id) DO UPDATE SET topic=excluded.topic, seq=excluded.seq,
                         data=excluded.data""",
                    (q["id"], subject, q.get("topic"), number, json.dumps(q, ensure_ascii=False)))

        # 좋은 자료: 처음에는 기본 폴더 하나를 만들어 둬요.
        if conn.execute("SELECT COUNT(*) FROM folders").fetchone()[0] == 0:
            conn.execute("INSERT INTO folders (name, created_at) VALUES ('내 자료', datetime('now','localtime'))")
        UPLOAD_DIR.mkdir(exist_ok=True)

        # 카드: JSON 파일을 읽어서 넣어요. 같은 id가 있으면 내용만 새로 고쳐요.
        for subject, _name, _exam, filename in SUBJECTS:
            path = DATA_DIR / filename
            if not path.exists():
                continue
            cards = json.loads(path.read_text(encoding="utf-8"))
            # enumerate: 카드마다 0, 1, 2 ... 번호를 붙여 줘요 → 이 번호가 '순서'가 돼요
            for number, c in enumerate(cards):
                conn.execute(
                    """INSERT INTO cards (id, subject, kind, grp, stars, data, seq)
                       VALUES (?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(id) DO UPDATE SET
                         kind=excluded.kind, grp=excluded.grp, stars=excluded.stars,
                         data=excluded.data, seq=excluded.seq""",
                    (c["id"], subject, c["k"], c.get("g"), c.get("s", 0),
                     json.dumps(c, ensure_ascii=False), number),
                )


def drop_favorite(conn, kind, ref):
    """항목을 지울 때 즐겨찾기에서도 빼요."""
    conn.execute("DELETE FROM favorites WHERE kind = ? AND ref = ?", (kind, str(ref)))


def used_bytes(conn):
    """올린 자료와 악보 파일의 크기 합계."""
    return conn.execute("""SELECT (SELECT COALESCE(SUM(size), 0) FROM files)
                               + (SELECT COALESCE(SUM(size), 0) FROM score_files)""").fetchone()[0]


def get_config(key):
    """app_config 표에서 값 하나 꺼내기 (없으면 None)."""
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM app_config WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_config(key, value):
    """app_config 표에 값 저장 (있으면 덮어쓰기)."""
    with get_conn() as conn:
        conn.execute("INSERT INTO app_config (key, value) VALUES (?, ?) "
                     "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
