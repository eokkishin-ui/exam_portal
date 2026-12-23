"""
quiz.py — 예상문제 (먼저 풀고 → 채점 → 정답·해설 보기)

  /quiz                      → 과목 폴더 목록 (푼 문제 수, 정답률)
  /quiz/<과목>                → 문제 풀기 화면 (보기를 고르고 '채점하기')
  /quiz/<과목>/answer (POST)  → 고른 답 저장
  /quiz/<과목>/result         → 맞았는지, 정답과 해설
"""
import json
import random
from datetime import datetime

from flask import Blueprint, abort, redirect, render_template, request, url_for

import db

bp = Blueprint("quiz", __name__, url_prefix="/quiz")

SUBJECTS = {code: name for code, name, _file in db.QUIZ_SUBJECTS}
MODES = {"all": "전체 문제", "unsolved": "안 푼 문제만", "wrong": "틀린 문제만"}
ORDERS = {"seq": "순서대로", "shuffle": "섞어서"}


def check_subject(subject):
    if subject not in SUBJECTS:
        abort(404)


def read_filters():
    """주소에서 풀이 조건(모드·순서·단원)을 읽어요."""
    mode = request.values.get("mode", "all")
    order = request.values.get("order", "seq")
    return dict(mode=mode if mode in MODES else "all",
                order=order if order in ORDERS else "seq",
                topic=request.values.get("topic", ""))


@bp.route("/")
def index():
    stats = []
    with db.get_conn() as conn:
        for code, name, _file in db.QUIZ_SUBJECTS:
            row = conn.execute(
                """SELECT COUNT(*) AS total,
                          SUM(CASE WHEN s.qid IS NOT NULL THEN 1 ELSE 0 END) AS solved,
                          SUM(CASE WHEN s.last_correct = 1 THEN 1 ELSE 0 END) AS right_,
                          SUM(CASE WHEN s.last_correct = 0 THEN 1 ELSE 0 END) AS wrong
                   FROM questions q LEFT JOIN quiz_state s ON s.qid = q.id
                   WHERE q.subject = ?""", (code,)).fetchone()
            topics = [r[0] for r in conn.execute(
                "SELECT topic FROM questions WHERE subject = ? GROUP BY topic ORDER BY MIN(seq)", (code,))]
            solved = row["solved"] or 0
            stats.append(dict(code=code, name=name, total=row["total"], solved=solved,
                              right=row["right_"] or 0, wrong=row["wrong"] or 0, topics=topics,
                              rate=round((row["right_"] or 0) / solved * 100) if solved else None))
    return render_template("quiz_index.html", stats=stats)


def pick_question(subject, filters, current=None, wanted=None):
    """조건에 맞는 문제 중 다음 문제를 골라요. (위치, 전체 수, 문제) 를 돌려줘요.
    wanted(문제 번호)를 주면 그 문제를 바로 골라요 (홈·검색에서 올 때)."""
    sql = """SELECT q.*, s.last_correct FROM questions q
             LEFT JOIN quiz_state s ON s.qid = q.id WHERE q.subject = ?"""
    params = [subject]
    if filters["topic"]:
        sql += " AND q.topic = ?"; params.append(filters["topic"])
    if filters["mode"] == "unsolved":
        sql += " AND s.qid IS NULL"
    elif filters["mode"] == "wrong":
        sql += " AND s.last_correct = 0"
    sql += " ORDER BY q.seq"
    with db.get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
        cur = conn.execute("SELECT seq FROM questions WHERE id = ?", (current,)).fetchone() if current else None
    if not rows:
        return 0, 0, None
    chosen = [r for r in rows if r["id"] == wanted]
    if chosen:
        row = chosen[0]
    elif filters["order"] == "shuffle":
        pool = [r for r in rows if r["id"] != current] or rows
        row = random.choice(pool)
    elif cur is None:
        row = rows[0]
    else:
        after = [r for r in rows if r["seq"] > cur["seq"]]
        row = after[0] if after else rows[0]
    return rows.index(row) + 1, len(rows), row


@bp.route("/<subject>")
def solve(subject):
    check_subject(subject)
    filters = read_filters()
    position, count, row = pick_question(subject, filters, request.args.get("after"),
                                         request.args.get("qid"))
    q = json.loads(row["data"]) if row else None
    with db.get_conn() as conn:
        topics = [r[0] for r in conn.execute(
            "SELECT topic FROM questions WHERE subject = ? GROUP BY topic ORDER BY MIN(seq)", (subject,))]
    return render_template("quiz_solve.html", subject=subject, name=SUBJECTS[subject], q=q,
                           last=row["last_correct"] if row else None, position=position,
                           count=count, filters=filters, topics=topics, modes=MODES, orders=ORDERS)


@bp.route("/<subject>/answer", methods=["POST"])
def answer(subject):
    check_subject(subject)
    qid = request.form["qid"]
    chosen = request.form.get("chosen", type=int)
    filters = read_filters()
    with db.get_conn() as conn:
        row = conn.execute("SELECT data FROM questions WHERE id = ? AND subject = ?", (qid, subject)).fetchone()
        if row is None:
            abort(404)
        if chosen is None:                         # 보기를 안 고르고 누른 경우
            return redirect(url_for("quiz.solve", subject=subject, **filters))
        correct = 1 if chosen == json.loads(row["data"])["answer"] else 0
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """INSERT INTO quiz_state (qid, last_correct, tries, wrong_count, updated_at)
               VALUES (?, ?, 1, ?, ?)
               ON CONFLICT(qid) DO UPDATE SET last_correct = excluded.last_correct,
                 tries = tries + 1, wrong_count = wrong_count + excluded.wrong_count,
                 updated_at = excluded.updated_at""",
            (qid, correct, 1 - correct, now))
        conn.execute("INSERT INTO quiz_log (qid, chosen, correct, answered_at) VALUES (?, ?, ?, ?)",
                     (qid, chosen, correct, now))
    return redirect(url_for("quiz.result", subject=subject, qid=qid, chosen=chosen, **filters))


@bp.route("/<subject>/result")
def result(subject):
    check_subject(subject)
    filters = read_filters()
    qid = request.args.get("qid", "")
    chosen = request.args.get("chosen", type=int)
    with db.get_conn() as conn:
        row = conn.execute("SELECT data FROM questions WHERE id = ? AND subject = ?", (qid, subject)).fetchone()
        st = conn.execute("SELECT * FROM quiz_state WHERE qid = ?", (qid,)).fetchone()
        # 이 과목 오늘 푼 기록 (오늘 정답 수 / 푼 수)
        today = datetime.now().strftime("%Y-%m-%d")
        t = conn.execute(
            """SELECT COUNT(*) AS n, COALESCE(SUM(l.correct), 0) AS c FROM quiz_log l
               JOIN questions q ON q.id = l.qid WHERE q.subject = ? AND l.answered_at LIKE ?""",
            (subject, today + "%")).fetchone()
    if row is None:
        abort(404)
    q = json.loads(row["data"])
    return render_template("quiz_result.html", subject=subject, name=SUBJECTS[subject], q=q,
                           chosen=chosen, ok=(chosen == q["answer"]), state=st,
                           today_n=t["n"], today_c=t["c"], filters=filters)


@bp.route("/<subject>/reset", methods=["POST"])
def reset(subject):
    check_subject(subject)
    with db.get_conn() as conn:
        ids = [r[0] for r in conn.execute("SELECT id FROM questions WHERE subject = ?", (subject,))]
        conn.executemany("DELETE FROM quiz_state WHERE qid = ?", [(i,) for i in ids])
        conn.executemany("DELETE FROM quiz_log WHERE qid = ?", [(i,) for i in ids])
    return redirect(url_for("quiz.index"))
