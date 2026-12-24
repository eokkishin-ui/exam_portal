"""
library.py — 좋은 자료 (글 목록, 폴더 만들기, 내 PC에서 파일 올리기, 보기, 내려받기, 지우기)

'블루프린트(Blueprint)'는 기능 하나를 별도 파일로 떼어 낸 묶음이에요.
app.py 에서 app.register_blueprint(library.bp) 로 붙여서 써요.
이 파일의 화면 주소는 모두 /library 로 시작해요.

  /library                       → 글 목록 + 폴더 목록 (글쓰기는 posts.py)
  /library/folder/<번호>          → 폴더 안 파일 목록, 올리기
  /library/file/<번호>            → 파일 보기 (PDF·그림·글·Word)
  /library/file/<번호>/download   → 내려받기
"""
import html
import uuid
from datetime import datetime
from pathlib import Path

from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   send_from_directory, url_for)

import db
import posts
from common import when_label

bp = Blueprint("library", __name__, url_prefix="/library")

# 올릴 수 있는 파일 종류 (확장자). 실행 파일 같은 위험한 파일은 막아요.
ALLOWED = {"pdf", "docx", "doc", "hwp", "hwpx", "xlsx", "xls", "pptx", "ppt", "txt", "md",
           "csv", "jpg", "jpeg", "png", "gif", "webp", "zip"}
INLINE = {"pdf", "jpg", "jpeg", "png", "gif", "webp", "txt", "md", "csv"}   # 브라우저에서 바로 열리는 종류


def ext_of(name):
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def human_size(n):
    if not n:
        return "0KB"
    return f"{n / 1024 / 1024:.1f}MB" if n >= 1024 * 1024 else f"{max(1, n // 1024)}KB"


def get_folder(folder_id):
    with db.get_conn() as conn:
        folder = conn.execute("SELECT * FROM folders WHERE id = ?", (folder_id,)).fetchone()
    if folder is None:
        abort(404)
    return folder


def get_file(file_id):
    with db.get_conn() as conn:
        f = conn.execute("SELECT * FROM files WHERE id = ?", (file_id,)).fetchone()
    if f is None:
        abort(404)
    return f


def store_file(f, allowed):
    """올린 파일 하나를 uploads 폴더에 저장하고 (이름, 저장 이름, 크기)를 돌려줘요. 안 되는 종류면 None."""
    name = Path(f.filename).name                          # 경로는 빼고 파일 이름만
    ext = ext_of(name)
    if ext not in allowed:
        return None
    stored = f"{uuid.uuid4().hex}.{ext}"                  # 저장 이름은 무작위 (한글·겹침 문제 방지)
    path = db.UPLOAD_DIR / stored
    f.save(path)
    return name, stored, path.stat().st_size


# ─────────────── 글 목록과 폴더 목록 ───────────────
@bp.route("/")
def index():
    category = request.args.get("category", "")
    if category not in posts.CATEGORIES:
        category = ""
    with db.get_conn() as conn:
        folders = conn.execute(
            """SELECT f.id, f.name, COUNT(x.id) AS n, COALESCE(SUM(x.size), 0) AS total
               FROM folders f LEFT JOIN files x ON x.folder_id = f.id
               GROUP BY f.id ORDER BY f.name""").fetchall()
        used = db.used_bytes(conn)
        counts = dict(conn.execute("SELECT category, COUNT(*) FROM posts GROUP BY category").fetchall())
        rows = conn.execute("""SELECT id, category, title, source, updated_at FROM posts
                               WHERE ? IN ('', category) ORDER BY updated_at DESC, id DESC""", (category,)).fetchall()
    written = [dict(p, when=when_label(p["updated_at"])) for p in rows]
    return render_template("library.html", folders=folders, posts=written, category=category, counts=counts,
                           categories=posts.CATEGORIES, doc_count=len(db.DOCS),
                           used=human_size(used), human_size=human_size)


@bp.route("/folder/new", methods=["POST"])
def folder_new():
    name = request.form.get("name", "").strip()[:60]
    if name:
        with db.get_conn() as conn:
            cur = conn.execute("INSERT INTO folders (name, created_at) VALUES (?, ?)",
                               (name, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        return redirect(url_for("library.folder", folder_id=cur.lastrowid))
    return redirect(url_for("library.index"))


# ─────────────── 폴더 안 ───────────────
@bp.route("/folder/<int:folder_id>")
def folder(folder_id):
    folder = get_folder(folder_id)
    with db.get_conn() as conn:
        files = conn.execute("SELECT * FROM files WHERE folder_id = ? ORDER BY name",
                             (folder_id,)).fetchall()
        others = conn.execute("SELECT id, name FROM folders WHERE id != ? ORDER BY name",
                              (folder_id,)).fetchall()
    items = [dict(id=f["id"], name=f["name"], size=human_size(f["size"]), ext=ext_of(f["name"]),
                  date=f["uploaded_at"][:10]) for f in files]
    return render_template("folder.html", folder=folder, files=items, others=others,
                           allowed=", ".join(sorted(ALLOWED)))


@bp.route("/folder/<int:folder_id>/upload", methods=["POST"])
def upload(folder_id):
    get_folder(folder_id)
    saved, skipped = 0, []
    for f in request.files.getlist("files"):            # 여러 파일을 한 번에 받을 수 있어요
        if not f or not f.filename:
            continue
        stored = store_file(f, ALLOWED)
        if stored is None:
            skipped.append(f.filename)
            continue
        with db.get_conn() as conn:
            conn.execute("""INSERT INTO files (folder_id, name, stored_name, size, uploaded_at)
                            VALUES (?, ?, ?, ?, ?)""",
                         (folder_id, *stored, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        saved += 1
    if saved:
        flash(f"{saved}개 파일을 올렸어요.")
    if skipped:
        flash("올릴 수 없는 종류라 건너뛴 파일: " + ", ".join(skipped))
    return redirect(url_for("library.folder", folder_id=folder_id))


@bp.route("/folder/<int:folder_id>/rename", methods=["POST"])
def folder_rename(folder_id):
    get_folder(folder_id)
    name = request.form.get("name", "").strip()[:60]
    if name:
        with db.get_conn() as conn:
            conn.execute("UPDATE folders SET name = ? WHERE id = ?", (name, folder_id))
    return redirect(url_for("library.folder", folder_id=folder_id))


@bp.route("/folder/<int:folder_id>/delete", methods=["POST"])
def folder_delete(folder_id):
    """폴더와 그 안의 파일을 모두 지워요."""
    get_folder(folder_id)
    with db.get_conn() as conn:
        for f in conn.execute("SELECT id, stored_name FROM files WHERE folder_id = ?", (folder_id,)).fetchall():
            (db.UPLOAD_DIR / f["stored_name"]).unlink(missing_ok=True)
            db.drop_favorite(conn, "file", f["id"])
        conn.execute("DELETE FROM files WHERE folder_id = ?", (folder_id,))
        conn.execute("DELETE FROM folders WHERE id = ?", (folder_id,))
    flash("폴더를 지웠어요.")
    return redirect(url_for("library.index"))


# ─────────────── 파일 ───────────────
@bp.route("/file/<int:file_id>")
def view(file_id):
    f = get_file(file_id)
    ext = ext_of(f["name"])
    body, kind = "", "none"
    if ext in ("pdf",):
        kind = "pdf"
    elif ext in ("jpg", "jpeg", "png", "gif", "webp"):
        kind = "image"
    elif ext in ("txt", "md", "csv"):
        kind = "text"
        body = (db.UPLOAD_DIR / f["stored_name"]).read_text(encoding="utf-8", errors="replace")
    elif ext == "docx":
        kind = "docx"
        body = docx_to_html(db.UPLOAD_DIR / f["stored_name"])
    return render_template("file_view.html", f=f, kind=kind, body=body, ext=ext)


@bp.route("/file/<int:file_id>/raw")
def raw(file_id):
    """PDF·그림을 화면에 띄울 때 쓰는 원본 주소 (내려받지 않고 브라우저 안에서 열기)."""
    f = get_file(file_id)
    if ext_of(f["name"]) not in INLINE:
        abort(404)
    return send_from_directory(db.UPLOAD_DIR, f["stored_name"], download_name=f["name"])


@bp.route("/file/<int:file_id>/download")
def download(file_id):
    f = get_file(file_id)
    return send_from_directory(db.UPLOAD_DIR, f["stored_name"], as_attachment=True,
                               download_name=f["name"])


@bp.route("/file/<int:file_id>/move", methods=["POST"])
def move(file_id):
    f = get_file(file_id)
    target = request.form.get("folder_id", type=int)
    if target:
        get_folder(target)
        with db.get_conn() as conn:
            conn.execute("UPDATE files SET folder_id = ? WHERE id = ?", (target, file_id))
        flash(f"'{f['name']}' 파일을 옮겼어요.")
    return redirect(url_for("library.folder", folder_id=f["folder_id"]))


@bp.route("/file/<int:file_id>/delete", methods=["POST"])
def delete(file_id):
    f = get_file(file_id)
    (db.UPLOAD_DIR / f["stored_name"]).unlink(missing_ok=True)
    with db.get_conn() as conn:
        conn.execute("DELETE FROM files WHERE id = ?", (file_id,))
        db.drop_favorite(conn, "file", file_id)
    flash(f"'{f['name']}' 파일을 지웠어요.")
    return redirect(url_for("library.folder", folder_id=f["folder_id"]))


def docx_to_html(path):
    """Word(.docx) 내용을 간단한 HTML로 바꿔요. (문단·표·굵은 글씨 정도만)
    python-docx 라이브러리가 없으면 안내 문구만 돌려줘요."""
    try:
        import docx                                    # pip install python-docx
    except ImportError:
        return "<p>Word 미리보기를 쓰려면 python-docx 설치가 필요해요. 내려받아서 열어 주세요.</p>"
    try:
        document = docx.Document(path)
    except Exception:
        return "<p>이 Word 파일은 미리보기를 할 수 없어요. 내려받아서 열어 주세요.</p>"

    def para_html(p):
        text = "".join(f"<strong>{html.escape(r.text)}</strong>" if r.bold else html.escape(r.text)
                       for r in p.runs)
        style = (p.style.name or "").lower() if p.style is not None else ""
        if style.startswith("heading 1") or style == "title":
            return f"<h2>{text}</h2>"
        if style.startswith("heading"):
            return f"<h3>{text}</h3>"
        if "list" in style:
            return f"<p>• {text}</p>"
        return f"<p>{text}</p>" if text.strip() else ""

    out = []
    # 문서 안의 문단과 표를 원래 순서대로 돌기
    for block in document.element.body.iterchildren():
        tag = block.tag.rsplit("}", 1)[-1]
        if tag == "p":
            out.append(para_html(docx.text.paragraph.Paragraph(block, document)))
        elif tag == "tbl":
            table = docx.table.Table(block, document)
            rows = []
            for row in table.rows:
                cells = "".join("<td>" + "".join(para_html(p) for p in cell.paragraphs) + "</td>"
                                for cell in row.cells)
                rows.append(f"<tr>{cells}</tr>")
            out.append("<table>" + "".join(rows) + "</table>")
    return "\n".join(out)
