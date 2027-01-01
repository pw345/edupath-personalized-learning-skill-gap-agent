import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
from agent import find_claims, find_evidence
from data import PROJECTS, ROLES, SKILLS, STRETCH_PROJECTS
from planner import make_plan, new_profile, record, required_skills


class SkillDetectionTests(unittest.TestCase):
    def test_detects_tool_names_without_substring_false_positives(self):
        self.assertIn("sql_filter", find_claims("Built reports with MySQL"))
        self.assertNotIn("sql_filter", find_claims("Used sequel planning"))
        self.assertIn("powerbi", find_claims("Created a Power BI dashboard"))
        self.assertEqual(find_evidence("Python and Excel"), {
            "python": "python",
            "excel": "excel",
        })


class LearningPlanTests(unittest.TestCase):
    def test_role_tracks_have_distinct_role_specific_skills(self):
        self.assertIn("product_metrics", ROLES["Product Analyst"])
        self.assertIn("machine_learning", ROLES["Data Scientist"])
        self.assertNotIn("machine_learning", ROLES["Product Analyst"])

    def test_java_developer_path_contains_the_requested_skillset(self):
        names = {SKILLS[skill][0] for skill in required_skills("Java Developer")}
        self.assertTrue({
            "Data structures and algorithms",
            "Object-oriented programming",
            "SQL and database fundamentals",
            "Frontend technologies (HTML, CSS, JavaScript)",
            "Backend development",
            "Java backend development",
            "Spring Framework",
        }.issubset(names))
        self.assertNotIn("Excel", names)

    def test_every_skill_has_starter_and_stretch_project_ideas(self):
        self.assertEqual(set(SKILLS), set(PROJECTS))
        self.assertEqual(set(SKILLS), set(STRETCH_PROJECTS))

    def test_plan_is_role_specific_and_advances_after_activity(self):
        profile = new_profile(set())
        plan = make_plan(profile, 6, "Business Analyst")
        self.assertTrue(all(task["skill"] in {
            "excel", "sql_filter", "stats", "sql_group", "powerbi", "sql_join",
            "storytelling",
        } for task in plan))
        first = plan[0]
        next_plan = make_plan(profile, 6, "Business Analyst", {first["id"]})
        self.assertNotIn(first["id"], {task["id"] for task in next_plan})
        self.assertTrue(any(task["id"].endswith(":project") for task in next_plan))

    def test_project_ideas_scale_with_experience(self):
        profile = new_profile(set())
        beginner = make_plan(profile, 6, "Data Analyst", experience="Beginner")
        experienced = make_plan(profile, 6, "Data Analyst", experience="Experienced")
        self.assertNotEqual(beginner[0]["Project"], experienced[0]["Project"])

    def test_struggling_prerequisite_adds_a_trackable_review_activity(self):
        profile = new_profile(set())
        record(profile, "sql_join", False)
        record(profile, "sql_join", False)
        plan = make_plan(profile, 6, "Data Analyst")
        review = next(task for task in plan if task["id"] == "sql_join:prerequisite-review")
        self.assertIn("SQL grouping", review["Task"])
        after_review = make_plan(
            profile, 6, "Data Analyst", {review["id"]}
        )
        self.assertNotIn(review["id"], {task["id"] for task in after_review})


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.db_patch = patch.object(main, "DB_PATH", self.db_path)
        self.db_patch.start()
        self.client = TestClient(main.app)

    def tearDown(self):
        self.db_patch.stop()
        self.temp_dir.cleanup()

    def create_profile(self, role="Data Analyst"):
        response = self.client.post("/api/start", data={
            "name": "Test Learner",
            "goal": "Move into analytics",
            "role": role,
            "hours": 6,
            "skills": "Excel and Python",
        })
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_java_role_returns_only_its_relevant_skill_map(self):
        profile = self.create_profile(role="Java Developer")
        names = {skill["name"] for skill in profile["skills"]}
        self.assertIn("Data structures and algorithms", names)
        self.assertIn("Java backend development", names)
        self.assertIn("Spring Framework", names)
        self.assertNotIn("Product metrics", names)
        self.assertTrue(all(task["skill"] in required_skills("Java Developer") for task in profile["plan"]))

    def test_activity_completion_updates_plan_and_report(self):
        profile = self.create_profile()
        first_task = profile["plan"][0]
        response = self.client.post("/api/activity", json={
            "id": profile["id"],
            "task_id": first_task["id"],
        })
        self.assertEqual(response.status_code, 200, response.text)
        updated = response.json()
        self.assertNotIn(first_task["id"], {task["id"] for task in updated["plan"]})
        self.assertEqual(updated["progress"]["completed_activities"], 1)
        project_task = next(
            task for task in updated["plan"]
            if task["id"].startswith(f"{first_task['skill']}:") and task["id"].endswith(":project")
        )
        project_response = self.client.post("/api/activity", json={
            "id": profile["id"],
            "task_id": project_task["id"],
        })
        self.assertEqual(project_response.status_code, 200, project_response.text)
        self.assertEqual(project_response.json()["progress"]["completed_activities"], 2)

        report = self.client.get(f"/api/report/{profile['id']}")
        self.assertEqual(report.status_code, 200)
        self.assertEqual(len(report.json()["recent_activity"]), 2)

    def test_quiz_runs_five_distinct_questions_without_ai_configuration(self):
        profile = self.create_profile()
        with patch.object(main.agent, "ask", return_value=None):
            response = self.client.post("/api/quiz", json={
                "id": profile["id"],
                "skill": "python",
            })
            self.assertEqual(response.status_code, 200, response.text)
            quiz = response.json()
            self.assertEqual(quiz["total_questions"], 5)
            self.assertEqual(len(quiz["options"]), 4)

            questions = [quiz["question"]]
            for index in range(5):
                answer = self.client.post("/api/quiz", json={
                    "id": profile["id"],
                    "skill": "python",
                    "choice": 0,
                    "question_index": index,
                })
                self.assertEqual(answer.status_code, 200, answer.text)
                result = answer.json()
                if index < 4:
                    self.assertFalse(result["quiz_complete"])
                    self.assertEqual(result["question_index"], index + 1)
                    self.assertEqual(
                        next(skill["status"] for skill in result["skills"] if skill["id"] == "python"),
                        "claimed",
                    )
                    questions.append(result["question"])
                else:
                    self.assertTrue(result["quiz_complete"])
                    self.assertTrue(result["passed"])
                    self.assertEqual(result["score"], 5)
                    self.assertEqual(
                        next(skill["status"] for skill in result["skills"] if skill["id"] == "python"),
                        "demonstrated",
                    )

        self.assertEqual(len(set(questions)), 5)

    def test_quiz_accepts_five_valid_ai_generated_questions(self):
        profile = self.create_profile()
        generated = json.dumps({
            "questions": [{
                "question": f"Question {index + 1}",
                "options": ["Correct", "Wrong one", "Wrong two", "Wrong three"],
                "answer": 0,
            } for index in range(5)],
        })
        with patch.object(main.agent, "ask", return_value=generated) as ask:
            response = self.client.post("/api/quiz", json={
                "id": profile["id"],
                "skill": "python",
            })

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["total_questions"], 5)
        self.assertEqual(response.json()["question"], "Question 1")
        self.assertIn("exactly 5", ask.call_args.args[0])

    def test_quiz_rejects_an_answer_for_a_stale_question(self):
        profile = self.create_profile()
        with patch.object(main.agent, "ask", return_value=None):
            self.client.post("/api/quiz", json={
                "id": profile["id"],
                "skill": "python",
            })
            response = self.client.post("/api/quiz", json={
                "id": profile["id"],
                "skill": "python",
                "choice": 0,
                "question_index": 1,
            })
        self.assertEqual(response.status_code, 409)

    def test_sql_challenge_updates_demonstrated_skill(self):
        profile = self.create_profile()
        response = self.client.post("/api/check", json={
            "id": profile["id"],
            "skill": "sql_filter",
            "query": "SELECT name FROM students WHERE city='Pune' AND score>85",
        })
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertTrue(result["passed"])
        self.assertEqual(
            next(skill["status"] for skill in result["skills"] if skill["id"] == "sql_filter"),
            "demonstrated",
        )

    def test_rejects_unknown_role(self):
        response = self.client.post("/api/start", data={
            "name": "Test Learner",
            "role": "Astronaut",
        })
        self.assertEqual(response.status_code, 400)

    def test_landing_page_offers_all_supported_roles(self):
        html = (main.BASE_DIR / "static" / "index.html").read_text(encoding="utf-8")
        self.assertTrue(all(f"<option>{role}</option>" in html for role in ROLES))

    def test_restores_and_migrates_older_saved_profiles(self):
        legacy_profile = {
            skill: {"status": "missing", "fails": 0}
            for skill in ("sql_filter", "sql_group", "sql_join", "python", "excel", "stats", "powerbi")
        }
        connection = main.db()
        try:
            connection.execute(
                "INSERT INTO learners VALUES (?, ?)",
                ("legacy-profile", json.dumps({
                    "name": "Legacy Learner",
                    "goal": "Learn analytics",
                    "hours": 6,
                    "profile": legacy_profile,
                })),
            )
            connection.commit()
        finally:
            connection.close()

        response = self.client.get("/api/state/legacy-profile")
        self.assertEqual(response.status_code, 200, response.text)
        restored = response.json()
        self.assertEqual(restored["role"], "Data Analyst")
        self.assertIn("storytelling", {skill["id"] for skill in restored["skills"]})
        self.assertEqual(restored["progress"]["completed_activities"], 0)


if __name__ == "__main__":
    unittest.main()
