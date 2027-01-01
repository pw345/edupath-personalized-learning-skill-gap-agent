from data import PROJECTS, ROLES, SKILLS, STRETCH_PROJECTS

def required_skills(role):
    required = set()

    def include(skill):
        if skill in required:
            return
        required.add(skill)
        prerequisite = SKILLS[skill][1]
        if prerequisite:
            include(prerequisite)

    for skill in ROLES.get(role, ROLES["Data Analyst"]):
        include(skill)
    return required

def new_profile(claimed, evidence=None):
    evidence = evidence or {}
    return {
        s: {
            "status": "claimed" if s in claimed else "missing",
            "fails": 0,
            "evidence": evidence.get(s, ""),
        }
        for s in SKILLS
    }

def record(profile, skill, passed):
    item = profile[skill]
    if passed:
        item.update(status="demonstrated", fails=0)
    else:
        item["fails"] += 1
        item["status"] = "struggling" if item["fails"] >= 2 else "practise"

def make_plan(profile, hours, role="Data Analyst", completed=None, experience=""):
    completed = completed or set()
    tasks, done = [], set()
    def add(skill):
        if skill in done or profile[skill]["status"] == "demonstrated":
            return
        done.add(skill)
        name, before, _, link = SKILLS[skill]
        if before:
            add(before)
        status = profile[skill]["status"]
        if status == "struggling" and before:
            review_id = f"{skill}:prerequisite-review"
            if review_id not in completed:
                tasks.append((
                    review_id,
                    before,
                    f"Review {SKILLS[before][0]} before retrying {name}",
                    1,
                    SKILLS[before][3],
                    status,
                ))
        text, cost = {
            "claimed": (f"Prove your {name} claim with a task", 1),
            "missing": (f"Learn {name} and build a small example", 3),
            "practise": (f"Targeted practice: {name}", 2),
            "struggling": (f"Redo the basics of {name}, then retry", 3),
        }[status]
        task_id = f"{skill}:{status}:learn"
        if task_id in completed:
            project_id = f"{skill}:{status}:project"
            if project_id in completed:
                return
            text = f"Apply {name} in a small portfolio project"
            cost = 2
            task_id = project_id
        tasks.append((task_id, skill, text, cost, link, status))
    # weak skills first
    target_skills = ROLES.get(role, ROLES["Data Analyst"])
    for s in sorted(target_skills, key=lambda skill: profile[skill]["fails"] == 0):
        add(s)
    rows, week, used = [], 1, 0
    for task_id, skill, text, cost, link, status in tasks:
        if used and used + cost > hours:
            week, used = week + 1, 0
        used += cost
        rows.append({
            "id": task_id,
            "skill": skill,
            "Week": week,
            "Task": text,
            "Objective": f"Build confidence in {SKILLS[skill][0]} through applied practice.",
            "Project": (
                STRETCH_PROJECTS[skill]
                if experience in ("Some experience", "Experienced")
                else PROJECTS[skill]
            ),
            "Hours": cost,
            "Resource": link,
            "completed": task_id in completed,
            "status": status,
        })
    return rows
