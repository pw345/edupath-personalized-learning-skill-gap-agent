# EduPath

EduPath is a responsive learning and skill-gap coach for people working toward an IT role. It turns experience, skills, projects, and an optional resume into an evidence-aware skill map and a weekly, role-specific learning plan.

## Supported tracks

- **Data and analytics:** Data Analyst, Product Analyst, Business Analyst, Data Scientist, and Data Engineer.
- **Software development:** Software Engineer, Java Developer, Frontend Developer, Backend Developer, Full Stack Developer, and Python Developer.
- **Cloud and quality:** DevOps Engineer and QA Automation Engineer.

Each role has its own skill map and learning plan. For example, the Java Developer path covers Java, data structures and algorithms, object-oriented programming, SQL, frontend and backend technologies, Java backend development, Spring, Git, and testing.

## What makes it different

- **Evidence before assumptions:** resume and profile keywords are labeled as claims, not demonstrated skills. SQL challenges and quizzes can verify knowledge.
- **Adaptive learning loop:** complete a learning activity to advance from a learning objective to a portfolio project; knowledge checks update skill status and reorder the plan.
- **Portfolio-first tasks:** plan items include objectives, project ideas, learning resources, and time estimates.
- **Progress you can share:** see acquired skills, practice, gaps, next steps, and recent activity; download a JSON report.
- **AI is optional:** coaching, chat, and five-question quizzes use an OpenAI-compatible API when configured. Curated five-question quizzes work without an API key.

## Run locally

```powershell
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload
```

Open http://127.0.0.1:8000. In VS Code, choose **Python: EduPath** from the launch configurations.

## Optional AI configuration

Copy `.env.example` to `.env` in this directory, then set the values for your provider:

```env
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
# Optional for OpenAI-compatible providers; omit for OpenAI:
LLM_BASE_URL=https://your-provider.example/v1
```

Restart the server after editing `.env`. The key stays on the server and `.env` is git-ignored; never commit or share the key. Without a key, AI-only actions return a setup hint and quizzes use curated questions.

## Learner flow

1. Select a target role, study hours, experience, skills, and projects. Optionally upload a PDF resume (maximum 10 MB).
2. Review your skill map. Resume/profile matches are marked **claimed** until demonstrated by practice.
3. Use a SQL challenge or complete a five-question practice quiz to assess a skill. Your score updates the learning path.
4. Complete a learning activity to unlock its portfolio-project stage. Completion is tracked separately from skill mastery.
5. Ask the coach questions or download the progress report.

## API overview

- `POST /api/start` - create a learner profile.
- `GET /api/state/{id}` - restore the profile and plan.
- `POST /api/check` and `POST /api/quiz` - assess a skill and adapt its status.
- `POST /api/activity` - record completion of a plan activity.
- `GET /api/report/{id}` - return progress, gaps, next steps, and recent activity.
- `POST /api/ask` and `GET /api/coach/{id}` - optional AI assistance.

## Development checks

```powershell
python -m unittest discover -s tests -v
python -m compileall -q main.py agent.py data.py grader.py planner.py tests
```

## Current scope

This is a hackathon-ready prototype: learner profiles are stored locally in SQLite and there is no login, cloud sync, or multi-user access control. Resume analysis uses keyword matching rather than a full semantic parser. Avoid uploading sensitive personal information to a public demo.
