"""
app.py — 버개미 포털의 '본체' 파일

Flask에서는 "어떤 주소(URL)로 들어오면 어떤 함수를 실행할지"를
@app.route("주소") 로 정해 줍니다. 이 연결을 '라우트(route)'라고 불러요.

  /                 → home()      : 홈 (시험 준비·좋은 자료·악보, 최근 항목, 즐겨찾기)
  /exam             → exam()      : 시험 준비 (D-day, 과목별 진도, 학습량)
  /study            → study()     : 암기카드 공부 화면
  /mark  (POST)     → mark()      : '외웠음/헷갈림' 결과 저장
  /note  (POST)     → note()      : 카드에 적은 내 메모 저장
  /docs             → docs()      : 시험 정리본 목록
  /search           → search()    : 카드·문제·자료·악보 한꺼번에 찾기
  /settings         → settings()  : 시험 날짜 바꾸기
  /reset (POST)     → reset()     : 학습 기록 초기화
  /login, /logout   → 로그인 / 로그아웃
  /setup            → 처음 실행할 때 비밀번호 만들기

좋은 자료(library.py, posts.py), 악보(scores.py), 예상문제(quiz.py), 즐겨찾기(favorites.py)는
파일을 따로 두었어요.

실행 방법:  python app.py   →  브라우저에서 http://127.0.0.1:5000
"""
import json
import math
import random
import re
from datetime import date, timedelta

from flask import Flask, abort, flash, redirect, render_template, request, send_from_directory, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import db
import favorites
import library
import posts
import quiz
import scores
from common import card_label, card_url, now_str, safe_next, when_label

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024   # 한 번에 올릴 수 있는 파일 크기: 20MB
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"         # 다른 사이트에서 몰래 보내는 요청 막기
app.register_blueprint(library.bp)                    # 좋은 자료: 폴더와 파일 (library.py)
app.register_blueprint(posts.bp)                      # 좋은 자료: 글 (posts.py)
app.register_blueprint(scores.bp)                     # 악보 (scores.py)
app.register_blueprint(favorites.bp)                  # 즐겨찾기 (favorites.py)
app.register_blueprint(quiz.bp)                       # 예상문제 (quiz.py)

# 프로그램이 시작될 때(직접 실행이든, 서버(PythonAnywhere)가 불러오든) DB를 준비해요.
db.init_db()
app.secret_key = db.get_config("secret_key")          # 로그인 상태를 안전하게 보관하는 열쇠
app.permanent_session_lifetime = timedelta(days=30)   # '로그인 유지' 기간

SUBJECT_NAMES = {code: name for code, name, _exam, _file in db.SUBJECTS}
DOCS_DIR = db.BASE_DIR / "docs"
SCOPES = {"all": "외운 카드: 모두 포함", "hideKnown": "외운 카드 제외", "missOnly": "헷갈린 카드만",
          "noted": "메모한 카드만"}
ORDERS = {"shuffle": "섞어서 보기", "seq": "순서대로 보기"}
NOTE_MAX = 5000   # 메모 한 개의 최대 글자 수


app.jinja_env.globals["is_fav"] = favorites.is_fav     # 화면 틀에서 별이 켜졌는지 확인할 때 써요


@app.context_processor
def style_version():
    """디자인 파일 주소 뒤에 붙일 번호. style.css를 고치면 번호가 바뀌어서 브라우저가 새 디자인을 바로 받아 와요."""
    return {"style_v": int((db.BASE_DIR / "static" / "style.css").stat().st_mtime)}


# ─────────────────────────────── 로그인 ───────────────────────────────
# 비밀번호는 그대로 저장하지 않고 '해시'(되돌릴 수 없는 암호문)로 바꿔 저장해요.
OPEN_PAGES = {"login", "setup", "static"}   # 로그인 없이 열 수 있는 화면


@app.before_request
def require_login():
    """모든 요청 전에 먼저 실행돼요. 로그인 안 했으면 로그인 화면으로 보내요."""
    if request.endpoint in OPEN_PAGES:
        return None
    if db.get_config("password_hash") is None:
        return redirect(url_for("setup"))       # 비밀번호가 아직 없으면 만들기부터
    if not session.get("logged_in"):
        return redirect(url_for("login", next=request.path))
    return None


@app.route("/setup", methods=["GET", "POST"])
def setup():
    """처음 한 번: 비밀번호 만들기. 이미 만들었으면 로그인 화면으로."""
    if db.get_config("password_hash") is not None:
        return redirect(url_for("login"))
    error = ""
    if request.method == "POST":
        pw, pw2 = request.form.get("pw", ""), request.form.get("pw2", "")
        if len(pw) < 8:
            error = "비밀번호는 8자 이상으로 만들어 주세요."
        elif pw != pw2:
            error = "두 비밀번호가 서로 달라요."
        else:
            db.set_config("password_hash", generate_password_hash(pw))
            session.permanent = True
            session["logged_in"] = True
            return redirect(url_for("home"))
    return render_template("login.html", mode="setup", error=error)


@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""
    if request.method == "POST":
        stored = db.get_config("password_hash")
        if stored and check_password_hash(stored, request.form.get("pw", "")):
            session.permanent = request.form.get("remember") == "1"
            session["logged_in"] = True
            return redirect(safe_next(request.args.get("next"), url_for("home")))
        error = "비밀번호가 맞지 않아요."
    return render_template("login.html", mode="login", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ─────────────────────────────── 홈 ───────────────────────────────
def exam_list(conn):
    """시험 이름, 날짜, 남은 날 수 (가까운 시험부터, 끝난 시험은 맨 뒤)."""
    today = date.today()
    rows = [dict(code=e["code"], name=e["name"], date=e["exam_date"],
                 dday=(date.fromisoformat(e["exam_date"]) - today).days)
            for e in conn.execute("SELECT * FROM exams ORDER BY exam_date")]
    return sorted(rows, key=lambda e: e["dday"] < 0)


def card_exam_dday(exams):
    """암기카드가 있는 시험 중 가장 가까운 시험까지 남은 날 수 (없으면 None)."""
    codes = {exam_code for _code, _name, exam_code, _file in db.SUBJECTS}
    return min([e["dday"] for e in exams if e["code"] in codes and e["dday"] >= 0], default=None)


def card_totals(conn):
    """암기카드 전체 진도와 오늘 본 카드 수."""
    row = conn.execute("""SELECT COUNT(*) AS total, COALESCE(SUM(s.last_result = 'know'), 0) AS known
                          FROM cards c LEFT JOIN card_state s ON s.card_id = c.id""").fetchone()
    seen = conn.execute("SELECT COUNT(*) FROM study_log WHERE studied_at LIKE ?",
                        (date.today().isoformat() + "%",)).fetchone()[0]
    return dict(total=row["total"], known=row["known"], today=seen,
                pct=round(row["known"] / row["total"] * 100) if row["total"] else 0)


def quiz_totals(conn):
    """예상문제 전체 진도와 정답률."""
    q = conn.execute(
        """SELECT COUNT(*) AS total, COUNT(s.qid) AS solved, COALESCE(SUM(s.last_correct), 0) AS right_
           FROM questions q LEFT JOIN quiz_state s ON s.qid = q.id""").fetchone()
    return dict(total=q["total"], solved=q["solved"], wrong=q["solved"] - q["right_"],
                pct=round(q["solved"] / q["total"] * 100) if q["total"] else 0,
                rate=round(q["right_"] / q["solved"] * 100) if q["solved"] else None)


@app.route("/")
def home():
    """첫 화면: 검색창, 큰 카드 3개(시험 준비·좋은 자료·악보), 최근 본 항목, 즐겨찾기."""
    with db.get_conn() as conn:
        exams = exam_list(conn)
        file_count = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]
        post_counts = dict(conn.execute("SELECT category, COUNT(*) FROM posts GROUP BY category").fetchall())
        last_post = conn.execute("SELECT title, updated_at FROM posts ORDER BY updated_at DESC, id DESC").fetchone()
        score_counts = conn.execute("""SELECT instrument, COUNT(*) AS n FROM scores WHERE instrument != ''
                                       GROUP BY instrument ORDER BY n DESC, instrument LIMIT 4""").fetchall()
        score_total = conn.execute("SELECT COUNT(*) FROM scores").fetchone()[0]
        playing = conn.execute(
            """SELECT s.title, (SELECT COUNT(*) FROM score_practice p WHERE p.score_id = s.id) AS days FROM scores s
               WHERE s.status = '연습 중' ORDER BY s.updated_at DESC, s.id DESC""").fetchone()
        view = dict(cards=card_totals(conn), quiz=quiz_totals(conn), recents=recent_items(conn),
                    favs=favorites.load(conn, 6),
                    popular=[r[0] for r in conn.execute("SELECT q FROM search_log ORDER BY n DESC, last_at DESC LIMIT 6")])
    today = date.today()
    return render_template("home.html", exams=exams, next_dday=card_exam_dday(exams),
                           today_label=f"{today.month}월 {today.day}일 {'월화수목금토일'[today.weekday()]}요일",
                           file_count=file_count, post_counts=post_counts, last_post=last_post,
                           last_post_when=when_label(last_post["updated_at"]) if last_post else "",
                           score_counts=score_counts, score_total=score_total, playing=playing, **view)


# ─────────────────────────────── 시험 준비 ───────────────────────────────
@app.route("/exam")
def exam():
    """시험 준비 첫 화면: D-day, 과목별 진도, 취약 카드, 최근 14일 학습량."""
    today = date.today()
    with db.get_conn() as conn:
        exams = exam_list(conn)
        ddays = {e["code"]: e["dday"] for e in exams}

        # 과목별 진도: 전체 카드 수, 외운 수, 헷갈린 수
        subjects = []
        for code, name, exam_code, _file in db.SUBJECTS:
            row = conn.execute(
                """SELECT COUNT(*) AS total,
                          SUM(CASE WHEN s.last_result='know' THEN 1 ELSE 0 END) AS known,
                          SUM(CASE WHEN s.last_result='miss' THEN 1 ELSE 0 END) AS missed
                   FROM cards c LEFT JOIN card_state s ON s.card_id = c.id
                   WHERE c.subject = ?""", (code,)).fetchone()
            total, known, missed = row["total"], row["known"] or 0, row["missed"] or 0
            days_left, left = ddays.get(exam_code, 0), total - known
            # 오늘 학습량 = 남은 카드 ÷ 남은 날짜 (최소 10장)
            daily = max(10, math.ceil(left / days_left)) if days_left > 0 and left > 0 else 0
            subjects.append(dict(code=code, name=name, total=total, known=known,
                                 missed=missed, left=left, daily=daily,
                                 pct=round(known / total * 100) if total else 0,
                                 doc_url=subject_doc_url(code)))

        # 최근 14일 날짜별 학습량 (막대그래프용)
        start = today - timedelta(days=13)
        rows = conn.execute(
            """SELECT substr(studied_at,1,10) AS d, COUNT(*) AS n FROM study_log
               WHERE studied_at >= ? GROUP BY d""", (start.isoformat(),)).fetchall()
        counts = {r["d"]: r["n"] for r in rows}
        days = [(start + timedelta(days=i)) for i in range(14)]
        history = [dict(label=f"{d.month}/{d.day}", n=counts.get(d.isoformat(), 0)) for d in days]
        peak = max([h["n"] for h in history] + [1])

        # 가장 많이 헷갈린 카드 5장 (취약 카드)
        weak = conn.execute(
            """SELECT c.id, c.subject, c.data, s.miss_count FROM card_state s JOIN cards c ON c.id = s.card_id
               WHERE s.last_result='miss' ORDER BY s.miss_count DESC, s.updated_at DESC LIMIT 5"""
        ).fetchall()
        weak = [dict(label=card_label(json.loads(w["data"])), miss=w["miss_count"],
                     url=card_url(w["subject"], w["id"])) for w in weak]
        totals = dict(cards=card_totals(conn), quiz=quiz_totals(conn))

    return render_template("exam.html", exams=exams, subjects=subjects, next_dday=card_exam_dday(exams),
                           history=history, peak=peak, weak=weak, doc_count=len(db.DOCS), **totals)


def subject_doc_url(subject):
    """과목의 정리본 주소. 정리본이 여러 개면 정리본 목록으로 보내고, 없으면 None."""
    slugs = [slug for slug, _title, subj, _grp in db.DOCS if subj == subject]
    if not slugs:
        return None
    return url_for("doc_view", slug=slugs[0]) if len(slugs) == 1 else url_for("docs")


def recent_items(conn, limit=6):
    """최근 공부한 카드, 푼 문제, 올린 파일, 쓴 글, 연습한 악보를 시간순으로 섞어서 돌려줘요 (홈 화면용)."""
    items = []
    for r in conn.execute(
            """SELECT c.id, c.subject, c.data, s.updated_at FROM card_state s JOIN cards c ON c.id = s.card_id
               ORDER BY s.updated_at DESC LIMIT ?""", (limit,)):
        items.append(dict(kind="카드", color="blue", title=card_label(json.loads(r["data"])),
                          at=r["updated_at"], url=card_url(r["subject"], r["id"])))
    for r in conn.execute(
            """SELECT q.id, q.subject, q.data, s.updated_at FROM quiz_state s JOIN questions q ON q.id = s.qid
               ORDER BY s.updated_at DESC LIMIT ?""", (limit,)):
        items.append(dict(kind="문제", color="violet", title=json.loads(r["data"])["question"],
                          at=r["updated_at"], url=url_for("quiz.solve", subject=r["subject"], qid=r["id"])))
    for r in conn.execute("SELECT id, name, uploaded_at FROM files ORDER BY uploaded_at DESC LIMIT ?", (limit,)):
        items.append(dict(kind="자료", color="green", title=r["name"],
                          at=r["uploaded_at"], url=url_for("library.view", file_id=r["id"])))
    for r in conn.execute("SELECT id, category, title, updated_at FROM posts ORDER BY updated_at DESC LIMIT ?", (limit,)):
        items.append(dict(kind=r["category"], color="green", title=r["title"],
                          at=r["updated_at"], url=url_for("posts.view", post_id=r["id"])))
    for r in conn.execute("SELECT id, title, updated_at FROM scores ORDER BY updated_at DESC LIMIT ?", (limit,)):
        items.append(dict(kind="악보", color="orange", title=r["title"],
                          at=r["updated_at"], url=url_for("scores.view", score_id=r["id"])))
    items.sort(key=lambda i: i["at"], reverse=True)
    for i in items:
        i["when"] = when_label(i["at"])
    return items[:limit]


# ─────────────────────────────── 검색 ───────────────────────────────
SEARCH_LIMIT = 20   # 종류마다 화면에 보여 줄 최대 개수


@app.route("/search")
def search():
    """검색어의 낱말이 모두 들어 있는 카드, 문제, 정리본, 자료, 악보를 찾아요."""
    q = request.args.get("q", "").strip()[:100]
    words = q.lower().split()

    def hit(*texts):
        joined = " ".join(t for t in texts if t).lower()
        return all(w in joined for w in words)

    cards, questions, guides, docs, sheets = [], [], [], [], []
    if words:
        with db.get_conn() as conn:
            for r in conn.execute("""SELECT c.id, c.subject, c.data, n.body AS note FROM cards c
                                     LEFT JOIN card_notes n ON n.card_id = c.id ORDER BY c.subject, c.seq"""):
                c = json.loads(r["data"])
                if hit(card_label(c), c.get("ch"), c.get("a"), c.get("w"), r["note"], *c.get("p", []), *c.get("tx", [])):
                    cards.append(dict(title=card_label(c), sub=f'{SUBJECT_NAMES[r["subject"]]} · {c["k"]}',
                                      url=card_url(r["subject"], r["id"])))
            for r in conn.execute("SELECT id, subject, data FROM questions ORDER BY subject, seq"):
                c = json.loads(r["data"])
                if hit(c["question"], c.get("box"), c.get("topic"), *c["choices"]):
                    questions.append(dict(title=c["question"], sub=f'{quiz.SUBJECTS[r["subject"]]} · {c["topic"]}',
                                          url=url_for("quiz.solve", subject=r["subject"], qid=r["id"])))
            for r in conn.execute("SELECT * FROM posts ORDER BY updated_at DESC"):
                if hit(r["title"], r["source"], r["body"], r["category"]):
                    docs.append(dict(title=r["title"], sub=" · ".join(filter(None, (r["category"], r["source"]))),
                                     url=url_for("posts.view", post_id=r["id"])))
            for r in conn.execute("SELECT * FROM scores ORDER BY title"):
                if hit(r["title"], r["artist"], r["instrument"], r["memo"]):
                    sheets.append(dict(title=r["title"], url=url_for("scores.view", score_id=r["id"]),
                                       sub=" · ".join(filter(None, (r["artist"], r["instrument"], r["status"])))))
            for r in conn.execute("SELECT id, name FROM folders ORDER BY name"):
                if hit(r["name"]):
                    docs.append(dict(title=r["name"], sub="폴더", url=url_for("library.folder", folder_id=r["id"])))
            for r in conn.execute("""SELECT x.id, x.name, f.name AS folder FROM files x
                                     JOIN folders f ON f.id = x.folder_id ORDER BY x.name"""):
                if hit(r["name"]):
                    docs.append(dict(title=r["name"], sub=r["folder"], url=url_for("library.view", file_id=r["id"])))
        for slug, title, _subj, _grp in db.DOCS:
            if hit(title):
                guides.append(dict(title=title, sub="시험 정리본", url=url_for("doc_view", slug=slug)))

        if cards or questions or guides or docs or sheets:
            remember_search(" ".join(q.split()))

    groups = [dict(name="암기카드", kind="카드", color="blue", rows=cards),
              dict(name="예상문제", kind="문제", color="violet", rows=questions),
              dict(name="시험 정리본", kind="정리본", color="blue", rows=guides),
              dict(name="좋은 자료", kind="자료", color="green", rows=docs),
              dict(name="악보", kind="악보", color="orange", rows=sheets)]
    return render_template("search.html", q=q, groups=groups, limit=SEARCH_LIMIT,
                           total=sum(len(g["rows"]) for g in groups))


def remember_search(q):
    """결과가 있었던 검색어를 세어 둬요 (홈의 '자주 찾는 검색어')."""
    with db.get_conn() as conn:
        conn.execute("""INSERT INTO search_log (q, n, last_at) VALUES (?, 1, ?)
                        ON CONFLICT(q) DO UPDATE SET n = n + 1, last_at = excluded.last_at""", (q, now_str()))


# ─────────────────────────────── 암기카드 ───────────────────────────────
@app.route("/study")
def study():
    # 주소 뒤에 붙은 값(?kind=OX&scope=hideKnown ...)을 읽어요. 없으면 기본값.
    subject = request.args.get("subject", "sangbeop")
    if subject not in SUBJECT_NAMES:
        subject = "sangbeop"
    kind = request.args.get("kind", "전체")
    grp = request.args.get("grp", "")
    star = request.args.get("star") == "1"
    scope = request.args.get("scope", "all")
    card_id = request.args.get("id")          # 지금 보고 있는 카드 (정답 보기 때 사용)
    show = request.args.get("show") == "1"    # 정답을 펼쳤는지
    pick = request.args.get("pick")           # OX에서 고른 답
    stay = request.args.get("stay") == "1"    # 다음 카드로 넘기지 않고 id 카드를 그대로 열기 (홈·검색에서 올 때)
    order = request.args.get("order", "seq")   # 'shuffle'(섞기) 또는 'seq'(순서대로)
    nav = request.args.get("nav", "next")          # 순서대로 볼 때 'next'(다음) / 'prev'(이전)
    if order not in ORDERS:
        order = "shuffle"

    # 조건에 맞는 카드만 고르는 SQL을 조립해요.
    sql = """SELECT c.*, s.last_result, n.body AS note, n.updated_at AS note_at FROM cards c
             LEFT JOIN card_state s ON s.card_id = c.id
             LEFT JOIN card_notes n ON n.card_id = c.id WHERE c.subject = ?"""
    params = [subject]
    if kind != "전체":
        sql += " AND c.kind = ?"; params.append(kind)
    if grp:
        sql += " AND (c.grp IS NULL OR c.grp = ?)"; params.append(grp)
    if star:
        sql += " AND (c.kind NOT IN ('조문', '이론', '용어') OR c.stars >= 3)"
    if scope == "hideKnown":
        sql += " AND (s.last_result IS NULL OR s.last_result != 'know')"
    elif scope == "missOnly":
        sql += " AND s.last_result = 'miss'"
    elif scope == "noted":
        sql += " AND n.card_id IS NOT NULL"

    sql += " ORDER BY c.seq"                  # 정리본 순서대로 정렬

    with db.get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
        # 이 과목에 있는 카드 종류와 범위 목록 (필터 버튼용, 정리본 순서대로)
        kinds = ["전체"] + [r[0] for r in conn.execute(
            "SELECT kind FROM cards WHERE subject = ? GROUP BY kind ORDER BY MIN(seq)", (subject,))]
        groups = [r[0] for r in conn.execute(
            """SELECT grp FROM cards WHERE subject = ? AND kind IN ('조문', '이론', '용어') AND grp IS NOT NULL
               GROUP BY grp ORDER BY MIN(seq)""", (subject,))]
        # 방금 본 카드의 순서 번호 (필터에서 빠졌더라도 찾을 수 있게 따로 조회)
        cur = conn.execute("SELECT seq FROM cards WHERE id = ?", (card_id,)).fetchone() if card_id else None

    filters = dict(subject=subject, kind=kind, grp=grp, star="1" if star else "", scope=scope, order=order)
    card = None
    position = 0
    if rows:
        same = [r for r in rows if r["id"] == card_id]
        if card_id and (show or pick or stay) and same:
            # 정답 보기 중이거나 카드를 콕 집어 열었으면 같은 카드
            row = same[0]
        elif order == "seq":
            # 순서대로: 방금 본 카드의 다음(또는 이전) 카드. 끝에 닿으면 처음(또는 끝)으로 돌아가요.
            if cur is None:
                row = rows[0]
            elif nav == "prev":
                before = [r for r in rows if r["seq"] < cur["seq"]]
                row = before[-1] if before else rows[-1]
            else:
                after = [r for r in rows if r["seq"] > cur["seq"]]
                row = after[0] if after else rows[0]
        else:
            # 섞어서: 무작위로 한 장 (방금 본 카드는 피해서)
            pool = [r for r in rows if r["id"] != card_id] or rows
            row = random.choice(pool)
        position = rows.index(row) + 1
        card = json.loads(row["data"])
        card["last_result"] = row["last_result"]
        card["memo"] = row["note"] or ""       # 'note'는 카드 원본에 이미 있는 이름이라 'memo'로
        card["memo_when"] = when_label(row["note_at"]) if row["note_at"] else ""
        card["doc_link"] = doc_link_for(subject, card)
        if pick:
            show = True

    return render_template("study.html", card=card, count=len(rows), show=show, pick=pick,
                           position=position, filters=filters, kinds=kinds, groups=groups,
                           scopes=SCOPES, orders=ORDERS, subjects=SUBJECT_NAMES, note_max=NOTE_MAX)


def keep_filters():
    """카드 화면에서 함께 보낸 필터 조건 (저장한 뒤에도 같은 조건으로 돌아가려고)."""
    return {k: request.form.get(k, "") for k in ("subject", "kind", "grp", "star", "scope", "order")}


def save_note(conn, card_id):
    """메모 칸의 글을 저장해요. 고치지 않았으면 그대로 두고, 비웠으면 메모를 지워요."""
    # 브라우저가 보내는 줄바꿈(CRLF)을 파이썬 줄바꿈 하나로 맞춰요
    body, before = (request.form.get(k, "").replace("\r\n", "\n").strip() for k in ("memo", "memo_was"))
    if body == before:
        return
    if not body:
        conn.execute("DELETE FROM card_notes WHERE card_id = ?", (card_id,))
        return
    # 실제로 있는 카드일 때만 저장돼요
    conn.execute(
        """INSERT INTO card_notes (card_id, body, updated_at) SELECT id, ?, ? FROM cards WHERE id = ?
           ON CONFLICT(card_id) DO UPDATE SET body = excluded.body, updated_at = excluded.updated_at""",
        (body[:NOTE_MAX], now_str(), card_id))


@app.route("/note", methods=["POST"])
def note():
    """'메모 저장' 버튼: 메모만 저장하고, 보던 카드의 정답 화면으로 돌아가요."""
    card_id = request.form["card_id"]
    with db.get_conn() as conn:
        save_note(conn, card_id)
        left = conn.execute("SELECT 1 FROM card_notes WHERE card_id = ?", (card_id,)).fetchone()
    keep = keep_filters()
    if keep["scope"] == "noted" and not left:
        return redirect(url_for("study", id=card_id, **keep))   # 메모를 지워 목록에서 빠졌으면 다음 카드로
    return redirect(url_for("study", id=card_id, show="1", pick=request.form.get("pick") or None,
                            _anchor="memo", **keep))


@app.route("/mark", methods=["POST"])
def mark():
    """'외웠음/헷갈림' 버튼을 누르면 여기로 와요. 기록을 저장하고 다음 카드로 이동."""
    card_id = request.form["card_id"]
    result = request.form["result"]           # 'know' 또는 'miss'
    if result not in ("know", "miss"):
        return redirect(url_for("study"))
    with db.get_conn() as conn:
        conn.execute(
            f"""INSERT INTO card_state (card_id, last_result, {result}_count, updated_at)
                VALUES (?, ?, 1, ?)
                ON CONFLICT(card_id) DO UPDATE SET
                  last_result = excluded.last_result,
                  {result}_count = {result}_count + 1,
                  updated_at = excluded.updated_at""",
            (card_id, result, now_str()))
        conn.execute("INSERT INTO study_log (card_id, result, studied_at) VALUES (?, ?, ?)",
                     (card_id, result, now_str()))
        save_note(conn, card_id)              # 메모를 적고 '메모 저장'을 안 눌렀어도 함께 저장
    # 필터 조건은 그대로 유지한 채 다음 카드로
    return redirect(url_for("study", id=card_id, **keep_filters()))


# ─────────────────────────────── 시험 정리본 ───────────────────────────────
_doc_cache = {}


def load_doc(slug):
    """정리본 HTML을 읽고, 목차(제목 목록)를 뽑아 둬요. 한 번 읽으면 기억(cache)해 둬요."""
    if slug not in _doc_cache:
        html = (DOCS_DIR / f"{slug}.html").read_text(encoding="utf-8")
        # <h1 id="...">제목</h1> 형태에서 (단계, id, 제목글자) 를 뽑아요
        heads = [(int(lv), hid, re.sub(r"<[^>]+>", "", text).strip())
                 for lv, hid, text in re.findall(r'<h([1-3]) id="([^"]*)"[^>]*>(.*?)</h\1>', html)]
        _doc_cache[slug] = (html, heads)
    return _doc_cache[slug]


def doc_link_for(subject, card):
    """조문 카드라면, 정리본에서 그 조문이 있는 위치(#id) 주소를 만들어 줘요."""
    if card.get("k") not in ("조문", "이론"):
        return None
    for slug, _title, subj, grp in db.DOCS:
        if subj == subject and (not grp or grp == card.get("g")):
            for level, hid, text in load_doc(slug)[1]:
                if text.startswith(card["no"] + "(") or text.startswith(card["no"] + " ") or text == card["no"]:
                    return url_for("doc_view", slug=slug) + "#" + hid
    return None


@app.route("/docs")
def docs():
    """시험 정리본 목록."""
    items = [dict(slug=slug, title=title, subject=SUBJECT_NAMES[subj],
                  size=library.human_size((DOCS_DIR / f"{slug}.docx").stat().st_size))
             for slug, title, subj, _grp in db.DOCS if (DOCS_DIR / f"{slug}.docx").exists()]
    return render_template("docs.html", items=items)


@app.route("/docs/<slug>")
def doc_view(slug):
    match = [d for d in db.DOCS if d[0] == slug]
    if not match:
        abort(404)
    html, heads = load_doc(slug)
    toc = [h for h in heads if h[0] <= 2]          # 목차에는 큰 제목(h1, h2)만
    return render_template("doc_view.html", slug=slug, title=match[0][1], html=html, toc=toc)


@app.errorhandler(413)
def too_large(_e):
    flash("파일이 너무 커요. 한 번에 20MB까지 올릴 수 있어요.")
    return redirect(request.referrer or url_for("library.index"))


@app.route("/docs/<slug>/download")
def doc_download(slug):
    match = [d for d in db.DOCS if d[0] == slug]
    if not match:
        abort(404)
    # 내려받을 때 보이는 파일 이름은 한글 제목으로
    name = match[0][1].split(" — ")[0].replace(" ", "_") + "_정리본.docx"
    return send_from_directory(DOCS_DIR, f"{slug}.docx", as_attachment=True, download_name=name)


# ─────────────────────────────── 설정 ───────────────────────────────
@app.route("/settings", methods=["GET", "POST"])
def settings():
    message = ""
    with db.get_conn() as conn:
        if request.method == "POST" and request.form.get("form") == "password":
            # 비밀번호 바꾸기
            old, new = request.form.get("old", ""), request.form.get("new", "")
            if not check_password_hash(db.get_config("password_hash"), old):
                message = "지금 비밀번호가 맞지 않아요."
            elif len(new) < 8:
                message = "새 비밀번호는 8자 이상이어야 해요."
            else:
                db.set_config("password_hash", generate_password_hash(new))
                message = "비밀번호를 바꿨어요."
        elif request.method == "POST":
            for code in request.form:
                value = request.form[code]
                try:
                    date.fromisoformat(value)  # 날짜 형식이 맞는지 확인
                except ValueError:
                    continue
                conn.execute("UPDATE exams SET exam_date = ? WHERE code = ?", (value, code))
            message = "저장했어요."
        exams = conn.execute("SELECT * FROM exams ORDER BY name").fetchall()
    return render_template("settings.html", exams=exams, message=message)


@app.route("/reset", methods=["POST"])
def reset():
    with db.get_conn() as conn:
        conn.execute("DELETE FROM card_state")
        conn.execute("DELETE FROM study_log")
    return redirect(url_for("settings"))


@app.route("/search/forget", methods=["POST"])
def search_forget():
    """'자주 찾는 검색어' 기록을 비워요."""
    with db.get_conn() as conn:
        conn.execute("DELETE FROM search_log")
    flash("검색 기록을 지웠어요.")
    return redirect(url_for("settings"))


if __name__ == "__main__":
    # host="0.0.0.0" 으로 바꾸면 같은 와이파이의 휴대폰에서도 접속할 수 있어요 (README 참고).
    app.run(host="127.0.0.1", port=5000, debug=True)
