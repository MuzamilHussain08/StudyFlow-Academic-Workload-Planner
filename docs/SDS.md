---
title: Software Design Specification
short: SDS
version: 1.0
---

## 1. Introduction

This document explains how StudyFlow is built and why. It follows the requirements in the Software Requirements Specification (SRS). Names in `this style` are real files, functions, tables or columns in the source code, so a reader can move from the design to the code.

The diagrams use UML and are written in Mermaid in `docs/SDS.md`.

## 2. Design objectives

<!-- table: Design objectives | 26,74 -->
| Objective | How the design meets it |
|---|---|
| Correct and explainable results | Each algorithm is a small function with a documented formula or rule. The same input always gives the same result |
| Privacy by default | The user ID comes only from a validated token, and it is part of every query and every foreign key |
| Easy to change | Each layer has one job. A page can change without touching the rules, and a rule can change without touching the SQL |
| Easy to test | The algorithms take plain data and a date, so they can be tested without a database or a browser |
| Easy to run | One command starts the application, and one file holds the data |

## 3. Architecture

StudyFlow uses a layered architecture. Each layer calls only the layers below it.

<!-- table: The layers of StudyFlow | 24,30,46 -->
| Layer | Location | Job |
|---|---|---|
| Presentation | `app.py`, `pages/`, `src/ui/` | Show pages, read forms, display results and errors. No SQL and no business rules |
| Authentication | `src/auth/` | Register, check passwords, issue and validate tokens |
| Authorization | `src/auth/authorization.py` | Turn a token into a user and check the role's permissions |
| Application services | `src/services/` | Business rules: tasks, courses, priority, workload, conflicts, dependencies, schedule and analytics |
| Data access | `src/repositories/` | All SQL statements, each filtered by the owner |
| Database | `src/database/` | Schema, connections, transactions and demonstration data |

Streamlit runs the pages and the services in one Python process, so there is no separate API server. The services still act as a backend. Each protected function receives the token, not a user ID, and validates it before it does anything. A page that forgot a check could therefore not open access to any data.

## 4. Layered architecture diagram

<!-- figure: 88 -->
```mermaid
%% name: architecture | Layered architecture and the direction of calls
flowchart TB
  B["Browser on the same computer"]
  subgraph P["Presentation"]
    direction LR
    A["app.py<br/>token check, navigation, logout"] --> PG["pages/<br/>8 pages"] --> UI["src/ui<br/>session, components, charts"]
  end
  subgraph S["Authentication, authorization and application services"]
    direction LR
    AU["auth_service<br/>jwt_service<br/>password_service"]
    AZ["authorization<br/>require_permission(token)"]
    SV["course, task, availability,<br/>priority, workload, conflict,<br/>dependency, schedule, analytics"]
    SV --> AZ --> AU
  end
  subgraph D["Data access"]
    R["user_repo, course_repo, task_repo,<br/>dependency_repo, availability_repo, schedule_repo<br/>every query filtered by user_id"]
  end
  DB[("SQLite<br/>study_planner.db")]
  B -->|"HTTP and WebSocket, localhost"| P
  P -->|"token and form values"| S
  S -->|"validated user_id"| D
  D -->|"SQL with parameters"| DB
```

## 5. Module responsibilities

<!-- table: Modules and what each one does | 36,64 -->
| Module | Responsibility |
|---|---|
| `app.py` | Starts the app, validates the token on every run, builds the navigation, handles logout |
| `pages/1_Login.py` to `8_Analytics.py` | One page for each workflow |
| `src/ui/session.py` | Keeps the token in the session, clears it, and turns errors into messages |
| `src/ui/components.py`, `charts.py`, `sign_in.py` | Reusable display parts and Plotly charts |
| `src/config.py` | Reads settings from the environment and holds the constants of the algorithms |
| `src/exceptions.py`, `src/utils.py` | Error classes, and helpers for dates, capacity and remaining effort |
| `src/auth/password_service.py` | Hashes and verifies passwords with bcrypt |
| `src/auth/jwt_service.py` | Creates and validates tokens |
| `src/auth/auth_service.py` | Registration, login and finding the current user |
| `src/auth/authorization.py` | Permissions for each role, and `require_permission` |
| `src/services/course_service.py` | Course rules and operations |
| `src/services/task_service.py` | Task rules, operations, search, filters and sorting |
| `src/services/priority_service.py` | Priority formula, levels and ranking |
| `src/services/dependency_service.py` | Prerequisites, circle detection and completion rules |
| `src/services/availability_service.py` | Study hours and preferred session length |
| `src/services/workload_service.py` | Planned hours for each day and load levels |
| `src/services/conflict_service.py` | The four types of conflict |
| `src/services/schedule_service.py` | Builds, saves and checks the schedule |
| `src/services/analytics_service.py` | Progress figures |
| `src/repositories/*_repo.py` | One module for each table |
| `src/database/db.py`, `schema.sql`, `seed.py` | Connections and transactions, tables, demonstration data |

## 6. Use-case diagram

<!-- figure: 74 -->
```mermaid
%% name: use-case | Use-case diagram
flowchart LR
  V["«actor»<br/>Visitor"]
  ST["«actor»<br/>Student"]
  subgraph SYS["StudyFlow"]
    U1(["UC-01 Register an account"])
    U2(["UC-02 Log in"])
    U3(["UC-03 Manage courses"])
    U4(["UC-04 Manage tasks and prerequisites"])
    U5(["UC-05 Complete a task"])
    U6(["UC-06 Set study hours"])
    U7(["UC-07 Review workload and conflicts"])
    U8(["UC-08 Generate a study schedule"])
    U9(["UC-09 View progress"])
    U10(["UC-10 Log out"])
    X1(["Validate token"])
    X2(["Check prerequisites"])
    X3(["Calculate priority"])
  end
  V --- U1
  V --- U2
  ST --- U3
  ST --- U4
  ST --- U5
  ST --- U6
  ST --- U7
  ST --- U8
  ST --- U9
  ST --- U10
  U3 -. "«include»" .-> X1
  U4 -. "«include»" .-> X1
  U5 -. "«include»" .-> X1
  U6 -. "«include»" .-> X1
  U7 -. "«include»" .-> X1
  U8 -. "«include»" .-> X1
  U9 -. "«include»" .-> X1
  U4 -. "«include»" .-> X3
  U4 -. "«include»" .-> X2
  U5 -. "«include»" .-> X2
  classDef actor fill:#152642,color:#ffffff,stroke:#152642
  class V,ST actor
```

"Validate token" is included in each use case of a logged-in student, because every protected service function starts with it.

## 7. Class diagrams

StudyFlow is written mostly as modules with functions, because the services keep no state between calls. In the diagrams such a module has the stereotype «module». The real classes are the data classes and the exceptions.

<!-- landscape -->

### 7.1 Domain classes

These are the entities that are stored in the database.

<!-- figure: 88 -->
```mermaid
%% name: class-domain | Class diagram of the domain
classDiagram
  direction LR
  class User {
    +int id
    +str name
    +str email
    -str password_hash
    +str role
    +float preferred_session_hours
  }
  class Course {
    +int id
    +int user_id
    +str name
    +str code
  }
  class Task {
    +int id
    +int user_id
    +int course_id
    +str title
    +date deadline
    +int importance
    +float effort_hours
    +float hours_spent
    +str status
    +float priority_score
  }
  class StudyAvailability {
    +int user_id
    +int weekday
    +float hours
  }
  class ScheduledTask {
    +int task_id
    +int position
    +date scheduled_date
    +float allocated_hours
    +float remaining_after
    +str reason
  }
  User "1" *-- "0..*" Course : owns
  User "1" *-- "0..7" StudyAvailability : sets
  Course "1" *-- "0..*" Task : contains
  Task "1" *-- "0..*" ScheduledTask : planned as
  Task "0..*" --> "0..*" Task : needs first
```

### 7.2 Service classes and modules

<!-- figure: 84 -->
```mermaid
%% name: class-services | Class diagram of the services
classDiagram
  direction TB
  class authorization {
    <<module>>
    +PERMISSIONS
    +require_permission(token, permission) CurrentUser
  }
  class auth_service {
    <<module>>
    +register(name, email, password, confirm) CurrentUser
    +login(email, password) token, CurrentUser
    +get_current_user(token) CurrentUser
  }
  class jwt_service {
    <<module>>
    +create_token(user_id, role) str
    +decode_token(token) claims
  }
  class password_service {
    <<module>>
    +hash_password(plain) str
    +verify_password(plain, hashed) bool
  }
  class CurrentUser {
    +int id
    +str name
    +str email
    +str role
  }
  class task_service {
    <<module>>
    +create_task(token, ...) dict
    +list_tasks(token) list
    +update_task(token, task_id, ...) dict
    +complete_task(token, task_id) dict
    +delete_task(token, task_id)
  }
  class priority_service {
    <<module>>
    +calculate_priority(deadline, importance, effort) float
    +rank_tasks(tasks) list
  }
  class dependency_service {
    <<module>>
    +find_path(edges, start, target) bool
    +validate_prerequisites(edges, task_id, ids) list
    +check_status_rules(status, prerequisites, dependents)
  }
  class workload_service {
    <<module>>
    +analyse(tasks, availability, start, end) WorkloadReport
    +get_workload(token, start, end) WorkloadReport
  }
  class WorkloadReport {
    +list days
    +total_planned() float
    +remaining_capacity() float
  }
  class conflict_service {
    <<module>>
    +detect(tasks, edges, availability) list
    +get_conflicts(token) list
  }
  class Conflict {
    +str type
    +str severity
    +str explanation
    +str suggestion
  }
  class schedule_service {
    <<module>>
    +build_schedule(tasks, edges, availability) Schedule
    +generate_schedule(token) Schedule
    +get_saved_schedule(token) Schedule
  }
  class Schedule {
    +list allocations
    +list unschedulable
    +bool is_current
  }
  class analytics_service {
    <<module>>
    +compute(tasks, courses, availability) Analytics
    +get_analytics(token) Analytics
  }
  task_service ..> authorization
  workload_service ..> authorization
  conflict_service ..> authorization
  schedule_service ..> authorization
  analytics_service ..> authorization
  authorization ..> auth_service
  auth_service ..> jwt_service
  auth_service ..> password_service
  auth_service ..> CurrentUser
  task_service ..> priority_service
  task_service ..> dependency_service
  schedule_service ..> priority_service
  conflict_service ..> workload_service
  conflict_service ..> dependency_service
  analytics_service ..> workload_service
  workload_service ..> WorkloadReport
  conflict_service ..> Conflict
  schedule_service ..> Schedule
```

`course_service`, `availability_service` and the repositories follow the same pattern and are left out to keep the diagram readable.

### 7.3 Exceptions

<!-- figure: 78 -->
```mermaid
%% name: class-errors | Class diagram of the exceptions
classDiagram
  direction TB
  AppError <|-- ValidationError
  AppError <|-- DuplicateError
  AppError <|-- NotFoundError
  AppError <|-- DependencyError
  AppError <|-- PermissionDeniedError
  AppError <|-- AuthenticationError
  AuthenticationError <|-- TokenError
  TokenError <|-- MissingTokenError
  TokenError <|-- MalformedTokenError
  TokenError <|-- ExpiredTokenError
  TokenError <|-- InvalidTokenError
```

## 8. Sequence diagrams

### 8.1 Completing a task

<!-- figure: 76 -->
```mermaid
%% name: sequence-complete | Sequence diagram: completing a task
sequenceDiagram
  actor S as Student
  participant P as 4_Tasks.py
  participant T as task_service
  participant A as authorization
  participant D as dependency_service
  participant R as repositories
  S->>P: choose Complete
  P->>T: complete_task(token, task_id)
  T->>A: require_permission(token, "tasks")
  A-->>T: CurrentUser
  T->>R: task_repo.get(user.id, task_id)
  R-->>T: task
  T->>R: list_prerequisites and list_dependents
  R-->>T: linked tasks
  T->>D: check_status_rules("Completed", prerequisites, dependents)
  alt a prerequisite is incomplete
    D-->>T: DependencyError
    T-->>P: DependencyError
    P-->>S: "Complete the prerequisites first"
  else all are completed
    T->>R: task_repo.update(user.id, task_id, fields)
    T-->>P: updated task
    P-->>S: "Task completed."
  end
```

### 8.2 Generating a schedule

<!-- figure: 96 -->
```mermaid
%% name: sequence-schedule | Sequence diagram: generating a schedule
sequenceDiagram
  actor S as Student
  participant P as 6_Schedule.py
  participant G as schedule_service
  participant A as authorization
  participant R as repositories
  participant DB as SQLite
  S->>P: choose Generate schedule
  P->>G: generate_schedule(token)
  G->>A: require_permission(token, "schedule")
  A-->>G: CurrentUser
  G->>R: tasks, prerequisites, study hours, session length
  R->>DB: SELECT ... WHERE user_id = ?
  DB-->>R: rows
  R-->>G: data of this user
  G->>G: build_schedule(): order, allocate, report
  G->>R: schedule_repo.replace(user.id, rows)
  R->>DB: one transaction: DELETE old rows, INSERT new rows
  G-->>P: Schedule
  P-->>S: week view and tasks that did not fit
```

## 9. Authentication sequence

<!-- figure: 76 -->
```mermaid
%% name: sequence-auth | Sequence diagram: login and a protected request
sequenceDiagram
  actor U as User
  participant L as 1_Login.py
  participant A as auth_service
  participant R as user_repo
  participant W as password_service
  participant J as jwt_service
  participant X as Protected service
  U->>L: email and password
  L->>A: login(email, password)
  A->>R: get_by_email(email)
  R-->>A: user row or nothing
  A->>W: verify_password(password, hash or dummy hash)
  alt wrong email or password
    A-->>L: AuthenticationError
    L-->>U: The email or password is not correct.
  else correct
    A->>J: create_token(user.id, role)
    J-->>A: signed JWT with sub, role, iat, exp
    A-->>L: token and user
    L->>L: keep the token in st.session_state
  end
  Note over U,X: Later, on every protected call
  U->>X: page calls service(token, ...)
  X->>J: decode_token(token)
  J-->>X: claims, or TokenError
  X->>R: get_by_id(sub)
  R-->>X: user still exists with the same role
  X-->>U: result, or back to the login page
```

<!-- portrait -->

<!-- table: JWT claims | 14,34,52 -->
| Claim | Example | Meaning |
|---|---|---|
| `sub` | `"1"` | User ID, stored as text as RFC 7519 requires |
| `role` | `"student"` | Role, compared with the stored role on each request |
| `iat` | `1798125205` | Time of issue, in seconds since 1970 (UTC) |
| `exp` | `1798128805` | Expiry time: `iat` plus 3600 seconds |

<!-- table: How each token problem is handled | 28,28,44 -->
| Problem | Exception | What the user sees |
|---|---|---|
| No token | `MissingTokenError` | Please log in to continue. |
| Not in JWT format | `MalformedTokenError` | Your session is not valid. Please log in again. |
| Older than `exp` | `ExpiredTokenError` | Your session has expired. Please log in again. |
| Wrong signature, changed content or no signature | `InvalidTokenError` | Your session is not valid. Please log in again. |
| A claim is missing, or the user was deleted | `InvalidTokenError` | Your session is not valid. Please log in again. |

In each case the session is cleared and the login page opens.

## 10. Authorization design

Two questions are asked before any data is touched:

1. **May this role do this?** `require_permission(token, permission)` validates the token, loads the user and checks the permission in the `PERMISSIONS` table. The student role has the permissions `courses`, `tasks`, `availability`, `workload`, `schedule` and `analytics`.
2. **Does this record belong to the user?** The service passes the ID of the validated user to the repository, which adds it to the query.

`app.py` also builds the navigation from the token. Without a valid token only Login and Registration are registered as pages. This is a convenience for the user. The protection itself is in the services.

## 11. Data-ownership design

Ownership is enforced three times, so one mistake is not enough to expose data. For another user's record the user sees "Task not found.", as for a record that does not exist.

<!-- table: The three ownership checks | 14,34,52 -->
| Place | Check | Example |
|---|---|---|
| Service | The user ID comes only from the validated token | `user = require_permission(token, "tasks")` |
| Repository | Every query contains the owner | `WHERE id = ? AND user_id = ?` |
| Database | A link must match the owner on both sides | `FOREIGN KEY (course_id, user_id) REFERENCES courses (id, user_id)` |

<!-- landscape -->

## 12. ER diagram

<!-- figure: 100 -->
```mermaid
%% name: er | Entity-relationship diagram of the database
erDiagram
  direction LR
  users ||--o{ courses : owns
  users ||--o{ tasks : owns
  users ||--o{ study_availability : sets
  courses ||--o{ tasks : contains
  tasks ||--o{ task_dependencies : "is the dependent task in"
  tasks ||--o{ task_dependencies : "is the prerequisite in"
  tasks ||--o{ scheduled_tasks : "is planned in"
  users {
    INTEGER id PK
    TEXT name
    TEXT email UK
    TEXT password_hash
    TEXT role
    REAL preferred_session_hours
    TEXT created_at
  }
  courses {
    INTEGER id PK
    INTEGER user_id FK
    TEXT name
    TEXT code "unique for each user"
    TEXT created_at
  }
  tasks {
    INTEGER id PK
    INTEGER user_id FK
    INTEGER course_id FK
    TEXT title
    TEXT deadline
    INTEGER importance
    REAL effort_hours
    REAL hours_spent
    TEXT status
    REAL priority_score
    TEXT created_at
    TEXT updated_at
  }
  task_dependencies {
    INTEGER user_id FK
    INTEGER task_id PK,FK
    INTEGER prerequisite_id PK,FK
  }
  study_availability {
    INTEGER user_id PK,FK
    INTEGER weekday PK
    REAL hours
  }
  scheduled_tasks {
    INTEGER id PK
    INTEGER user_id FK
    INTEGER task_id FK
    INTEGER position
    TEXT scheduled_date
    REAL allocated_hours
    REAL remaining_after
    TEXT reason
    TEXT generated_at
  }
```

<!-- portrait -->

## 13. Database schema

The full definition is in `src/database/schema.sql`. The tables are in third normal form: each fact is stored once. Two values are stored although they are calculated. `priority_score` is saved with the task because the brief asks for the score to be persisted, and it is refreshed whenever the tasks are listed. `scheduled_tasks` holds the last generated plan.

<!-- table: Tables, keys and rules | 26,30,44 -->
| Table | Keys | Main rules |
|---|---|---|
| `users` | PK `id` | `email` is unique, ignoring capitals. `role` must be `student` |
| `courses` | PK `id`, FK `user_id` | Unique (`user_id`, `code`) |
| `tasks` | PK `id`, FK `user_id`, FK (`course_id`, `user_id`) | Importance 1 to 5, effort above 0, hours spent from 0 to the effort, one of three statuses, score 0 to 100 |
| `task_dependencies` | PK (`task_id`, `prerequisite_id`), two FKs to `tasks` with `user_id` | A task cannot be its own prerequisite |
| `study_availability` | PK (`user_id`, `weekday`), FK `user_id` | Weekday 0 to 6, hours 0 to 24 |
| `scheduled_tasks` | PK `id`, FK (`task_id`, `user_id`) | A row is either an allocation (date and hours) or a reason, never both. One row per task and day |

- **Deleting.** Foreign keys use `ON DELETE CASCADE`. Deleting a course deletes its tasks, and deleting a task deletes its links and schedule rows.
- **Indexes.** Five indexes support the common searches: tasks by user and deadline, tasks by course, prerequisites by user and by prerequisite, and the schedule by user and date.
- **Transactions.** `get_connection()` commits when the block succeeds and rolls back on any error. A task and its prerequisites are therefore saved together or not at all.

## 14. Priority algorithm

Module: `src/services/priority_service.py` (FR-02).

```text
Priority = 0.50 x U + 0.35 x I + 0.15 x E

U = 100                            due today or overdue
U = 100 x (1 - days left / 30)     due in 1 to 29 days
U = 0                              due in 30 days or more
I = 100 x (importance - 1) / 4
E = 100 x min(effort hours, 20) / 20
```

U, I and E are each from 0 to 100 and the weights add up to 1, so the score is also from 0 to 100.

**Why these weights?** Urgency has the largest weight because a missed deadline cannot be recovered. Importance comes second: it decides between tasks with similar deadlines. Effort has the smallest weight. A large task should start earlier, but size alone should not push it above urgent or important work.

**Why a cap of 20 hours?** Without a limit, one very large task would dominate the list. A task of 20 hours or more gets the full 15 points for effort and no more.

**Worked example.** A task is due in 3 days, has importance 5 and needs 9 hours.

<!-- table: Worked example of the priority score | 24,46,30 -->
| Factor | Calculation | Points |
|---|---|---|
| Urgency | 100 x (1 - 3/30) = 90 | 0.50 x 90 = 45.00 |
| Importance | 100 x (5 - 1)/4 = 100 | 0.35 x 100 = 35.00 |
| Effort | 100 x 9/20 = 45 | 0.15 x 45 = 6.75 |
| **Total** | | **86.75 (Critical)** |

<!-- table: Priority levels | 40,60 -->
| Level | Score |
|---|---|
| Critical | 75 or more |
| High | 55 to below 75 |
| Medium | 35 to below 55 |
| Low | below 35 |

**Overdue and due today.** Both get the maximum urgency of 100. If their scores are equal, the earlier deadline comes first, so the overdue task is listed above the one due today. Completed tasks are always listed last.

## 15. Workload algorithm

Module: `src/services/workload_service.py` (FR-03).

If all the hours of a task were counted on its due date, that day would look overloaded and the days before it would look free. StudyFlow therefore spreads the remaining effort evenly:

```text
share per day = remaining effort / number of days from today to the deadline, both included
planned(day)  = sum of the shares of all open tasks on that day
```

Overdue work is counted in full today. Days before today have no planned work and no usable capacity.

<!-- table: Load levels | 26,48,26 -->
| Level | Rule | Colour |
|---|---|---|
| Overloaded | planned > study hours | Red |
| Approaching capacity | planned is at least 80 % of the study hours | Amber |
| Safe | planned < 80 % of the study hours | Green |

**Example.** An 8-hour task is due in 3 days. Today and the next three days get 8 / 4 = 2 hours each. If another task adds 2.5 hours today and the student has 4 study hours, today has 4.5 hours and is overloaded.

A week runs from Monday to Sunday. A weekday without a setting uses 3 hours.

## 16. Conflict-detection algorithm

Module: `src/services/conflict_service.py` (FR-04). Only open tasks are examined.

<!-- table: Rules for the four types of conflict | 24,46,30 -->
| Type | Rule | Severity |
|---|---|---|
| Overloaded day | A day in the next 14 days has more planned work than study hours | High above 150 % of capacity, otherwise Medium |
| Deadlines close together | Three or more tasks are due within two days of the first one | High if together they need more hours than are left, Medium if more than half, otherwise Low |
| Not enough time | The task needs more hours than are left before its deadline, or it is overdue | High |
| Prerequisite conflict | The task and all its unfinished prerequisites need more hours than are left before the task's deadline | High |
| Prerequisite conflict | A prerequisite is due after the task that needs it | Medium |

"Hours left" is the sum of the study hours from today to the deadline. Prerequisites of prerequisites are included. Each result holds the type, severity, tasks, an explanation with the actual numbers, and a suggestion. The list is sorted by severity and then by date.

## 17. Dependency-validation algorithm

Module: `src/services/dependency_service.py` (FR-06).

Tasks and prerequisites form a directed graph. Each link goes from a task to a prerequisite. The new link "T needs P" closes a circle exactly when P already needs T, directly or through other tasks. StudyFlow searches for such a path with a depth-first search (DFS):

```text
find_path(links, start = P, target = T):
    stack = [P], visited = {}
    while the stack is not empty:
        take the last node from the stack
        if it is T: return True            -> reject, this would be a circle
        if it was not visited:
            mark it as visited and push its prerequisites
    return False                           -> the link is allowed
```

The `visited` set makes sure that each task is examined once, so the search always ends and takes time proportional to the number of tasks and links.

**Example.** C needs B, and B needs A. If the student tries to make A need C, the search starts at C, goes to B and then reaches A. The change is refused.

**Status rules**, checked by `check_status_rules`:

- A task can become Completed only when all its prerequisites are Completed.
- A Completed task cannot be reopened while a Completed task depends on it.
- A Completed task cannot be given an incomplete prerequisite.

## 18. Scheduling algorithm

Module: `src/services/schedule_service.py` (FR-05). The heuristic is "earliest deadline first, prerequisites before the tasks that need them".

<!-- figure: 90 -->
```mermaid
%% name: schedule-flow | Flow of the scheduling algorithm
flowchart TB
  A["Take open tasks with hours left"] --> B["Order them: prerequisites first,<br/>then earliest deadline,<br/>then higher priority"]
  B --> C{"Next task?"}
  C -->|"none left"| Z["Save the schedule and the reasons"]
  C -->|"yes"| D{"Can it start?"}
  D -->|"no: deadline passed or<br/>prerequisite not scheduled"| R["Report the task with the reason"]
  D -->|"yes"| E["Start on the later of today and the<br/>day its last prerequisite finishes"]
  E --> F["Fill each day up to the deadline with the<br/>smallest of: free hours, hours left,<br/>session length"]
  F --> G{"All hours placed?"}
  G -->|"yes"| H["Keep the hours"]
  G -->|"no"| I["Give the hours back"]
  H --> C
  I --> R
  R --> C
```

1. **Order.** Kahn's algorithm for topological sorting puts prerequisites first. A heap picks the next task among those that are ready: earliest deadline, then higher priority score, then lower ID. The order is therefore always the same for the same data.
2. **Allocate.** Each task takes free study hours from its first possible day to its deadline. A task may be split over days.
3. **All or nothing.** A task that does not fit before its deadline gets no hours. Its hours are free for the next tasks. Spending hours on a task that cannot be finished in time would push out work that can.
4. **Report.** Each task that is not scheduled is listed with one of these reasons: the deadline has passed, a prerequisite could not be scheduled, the prerequisites finish too late, there is not enough free time, or all estimated hours are already used.

A dependent task may start on the same day that its prerequisite finishes. The `position` column keeps the order of work within the day.

**Guarantees.** For every schedule, and checked by tests with randomly generated data: no day exceeds its study hours, no task gets more or fewer hours than it needs, nothing is placed after a deadline, prerequisites finish first, and each open task appears exactly once, in the plan or in the list of reasons.

**Out-of-date plans.** When the page opens, the schedule is built again in memory and compared with the saved one. If they differ, the page asks the student to regenerate it.

**Cost.** With n tasks, m links and d days, ordering takes O((n + m) log n) and allocation at most O(n x d). For the 69 demonstration tasks the result appears at once.

## 19. Security design

<!-- table: Security measures | 28,72 -->
| Risk | Measure |
|---|---|
| Stolen database file reveals passwords | Only bcrypt hashes with separate salts are stored |
| Guessing which emails have accounts | One message for all failed logins, and the password check also runs for unknown emails |
| Forged or changed token | HMAC signature check. The algorithm is fixed in the settings, so unsigned tokens are refused |
| Old token used again | `exp` is required and checked. Lifetime is one hour |
| Secret in the repository | The secret is read from the environment. `.env` is ignored by Git, and `.env.example` holds only a placeholder, which is never accepted as a real secret |
| Access to another user's data | Three ownership checks (section 11) |
| SQL injection | Values are always passed as parameters. Column names come from a fixed list in the code |
| Script injection in the page | User text is escaped before it is placed in HTML |
| Data left behind after logout | The whole session state is cleared, and personal data is never placed in Streamlit's shared cache |
| Access from other computers | The server listens on `localhost` only |

**Remaining risks.** The database file is not encrypted, there is no limit on the number of login attempts, and a token cannot be revoked before it expires. These are acceptable for a local course project and are listed as future work.

## 20. Error handling

- Expected problems are raised as subclasses of `AppError` with a message written for students. The pages show the message and stay usable.
- A `TokenError` clears the session and opens the login page.
- Validation happens in the services before anything is saved. The database constraints are a second safety net.
- Any error inside a transaction rolls it back.
- Unexpected errors are not hidden. Streamlit is set to show no technical details in the page, and the full error appears in the terminal.

## 21. Design decisions

<!-- table: Main design decisions | 26,34,40 -->
| Decision | Alternative | Reason |
|---|---|---|
| SQLite | MySQL or PostgreSQL | Runs from one file with no server, which suits one computer |
| Services inside the Streamlit process | A separate API server | Simpler to install and run. Services still validate the token, so an API could be added on top |
| Repository pattern | SQL inside the services | All SQL is in one place, and the owner filter is easy to check |
| Token kept in the session only | Token in a cookie | Nothing is left in the browser after logout. The cost is a new login after a page reload |
| Effort spread evenly over the days | All effort counted on the due date | Gives a realistic picture of each day |
| Schedule is all or nothing for each task | Partial allocation | Hours are never spent on work that cannot be finished in time |
| Prerequisites replaced as a set | Add and remove one at a time | The form saves the task and its links in one transaction |
| Study hours for each weekday | A separate value for every date | Little to enter, and it matches how students plan a term |
| Only the student role | An administrator dashboard | It is optional in the brief, and it would weaken privacy without helping the client |

## 22. Future improvements

- A password reset and a limit on failed login attempts.
- Single exceptions to the weekly study hours, such as holidays.
- Import of deadlines from a calendar file.
- Reminders before a deadline.
- A comparison of estimated and actual hours, to help students estimate better.
- An API, so that a mobile application could use the same services.

## 23. Traceability from requirements to design

<!-- table: Requirements, design sections and modules | 18,20,62 -->
| Requirement | Design section | Implementation |
|---|---|---|
| FR-01 | 5, 8.1, 13 | `course_service`, `task_service`, `course_repo`, `task_repo`, `4_Tasks.py`, `5_Courses.py` |
| FR-02 | 14 | `priority_service`, `task_service.list_tasks` |
| FR-03 | 15 | `workload_service`, `availability_service`, `7_Workload.py` |
| FR-04 | 16 | `conflict_service`, `7_Workload.py` |
| FR-05 | 8.2, 18 | `schedule_service`, `schedule_repo`, `6_Schedule.py` |
| FR-06 | 8.1, 17 | `dependency_service`, `dependency_repo`, `4_Tasks.py` |
| FR-07 | 5, 7.2 | `analytics_service`, `3_Dashboard.py`, `8_Analytics.py` |
| FR-08 | 9, 19 | `auth_service`, `password_service`, `user_repo`, `1_Login.py`, `2_Register.py` |
| FR-09 | 9 | `jwt_service`, `auth_service.get_current_user`, `config` |
| FR-10 | 3, 10 | `app.py`, `pages/`, `authorization` |
| FR-11 | 9, 19 | `src/ui/session.py`, `app.py` |
| NFR-01 | 20 | `src/ui/`, `assets/styles.css`, messages in the services |
| NFR-02 | 3, 4 | Separate folders for pages, services and repositories |
| NFR-03 | 5 | One service module for each function |
| NFR-04 | 20 | Validation functions in the services, `exceptions.py` |
| NFR-05 | 13, 17 | `schema.sql`, `db.get_connection`, `check_status_rules` |
| NFR-06 | 21 | `README.md`, `requirements.txt`, `config.py` |
| NFR-07 | 23 | This table, and the matrix in the STS |
| NFR-08 | 10, 11 | `authorization`, all repositories, composite foreign keys |

## References

1. A. Muqtadar, "CSC3109 Introduction to Software Engineering: Semester Project", SZABIST University Larkana, 2026.
2. IEEE Std 1016-2009, "IEEE Standard for Information Technology: Systems Design: Software Design Descriptions".
3. M. Jones, J. Bradley and N. Sakimura, "JSON Web Token (JWT)", RFC 7519, IETF, 2015.
4. N. Provos and D. Mazières, "A Future-Adaptable Password Scheme", USENIX Annual Technical Conference, 1999.
5. A. B. Kahn, "Topological sorting of large networks", Communications of the ACM, 5(11), 1962.
6. T. H. Cormen, C. E. Leiserson, R. L. Rivest and C. Stein, "Introduction to Algorithms", 4th edition, MIT Press, 2022.
