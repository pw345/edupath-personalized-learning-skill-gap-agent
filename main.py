import json, sqlite3, uuid
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from pypdf import PdfReader
import agent
from data import SKILLS, SETUP, CHALLENGES, ROLES
from grader import check_sql
from planner import new_profile, record, make_plan, required_skills

load_dotenv()
app = FastAPI(title="EduPath")
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "edupath.db"

def db():
    con = sqlite3.connect(DB_PATH)
    con.execute("CREATE TABLE IF NOT EXISTS learners(id TEXT PRIMARY KEY, state TEXT)")
    return con

def load(uid):
    con = db()
    try:
        row = con.execute("SELECT state FROM learners WHERE id=?", (uid,)).fetchone()
    finally:
        con.close()
    if not row:
        raise HTTPException(404, "Profile not found")
    st = json.loads(row[0])
    changed = False
    profile = st.setdefault("profile", {})
    defaults = new_profile(set())
    for skill, default in defaults.items():
        if skill not in profile:
            profile[skill] = default
            changed = True
            continue
        for key, value in default.items():
            if key not in profile[skill]:
                profile[skill][key] = value
                changed = True
    for key, value in {
        "role": "Data Analyst",
        "experience": "",
        "hours": 6,
        "old": None,
        "note": "",
        "completed_tasks": {},
        "activity_log": [],
    }.items():
        if key not in st:
            st[key] = value
            changed = True
    if st["role"] not in ROLES:
        st["role"] = "Data Analyst"
        changed = True
    if changed:
        save(uid, st)
    return st

def save(uid, st):
    con = db()
    try:
        con.execute("REPLACE INTO learners VALUES (?,?)", (uid, json.dumps(st)))
        con.commit()
    finally:
        con.close()

def view(uid, st):
    completed = set(st.get("completed_tasks", {}))
    target_skills = required_skills(st.get("role", "Data Analyst"))
    skills = [{
        "id": key,
        "name": skill[0],
        "status": st["profile"][key]["status"],
        "evidence": st["profile"][key].get("evidence", ""),
        "fails": st["profile"][key]["fails"],
        "question": CHALLENGES.get(key, [None])[0],
    } for key, skill in SKILLS.items() if key in target_skills]
    demonstrated = sum(skill["status"] == "demonstrated" for skill in skills)
    return {
        **st,
        "id": uid,
        "skills": skills,
        "plan": make_plan(
            st["profile"], st["hours"], st.get("role", "Data Analyst"),
            completed, st.get("experience", ""),
        ),
        "setup": SETUP,
        "progress": {
            "acquired": demonstrated,
            "total": len(required_skills(st.get("role", "Data Analyst"))),
            "completed_activities": len(completed),
        },
    }

@app.get("/")
def home():
    return FileResponse(BASE_DIR / "static" / "index.html")

@app.post("/api/start")
def start(name: str = Form(..., max_length=80), goal: str = Form("", max_length=180),
          role: str = Form("Data Analyst"), experience: str = Form("", max_length=80),
          hours: int = Form(6, ge=2, le=20), skills: str = Form("", max_length=5000),
          projects: str = Form("", max_length=5000), resume: UploadFile | None = File(None)):
    name = name.strip()
    if not name:
        raise HTTPException(400, "Please enter your name")
    if role not in ROLES:
        raise HTTPException(400, "Choose a supported target role")
    text = "\n".join((skills, experience, projects))
    if resume and resume.filename:
        try:
            if not resume.filename.lower().endswith(".pdf"):
                raise HTTPException(400, "Upload a PDF resume")
            if resume.size and resume.size > 10 * 1024 * 1024:
                raise HTTPException(413, "Resume must be 10 MB or smaller")
            text += " ".join(p.extract_text() or "" for p in PdfReader(resume.file).pages)
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(400, "Could not read that PDF. Try another file.")
    claims = agent.find_claims(text[:100_000])
    st = {
        "name": name,
        "goal": goal.strip(),
        "role": role,
        "experience": experience.strip(),
        "hours": hours,
        "profile": new_profile(claims, agent.find_evidence(text[:100_000])),
        "old": None,
        "note": "",
        "completed_tasks": {},
        "activity_log": [],
    }
    uid = uuid.uuid4().hex
    save(uid, st)
    return view(uid, st)

@app.get("/api/state/{uid}")
def state(uid: str):
    return view(uid, load(uid))

class Attempt(BaseModel):
    id: str
    skill: str
    query: str = Field(min_length=1, max_length=10_000)

@app.post("/api/check")
def check(a: Attempt):
    if a.skill not in CHALLENGES:
        raise HTTPException(400, "No challenge for this skill")
    st = load(a.id)
    if a.skill not in required_skills(st.get("role", "Data Analyst")):
        raise HTTPException(400, "This skill is not part of the selected role path")
    question, answer = CHALLENGES[a.skill]
    old = make_plan(
        st["profile"], st["hours"], st.get("role", "Data Analyst"),
        set(st.get("completed_tasks", {})),
        st.get("experience", ""),
    )
    passed, got = check_sql(SETUP, a.query, answer)
    record(st["profile"], a.skill, passed)
    st.update(old=old, note=f"You {'passed' if passed else 'did not pass'} {SKILLS[a.skill][0]}, so your plan was updated.")
    save(a.id, st)
    tip = None if passed else agent.ask(f"Task: {question}\nSQL: {a.query}\nResult: {got}\n"
                                        "Explain the mistake in 2 sentences without giving the answer.")
    feedback = "Correct." if passed else tip or f"Not yet. Your result: {got}"
    return {**view(a.id, st), "passed": passed, "feedback": feedback}

class Question(BaseModel):
    id: str
    text: str = Field(min_length=1, max_length=1_000)

class Activity(BaseModel):
    id: str
    task_id: str = Field(min_length=1, max_length=120)

@app.post("/api/activity")
def complete_activity(activity: Activity):
    st = load(activity.id)
    plan = make_plan(
        st["profile"], st["hours"], st.get("role", "Data Analyst"),
        set(st.get("completed_tasks", {})),
        experience=st.get("experience", ""),
    )
    task = next((row for row in plan if row["id"] == activity.task_id), None)
    if task is None:
        raise HTTPException(404, "Learning activity not found")
    completed = st.setdefault("completed_tasks", {})
    if activity.task_id not in completed:
        timestamp = datetime.now(timezone.utc).isoformat()
        completed[activity.task_id] = timestamp
        st.setdefault("activity_log", []).append({
            "task_id": task["id"],
            "skill": task["skill"],
            "task": task["Task"],
            "completed_at": timestamp,
        })
    save(activity.id, st)
    return view(activity.id, st)

@app.get("/api/report/{uid}")
def report(uid: str):
    st = load(uid)
    result = view(uid, st)
    skills = result["skills"]
    plan = result["plan"]
    return {
        "name": st["name"],
        "role": st.get("role", "Data Analyst"),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "progress": result["progress"],
        "acquired": [skill["name"] for skill in skills if skill["status"] == "demonstrated"],
        "in_progress": [skill["name"] for skill in skills if skill["status"] in ("practise", "struggling")],
        "remaining_gaps": [skill["name"] for skill in skills if skill["status"] in ("missing", "claimed")],
        "next_steps": [task["Task"] for task in plan if not task["completed"]][:3],
        "recent_activity": st.get("activity_log", [])[-10:],
    }

class Quiz(BaseModel):
    id: str
    skill: str
    choice: int | None = Field(default=None, ge=0, le=3)

QUIZ_FALLBACKS = {
    "python": ("What does a Python list store?", ["Ordered, changeable values", "Only database tables", "Only numbers", "HTML pages"], 0),
    "excel": ("Which Excel feature is used to summarize rows by categories?", ["PivotTable", "Conditional Formatting", "Freeze Panes", "Hyperlink"], 0),
    "stats": ("What is the median of 2, 4, 7, 9, 12?", ["4", "7", "9", "34"], 1),
    "powerbi": ("Which Power BI object is used to build interactive visual reports?", ["Report", "Workbook", "Table function", "SQL trigger"], 0),
    "product_metrics": ("Which metric best measures how many new users reach a product's key first action?", ["Activation rate", "Server uptime", "Total page count", "Number of releases"], 0),
    "experimentation": ("Why define a primary metric before running an A/B test?", ["To reduce cherry-picking and focus the decision", "To guarantee a positive result", "To avoid collecting data", "To replace a control group"], 0),
    "storytelling": ("What makes a data recommendation useful to a stakeholder?", ["A clear takeaway connected to a decision", "More charts regardless of context", "Only technical terminology", "A longer spreadsheet"], 0),
    "machine_learning": ("What does a held-out test set help estimate?", ["Performance on unseen data", "Training speed only", "The number of input columns", "Whether labels are spelled correctly"], 0),
    "programming": ("Why validate user input in a program?", ["To reject or handle invalid values safely", "To make every input valid automatically", "To avoid writing tests", "To change the programming language"], 0),
    "dsa": ("Which data structure is suited to average constant-time key lookup?", ["Hash map", "Queue", "Stack", "Linked list"], 0),
    "oop": ("What does encapsulation help a class do?", ["Control access to its internal state", "Run without methods", "Replace all tests", "Store code only in global variables"], 0),
    "java": ("Which method is the usual Java application entry point?", ["public static void main(String[] args)", "start_app()", "if __name__ == '__main__'", "document.ready()"], 0),
    "database_sql": ("What is the purpose of a primary key?", ["Uniquely identify each row", "Sort every query automatically", "Encrypt the table", "Replace all foreign keys"], 0),
    "frontend": ("What is semantic HTML mainly useful for?", ["Giving page content meaningful structure", "Replacing CSS styling", "Storing server credentials", "Creating database indexes"], 0),
    "backend": ("What is a backend service primarily responsible for?", ["Handling application logic and data requests", "Styling text in the browser", "Choosing a monitor size", "Editing image pixels only"], 0),
    "java_backend": ("Why separate a Java service into controller and service layers?", ["Keep request handling separate from application logic", "Make every method static", "Avoid input validation", "Remove the need for persistence"], 0),
    "spring": ("What does dependency injection provide?", ["Dependencies from outside a class rather than constructing them internally", "Automatic deletion of application data", "A replacement for HTTP", "A CSS layout system"], 0),
    "react": ("In React, what are props used for?", ["Pass data from a parent component to a child", "Write SQL queries", "Start a web server", "Store passwords in source code"], 0),
    "rest_api": ("Which HTTP method is commonly used to retrieve a resource?", ["GET", "DELETE", "PATCH", "TRACE"], 0),
    "git": ("What does a Git branch let a developer do?", ["Work on changes independently from another line of development", "Back up passwords inside source files", "Compile Java automatically", "Replace the test suite"], 0),
    "testing": ("What is a unit test intended to check?", ["A small isolated piece of behavior", "The full production network", "Every browser on the internet", "Only code formatting"], 0),
    "software_design": ("What is a useful first step when comparing application architectures?", ["Identify requirements and trade-offs", "Choose the most complex design", "Skip operational constraints", "Write code before understanding the problem"], 0),
    "web_accessibility": ("Why should interactive controls be usable by keyboard?", ["Some users navigate without a mouse", "It makes pages load without HTML", "It prevents all network errors", "It removes the need for labels"], 0),
    "linux": ("Which command lists files in the current directory?", ["ls", "cd", "pwd", "mkdir"], 0),
    "docker": ("What is a Docker image?", ["A packaged template used to create containers", "A running database query", "A Git branch", "A browser stylesheet"], 0),
    "cicd": ("What is a CI pipeline commonly used to do after a code change?", ["Run automated checks and tests", "Store a developer's API key in Git", "Skip code review", "Change the target role"], 0),
    "cloud": ("What does least privilege mean for cloud access?", ["Grant only the permissions needed for a task", "Give every service administrator access", "Share one account between all users", "Disable identity checks"], 0),
    "automation_testing": ("What makes a browser test selector more stable?", ["A semantic role or dedicated test identifier", "A random generated CSS class", "The element's screen coordinates", "Its color value"], 0),
    "data_engineering": ("What does an idempotent data pipeline do?", ["Repeated runs produce the same intended result", "Every run duplicates all records", "It works only when run once", "It removes data validation"], 0),
}

@app.post("/api/quiz")
def quiz(q: Quiz):
    if q.skill not in SKILLS:
        raise HTTPException(400, "Unknown skill")
    st = load(q.id)
    if q.skill not in required_skills(st.get("role", "Data Analyst")):
        raise HTTPException(400, "This skill is not part of the selected role path")

    if q.choice is not None:
        current = st.get("quiz")
        if not current or current.get("skill") != q.skill:
            raise HTTPException(400, "Create a quiz question first")
        passed = q.choice == current["answer"]
        old = make_plan(
            st["profile"], st["hours"], st.get("role", "Data Analyst"),
            set(st.get("completed_tasks", {})),
            st.get("experience", ""),
        )
        record(st["profile"], q.skill, passed)
        st["old"] = old
        st["note"] = f"You {'passed' if passed else 'did not pass'} {SKILLS[q.skill][0]}."
        st.pop("quiz", None)
        save(q.id, st)
        return {
            **view(q.id, st),
            "passed": passed,
            "feedback": "Correct." if passed else f"Not quite. The answer is: {current['options'][current['answer']]}",
        }

    question, options, answer = QUIZ_FALLBACKS.get(
        q.skill,
        (f"Choose the best next step for improving {SKILLS[q.skill][0]}.",
         ["Build a small practical example", "Memorize definitions only", "Skip the basics", "Avoid practice"],
         0),
    )
    prompt = (
        f"Create one multiple-choice quiz question for learning {SKILLS[q.skill][0]} "
        f"for a {st.get('role', 'Data Analyst')} with experience level "
        f"{st.get('experience') or 'not specified'}. Return strict JSON with keys question, options (4 strings), "
        "and answer (zero-based index)."
    )
    generated = agent.ask(prompt)
    if generated:
        try:
            candidate = json.loads(generated.strip().removeprefix("```json").removesuffix("```").strip())
            if (isinstance(candidate.get("question"), str)
                    and isinstance(candidate.get("options"), list)
                    and len(candidate["options"]) == 4
                    and all(isinstance(option, str) for option in candidate["options"])
                    and isinstance(candidate.get("answer"), int)
                    and 0 <= candidate["answer"] < 4):
                question = candidate["question"]
                options = candidate["options"]
                answer = candidate["answer"]
        except (json.JSONDecodeError, AttributeError):
            pass

    st["quiz"] = {"skill": q.skill, "answer": answer, "options": options}
    save(q.id, st)
    return {"question": question, "options": options}

@app.get("/api/coach/{uid}")
def coach(uid: str):
    v = view(uid, load(uid))
    reply = agent.ask(
        f"Target role: {v['role']}\nExperience: {v['experience']}\nGoal: {v['goal']}\n"
        f"Profile: {v['profile']}\nPlan: {v['plan']}\n"
        "Review this learner's progress and give one encouraging, actionable recommendation "
        "in 2 short sentences."
    )
    return {"reply": reply or "Add an API key in the .env file to enable AI coaching."}

@app.post("/api/ask")
def ask(q: Question):
    v = view(q.id, load(q.id))
    reply = agent.ask(
        f"Target role: {v['role']}\nExperience: {v['experience']}\nGoal: {v['goal']}\n"
        f"Profile: {v['profile']}\nPlan: {v['plan']}\nQuestion: {q.text}"
    )
    return {"reply": reply or "Chat needs an API key in the .env file."}
