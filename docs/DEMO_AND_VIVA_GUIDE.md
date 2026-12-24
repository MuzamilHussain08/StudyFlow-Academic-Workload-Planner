# Demonstration and viva guide

## Before you start

```powershell
python -m src.database.seed --refresh-demo
streamlit run app.py
```

Refreshing puts the deadlines around today. Log in as `demo1@test.com` with `Demo1234`. The second account is `demo2@test.com` with the same password. Keep a terminal open for the tests.

The demonstration takes about ten minutes.

## Demonstrate each requirement

| Requirement | Page | What to do | What to say |
|---|---|---|---|
| FR-08 Registration and login | Create account, Log in | Register with a weak password, then a good one. Log in with a wrong password, then the right one | Input is validated. Only a bcrypt hash is stored |
| FR-09 JWT | Any page | Point at "Signed in until" in the sidebar. In the terminal run `python -m pytest tests/test_jwt.py -v` | The token has sub, role, iat and exp, and lasts one hour |
| FR-10 Dashboards | Sidebar | Open the six student pages. After logging out, only login and registration are left | Access is also checked in the services |
| FR-01 Courses and tasks | Courses, Tasks | Add a course, then add, edit and delete a task. Try the search and the filters | Every change is saved in SQLite |
| FR-02 Priority | Tasks | Edit a task and point at the sum at the bottom. Raise the importance and save | 0.50 urgency + 0.35 importance + 0.15 effort |
| FR-06 Prerequisites | Tasks | Choose **Complete** on a task that is waiting for another. Then open the tab **Prerequisites** | The message names the missing task. DFS refuses circles |
| FR-03 Workload | Workload | Show Day, Week and Date range. In **Study hours**, change a day and look again | Red is overloaded, amber from 80 %, green is safe |
| FR-04 Conflicts | Workload, tab Conflicts | Filter by type to show each of the four | Each has a severity, an explanation and a suggestion |
| FR-05 Schedule | Schedule | Choose **Generate schedule**. Show Week, Day and the tasks that did not fit | No day goes over its hours, and nothing is left out silently |
| FR-07 Analytics | Analytics | Note the completion percentage, complete a task, and return | Everything is calculated from the database |
| NFR-08 Isolation | Dashboard, Schedule | Log out and log in as demo2 | Other courses, other tasks, and no schedule although demo1 has one |
| FR-11 Logout | Sidebar | Choose **Log out**, then type `localhost:8501/Tasks` in the address bar | The token is deleted, so the login page opens |

**Show a circle being refused:** create task A, then task B with A as a prerequisite. Edit A and choose B as its prerequisite. Saving is refused.

**Show the tests:** `python -m pytest -v`

## Questions and answers

**What is software engineering?**
Applying a disciplined and measurable approach to building, testing and maintaining software. In this project: requirements in the SRS, design in the SDS, layered code, tests in the STS, and version control with CI.

**What problem does StudyFlow solve?**
A task list does not tell a student what to do first, whether the work fits, or where deadlines clash. StudyFlow calculates a priority, compares work with study hours, reports conflicts and suggests a schedule.

**Why SQLite?**
It is a relational database in one file and needs no server. That suits an application that runs on one computer. It still gives us foreign keys, constraints and transactions.

**Why a layered architecture?**
Each layer has one job: pages show, services decide, repositories store. We can change or test one without touching the others. A test even checks that no page contains SQL.

**What is the repository pattern?**
All SQL for a table is in one module, and the services call its functions. The owner filter `user_id = ?` is therefore easy to find and check.

**What is a JWT, and how do you use it?**
A signed text with a header, claims and a signature. After login we create one with the user ID, role, issue time and expiry, signed with HS256. Each protected service function checks it before it does anything. The claims are signed but not encrypted, so we never put a password in them.

**What does bcrypt do?**
It turns the password into a hash that cannot be reversed. It adds a random salt, so equal passwords have different hashes, and it is slow on purpose to make guessing expensive.

**What is the difference between authentication and authorization?**
Authentication asks who you are: password and token. Authorization asks what you may do: `require_permission` checks the role, and then the ownership of the record is checked.

**How do you isolate the data of users?**
Three times. The user ID comes only from the validated token. Every query filters by it. Composite foreign keys stop the database from linking records of different users. Another user's record gives "not found".

**How is the priority calculated?**
0.50 U + 0.35 I + 0.15 E, each from 0 to 100. Urgency falls from 100 on the due date to 0 at 30 days. Importance 1 to 5 becomes 0 to 100. Effort counts up to 20 hours. Example: due in 3 days, importance 5, 9 hours gives 45 + 35 + 6.75 = 86.75.

**Why these weights?**
A missed deadline cannot be repaired, so urgency counts most. Importance decides between similar deadlines. Effort counts least, so a big task does not win just by being big. The brief names U, I and E, and the weights are our documented choice.

**How is the workload calculated?**
The remaining hours of each task are spread evenly from today to its deadline, and the shares of each day are added up. We compare the sum with the study hours of that weekday.

**How do you validate prerequisites?**
A task cannot need itself, both tasks must belong to the same user, and no circle may arise. A task can be completed only when all its prerequisites are completed.

**How does the DFS find a circle?**
Before we save "A needs C", we start at C and follow its prerequisites. If we reach A, the link would close a circle and is refused. A set of visited tasks makes sure that the search ends.

**How does the scheduler work?**
Prerequisites first, then the earliest deadline, then the higher priority. Each task takes free hours from today to its deadline. If it does not fit, it gives its hours back and is reported with the reason. Ordering uses Kahn's topological sort with a heap.

**Is the schedule optimal?**
Not always. It is a heuristic: easy to explain, always the same for the same data, and it never breaks a rule.

**What is unit testing?**
Testing one small part on its own, for example the priority formula with values that we calculated by hand.

**What is integration testing?**
Testing parts together. For example: register, log in, create a task, and read it back from SQLite. Another test confirms that user B cannot reach user A's records.

**How do the tests protect the demo data?**
Each test gets its own database in a temporary folder. A check at the end confirms that the demo database did not change.

**What is CI?**
Continuous Integration: every push is tested automatically, so mistakes are found early. We do not deploy, so it is CI and not CI/CD.

**How does GitHub Actions run the tests?**
A push or a pull request starts `ci.yml`. GitHub starts a fresh Linux machine, checks out the code, sets up Python 3.11 and 3.13, installs `requirements.txt`, sets a test-only secret and runs pytest. If a test fails, pytest returns an error code and the run turns red.

**What are the limits of the project?**
One computer, no password reset, no reminders, the database file is not encrypted, and study hours repeat each week.

## Where to find things in the code

| Topic | File and function |
|---|---|
| Priority formula | `src/services/priority_service.py`, `calculate_priority` |
| DFS | `src/services/dependency_service.py`, `find_path` |
| Workload | `src/services/workload_service.py`, `daily_shares` and `classify` |
| Conflicts | `src/services/conflict_service.py`, `detect` |
| Schedule | `src/services/schedule_service.py`, `work_order` and `build_schedule` |
| JWT | `src/auth/jwt_service.py`, `create_token` and `decode_token` |
| bcrypt | `src/auth/password_service.py` |
| Permissions | `src/auth/authorization.py`, `require_permission` |
| Owner filter | `src/repositories/task_repo.py`, each query |
| Foreign keys | `src/database/schema.sql` |
| Logout | `src/ui/session.py`, `clear` |
