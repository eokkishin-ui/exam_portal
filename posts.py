"""
posts.py — 좋은 자료의 글 (독후감, 요약 정리, 참고 자료)

  /posts/new              → 새 글 쓰기
  /posts/<번호>            → 글 읽기
  /posts/<번호>/edit       → 고치기
  /posts/<번호>/delete     → 지우기 (POST)

글 목록은 '좋은 자료' 첫 화면(library.py 의 index)에서 보여 줘요.
"""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import db
from common import clean_text, now_str, when_label

bp = Blueprint("posts", __name__, url_prefix="/posts")

CATEGORIES = ["독후감", "요약 정리", "참고 자료"]
BODY_MAX = 50000   # 글 하나의 최대 글자 수


def get_post(post_id):
    with db.get_conn() as conn:
        post = conn.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
    if post is None:
        abort(404)
    return post


def read_form():
    """글쓰기 화면에서 보낸 값."""
    category = request.form.get("category", "")
    return dict(category=category if category in CATEGORIES else CATEGORIES[0],
                title=clean_text(request.form.get("title"), 200),
                source=clean_text(request.form.get("source"), 200),
                body=clean_text(request.form.get("body"), BODY_MAX))


def show_form(post, post_id=None, error=""):
    return render_template("post_form.html", post=post, post_id=post_id, error=error,
                           categories=CATEGORIES, body_max=BODY_MAX)


@bp.route("/new", methods=["GET", "POST"])
def new():
    if request.method == "GET":
        category = request.args.get("category", "")
        return show_form(dict(category=category if category in CATEGORIES else CATEGORIES[0],
                              title="", source="", body=""))
    post = read_form()
    if not post["title"]:
        return show_form(post, error="제목을 적어 주세요.")
    with db.get_conn() as conn:
        cur = conn.execute("""INSERT INTO posts (category, title, source, body, created_at, updated_at)
                              VALUES (?, ?, ?, ?, ?, ?)""", (*post.values(), now_str(), now_str()))
    return redirect(url_for("posts.view", post_id=cur.lastrowid))


@bp.route("/<int:post_id>")
def view(post_id):
    post = get_post(post_id)
    return render_template("post_view.html", post=post, when=when_label(post["updated_at"]))


@bp.route("/<int:post_id>/edit", methods=["GET", "POST"])
def edit(post_id):
    post = get_post(post_id)
    if request.method == "GET":
        return show_form(post, post_id)
    changed = read_form()
    if not changed["title"]:
        return show_form(changed, post_id, "제목을 적어 주세요.")
    with db.get_conn() as conn:
        conn.execute("""UPDATE posts SET category = ?, title = ?, source = ?, body = ?, updated_at = ?
                        WHERE id = ?""", (*changed.values(), now_str(), post_id))
    return redirect(url_for("posts.view", post_id=post_id))


@bp.route("/<int:post_id>/delete", methods=["POST"])
def delete(post_id):
    post = get_post(post_id)
    with db.get_conn() as conn:
        conn.execute("DELETE FROM posts WHERE id = ?", (post_id,))
        db.drop_favorite(conn, "post", post_id)
    flash(f"'{post['title']}' 글을 지웠어요.")
    return redirect(url_for("library.index"))
