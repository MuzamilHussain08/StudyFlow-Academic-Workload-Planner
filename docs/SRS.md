---
title: Software Requirements Specification
short: SRS
version: 1.0
---

## 1. Introduction

StudyFlow is an academic workload planner for university students. A student enters courses, tasks, deadlines and study hours. StudyFlow then ranks the tasks, compares the planned work with the available time, points out conflicts and suggests a study schedule. Several students can use the same installation, and each one sees only their own data.

This document states what StudyFlow must do. The Software Design Specification (SDS) explains how it is built, and the Software Test Specification (STS) shows how each requirement was tested.

### 1.1 Terms and abbreviations

<!-- table: Terms used in this document | 22,78 -->
| Term | Meaning |
|---|---|
| Task | A piece of academic work with a deadline: assignment, quiz, exam, project or presentation |
| Effort | The estimated hours a task needs in total |
| Remaining effort | Estimated effort minus the hours already spent. It is zero for a completed task |
| Capacity | The study hours a student has on a given day |
| Prerequisite | A task that must be completed before another task can be completed |
| Dependent task | A task that has one or more prerequisites |
| Conflict | A planning problem that StudyFlow detects, such as an overloaded day |
| JWT | JSON Web Token, the signed text that proves a user has logged in (RFC 7519) |
| CI | Continuous Integration: the tests run automatically after every push |
| CRUD | Create, retrieve, update and delete |
| FR, NFR | Functional requirement, non-functional requirement |

### 1.2 Priority words

"Must" marks a requirement that has to be met for the project to be accepted. "Should" marks something desirable. "May" marks something optional. FR-01 to FR-11 and NFR-01 to NFR-08 come from the course brief [1] and are all "must".

## 2. Purpose

The purpose of this document is to give the client, the instructor and the three team members one agreed description of the system. It is used to:

- decide what is inside and outside the project,
- guide the design and the implementation,
- decide which tests are needed, and
- judge at the end whether the system is acceptable (section 21).

## 3. Scope

### 3.1 In scope

- A multi-user academic workload planning application.
- Local execution on a student's own computer with a local SQLite database.
- Registration, login, JWT authentication and authorization.
- Courses, tasks, deadlines, estimated effort, importance, prerequisites and study hours entered by the user.
- Priority calculation, workload analysis, conflict detection, schedule recommendation and progress analytics.
- Automated tests and a GitHub Actions workflow that runs them.

### 3.2 Out of scope

- A deployment pipeline (CI/CD) and cloud hosting. The workflow only runs tests.
- Third-party APIs, including third-party login.
- Artificial intelligence or machine-learning models. All results come from documented formulas and rules.
- A mobile application or a public website.
- A polished commercial product.

### 3.3 How the brief was interpreted

<!-- table: Points in the brief that needed a decision | 40,60 -->
| Point in the brief | Decision |
|---|---|
| "Mobile or web application" is out of scope, but Streamlit pages are required | Streamlit is used as the local user interface. It opens in the browser on the same computer and is set to listen on `localhost` only |
| "CI/CD pipeline" is out of scope, but a CI pipeline is required | The workflow installs the requirements and runs the tests. It deploys nothing |
| The brief names urgency, importance and effort but gives no weights | The weights 0.50, 0.35 and 0.15 are used. The reasons are in the SDS, section 14 |
| Roles are mentioned, and an administrator dashboard is optional | Only the student role exists. The role is still stored, put in the token and checked, so another role can be added later |
| Availability is "hours available on each day" | The student sets hours for each weekday, and they repeat every week |

## 4. Client problem statement

Students manage assignments, quizzes, examinations, projects and presentations across several courses. A list or a calendar records the tasks but leaves three questions open:

1. **What should I work on first?** The nearest deadline is not always the right answer. A small quiz tomorrow can matter less than a large project due in four days.
2. **Is my workload realistic?** A list does not add up the hours or compare them with the time a student has.
3. **Where are the problems?** Deadlines that fall together, or a project that depends on unfinished work, are often noticed too late.

The client needs a tool that helps a student plan, prioritize, schedule and monitor academic work.

## 5. Product overview

StudyFlow is a new, self-contained application. It has eight pages, runs with one command and keeps all data in one SQLite file. Table 3 separates what the student enters from what the system works out. The student is never asked to enter a value from the second column.

<!-- table: User-provided and system-derived data | 50,50 -->
| The student provides | The system derives |
|---|---|
| Course name and code | Priority score, priority level and task order |
| Task title, course, deadline, importance (1 to 5), estimated effort, hours already spent and status | Daily, weekly and date-range workload totals |
| Prerequisites of a task | Overload warnings and the four types of conflict |
| Study hours for each weekday | Suggested schedule, with a reason for each task that does not fit |
| Preferred study-session length (optional) | Completion percentage, overdue count and remaining hours |

"Hours already spent" was added to the task fields named in the brief. Without it the system could not know the remaining effort of a task that is in progress, which FR-04, FR-05 and FR-07 need. It is optional and starts at zero.

## 6. Stakeholders

<!-- table: Stakeholders and what they need | 28,72 -->
| Stakeholder | Interest |
|---|---|
| Students (end users) | Know what to do next, see problems early and keep their plans private |
| Client, represented by the instructor | A working solution to the stated problem |
| Instructor and examiner, Abdul Muqtadar | Evidence of correct requirements, design, testing and teamwork |
| Development team (three members) | Clear requirements, an equal division of work and code that can be explained |
| Department of Computer Science, SZABIST University Larkana | Work that follows the course outcomes and academic rules |

## 7. User characteristics

The users are undergraduate students. They can use a browser and fill in forms, but they are not expected to know about databases, tokens or scheduling algorithms. A typical student has five to seven courses, with eight to twelve tasks in each. Most sessions are short: check the dashboard, update a task, look at the plan. The person who installs StudyFlow needs to be able to follow the commands in the README.

## 8. User roles

<!-- table: Roles and permissions | 22,48,30 -->
| Role | May do | May not do |
|---|---|---|
| Visitor (not logged in) | Register an account, log in | Open any other page or call any protected operation |
| Student (logged in) | Manage their own courses, tasks, prerequisites and study hours. View their own workload, conflicts, schedule and analytics | See, change or link to any record of another user |

There is no administrator. Nobody can look at another student's data through the application.

## 9. Assumptions

- The computer has Python 3.11 or newer and a modern browser.
- The date and time of the computer are correct, because urgency, overdue status and token expiry depend on them.
- Students enter honest estimates. The results are only as good as the hours entered.
- Study hours repeat every week. One-off changes are made by editing the hours for that weekday.
- Work on a task can be split over several days.
- The person who runs StudyFlow controls the computer and the database file.

## 10. Constraints

- Python, Streamlit, SQLite, bcrypt, PyJWT and pytest must be used, with GitHub Actions for CI.
- The application must run locally and must not need an internet connection once it is installed.
- The demonstration data must hold exactly two users, each with six to seven courses and eight to twelve tasks per course.
- Automated tests must never touch the demonstration database.
- No secret may be stored in the source code or in the repository.
- The team has three members, who must contribute equally.

## 11. Functional requirements

Each requirement has an ID that is used in the SDS and STS. The detailed rules (FR-01.1 and so on) are what the implementation was built and tested against.

### 11.1 FR-01 Task and course management

The user must be able to record and maintain courses and tasks.

- **FR-01.1** Create, view, change and delete courses. A course has a name (2 to 100 characters) and a code (up to 20 characters).
- **FR-01.2** A course code must be unique for each user. Capital and small letters count as the same. Two users may use the same code.
- **FR-01.3** Create, view, change and delete tasks with title, course, deadline, importance, estimated effort, hours spent and status.
- **FR-01.4** Status is Pending, In-Progress or Completed.
- **FR-01.5** Invalid values must be rejected with a message that says what to correct, and nothing may be saved.
- **FR-01.6** Search tasks by title or course. Filter by course, status, priority level and deadline. Sort by priority, deadline, importance, effort or course.
- **FR-01.7** Deleting a course also deletes its tasks. The user must confirm, and the message states how many tasks will go.

### 11.2 FR-02 Smart priority management

- **FR-02.1** The score is `Priority = 0.50 U + 0.35 I + 0.15 E`, where U is urgency, I is importance and E is the effort factor, each from 0 to 100. The score is therefore also from 0 to 100.
- **FR-02.2** Importance must be a whole number from 1 to 5. Effort must be more than zero. Deadlines must be valid dates.
- **FR-02.3** The score must be recalculated when a task changes and as days pass.
- **FR-02.4** The score and its level (Critical, High, Medium or Low) are shown, and tasks are listed with the highest score first. Completed tasks come last.
- **FR-02.5** Tasks due today and overdue tasks both get the highest urgency. When scores are equal, the earlier deadline comes first.

### 11.3 FR-03 Workload analysis

- **FR-03.1** Show the planned hours for a selected day, week or date range.
- **FR-03.2** Compare them with the user's study hours, and show total work, study hours and remaining capacity.
- **FR-03.3** Mark each day as Overloaded (red), Approaching capacity (amber, from 80 %) or Safe (green). The level is also written in words, so colour is never the only signal.
- **FR-03.4** The user can set study hours for each weekday, from 0 to 24.

### 11.4 FR-04 Deadline and conflict detection

- **FR-04.1** Detect an overloaded day within the next 14 days.
- **FR-04.2** Detect three or more tasks that are due within two days of each other.
- **FR-04.3** Detect a task with too little time left before its deadline, or one that is overdue.
- **FR-04.4** Detect a prerequisite that cannot be completed before the deadline of the dependent task.
- **FR-04.5** Each conflict shows its type, affected tasks, explanation, severity (High, Medium or Low) and a suggested solution.

### 11.5 FR-05 Study schedule generation

- **FR-05.1** Generate a schedule from open tasks, using deadline, priority, remaining effort, prerequisites and daily capacity.
- **FR-05.2** Never give a day more hours than its study hours, and never give a task more hours than it still needs.
- **FR-05.3** Never schedule a task before its prerequisites are finished, or after its own deadline.
- **FR-05.4** Report every task that cannot be scheduled, with the reason. No open task may be left out silently.
- **FR-05.5** Save the schedule. Warn the user when their data has changed since it was made, and let them regenerate it.
- **FR-05.6** Show a week view and a day view, and explain how the plan was made.

### 11.6 FR-06 Task dependencies

- **FR-06.1** A task may have any number of prerequisites.
- **FR-06.2** Reject a task that depends on itself, directly or through other tasks.
- **FR-06.3** Refuse to complete a task while any prerequisite is incomplete, and name the prerequisites that are missing.
- **FR-06.4** Refuse to reopen a completed task while completed work depends on it.
- **FR-06.5** Show the dependency relationships.

### 11.7 FR-07 Progress analytics

- **FR-07.1** Show total, completed, in-progress, pending and overdue tasks, the remaining hours and the completion percentage.
- **FR-07.2** Show progress for each course, the planned work for each week and the distribution of task status.
- **FR-07.3** Calculate every value from the stored data each time the page opens. No value may be fixed in the code.

### 11.8 FR-08 Account registration and login

- **FR-08.1** Register with name, email and password. The email must be well formed and not yet used.
- **FR-08.2** A password needs at least 8 characters, with a letter and a number, and must be entered twice.
- **FR-08.3** Store only a bcrypt hash. The plaintext password must never be stored.
- **FR-08.4** Log in with email and password. A wrong email and a wrong password give the same message.

### 11.9 FR-09 JWT authentication

- **FR-09.1** Issue a signed JWT after a successful login, with the claims `sub`, `role`, `iat` and `exp`.
- **FR-09.2** A token is valid for one hour.
- **FR-09.3** Every protected operation must check the signature, the expiry, the required claims and that the user still exists.
- **FR-09.4** Reject missing, malformed, expired, tampered and wrongly signed tokens, and ask the user to log in again.
- **FR-09.5** Read the signing secret from the environment, never from the source code.

### 11.10 FR-10 Multiple Streamlit dashboards

- **FR-10.1** Provide separate pages for Login, Registration, Dashboard, Tasks, Courses, Schedule, Workload and Analytics.
- **FR-10.2** Show only Login and Registration to a visitor, and the other six pages to a logged-in student.
- **FR-10.3** Enforce access in the services. Hiding a page is not enough.

### 11.11 FR-11 Logout and session handling

- **FR-11.1** Logging out removes the token and all other user data from the session and returns to the login page.
- **FR-11.2** After logout or expiry, no protected page or operation is available until the user logs in again.

## 12. Non-functional requirements

<!-- table: Non-functional requirements and how each is judged | 20,38,42 -->
| ID and name | Requirement | How it is judged |
|---|---|---|
| NFR-01 Usability | Core workflows can be used without specialist knowledge | Each core workflow is completed in a browser using only on-screen text. Errors say what to correct |
| NFR-02 Maintainability | Presentation, business logic and data access are separate | An automated test confirms that no page contains SQL or imports the database or repositories |
| NFR-03 Modularity | Priority, workload, dependency, scheduling and reporting are separate | Each has its own module that can be tested without the user interface |
| NFR-04 Reliability | Missing, invalid, boundary and conflicting data is handled safely | Tests cover each case. A rejected change leaves the data as it was |
| NFR-05 Data integrity | Task relationships and status rules stay valid | Database constraints and service rules both refuse invalid data |
| NFR-06 Portability | StudyFlow runs locally in a clean environment by following the README | The README commands work in a new virtual environment |
| NFR-07 Traceability | Requirements are mapped to design, modules and tests | Every requirement appears in the matrices in the SDS and STS |
| NFR-08 Privacy | No user's data reaches another user | Tests confirm that a second user cannot read, change, delete or link to records, and that errors reveal nothing |

## 13. External interface requirements

### 13.1 User interface

Eight Streamlit pages open in a browser on the same computer. The page width adapts to small screens. Forms have labels, buttons say what they do, and deleting always asks for confirmation.

<!-- figure: 78 -->
![The dashboard after logging in as the first demonstration user](screenshots/03_dashboard.png)

### 13.2 Hardware interface

No special hardware is needed. Any computer that can run Python 3.11 and a browser is enough.

### 13.3 Software interface

<!-- table: Software that StudyFlow uses | 28,72 -->
| Software | Use |
|---|---|
| Python 3.11 or newer | Runs the application |
| Streamlit | User interface |
| SQLite, through the Python module `sqlite3` | Local data storage |
| bcrypt and PyJWT | Password hashing and tokens |
| Plotly | Charts |
| python-dotenv | Reads settings from `.env` |

### 13.4 Communication interface

The browser and the application communicate over HTTP and WebSocket on `localhost`, port 8501 by default. StudyFlow contacts no other server.

## 14. Database requirements

- Data is stored in SQLite, in normalized tables: `users`, `courses`, `tasks`, `task_dependencies`, `study_availability` and `scheduled_tasks`.
- Tables have primary keys, foreign keys, unique and NOT NULL constraints, value checks and indexes.
- Foreign-key enforcement must be switched on for every connection, because SQLite leaves it off by default.
- All SQL must use parameters for values.
- A change that touches several rows must be one transaction: it is saved completely or not at all.
- Creating the tables again must not remove existing data.
- Loading the demonstration data again must not create duplicates or change what users entered.

## 15. Authentication requirements

<!-- table: Authentication requirements | 12,88 -->
| ID | Requirement |
|---|---|
| AU-1 | Passwords are hashed with bcrypt and a separate salt for each user |
| AU-2 | Login failure gives one general message and takes a similar time for known and unknown emails |
| AU-3 | Tokens are signed with an HMAC algorithm (HS256 by default). Unsigned tokens are refused |
| AU-4 | Tokens expire after one hour, and the user must then log in again |
| AU-5 | The secret comes from the `JWT_SECRET` environment variable. If it is missing or still holds the example text, a random secret is used for that run |
| AU-6 | The token is kept only in the Streamlit session, never in the page address, the database or a file |

## 16. Authorization requirements

<!-- table: Authorization requirements | 12,88 -->
| ID | Requirement |
|---|---|
| AZ-1 | Every protected service function validates the token before it does anything else |
| AZ-2 | The role in the token must match the stored role and must include the requested permission |
| AZ-3 | The user ID is taken from the validated token. It is never accepted from a form or from a page |
| AZ-4 | Every query on user-owned data is filtered by that user ID, in the data-access layer |

## 17. Data-isolation requirements

<!-- table: Data-isolation requirements | 12,88 -->
| ID | Requirement |
|---|---|
| DI-1 | A user cannot read, change or delete another user's courses, tasks, study hours or schedule |
| DI-2 | A task cannot be placed in another user's course or depend on another user's task. The database refuses this as well |
| DI-3 | A request for another user's record gives the same "not found" message as a record that does not exist |
| DI-4 | Workload, conflicts, schedule and analytics use only the logged-in user's records |
| DI-5 | Personal data is not placed in a cache that sessions share |

## 18. Use cases

The use-case diagram is in the SDS, section 6.

<!-- table: List of use cases | 12,44,18,26 -->
| ID | Use case | Actor | Requirement |
|---|---|---|---|
| UC-01 | Register an account | Visitor | FR-08 |
| UC-02 | Log in | Visitor | FR-08, FR-09 |
| UC-03 | Manage courses | Student | FR-01 |
| UC-04 | Manage tasks and prerequisites | Student | FR-01, FR-02, FR-06 |
| UC-05 | Complete a task | Student | FR-06 |
| UC-06 | Set study hours | Student | FR-03 |
| UC-07 | Review workload and conflicts | Student | FR-03, FR-04 |
| UC-08 | Generate a study schedule | Student | FR-05 |
| UC-09 | View progress | Student | FR-07, FR-10 |
| UC-10 | Log out | Student | FR-11 |

### 18.1 UC-02 Log in

<!-- table: Use case UC-02 | 22,78 -->
| Part | Description |
|---|---|
| Precondition | The user has an account and is not logged in |
| Main flow | 1. The user enters email and password.<br>2. The system finds the account and checks the password against the hash.<br>3. The system issues a token that is valid for one hour.<br>4. The dashboard opens |
| Alternative | 2a. The email or password is wrong: the system shows "The email or password is not correct." and the user can try again |
| Postcondition | The session holds a valid token |

### 18.2 UC-04 Manage tasks and prerequisites

<!-- table: Use case UC-04 | 22,78 -->
| Part | Description |
|---|---|
| Precondition | The student is logged in and has at least one course |
| Main flow | 1. The student chooses "Add task".<br>2. They enter the details and, if needed, choose prerequisites.<br>3. The system validates the values.<br>4. It calculates the priority score and saves the task and its prerequisites together.<br>5. The task appears in the list in priority order |
| Alternative | 3a. A value is invalid: the system explains what to correct and saves nothing.<br>3b. While editing, a prerequisite would close a circle: the change is refused |
| Postcondition | The task is stored with its score, or nothing has changed |

### 18.3 UC-05 Complete a task

<!-- table: Use case UC-05 | 22,78 -->
| Part | Description |
|---|---|
| Precondition | The student has an open task |
| Main flow | 1. The student chooses "Complete".<br>2. The system checks the prerequisites.<br>3. The task becomes Completed and its remaining effort becomes zero |
| Alternative | 2a. A prerequisite is not completed: the system names it and the task stays open |
| Postcondition | Dashboard, workload and analytics use the new status |

### 18.4 UC-08 Generate a study schedule

<!-- table: Use case UC-08 | 22,78 -->
| Part | Description |
|---|---|
| Precondition | The student is logged in |
| Main flow | 1. The student opens Schedule and chooses "Generate schedule".<br>2. The system orders the open tasks and assigns hours from today.<br>3. It saves the plan.<br>4. It shows the plan by week or day, followed by the tasks that did not fit and why |
| Alternative | 2a. There are no open tasks: the system says so.<br>4a. The data changes later: the page warns that the plan is out of date and offers "Regenerate schedule" |
| Postcondition | Every open task is either in the plan or in the list of tasks that could not be scheduled |

## 19. User stories

<!-- table: User stories | 10,64,26 -->
| ID | Story | Requirement |
|---|---|---|
| US-01 | As a student, I want to record my courses and tasks, so that all my work is in one place | FR-01 |
| US-02 | As a student, I want my tasks ranked, so that I know what to do first | FR-02 |
| US-03 | As a student, I want to compare my work with my study hours, so that I know if my week is realistic | FR-03 |
| US-04 | As a student, I want to be warned about clashing deadlines, so that I can act early | FR-04 |
| US-05 | As a student, I want a suggested schedule, so that I do not have to plan each day myself | FR-05 |
| US-06 | As a student, I want to say which task depends on which, so that I do them in the right order | FR-06 |
| US-07 | As a student, I want to see my progress, so that I stay motivated and notice overdue work | FR-07 |
| US-08 | As a student, I want my own account, so that my plans stay private | FR-08, NFR-08 |
| US-09 | As a student who shares a computer, I want to log out completely, so that the next person cannot see my work | FR-11 |

## 20. Demonstration data

The demonstration data belongs to two fictional students. Both accounts use the password `Demo1234`.

<!-- table: Demonstration accounts | 24,20,14,14,28 -->
| Email | Name | Courses | Tasks | Pattern |
|---|---|---|---|---|
| demo1@test.com | Ayesha Khan | 7 | 69 | Heavy workload with many overloaded days |
| demo2@test.com | Bilal Ahmed | 6 | 52 | Lighter workload, study sessions of at most 2 hours |

Deadlines are placed around the day on which the data is loaded, so overdue, current and future tasks are always available for a demonstration.

## 21. Acceptance criteria

<!-- table: Acceptance criteria | 12,64,24 -->
| ID | The system is accepted when | Requirement |
|---|---|---|
| AC-01 | courses and tasks can be created, viewed, changed and deleted, and are still there after a restart | FR-01 |
| AC-02 | a score calculated by hand matches the score shown, and tasks are listed by score | FR-02 |
| AC-03 | the totals for a day, a week and a date range match a hand calculation, and overloaded days are marked | FR-03 |
| AC-04 | the demonstration data shows all four conflict types, each with an explanation and a suggestion | FR-04 |
| AC-05 | no day in a generated schedule exceeds its study hours, and each open task is scheduled or reported | FR-05 |
| AC-06 | completing a task before its prerequisite is refused, and circular prerequisites are refused | FR-06 |
| AC-07 | completing a task changes the analytics | FR-07 |
| AC-08 | a new user can register and log in, and the database holds only a password hash | FR-08 |
| AC-09 | missing, malformed, expired, tampered and wrongly signed tokens are refused | FR-09 |
| AC-10 | all eight pages work, and a visitor can open only two of them | FR-10 |
| AC-11 | after logging out, no protected page can be opened | FR-11 |
| AC-12 | user B cannot retrieve, change or delete anything that belongs to user A | NFR-08 |
| AC-13 | all automated tests pass without touching the demonstration database | NFR-04, NFR-05 |
| AC-14 | the application starts in a clean environment by following the README | NFR-06 |

## 22. System limitations

- StudyFlow runs on one computer. It does not synchronize between devices.
- There is no password reset, because no email service is used.
- Reloading the browser page or closing the tab ends the session, because the token is kept only in memory.
- A token cannot be withdrawn from the server side before it expires. Logging out removes it from the session.
- Study hours repeat weekly. Holidays and single exceptions cannot be entered separately.
- The schedule follows a clear rule of thumb. It gives a good plan, but it does not prove that no better plan exists.
- The database file is not encrypted. Anyone with access to the file can read everything in it except the passwords.
- There are no reminders or notifications.

## References

1. A. Muqtadar, "CSC3109 Introduction to Software Engineering: Semester Project", SZABIST University Larkana, 2026.
2. ISO/IEC/IEEE 29148:2018, "Systems and software engineering: Life cycle processes: Requirements engineering".
3. M. Jones, J. Bradley and N. Sakimura, "JSON Web Token (JWT)", RFC 7519, IETF, 2015.
4. I. Sommerville, "Software Engineering", 10th edition, Pearson, 2016.
