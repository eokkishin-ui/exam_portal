"""
scores.py — 악보 (곡 정보와 악보 파일, 연습 기록)

곡 하나(scores 표)에 악보 파일(score_files 표)을 여러 개 붙일 수 있어요.
휴대폰으로 찍은 악보 사진 여러 장도 한 곡으로 묶여요.

  /scores                         → 악보 목록 (악기·연습 상태로 고르기)
  /scores/new                     → 새 악보 올리기
  /scores/<번호>                   → 악보 보기
  /scores/<번호>/edit              → 곡 정보 고치기
  /scores/<번호>/files   (POST)    → 악보 파일 더 올리기
  /scores/<번호>/practice (POST)   → 오늘 연습 기록하기 / 취소하기
  /scores/<번호>/delete  (POST)    → 곡과 악보 파일 지우기
  /scores/file/<번호>              → 악보 파일 원본 (…/download 내려받기, …/delete 지우기)
"""
from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, send_from_directory, url_for

import db
from common import clean_text, now_str
from library import ext_of, store_file

bp = Blueprint("scores", __name__, url_prefix="/scores")

ALLOWED = {"pdf", "jpg", "jpeg", "png", "gif", "webp"}   # 화면에서 바로 볼 수 있는 종류만
STATUSES = ["연습 전", "연습 중", "완성"]
INSTRUMENTS = ["피아노", "기타", "우쿨렐레", "바이올린", "플루트", "리코더", "하모니카", "노래"]   # 입력할 때 추천으로 보여 줘요


def get_score(score_id):
    with db.get_conn() as conn:
        score = conn.execute("SELECT * FROM scores WHERE id = ?", (score_id,)).fetchone()
    if score is None:
        abort(404)
    return score


def get_file(file_id):
    with db.get_conn() as conn:
        f = conn.execute("SELECT * FROM score_files WHERE id = ?", (file_id,)).fetchone()
    if f is None:
        abort(404)
    return f


def read_form():
    status = request.form.get("status", "")
    return dict(title=clean_text(request.form.get("title"), 200),
                artist=clean_text(request.form.get("artist"), 100),
                instrument=clean_text(request.form.get("instrument"), 30),
                status=status if status in STATUSES else STATUSES[0],
                link=clean_text(request.form.get("link"), 500),
                memo=clean_text(request.form.get("memo"), 5000))


def problem(score):
    """입력값에 문제가 있으면 안내 문구를, 없으면 빈 글자를 돌려줘요."""
    if not score["title"]:
        return "곡 제목을 적어 주세요."
    if score["link"] and not score["link"].startswith(("https://", "http://")):
        return "영상 주소는 https:// 로 시작해야 해요."
    return ""


def show_form(score, score_id=None, error=""):
    return render_template("score_form.html", score=score, score_id=score_id, error=error, statuses=STATUSES,
                           instruments=INSTRUMENTS, accept=accept())


def accept():
    """파일 고르기 창에서 보여 줄 종류."""
    return ",".join("." + e for e in sorted(ALLOWED))


def add_files(score_id):
    """함께 보낸 악보 파일을 저장해요."""
    saved, skipped = 0, []
    for f in request.files.getlist("files"):
        if not f or not f.filename:
            continue
        stored = store_file(f, ALLOWED)
        if stored is None:
            skipped.append(f.filename)
            continue
        with db.get_conn() as conn:
            conn.execute("""INSERT INTO score_files (score_id, name, stored_name, size, uploaded_at)
                            VALUES (?, ?, ?, ?, ?)""", (score_id, *stored, now_str()))
        saved += 1
    if saved:
        flash(f"악보 파일 {saved}개를 올렸어요.")
    if skipped:
        flash("악보는 PDF와 그림 파일만 올릴 수 있어요. 건너뛴 파일: " + ", ".join(skipped))


@bp.route("/")
def index():
    instrument, status = request.args.get("instrument", ""), request.args.get("status", "")
    sql = """SELECT s.*, (SELECT COUNT(*) FROM score_files f WHERE f.score_id = s.id) AS files,
                    (SELECT COUNT(*) FROM score_practice p WHERE p.score_id = s.id) AS practiced
             FROM scores s WHERE 1 = 1"""
    params = []
    if instrument:
        sql += " AND s.instrument = ?"; params.append(instrument)
    if status:
        sql += " AND s.status = ?"; params.append(status)
    with db.get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM scores").fetchone()[0]
        rows = conn.execute(sql + " ORDER BY s.title", params).fetchall()
        instruments = [r[0] for r in conn.execute(
            "SELECT instrument FROM scores WHERE instrument != '' GROUP BY instrument ORDER BY COUNT(*) DESC, instrument")]
    return render_template("scores.html", scores=rows, total=total, instruments=instruments, statuses=STATUSES,
                           instrument=instrument, status=status)


@bp.route("/new", methods=["GET", "POST"])
def new():
    if request.method == "GET":
        return show_form(dict(title="", artist="", instrument="", status=STATUSES[0], link="", memo=""))
    score = read_form()
    error = problem(score)
    if error:
        return show_form(score, error=error)
    with db.get_conn() as conn:
        cur = conn.execute("""INSERT INTO scores (title, artist, instrument, status, link, memo, created_at, updated_at)
                              VALUES (?, ?, ?, ?, ?, ?, ?, ?)""", (*score.values(), now_str(), now_str()))
    add_files(cur.lastrowid)
    return redirect(url_for("scores.view", score_id=cur.lastrowid))


@bp.route("/<int:score_id>")
def view(score_id):
    score = get_score(score_id)
    with db.get_conn() as conn:
        files = [dict(id=f["id"], name=f["name"], pdf=ext_of(f["name"]) == "pdf") for f in conn.execute(
            "SELECT * FROM score_files WHERE score_id = ? ORDER BY id", (score_id,))]
        days = [r[0] for r in conn.execute(
            "SELECT day FROM score_practice WHERE score_id = ? ORDER BY day DESC", (score_id,))]
    return render_template("score_view.html", score=score, files=files, days=days,
                           today=date.today().isoformat(), accept=accept())


@bp.route("/<int:score_id>/edit", methods=["GET", "POST"])
def edit(score_id):
    score = get_score(score_id)
    if request.method == "GET":
        return show_form(score, score_id)
    changed = read_form()
    error = problem(changed)
    if error:
        return show_form(changed, score_id, error)
    with db.get_conn() as conn:
        conn.execute("""UPDATE scores SET title = ?, artist = ?, instrument = ?, status = ?, link = ?, memo = ?,
                        updated_at = ? WHERE id = ?""", (*changed.values(), now_str(), score_id))
    return redirect(url_for("scores.view", score_id=score_id))


@bp.route("/<int:score_id>/files", methods=["POST"])
def upload(score_id):
    get_score(score_id)
    add_files(score_id)
    return redirect(url_for("scores.view", score_id=score_id))


@bp.route("/<int:score_id>/practice", methods=["POST"])
def practice(score_id):
    """오늘 연습을 기록해요. 이미 기록했으면 취소해요. (하루에 한 번만 세요)"""
    score, today = get_score(score_id), date.today().isoformat()
    with db.get_conn() as conn:
        undone = conn.execute("DELETE FROM score_practice WHERE score_id = ? AND day = ?", (score_id, today)).rowcount
        if not undone:
            conn.execute("INSERT INTO score_practice (score_id, day) VALUES (?, ?)", (score_id, today))
            # 처음 연습하면 상태도 '연습 중'으로 바꿔요
            status = STATUSES[1] if score["status"] == STATUSES[0] else score["status"]
            conn.execute("UPDATE scores SET status = ?, updated_at = ? WHERE id = ?", (status, now_str(), score_id))
    return redirect(url_for("scores.view", score_id=score_id))


@bp.route("/<int:score_id>/delete", methods=["POST"])
def delete(score_id):
    score = get_score(score_id)
    with db.get_conn() as conn:
        stored = [r[0] for r in conn.execute("SELECT stored_name FROM score_files WHERE score_id = ?", (score_id,))]
        conn.execute("DELETE FROM score_files WHERE score_id = ?", (score_id,))
        conn.execute("DELETE FROM score_practice WHERE score_id = ?", (score_id,))
        conn.execute("DELETE FROM scores WHERE id = ?", (score_id,))
        db.drop_favorite(conn, "score", score_id)
    for name in stored:
        (db.UPLOAD_DIR / name).unlink(missing_ok=True)
    flash(f"'{score['title']}' 악보를 지웠어요.")
    return redirect(url_for("scores.index"))


@bp.route("/file/<int:file_id>")
def raw(file_id):
    f = get_file(file_id)
    return send_from_directory(db.UPLOAD_DIR, f["stored_name"], download_name=f["name"])


@bp.route("/file/<int:file_id>/download")
def download(file_id):
    f = get_file(file_id)
    return send_from_directory(db.UPLOAD_DIR, f["stored_name"], as_attachment=True, download_name=f["name"])


@bp.route("/file/<int:file_id>/delete", methods=["POST"])
def file_delete(file_id):
    f = get_file(file_id)
    with db.get_conn() as conn:
        conn.execute("DELETE FROM score_files WHERE id = ?", (file_id,))
    (db.UPLOAD_DIR / f["stored_name"]).unlink(missing_ok=True)
    flash(f"'{f['name']}' 파일을 지웠어요.")
    return redirect(url_for("scores.view", score_id=f["score_id"]))
