"""Local test app. Run: python app.py  (no real login, do not put online)"""
import os, random
from datetime import date, datetime, timedelta
import mysql.connector
from flask import Flask, request, redirect, session, render_template_string, flash, abort

app = Flask(__name__)
app.secret_key = os.urandom(16)

def q(sql, args=()):
    con = mysql.connector.connect(host=os.getenv("DB_HOST", "127.0.0.1"), user=os.getenv("DB_USER", "root"),
                                  password=os.getenv("DB_PASSWORD", ""), database="revision_db")
    cur = con.cursor(dictionary=True)
    cur.execute(sql, args)
    out = cur.fetchall() if cur.with_rows else cur.lastrowid
    con.commit()
    con.close()
    return out

def me():
    r = q("SELECT * FROM user WHERE user_id=%s AND is_active", (session.get("uid", 1),))
    return r[0] if r else q("SELECT * FROM user WHERE user_id=1")[0]

def need(*roles):
    u = me()
    if u["role"] not in roles:
        abort(403, "Switch to this role first: " + ", ".join(roles))
    return u

LAYOUT = """<!doctype html><meta name=viewport content="width=device-width"><title>Revision System</title>
<style>body{font-family:sans-serif;max-width:900px;margin:auto;padding:12px}table{border-collapse:collapse;display:block;overflow:auto}
td,th{border:1px solid #ccc;padding:4px 8px}input,select,button{padding:5px;margin:3px}</style>
<form action=/switch method=post>Acting as <select name=uid onchange=this.form.submit()>
{% for x in users %}<option value={{x.user_id}} {{'selected' if x.user_id==u.user_id}}>{{x.full_name}} ({{x.role}})</option>{% endfor %}</select></form>
<p><a href=/>Student</a> | <a href=/questions>Questions</a> | <a href=/admin>Admin</a> | <a href=/report>Reports</a> | <a href=/tables>Tables</a></p>
{% for m in get_flashed_messages() %}<p><b>{{m}}</b></p>{% endfor %}"""

def page(body, **kw):
    return render_template_string(LAYOUT + body, u=me(), users=q("SELECT * FROM user WHERE is_active"), **kw)

def table(rows):
    return page("""{% if rows %}<table><tr>{% for k in rows[0] %}<th>{{k}}</th>{% endfor %}</tr>
    {% for r in rows %}<tr>{% for v in r.values() %}<td>{{v}}</td>{% endfor %}</tr>{% endfor %}</table>
    {% else %}No rows yet.{% endif %}""", rows=rows)

@app.post("/switch")
def switch():
    session["uid"] = int(request.form["uid"])
    return redirect("/")

def priorities(uid):
    rows = q("""SELECT t.topic_id, t.topic_title, COALESCE(m.mastery_score,0) mastery,
        (SELECT DATEDIFF(MIN(exam_date),CURDATE()) FROM examination x WHERE x.course_id=t.course_id AND exam_date>=CURDATE()) days
        FROM topic t JOIN course_enrollment e ON e.course_id=t.course_id AND e.user_id=%s
        LEFT JOIN topic_mastery m ON m.topic_id=t.topic_id AND m.student_id=%s WHERE NOT t.is_archived""", (uid, uid))
    for r in rows:
        urgency = max(0, 1 - r["days"] / 30) if r["days"] is not None else 0
        r["priority"] = round(0.6 * (1 - r["mastery"]) + 0.4 * urgency, 2)
    return sorted(rows, key=lambda r: -r["priority"])

@app.get("/")
def home():
    u = me()
    if u["role"] != "Student":
        return page("<p>Switch to a student to practise and plan.</p>")
    uid = u["user_id"]
    return page("""<h3>Revision priority</h3><table><tr><th>Topic<th>Mastery<th>Days to exam<th>Priority<th></tr>
    {% for t in topics %}<tr><td>{{t.topic_title}}<td>{{(t.mastery*100)|round|int}}%<td>{{t.days}}<td>{{t.priority}}
    <td><a href=/practice/{{t.topic_id}}>Practise</a></tr>{% endfor %}</table>
    <form method=post action=/plan><button>Generate study plan</button></form>
    <h3>Study sessions</h3>{% for s in sessions %}<form method=post action=/session/{{s.session_id}}>{{s.scheduled_start}} {{s.topic_title}}: {{s.status}}
    <button name=s value=Completed>Done</button><button name=s value=Missed>Missed</button></form>{% endfor %}
    <h3>Spaced reminders</h3>{% for r in rem %}<p>{{r.topic_title}}: review on {{r.due_date}}</p>{% endfor %}""",
        topics=priorities(uid),
        sessions=q("SELECT s.*, t.topic_title FROM study_session s JOIN topic t USING(topic_id) WHERE student_id=%s ORDER BY scheduled_start", (uid,)),
        rem=q("SELECT r.*, t.topic_title FROM spaced_reminder r JOIN topic t USING(topic_id) WHERE student_id=%s AND status='Pending' ORDER BY due_date", (uid,)))

@app.post("/plan")
def plan():
    uid = need("Student")["user_id"]
    # Replace only sessions not yet acted on, then one session per topic per day, highest priority first
    q("DELETE FROM study_session WHERE student_id=%s AND status='Scheduled'", (uid,))
    for i, t in enumerate(priorities(uid)):
        cid = q("SELECT course_id FROM topic WHERE topic_id=%s", (t["topic_id"],))[0]["course_id"]
        p = q("SELECT plan_id FROM revision_plan WHERE student_id=%s AND course_id=%s", (uid, cid))
        pid = p[0]["plan_id"] if p else q("INSERT INTO revision_plan (student_id,course_id,plan_title,start_date) VALUES (%s,%s,'My plan',CURDATE())", (uid, cid))
        when = datetime.combine(date.today() + timedelta(days=i + 1), datetime.min.time()).replace(hour=19)
        q("INSERT INTO study_session (plan_id,student_id,topic_id,scheduled_start,estimated_duration_min) VALUES (%s,%s,%s,%s,60)", (pid, uid, t["topic_id"], when))
    return redirect("/")

@app.post("/session/<int:sid>")
def mark(sid):
    uid = need("Student")["user_id"]
    q("UPDATE study_session SET status=%s WHERE session_id=%s AND student_id=%s", (request.form["s"], sid, uid))
    q("""UPDATE revision_plan p SET completion_rate=(SELECT COALESCE(AVG(status='Completed'),0) FROM study_session s
        WHERE s.plan_id=p.plan_id) WHERE student_id=%s""", (uid,))
    return redirect("/")

@app.route("/practice/<int:tid>", methods=["GET", "POST"])
def practice(tid):
    uid = need("Student")["user_id"]
    topic = q("SELECT t.* FROM topic t JOIN course_enrollment e USING(course_id) WHERE topic_id=%s AND user_id=%s", (tid, uid)) or abort(404)
    m = q("SELECT * FROM topic_mastery WHERE student_id=%s AND topic_id=%s", (uid, tid))
    score = m[0]["mastery_score"] if m else 0
    if request.method == "GET":
        target = "Easy" if score < 0.4 else "Medium" if score <= 0.7 else "Hard"
        qs = q("SELECT * FROM question WHERE topic_id=%s AND status='Approved' AND question_type='Objective'", (tid,))
        missed = {r["question_id"] for r in q("""SELECT question_id FROM attempt_response r JOIN practice_attempt a USING(attempt_id)
            WHERE student_id=%s AND NOT is_correct ORDER BY response_id DESC LIMIT 10""", (uid,))}
        qs.sort(key=lambda x: -(2 * (x["difficulty"] == target) + (x["question_id"] in missed) + random.random()))
        return page("""<h3>Practice (mostly {{target}})</h3><form method=post>{% for x in qs %}<p>{{x.question_text}} <i>{{x.difficulty}}</i><br>
        <input type=hidden name=qid value={{x.question_id}}>{% for o in x.answer_options.split('|') %}
        <label><input type=radio name=a{{x.question_id}} value="{{o}}" required>{{o}}</label>{% endfor %}</p>{% endfor %}<button>Submit</button></form>""",
            qs=qs[:5], target=target)
    ids = request.form.getlist("qid") or abort(400, "No questions in this topic yet")
    aid = q("INSERT INTO practice_attempt (student_id,course_id,status,submitted_at) VALUES (%s,%s,'Submitted',NOW())", (uid, topic[0]["course_id"]))
    results = []
    for i in ids:
        x = q("SELECT * FROM question WHERE question_id=%s AND topic_id=%s AND status='Approved'", (i, tid))[0]
        x["given"] = request.form.get("a" + i, "")
        x["ok"] = x["given"] == x["correct_answer"]
        q("INSERT INTO attempt_response (attempt_id,question_id,student_answer,is_correct,marks_awarded) VALUES (%s,%s,%s,%s,%s)",
          (aid, i, x["given"], x["ok"], int(x["ok"])))
        results.append(x)
    pct = sum(x["ok"] for x in results) / len(results)
    q("UPDATE practice_attempt SET total_score=%s WHERE attempt_id=%s", (pct * 100, aid))
    last = q("""SELECT r.is_correct FROM attempt_response r JOIN question x USING(question_id) JOIN practice_attempt a USING(attempt_id)
        WHERE a.student_id=%s AND x.topic_id=%s ORDER BY response_id DESC LIMIT 20""", (uid, tid))
    mastery = sum(r["is_correct"] for r in last) / len(last)
    old = m[0]["current_interval_days"] if m else 0
    days = {0: 1, 1: 3, 3: 7, 7: 14, 14: 14}[old] if pct >= 0.6 else 1
    q("""INSERT INTO topic_mastery (student_id,topic_id,mastery_score,current_interval_days,last_practiced_at) VALUES (%s,%s,%s,%s,NOW())
        ON DUPLICATE KEY UPDATE mastery_score=VALUES(mastery_score), current_interval_days=VALUES(current_interval_days), last_practiced_at=NOW()""",
      (uid, tid, mastery, days))
    q("UPDATE spaced_reminder SET status='Dismissed' WHERE student_id=%s AND topic_id=%s", (uid, tid))
    q("INSERT INTO spaced_reminder (student_id,topic_id,due_date) VALUES (%s,%s,%s)", (uid, tid, date.today() + timedelta(days=days)))
    return page("""<h3>Score {{(pct*100)|round|int}}%. Next review in {{days}} day(s).</h3>{% for x in results %}
    <p>{{x.question_text}}<br>Yours: {{x.given}} ({{'correct' if x.ok else 'wrong'}}). Answer: {{x.correct_answer}}. {{x.explanation_rubric}}</p>{% endfor %}""",
        pct=pct, days=days, results=results)

@app.route("/questions", methods=["GET", "POST"])
def questions():
    u = need("Lecturer", "Coordinator")
    f = request.form
    if request.method == "POST":
        if u["role"] == "Lecturer" and "text" in f:
            if f["answer"] not in f["options"].split("|"):
                flash("The answer must match one of the options exactly.")
            else:
                q("""INSERT INTO question (topic_id,author_id,question_text,answer_options,correct_answer,explanation_rubric,difficulty)
                    VALUES (%s,%s,%s,%s,%s,%s,%s)""", (f["topic"], u["user_id"], f["text"], f["options"], f["answer"], f["why"], f["difficulty"]))
        elif u["role"] == "Coordinator" and "decision" in f:
            q("UPDATE question SET status=%s, reviewer_id=%s WHERE question_id=%s", (f["decision"], u["user_id"], f["id"]))
        return redirect("/questions")
    return page("""{% if u.role=='Lecturer' %}<h3>Add question</h3><form method=post><select name=topic>{% for t in topics %}
    <option value={{t.topic_id}}>{{t.topic_title}}</option>{% endfor %}</select><input name=text placeholder=Question required>
    <input name=options placeholder="A|B|C" required><input name=answer placeholder="Correct answer" required><input name=why placeholder=Explanation>
    <select name=difficulty><option>Easy<option>Medium<option>Hard</select><button>Save draft</button></form>{% endif %}
    {% for x in qs %}<form method=post>#{{x.question_id}} {{x.question_text}} [{{x.difficulty}}, {{x.status}}]<input type=hidden name=id value={{x.question_id}}>
    {% if u.role=='Coordinator' %}<button name=decision value=Approved>Approve</button><button name=decision value=Returned>Return</button>{% endif %}</form>{% endfor %}""",
        topics=q("SELECT * FROM topic"), qs=q("SELECT * FROM question"))

@app.route("/admin", methods=["GET", "POST"])
def admin():
    need("Admin")
    f = request.form
    if request.method == "POST":
        try:
            if "name" in f:
                q("INSERT INTO user (institutional_id,full_name,email,password_hash,role) VALUES (%s,%s,%s,'demo-only',%s)",
                  (f["iid"], f["name"], f["email"], f["role"]))
            else:
                q("INSERT INTO course_enrollment (user_id,course_id,course_role) VALUES (%s,%s,'Student')", (f["student"], f["course"]))
            flash("Saved.")
        except mysql.connector.IntegrityError:
            flash("Duplicate or invalid record.")
        return redirect("/admin")
    return page("""<h3>Add user</h3><form method=post><input name=iid placeholder=ID required><input name=name placeholder=Name required>
    <input name=email type=email placeholder=Email required><select name=role><option>Student<option>Lecturer<option>Coordinator<option>Admin</select><button>Add</button></form>
    <h3>Enrol student</h3><form method=post><select name=student>{% for s in students %}<option value={{s.user_id}}>{{s.full_name}}</option>{% endfor %}</select>
    <select name=course>{% for c in courses %}<option value={{c.course_id}}>{{c.course_code}}</option>{% endfor %}</select><button>Enrol</button></form>""",
        students=q("SELECT * FROM user WHERE role='Student'"), courses=q("SELECT * FROM course"))

@app.get("/report")
def report():
    u = me()
    only = "WHERE u.user_id=%s" if u["role"] == "Student" else ""
    return table(q(f"""SELECT u.full_name, t.topic_title, ROUND(m.mastery_score*100) mastery_pct, m.last_practiced_at
        FROM topic_mastery m JOIN user u ON u.user_id=m.student_id JOIN topic t USING(topic_id) {only} ORDER BY mastery_pct""",
        (u["user_id"],) if only else ()))

@app.route("/tables")
@app.route("/tables/<name>")
def tables(name=None):
    names = [list(r.values())[0] for r in q("SHOW TABLES")]
    if name not in names:
        return page("{% for n in names %}<a href=/tables/{{n}}>{{n}}</a><br>{% endfor %}", names=names)
    rows = q(f"SELECT * FROM `{name}` LIMIT 200")
    for r in rows:
        r.pop("password_hash", None)
    return table(rows)

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)