# StudyFlow: Academic Workload Planner

![StudyFlow dashboard](docs/screenshots/03_dashboard.png)

Semester project for CSC3109 Introduction to Software Engineering, Department of Computer Science, SZABIST University, Larkana Campus. Instructor: Abdul Muqtadar.

| Team member | Registration number | GitHub username |
|---|---|---|
| [Member 1 name] | [Reg. no.] | [username] |
| [Member 2 name] | [Reg. no.] | [username] |
| [Member 3 name] | [Reg. no.] | [username] |

## The client's problem

Students have assignments, quizzes, exams, projects and presentations in several courses. A plain task list does not tell them what to do first, whether the work fits into their week, or which deadlines clash.

## Objectives

- Rank tasks with a clear formula.
- Compare the planned work with the student's study hours.
- Warn about conflicts early and suggest what to do.
- Suggest a study schedule that respects deadlines, prerequisites and capacity.
- Keep each student's data private.

## Features

- **Courses and tasks:** add, edit, delete, search, filter and sort.
- **Priority:** a score from 0 to 100 made of urgency (50 %), importance (35 %) and effort (15 %).
- **Workload:** planned hours for a day, a week or a date range in red, amber and green.
- **Conflicts:** overloaded days, deadlines close together, too little time and prerequisite problems.
- **Schedule:** a plan by week or day. Tasks that do not fit are listed with the reason.
- **Prerequisites:** a task cannot be completed too early, and circular links are refused.
- **Analytics:** progress by status, course and week.
- **Accounts:** bcrypt password hashes, JWT sessions of one hour and a complete logout.

## Scope

StudyFlow runs on one computer and can have many users. It has no cloud hosting, no deployment pipeline, no third-party services, no AI models and no mobile app. The page opens in your browser, but it is served only to your own computer.

## Technology

Python, Streamlit, SQLite, bcrypt, PyJWT, Plotly, python-dotenv, pytest and GitHub Actions. python-docx and python-pptx create the reports and the presentation.

## Architecture

```text
app.py and pages/        what the user sees
        | token
src/auth, src/services   token check, permissions, business rules
        | validated user ID
src/repositories         all SQL, always filtered by user
        |
src/database             SQLite schema, connections, demo data
```

The details, with UML diagrams, are in [docs/SDS.md](docs/SDS.md).

## Project structure

```text
study-planner/
├── app.py                    start file: navigation, token check, logout
├── requirements.txt
├── .env.example              copy to .env
├── .streamlit/config.toml    theme and local-only server settings
├── .github/workflows/ci.yml  runs the tests on GitHub
├── pages/                    the eight pages
├── src/
│   ├── auth/                 passwords, JWT, login, permissions
│   ├── services/             priority, workload, conflicts, schedule, ...
│   ├── repositories/         database access
│   ├── database/             schema.sql, db.py, seed.py
│   └── ui/                   session, components, charts
├── tests/                    pytest tests, and tests/e2e for the browser
├── docs/                     SRS, SDS, STS, guides, diagrams, evidence
├── reports/                  Word reports and presentation
├── assets/  static/          logo, styles, font
└── scripts/                  create reports, slides and the ZIP file
```

## Prerequisites

- Python 3.11 or newer. On Windows, tick **Add python.exe to PATH** in the installer.
- A modern browser.
- An internet connection for the installation only.

## Installation

Open PowerShell in the `study-planner` folder.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**If PowerShell refuses to run the activation script,** do not change the policy of the computer. Use one of these instead:

```powershell
# Option 1: allow scripts in this window only
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1

# Option 2: no activation, call Python in the environment directly
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m src.database.seed
.venv\Scripts\python.exe -m streamlit run app.py
```

You can also use Command Prompt and run `.venv\Scripts\activate.bat`.

On Linux or macOS: `python3 -m venv .venv`, then `source .venv/bin/activate`.

## Environment setup

Copy the example file, and put your own secret in it:

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

Open `.env` and replace `replace_with_a_secure_random_secret` with the printed value.

| Setting | Meaning | Default |
|---|---|---|
| `JWT_SECRET` | Signs the login tokens | A random value for each start |
| `JWT_ALGORITHM` | HS256, HS384 or HS512 | HS256 |
| `JWT_EXPIRATION_HOURS` | Lifetime of a login | 1 |
| `DATABASE_PATH` | Database file | study_planner.db |

StudyFlow also starts without a `.env` file. It then makes a random secret, and everybody has to log in again after a restart. Never commit `.env`.

## Database and demonstration data

```powershell
python -m src.database.seed
```

This creates the database and the two demonstration accounts. You can run it again at any time: it changes nothing that already exists.

The deadlines are set around the day on which you load the data. Before a presentation, bring them up to date with the next command. It replaces the two demo accounts only, and other accounts are kept.

```powershell
python -m src.database.seed --refresh-demo
```

| Email | Password | Data |
|---|---|---|
| demo1@test.com | Demo1234 | 7 courses, 69 tasks, a heavy workload |
| demo2@test.com | Demo1234 | 6 courses, 52 tasks, a lighter workload |

These accounts are for demonstrations only.

## Start the application

```powershell
streamlit run app.py
```

Open http://localhost:8501 if the browser does not open by itself. Press Ctrl+C in the terminal to stop.

## How to use it

1. **Create an account** or log in with a demo account.
2. **Courses:** add your courses.
3. **Tasks:** add tasks with deadline, importance and effort. Choose prerequisites if a task needs another one first.
4. **Workload, tab Study hours:** enter how many hours you can study on each weekday.
5. **Workload:** see which days are too full. The tab **Conflicts** explains each problem.
6. **Schedule:** choose **Generate schedule**. Regenerate it when your tasks change.
7. **Analytics:** follow your progress.
8. **Log out** at the bottom of the sidebar.

## Tests

```powershell
python -m pytest -v
```

The tests use temporary databases and never touch your data. The results of the recorded run are in [docs/STS.md](docs/STS.md) and [docs/evidence](docs/evidence).

## GitHub workflow

1. Take the latest `main` and create a branch: `git switch -c feature/short-name`.
2. Commit small steps with clear messages, and push the branch.
3. Open a pull request. Another member reviews it.
4. Merge when the tests are green.

The complete guide, from creating the repository to solving conflicts, is in [docs/GITHUB_GUIDE.md](docs/GITHUB_GUIDE.md).

## Continuous integration

`.github/workflows/ci.yml` runs on every push and pull request. It sets up Python 3.11 and 3.13, installs the requirements, supplies a test-only JWT secret and runs pytest. If a test fails, the run fails. It never deploys anything.

## Create the reports again

```powershell
python scripts/generate_sts.py
python scripts/generate_reports.py
python scripts/generate_presentation.py
python scripts/package_project.py
```

These write `docs/STS.md`, the Word files, the presentation and the submission ZIP. Fill in the team names in `docs/team.json` first.

## Troubleshooting

| Problem | Solution |
|---|---|
| `python` is not recognized | Install Python again with **Add python.exe to PATH**, or use `py` instead of `python` |
| Running scripts is disabled on this system | See Installation, options 1 and 2 |
| `No module named streamlit` | The environment is not active. Activate it, or use option 2 |
| `No module named src` | Run the command in the `study-planner` folder |
| Port 8501 is already in use | `streamlit run app.py --server.port 8502` |
| "The email or password is not correct." for a demo account | Run `python -m src.database.seed` |
| You must log in again after reloading the page | This is intended. The token is kept only in memory |
| The schedule is empty | Add open tasks with future deadlines, and set study hours above 0 |
| Start again with an empty database | Stop the app and delete `study_planner.db`. This deletes all accounts and tasks |
