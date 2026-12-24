"""
favorites.py — 즐겨찾기 (별 버튼)

카드, 문제, 정리본, 파일, 글, 악보에 별을 달아 두면 홈과 /favorites 에 모여요.
favorites 표에는 '종류(kind)'와 '번호(ref)'만 저장하고, 제목은 볼 때마다 원래 표에서 읽어요.

  /favorites          → 즐겨찾기 전체 목록
  /favorites/toggle   → 별 켜기 / 끄기 (POST)
"""
import json

from flask import Blueprint, abort, redirect, render_template, request, url_for

import db
from common import card_label, card_url, now_str, safe_next

bp = Blueprint("favorites", __name__, url_prefix="/favorites")

KINDS = {"card", "question", "doc", "file", "post", "score"}


def is_fav(kind, ref):
    """별이 켜져 있는지 (화면 틀에서 써요)."""
    with db.get_conn() as conn:
        return conn.execute("SELECT 1 FROM favorites WHERE kind = ? AND ref = ?",
                            (kind, str(ref))).fetchone() is not None


def describe(conn, kind, ref):
    """즐겨찾기 한 개의 제목과 주소. 원래 항목이 없어졌으면 None."""
    if kind == "card":
        r = conn.execute("SELECT subject, data FROM cards WHERE id = ?", (ref,)).fetchone()
        return r and dict(kind="카드", color="blue", title=card_label(json.loads(r["data"])),
                          url=card_url(r["subject"], ref))
    if kind == "question":
        r = conn.execute("SELECT subject, data FROM questions WHERE id = ?", (ref,)).fetchone()
        return r and dict(kind="문제", color="violet", title=json.loads(r["data"])["question"],
                          url=url_for("quiz.solve", subject=r["subject"], qid=ref))
    if kind == "doc":
        title = next((d[1] for d in db.DOCS if d[0] == ref), None)
        return title and dict(kind="정리본", color="blue", title=title, url=url_for("doc_view", slug=ref))
    if kind == "file":
        r = conn.execute("SELECT name FROM files WHERE id = ?", (ref,)).fetchone()
        return r and dict(kind="자료", color="green", title=r["name"], url=url_for("library.view", file_id=ref))
    if kind == "post":
        r = conn.execute("SELECT category, title FROM posts WHERE id = ?", (ref,)).fetchone()
        return r and dict(kind=r["category"], color="green", title=r["title"], url=url_for("posts.view", post_id=ref))
    if kind == "score":
        r = conn.execute("SELECT title FROM scores WHERE id = ?", (ref,)).fetchone()
        return r and dict(kind="악보", color="orange", title=r["title"], url=url_for("scores.view", score_id=ref))
    return None


def load(conn, limit=None):
    """즐겨찾기를 최근에 단 순서로 돌려줘요."""
    found = []
    for f in conn.execute("SELECT kind, ref FROM favorites ORDER BY created_at DESC, rowid DESC"):
        item = describe(conn, f["kind"], f["ref"])
        if item:
            found.append(item)
        if limit and len(found) == limit:
            break
    return found


@bp.route("/")
def index():
    with db.get_conn() as conn:
        return render_template("favorites.html", items=load(conn))


@bp.route("/toggle", methods=["POST"])
def toggle():
    kind, ref = request.form.get("kind", ""), request.form.get("ref", "")
    if kind not in KINDS:
        abort(400)
    with db.get_conn() as conn:
        removed = conn.execute("DELETE FROM favorites WHERE kind = ? AND ref = ?", (kind, ref)).rowcount
        if not removed:
            if not describe(conn, kind, ref):
                abort(404)
            conn.execute("INSERT INTO favorites (kind, ref, created_at) VALUES (?, ?, ?)", (kind, ref, now_str()))
    if request.headers.get("X-Requested-With") == "fetch":   # 화면을 새로 열지 않고 별만 바꿀 때 (base.html)
        return {"on": not removed}
    return redirect(safe_next(request.form.get("next"), url_for("favorites.index")))
