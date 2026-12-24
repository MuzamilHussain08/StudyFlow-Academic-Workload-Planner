---
title: Software Test Specification
short: STS
version: 1.0
---

## 1. Introduction

This document describes how StudyFlow was tested and what the results were. It covers the requirements FR-01 to FR-11 and NFR-01 to NFR-08 from the Software Requirements Specification (SRS).

The results in sections 13 to 18 are not typed by hand. `scripts/generate_sts.py` reads them from the files that the test tools wrote, which are kept in `docs/evidence`. A case without a recorded run is reported as Not Executed.

## 2. Objectives

- Show that each requirement is met, with at least one test case for each.
- Show that the calculations are correct, by comparing them with values worked out by hand.
- Show that wrong, missing and extreme input is refused safely.
- Show that one user can never reach the data of another.
- Make the tests repeatable, so that every change can be checked in the same way.

## 3. Scope

**Tested:** authentication, tokens, authorization, data isolation, courses, tasks, priority, workload, conflicts, prerequisites, schedule, analytics, database rules, demonstration data, all eight pages and the complete workflows.

**Not tested:** many users at the same time, very large databases, browsers other than Chromium, and professional penetration testing. These are outside the scope of a local course project.

## 4. Test strategy

<!-- table: Test levels | 18,42,40 -->
| Level | What is tested | How |
|---|---|---|
| Unit | One rule or service at a time | pytest, with plain data or a temporary database |
| Component | Pages, navigation and session | pytest with Streamlit's `AppTest`, without a browser |
| Integration | Complete workflows through services, repositories and SQLite | pytest with a temporary database |
| System | The running application, used like a student would use it | A script that controls a real Chromium browser |
| Regression | Everything above except the browser test | GitHub Actions on each push and pull request |

**Design of test data.** Equivalence classes and boundary values are used: for example importance 0, 1, 5 and 6, and planned hours of 3.9, 4, 5 and 5.01 against a capacity of 5. The scheduler is also tested with 12 sets of 40 generated tasks, and every rule is checked for each set.

**Entry criteria.** The requirements are installed and the application starts. **Exit criteria.** All automated tests pass, and each requirement has at least one passed case.

## 5. Unit testing

Unit tests check the algorithms with small examples that can be verified by hand. The fixed date Monday 1 March 2027 is used as "today", so the results do not depend on the day on which the tests run. The unit tests for priority, workload, conflicts and scheduling need no database.

## 6. Integration testing

The six integration tests follow the workflows named in the course brief:

1. Register, log in, receive a token and use a protected workflow.
2. Create a course and a task as user A, and confirm that user B cannot retrieve, change or delete them.
3. Call every protected operation without a token, with an expired token and with a tampered token.
4. Create a task, calculate its priority, save it, retrieve it and compare the stored values.
5. Create a prerequisite and a dependent task, and check the completion rules.
6. Generate a schedule and check capacity, prerequisites and the tasks that could not be scheduled.

## 7. Authentication testing

Correct, incorrect and empty credentials are tested, as well as duplicate accounts, invalid emails and weak passwords. One test searches the whole database file for the password to prove that it is not stored. Token tests cover the claims, the expiry after one hour, and missing, malformed, expired, tampered, unsigned and wrongly signed tokens.

## 8. Authorization testing

The tests confirm that a student can use every student feature, and that an action outside the role's permissions is refused. Test IT-03 calls all 24 protected service functions with three kinds of bad token and expects each of the 72 calls to be refused.

## 9. Security testing

- **Data isolation:** a second user tries to read, change, delete and link to the first user's records, through the services, through the repositories and directly in the database.
- **No information in errors:** the message for another user's record is the same as for a record that does not exist.
- **SQL injection:** a task title that contains SQL is stored as plain text.
- **Configuration:** the example secret, a missing secret, an unsafe algorithm and an invalid expiry time are handled safely.
- **Direct addresses:** protected pages are opened by address without logging in.

## 10. Database testing

The tests check that deleting a course removes its tasks, that a failed transaction leaves nothing behind, that creating the tables again keeps the data, and that SQLite itself refuses links between users. The demonstration data is checked against the numbers in the brief, and loading it twice must not add anything.

## 11. Test environment

<!-- table: Environment of the recorded test run | 34,66 -->
| Item | Value |
|---|---|
| Date of the pytest run | 24 December 2026, 15:20 UTC |
| Clean installation | Linux, Python 3.13.18, Streamlit 1.69.0, Plotly 7.3.0, bcrypt 5.1.0, PyJWT 2.15.1, pytest 9.2.0. The tests were repeated on Python 3.11.18. The Windows commands in the README were not run on Windows |
| Browser walkthrough | Chromium 159.0.8154.112, 2026-12-24 |
| Database | SQLite, a new temporary file for each test |
| JWT secret | A random test-only value, or `CI_JWT_SECRET` in GitHub Actions |

**Isolation.** The fixture `isolated_database` in `tests/conftest.py` gives every test its own database in pytest's `tmp_path`. A second fixture compares a fingerprint of the demonstration database before and after the run, and fails the run if it changed.

To repeat the tests, run `python -m pytest -v` in the project folder.

## 12. Test data

<!-- table: Test data | 28,72 -->
| Data | Use |
|---|---|
| Alice and Bob | Two users who are created for a test. Alice owns the data, and Bob tries to reach it |
| Course CSC3109 and small tasks | Created by the fixtures `course` and `add_task` with the values a test needs |
| Plain task records | Made by `make_task` for the algorithm tests, without a database |
| Generated task sets | 12 sets of 40 tasks from a fixed random seed, so they are the same in each run |
| Demonstration data | Loaded into a temporary database for the seed and page tests, and for the browser walkthrough |

<!-- landscape -->

## 13. Detailed test cases, expected and actual results

"n of n checks passed" means that the case was run with n different inputs or by several test functions. Appendix A names the test functions of each case.

### 13.1 Priority (unit)

Test file: `tests/test_priority.py`

<!-- table: Priority (unit) | 6,8,14,12,15,15,15,9,6 -->
| ID | Requirement | Scenario | Preconditions | Steps | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|---|---|
| PR-01 | FR-02 | Normal values match a hand calculation | None | Calculate the priority | Due in 15 days, importance 3, 10 h; due in 6 days, importance 4, 8 h | 50.00 and 72.25 | As expected | Pass |
| PR-02 | FR-02 | Urgency before, on and after the deadline | None | Calculate the urgency factor | Days left: -5, 0, 3, 15, 30, 90 | 100, 100, 90, 50, 0, 0 | As expected (6 of 6 checks passed) | Pass |
| PR-03 | FR-02 | Minimum to maximum importance | None | Calculate the importance factor | 1, 2, 3, 4, 5 | 0, 25, 50, 75, 100 | As expected (5 of 5 checks passed) | Pass |
| PR-04 | FR-02 | Effort factor is capped at 20 hours | None | Calculate the effort factor | 1, 10, 20 and 80 h | 5, 50, 100, 100 | As expected (4 of 4 checks passed) | Pass |
| PR-05 | FR-02, NFR-04 | Invalid importance | None | Calculate the priority | 0, 6, -1, 2.5, text, empty, true, not-a-number | ValidationError for each value | As expected (8 of 8 checks passed) | Pass |
| PR-06 | FR-02, NFR-04 | Negative effort | None | Calculate the priority | -1 h and -0.5 h | ValidationError | As expected (2 of 2 checks passed) | Pass |
| PR-07 | FR-02, NFR-04 | Zero and unusable effort | None | Calculate the priority | 0, 0.001, empty, not-a-number, 501, infinity | ValidationError for each value | As expected (7 of 7 checks passed) | Pass |
| PR-08 | FR-02, NFR-04 | Invalid deadline | None | Calculate the priority | Empty, 31-12-2027, 2027-02-30 | ValidationError for each value | As expected (4 of 4 checks passed) | Pass |
| PR-09 | FR-02 | Score boundaries | None | Calculate the extremes and a grid of 50 combinations | Overdue, importance 5, 20 h; due in 60 days, importance 1, 0.01 h | 100 and 0, and every other score between 0 and 100 | As expected | Pass |
| PR-10 | FR-02 | Priority levels at their limits | None | Convert a score to a level | 100, 75, 74.99, 55, 35, 34.9, 0 | Critical, Critical, High, High, Medium, Low, Low | As expected (7 of 7 checks passed) | Pass |
| PR-11 | FR-02 | Order of the task list | None | Rank tasks | Four tasks, one completed; two tasks with equal scores | Highest score first, completed last, overdue before due today | As expected (2 of 2 checks passed) | Pass |
| PR-12 | FR-02 | Score is recalculated | Alice has the course CSC3109 | 1. Create a task. 2. Change importance and deadline. 3. List tasks 10 days later | Importance 2 to 5, due in 20 days to 2 days | New score is saved after the change and as days pass | As expected (2 of 2 checks passed) | Pass |
| PR-13 | FR-02 | Explanation of a score | None | Add the three displayed parts | Due in 6 days, importance 4, 8 h | The parts add up to 72.25, apart from rounding | As expected | Pass |

### 13.2 Workload (unit)

Test file: `tests/test_workload.py`

<!-- table: Workload (unit) | 6,8,14,12,15,15,15,9,6 -->
| ID | Requirement | Scenario | Preconditions | Steps | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|---|---|
| WL-01 | FR-03 | Correct totals | 5 study hours a day | Analyse 7 days | One task: 8 h, due in 3 days | 2 h on each of 4 days, total 8 h, available 35 h, remaining 27 h | As expected | Pass |
| WL-02 | FR-03 | Several tasks on the same days | 5 study hours a day | Analyse 2 days | 4 h and 3 h due tomorrow, 1 h due today | 4.5 h and 3.5 h | As expected | Pass |
| WL-03 | FR-03 | Only remaining hours count | None | Analyse today | 6 h task with 4 h spent, and a completed task | 2 h | As expected | Pass |
| WL-04 | FR-03 | Capacity exceeded | 5 study hours a day | Analyse 2 days | 6 h due today | Today is Overloaded with -1 h remaining, tomorrow is Safe | As expected | Pass |
| WL-05 | FR-03 | Capacity not exceeded | 5 study hours a day | Analyse 2 days | 4 h due tomorrow | No overloaded day, two safe days | As expected | Pass |
| WL-06 | FR-03 | Limits of the load levels | None | Classify a day | 3.9, 4, 5 and 5.01 h of 5 h; 0 and 0.5 h of 0 h | Safe, Approaching, Approaching, Overloaded, Safe, Overloaded | As expected (6 of 6 checks passed) | Pass |
| WL-07 | FR-03 | Empty task list | 4 study hours a day | Analyse 7 days | No tasks | 0 h planned, seven safe days | As expected | Pass |
| WL-08 | FR-03 | Zero available hours | 0 study hours | Analyse today | 1 h due today | Overloaded, 0 h available | As expected | Pass |
| WL-09 | FR-03 | Overdue work and past days | 5 study hours a day | Analyse a range that starts in the past | 3 h task, 4 days overdue | 3 h counted today. Past days have no capacity | As expected (2 of 2 checks passed) | Pass |
| WL-10 | FR-03 | Different hours for each weekday | None | Analyse one week | 1 to 7 h, Monday to Sunday | Each day uses its own hours | As expected | Pass |
| WL-11 | FR-03, NFR-04 | Invalid ranges and negative hours | None | Analyse or classify | End before start, 401 days, -1 h | ValidationError | As expected (2 of 2 checks passed) | Pass |
| WL-12 | FR-03 | Study hours and session length are saved | Student Alice is logged in | Save and read back | Monday 6.5 h; session 1.5 h, then 0 | Monday 6.5 h, other days 3 h by default. Session is saved, then cleared | As expected (2 of 2 checks passed) | Pass |
| WL-13 | FR-03, NFR-04 | Invalid study hours | Student Alice is logged in | Save study hours | -1, 25, text, weekday 7, not-a-number | ValidationError for each value | As expected (5 of 5 checks passed) | Pass |
| WL-14 | FR-03 | Workload from stored data | Alice has the course CSC3109 | 1. Save 2 h a day. 2. Add a 3 h task due today. 3. Get the week | Stored task and hours | 14 h available, only today overloaded | As expected | Pass |

### 13.3 Conflicts (unit)

Test file: `tests/test_conflict.py`

<!-- table: Conflicts (unit) | 6,8,14,12,15,15,15,9,6 -->
| ID | Requirement | Scenario | Preconditions | Steps | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|---|---|
| CF-01 | FR-04 | Overloaded day | 5 study hours a day | Detect conflicts | 6 h and 1 h due today; then 8 h due today | One conflict with both tasks, Medium. High for 8 h | As expected | Pass |
| CF-02 | FR-04 | Exactly at capacity | 5 study hours a day | Detect conflicts | 5 h due today | No overload | As expected | Pass |
| CF-03 | FR-04 | Deadlines close together | None | Detect conflicts | Due in 4, 5, 6 and 9 days; then two tasks; then 4, 5 and 7 days | Only the first three tasks are reported, and nothing in the other cases | As expected (2 of 2 checks passed) | Pass |
| CF-04 | FR-04 | Severity of close deadlines | 20 study hours before the deadline | Detect conflicts | Three tasks of 1, 5 and 8 h each | Low, Medium, High | As expected | Pass |
| CF-05 | FR-04 | Not enough preparation time | 10 study hours before the deadline | Detect conflicts | 11 h and 10 h tasks | Only the 11 h task is reported, High | As expected | Pass |
| CF-06 | FR-04 | Overdue task | None | Detect conflicts | Due 3 days ago | Reported as 3 days overdue | As expected | Pass |
| CF-07 | FR-04, FR-06 | Prerequisite due after the dependent task | None | Detect conflicts | Task due in 5 days needs a task due in 8 days | Conflict, Medium | As expected | Pass |
| CF-08 | FR-04, FR-06 | Chain that cannot be finished in time | 15 study hours before the deadline | Detect conflicts | Three linked tasks of 6 h each | Conflict with all three tasks, High | As expected | Pass |
| CF-09 | FR-04 | Completed work is ignored | None | Detect conflicts | Four completed tasks of 50 h | No conflicts | As expected | Pass |
| CF-10 | FR-04 | Each conflict is complete | Alice has the course CSC3109 | Create four tasks and get conflicts | Stored tasks that cause all four types | All four types, each with severity, explanation, suggestion and tasks, sorted by severity | As expected | Pass |

### 13.4 Dependencies (unit)

Test file: `tests/test_dependency.py`

<!-- table: Dependencies (unit) | 6,8,14,12,15,15,15,9,6 -->
| ID | Requirement | Scenario | Preconditions | Steps | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|---|---|
| DP-01 | FR-06 | Incomplete prerequisite blocks completion | Alice has the course CSC3109 | Complete the dependent task | Database project needs ER diagram | DependencyError that names the ER diagram. The task stays Pending | As expected | Pass |
| DP-02 | FR-06 | Completed prerequisite permits completion | Alice has the course CSC3109 | Complete the prerequisite, then the task | Same tasks | Both tasks are Completed | As expected | Pass |
| DP-03 | FR-06 | Self-dependency | Alice has the course CSC3109 | Set a task as its own prerequisite | One task | DependencyError | As expected | Pass |
| DP-04 | FR-06 | Circular dependency | Alice has the course CSC3109 | Close the circle | B needs A, then A needs B; a chain of five tasks | DependencyError in both cases, no link is added | As expected (2 of 2 checks passed) | Pass |
| DP-05 | FR-06 | Two paths without a circle | None | Validate the links | 4 needs 2 and 3, and both need 1 | Accepted | As expected | Pass |
| DP-06 | FR-06 | Several prerequisites | Alice has the course CSC3109 | Try to complete the project after each prerequisite | ER diagram, Schema, SQL queries | Refused until all three are completed | As expected | Pass |
| DP-07 | FR-06, NFR-05 | Status rules for completed work | Alice has the course CSC3109 | Reopen a prerequisite; add an open prerequisite to a completed task | Completed tasks | DependencyError in each case | As expected (2 of 2 checks passed) | Pass |
| DP-08 | FR-06, NFR-05 | Changing and removing links | Alice has the course CSC3109 | Reverse a link; delete a prerequisite | Two linked tasks | The reversed link is accepted. Links are listed both ways and go with the task | As expected (2 of 2 checks passed) | Pass |
| DP-09 | FR-06, NFR-04 | Rejected edit and unknown prerequisite | Alice has the course CSC3109 | Rename and complete a blocked task; use task 9999 | Blocked task, unknown ID | Error in each case. The title does not change | As expected (2 of 2 checks passed) | Pass |

### 13.5 Schedule (unit)

Test file: `tests/test_schedule.py`

<!-- table: Schedule (unit) | 6,8,14,12,15,15,15,9,6 -->
| ID | Requirement | Scenario | Preconditions | Steps | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|---|---|
| SC-01 | FR-05 | Capacity is not exceeded and tasks can be split | 3 study hours a day | Build the schedule | One 7 h task | 3 h, 3 h and 1 h on three days | As expected | Pass |
| SC-02 | FR-05 | Allocations equal the remaining effort | 3 study hours a day | Build the schedule | 10 h task with 6 h spent | 4 h in total | As expected | Pass |
| SC-03 | FR-05 | Order by deadline, then priority | 2 study hours a day | Build the schedule | Due in 9, 2 and 9 days; the last has importance 5 | Task 2, task 3, task 1 | As expected | Pass |
| SC-04 | FR-05, FR-06 | Prerequisites come first | 3 study hours a day | Build the schedule | The dependent task has the earlier deadline | The prerequisite finishes before the dependent task starts | As expected (2 of 2 checks passed) | Pass |
| SC-05 | FR-05 | Nothing is placed after a deadline | 3 study hours a day | Build the schedule | 7 h task due tomorrow | Not scheduled. Reason: only 6 h is free | As expected | Pass |
| SC-06 | FR-05 | Hours of a rejected task are reused | 3 study hours a day | Build the schedule | 20 h due tomorrow, 9 h due in 2 days | The first task is reported and the second gets all 9 h | As expected | Pass |
| SC-07 | FR-05 | Completed tasks are excluded | None | Build the schedule | One completed task | Not in the plan and not reported | As expected | Pass |
| SC-08 | FR-05 | Each unschedulable task is reported | None | Build the schedule | Overdue; prerequisite not scheduled; prerequisite too late; no hours left; circular data; 0 study hours | Each task is listed with its own reason | As expected (6 of 6 checks passed) | Pass |
| SC-09 | FR-05 | Free days and session length | None | Build the schedule | 0 h on Tuesday; sessions of 2 h | Tuesday is skipped. No task gets more than 2 h in a day | As expected (2 of 2 checks passed) | Pass |
| SC-10 | FR-05, NFR-04 | All rules hold for random data | None | Build 12 schedules and check every rule | 12 sets of 40 generated tasks with random links and hours | Capacity, effort, deadlines and order are respected. No open task is missing | As expected (12 of 12 checks passed) | Pass |
| SC-11 | FR-05 | Saved schedule goes out of date | Alice has the course CSC3109 | 1. Generate. 2. Read back. 3. Change a task. 4. Regenerate | 5 h changed to 6 h | The saved plan is the same, then marked out of date, then current again | As expected | Pass |

### 13.6 Courses, tasks and database (unit)

Test file: `tests/test_courses_tasks.py`

<!-- table: Courses, tasks and database (unit) | 6,8,14,12,15,15,15,9,6 -->
| ID | Requirement | Scenario | Preconditions | Steps | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|---|---|
| CT-01 | FR-01 | Course CRUD | Student Alice is logged in | Create, list, change and delete a course | Databases, CSC2203 | Each change can be read back. The course is gone at the end | As expected | Pass |
| CT-02 | FR-01, NFR-04 | Invalid and duplicate courses | Student Alice is logged in | Create or change a course | Empty and too long names and codes, CSC@1, the same code in small letters | ValidationError or DuplicateError | As expected (7 of 7 checks passed) | Pass |
| CT-03 | FR-01 | Task CRUD | Alice has the course CSC3109 | Create, read, change and delete a task | Assignment 1, due in 4 days, importance 4, 3.5 h | Each change can be read back. The task is gone at the end | As expected | Pass |
| CT-04 | FR-01, NFR-04 | Invalid task values | Alice has the course CSC3109 | Change a task | 14 invalid values for title, deadline, importance, effort, hours spent, status and owner | ValidationError for each, and the stored task does not change | As expected (14 of 14 checks passed) | Pass |
| CT-05 | FR-01 | Search, filter and sort | Four stored tasks | Apply each filter | Text, course, status, level, deadline and sort order | Only the matching tasks, in order | As expected | Pass |
| DB-01 | NFR-05 | Deleting a course deletes its tasks | Alice has the course CSC3109 | Delete the course | Course with one task | No task is left | As expected | Pass |
| DB-02 | NFR-05 | Failed transaction | Alice has the course CSC3109 | Run a valid and an invalid change together | Unknown owner 999 | IntegrityError, and the first change is undone | As expected | Pass |
| DB-03 | NFR-05 | Creating the tables again | Alice has the course CSC3109 | Run init_db() again | Existing course | The course is still there | As expected | Pass |
| DB-04 | NFR-05 | SQL text in a title | Alice has the course CSC3109 | Create a task | x'); DROP TABLE tasks; -- | Stored as plain text. The table still exists | As expected | Pass |

### 13.7 Demonstration data (unit)

Test file: `tests/test_seed.py`

<!-- table: Demonstration data (unit) | 6,8,14,12,15,15,15,9,6 -->
| ID | Requirement | Scenario | Preconditions | Steps | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|---|---|
| SD-01 | NFR-06 | Seed data matches the brief | Empty temporary database | Run the seed | Two demonstration users | Exactly 2 users, 6 to 7 courses each, 8 to 12 tasks a course, all statuses, 5 or more links | As expected | Pass |
| SD-02 | FR-04, FR-05 | Seed data shows the main features | Seeded database | Get conflicts and generate a schedule | Demo user 1 | All four conflict types, and at least 3 unschedulable tasks | As expected | Pass |
| SD-03 | NFR-05 | Seeding again | Seeded database and other users | Seed again; refresh the demo accounts | A user course and a course added by demo user 1 | No duplicates. User data is kept. Refresh replaces only the two demo accounts | As expected (2 of 2 checks passed) | Pass |

### 13.8 Analytics (unit)

Test file: `tests/test_analytics.py`

<!-- table: Analytics (unit) | 6,8,14,12,15,15,15,9,6 -->
| ID | Requirement | Scenario | Preconditions | Steps | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|---|---|
| AN-01 | FR-07 | Figures match the stored tasks | Alice has the course CSC3109 | Get analytics | 1 completed, 1 in progress, 2 pending, 1 of them overdue | 4 tasks, 25 % completed, 8 h left, 1 overdue | As expected | Pass |
| AN-02 | FR-07 | Progress for each course | Two courses | Get analytics | One of two tasks completed; an empty course | 50 % and 0 % | As expected | Pass |
| AN-03 | FR-07 | Weekly workload | Alice has the course CSC3109 | Get analytics | 13 h due in 12 days | 7 h this week and 6 h next week | As expected | Pass |
| AN-04 | FR-07, NFR-04 | No data | Student Alice is logged in | Get analytics | No courses | All figures are zero | As expected | Pass |
| AN-05 | FR-07 | Figures change with the data | Alice has the course CSC3109 | Complete the only task | One task | 0 % becomes 100 % | As expected | Pass |

### 13.9 Authentication (unit)

Test file: `tests/test_auth.py`

<!-- table: Authentication (unit) | 6,8,14,12,15,15,15,9,6 -->
| ID | Requirement | Scenario | Preconditions | Steps | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|---|---|
| AU-01 | FR-08 | Correct credentials | Sara is registered | Log in | Correct email in capitals, correct password | A token for Sara with the role student | As expected | Pass |
| AU-02 | FR-08, NFR-08 | Incorrect credentials | Sara is registered | Log in | Wrong password; unknown email | The same general message for both | As expected (2 of 2 checks passed) | Pass |
| AU-03 | FR-08 | Empty credentials | None | Log in | Empty email, password or both | AuthenticationError | As expected (3 of 3 checks passed) | Pass |
| AU-04 | FR-08 | Password hashing and verification | None | Hash a password twice and verify | Correct and incorrect passwords | Two different bcrypt hashes. Only the correct password is accepted | As expected | Pass |
| AU-05 | FR-08 | Plaintext password is not stored | Sara is registered | Search the whole database file | The password | Not found in the file. The column holds a bcrypt hash | As expected | Pass |
| AU-06 | FR-08 | Duplicate account | Sara is registered | Register again | The same email, and the same email in capitals | DuplicateError | As expected (2 of 2 checks passed) | Pass |
| AU-07 | FR-08, NFR-04 | Invalid registration details | None | Register | 7 invalid emails, 5 weak or too long passwords, empty name, different second password | ValidationError for each | As expected (13 of 13 checks passed) | Pass |

### 13.10 Token validation (unit)

Test file: `tests/test_jwt.py`

<!-- table: Token validation (unit) | 6,8,14,12,15,15,15,9,6 -->
| ID | Requirement | Scenario | Preconditions | Steps | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|---|---|
| JW-01 | FR-09 | Claims are correct | None | Create and decode a token | User 7, role student | sub, role and iat are correct, and exp is iat + 3600 s | As expected | Pass |
| JW-02 | FR-09, FR-11 | Expiry after one hour | None | Decode | Tokens issued 59 and 61 minutes ago | The first is accepted, the second is ExpiredTokenError | As expected | Pass |
| JW-03 | FR-09 | Missing token | None | Decode | None and empty text | MissingTokenError | As expected (2 of 2 checks passed) | Pass |
| JW-04 | FR-09 | Malformed token | None | Decode | Six values that are not a JWT | MalformedTokenError | As expected (6 of 6 checks passed) | Pass |
| JW-05 | FR-09 | Invalid signature | None | Decode | Token signed with another secret | InvalidTokenError | As expected | Pass |
| JW-06 | FR-09 | Tampered or unsigned token | None | Decode | User ID changed from 1 to 2; algorithm none | InvalidTokenError | As expected (2 of 2 checks passed) | Pass |
| JW-07 | FR-09 | Required claims | None | Decode | Tokens without sub, role, iat or exp; sub that is not a number | InvalidTokenError | As expected (5 of 5 checks passed) | Pass |
| JW-08 | FR-09 | User identity | Student Alice is logged in | Use the token | User was deleted; role in the token is admin | InvalidTokenError | As expected (2 of 2 checks passed) | Pass |
| JW-09 | FR-09 | Secret and settings | Environment variables changed | Read the settings | Secret missing or left as the example; algorithm none; expiry 0 or text | A random secret is used. Unsafe settings are refused | As expected (6 of 6 checks passed) | Pass |

### 13.11 Authorization and data isolation (security)

Test file: `tests/test_authorization.py`

<!-- table: Authorization and data isolation (security) | 6,8,14,12,15,15,15,9,6 -->
| ID | Requirement | Scenario | Preconditions | Steps | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|---|---|
| AZ-01 | FR-10 | Student permissions | Alice has the course CSC3109 | Use each student feature | Valid token | All features work | As expected | Pass |
| AZ-02 | FR-10 | Role restriction | The role has only the permission for courses | List tasks | Valid token | PermissionDeniedError | As expected | Pass |
| AZ-03 | NFR-08, FR-01 | Another user's courses | Alice and Bob are registered. Alice has a course and a task | Read, change and delete as Bob | ID of Alice's course | NotFoundError. The course does not change | As expected (2 of 2 checks passed) | Pass |
| AZ-04 | NFR-08, FR-01 | Another user's tasks | Alice and Bob are registered. Alice has a course and a task | Read, change, complete and delete as Bob | ID of Alice's task | NotFoundError. The task does not change | As expected (2 of 2 checks passed) | Pass |
| AZ-05 | NFR-08, FR-06 | Links between users | Alice and Bob are registered. Alice has a course and a task | Use the other user's course; use the other user's task as a prerequisite | Both directions | NotFoundError | As expected (2 of 2 checks passed) | Pass |
| AZ-06 | NFR-08 | Calculated data | Alice and Bob are registered. Alice has a course and a task | Read Bob's schedule, study hours, workload, conflicts and analytics | Alice has data in each | Bob sees no data of Alice. Alice's schedule is kept when Bob generates one | As expected (2 of 2 checks passed) | Pass |
| AZ-07 | NFR-08 | Error messages | Alice and Bob are registered. Alice has a course and a task | Read as Bob | ID of Alice's course and an ID that does not exist | The same message for both | As expected | Pass |
| AZ-08 | NFR-08, NFR-05 | Repositories and database refuse on their own | Alice and Bob are registered. Alice has a course and a task | Call the repositories with Bob's ID; insert linked rows with SQL | Alice's records | NotFoundError, and a FOREIGN KEY error from SQLite | As expected (2 of 2 checks passed) | Pass |
| AZ-09 | FR-01 | Same course code for two users | Alice and Bob are registered. Alice has a course and a task | Create a course as Bob | CSC3109 | Accepted as a separate course | As expected | Pass |

### 13.12 Pages and structure (component)

Test file: `tests/test_pages.py`

<!-- table: Pages and structure (component) | 6,8,14,12,15,15,15,9,6 -->
| ID | Requirement | Scenario | Preconditions | Steps | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|---|---|
| PG-01 | FR-10 | All eight pages exist and open | Demo user 1 has a valid token | Open each student page | Seeded temporary database | The right heading and no error | As expected (7 of 7 checks passed) | Pass |
| PG-02 | FR-08, FR-10 | Login form | Demo users exist | Submit the form | Correct and wrong password | Valid token in the session; error message and no token | As expected (2 of 2 checks passed) | Pass |
| PG-03 | FR-10, FR-11 | Pages without a token | Not logged in | Open each student page | No token; each page opened outside app.py | The student pages do not exist. Every page first checks that app.py opened it | As expected (14 of 14 checks passed) | Pass |
| PG-04 | FR-11 | Logout and expiry | A session with a token and other data | Log out; open the app with an expired token | Session state | The session is empty. The login page opens with a message | As expected (2 of 2 checks passed) | Pass |
| PG-05 | NFR-02, NFR-03 | Layers are separate | Source code | Search the pages for SQL and imports of the database or repositories | All page files | None found | As expected | Pass |

### 13.13 Integration

Test file: `tests/test_integration.py`

<!-- table: Integration | 6,8,14,12,15,15,15,9,6 -->
| ID | Requirement | Scenario | Preconditions | Steps | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|---|---|
| IT-01 | FR-08, FR-09, FR-01 | Register, log in, get a token, use a protected workflow | Empty database | 1. Register. 2. Log in. 3. Decode the token. 4. Create and list a course | Hina, Operating Systems CSC3201 | The token belongs to Hina, and the course is listed | As expected | Pass |
| IT-02 | NFR-08, FR-01 | User B cannot reach user A's records | Alice and Bob are registered. Alice has a course and a task | Retrieve as A. Retrieve, update and delete as B | A course and the task Private | A can read it. B gets NotFoundError each time, and the task does not change | As expected | Pass |
| IT-03 | FR-09, FR-11 | Protected operations need a valid token | Alice has the course CSC3109 | Call each of the 24 protected functions with three bad tokens | No token, expired token, tampered token | TokenError for all 72 calls, and the data does not change | As expected (24 of 24 checks passed) | Pass |
| IT-04 | FR-01, FR-02 | Priority is calculated, saved and retrieved | Alice has the course CSC3109 | 1. Create a task. 2. Read the row from the database | Due in 6 days, importance 4, 8 h | Stored score 72.25, and all fields as entered | As expected | Pass |
| IT-05 | FR-06, FR-07 | Prerequisite and completion workflow | Alice has the course CSC3109 | 1. Complete the dependent task. 2. Complete the prerequisite. 3. Complete the dependent task | Two linked tasks | Step 1 is refused. Analytics shows 2 completed tasks at the end | As expected | Pass |
| IT-06 | FR-05, FR-06 | Schedule respects capacity, prerequisites and deadlines | 3 study hours a day | Generate, then read the saved schedule | Design 5 h, Build 7 h after Design, Huge 40 h due in 2 days | At most 3 h a day, Design before Build, Huge reported with a reason | As expected | Pass |

### 13.14 Browser walkthrough (system)

Script: `tests/e2e/walkthrough.js`. It uses a separate database with the demonstration data. "Actual result" is the text recorded by the script.

<!-- table: Browser walkthrough | 7,12,26,24,24,7 -->
| ID | Requirement | Steps | Expected result | Actual result | Status |
|---|---|---|---|---|---|
| E2E-01 | FR-10, FR-11 | A protected page cannot be opened by address without logging in | The login form opens. No navigation is shown | Tasks, Analytics and Schedule addresses all show the login form | Pass |
| E2E-02 | FR-08, NFR-01 | Register a new account in the browser | A message confirms the new account | Account created message shown on the login page | Pass |
| E2E-03 | FR-08, FR-09 | A wrong password is refused, the right one opens the dashboard | Error for the wrong password, dashboard for the right one | Wrong password refused, then dashboard opened | Pass |
| E2E-04 | FR-01, NFR-08 | A new account is empty and can add its first course | No data at first, then the new course | No other data visible, course CSC3109 added | Pass |
| E2E-05 | FR-01, FR-06 | Add two tasks, the second needing the first | Both tasks are listed. The second waits for the first | Both tasks listed, the second shows that it is waiting for the first | Pass |
| E2E-06 | FR-06 | The dependent task cannot be completed first | A message names the missing prerequisite | Complete the prerequisites first: “Write the SRS”. | Pass |
| E2E-07 | FR-06 | Complete the prerequisite, then the dependent task | Both tasks can be completed in order | Both tasks completed in the right order | Pass |
| E2E-08 | FR-01 | Edit and delete a task | The new title is shown, and the deleted task is gone | Title changed, then one task removed | Pass |
| E2E-09 | FR-11 | Logging out returns to the login page and removes the pages | The login page opens, and the Tasks address no longer works | Login page shown, Tasks address no longer opens | Pass |
| E2E-10 | FR-07, NFR-08 | Demo user 1 sees only their own courses and tasks | 7 courses and 69 tasks | 7 courses and 69 tasks, none from the other accounts | Pass |
| E2E-11 | FR-01 | Search and filter the task list | The list gets shorter with each filter | Search: Showing 1 to 6 of 6 tasks. With status Completed: Showing 1 to 1 of 1 tasks | Pass |
| E2E-12 | FR-03, FR-04, FR-05 | Workload, conflicts, study hours and generated schedule | Conflicts are listed, and a schedule is generated | 24 of 24 conflicts, most severe first. Schedule generated | Pass |
| E2E-13 | FR-05 | Changing study hours marks the schedule as out of date | A warning appears and disappears after regenerating | Warning shown, and gone after regenerating | Pass |
| E2E-14 | NFR-08 | Demo user 2 has separate data and sees none of user 1 | 52 tasks, and no schedule of user 1 | 52 tasks of their own, and no schedule although user 1 generated one | Pass |

### 13.15 Environment and CI

These cases cannot be run by pytest. Their results are recorded in `docs/evidence/other_results.json`.

<!-- table: Environment and CI | 7,12,24,24,26,7 -->
| ID | Requirement | Steps | Expected result | Actual result | Status |
|---|---|---|---|---|---|
| ENV-01 | NFR-06 | Install and start in a clean environment by following the README | All commands work, the tests pass and the application answers | 24 December 2026: installed in a new virtual environment, demonstration data created, 284 tests passed, application answered with HTTP 200. Repeated on Python 3.11 with 284 tests passed | Pass |
| CI-01 | NFR-04, NFR-06 | GitHub Actions run on the finished code | The workflow installs the requirements, runs the tests and succeeds | None | Not Executed |
| CI-02 | NFR-04 | GitHub Actions run with a deliberately failing test | The workflow fails and names the failing test | None | Not Executed |

<!-- portrait -->

## 14. Actual results of the automated test run

<!-- table: Totals reported by pytest | 50,50 -->
| Item | Result |
|---|---|
| Total tests | 284 |
| Passed | 284 |
| Failed | 0 |
| Skipped | 0 |
| Duration | 14.5 seconds |

The complete output is in `docs/evidence/pytest_output.txt`, and the machine-readable report is in `docs/evidence/pytest_results.xml`.

<!-- figure: 80 -->
![A blocked completion in the browser walkthrough (case E2E-06)](screenshots/06_blocked_completion.png)

## 15. Problems found by testing

Testing led to these corrections before the final run:

<!-- table: Defects found and corrected | 44,56 -->
| Defect | Correction |
|---|---|
| When a protected page was the first address opened after a start, Streamlit showed the empty page outside `app.py`. No data was visible, because the services refused the missing token, but the login form did not appear | Every page now calls `session.require_app()` first, which sends the user to `app.py`. Cases PG-03 and E2E-01 cover this |
| Axis labels of some charts were cut off | The charts reserve space for labels automatically |
| The first version of the demonstration data overloaded almost every day | Study hours and efforts were adjusted, so all load levels can be shown |

## 16. Traceability matrix

<!-- table: Requirements and test cases | 15,22,43,20 -->
| Requirement | Name | Test cases | Result |
|---|---|---|---|
| FR-01 | Task and course management | CT-01, CT-02, CT-03, CT-04, CT-05, AZ-03, AZ-04, AZ-09, IT-01, IT-02, IT-04, E2E-04, E2E-05, E2E-08, E2E-11 | 15 Pass |
| FR-02 | Smart priority | PR-01, PR-02, PR-03, PR-04, PR-05, PR-06, PR-07, PR-08, PR-09, PR-10, PR-11, PR-12, PR-13, IT-04 | 14 Pass |
| FR-03 | Workload analysis | WL-01, WL-02, WL-03, WL-04, WL-05, WL-06, WL-07, WL-08, WL-09, WL-10, WL-11, WL-12, WL-13, WL-14, E2E-12 | 15 Pass |
| FR-04 | Conflict detection | CF-01, CF-02, CF-03, CF-04, CF-05, CF-06, CF-07, CF-08, CF-09, CF-10, SD-02, E2E-12 | 12 Pass |
| FR-05 | Study schedule | SC-01, SC-02, SC-03, SC-04, SC-05, SC-06, SC-07, SC-08, SC-09, SC-10, SC-11, SD-02, IT-06, E2E-12, E2E-13 | 15 Pass |
| FR-06 | Task dependencies | CF-07, CF-08, DP-01, DP-02, DP-03, DP-04, DP-05, DP-06, DP-07, DP-08, DP-09, SC-04, AZ-05, IT-05, IT-06, E2E-05, E2E-06, E2E-07 | 18 Pass |
| FR-07 | Progress analytics | AN-01, AN-02, AN-03, AN-04, AN-05, IT-05, E2E-10 | 7 Pass |
| FR-08 | Registration and login | AU-01, AU-02, AU-03, AU-04, AU-05, AU-06, AU-07, PG-02, IT-01, E2E-02, E2E-03 | 11 Pass |
| FR-09 | JWT authentication | JW-01, JW-02, JW-03, JW-04, JW-05, JW-06, JW-07, JW-08, JW-09, IT-01, IT-03, E2E-03 | 12 Pass |
| FR-10 | Streamlit dashboards | AZ-01, AZ-02, PG-01, PG-02, PG-03, E2E-01 | 6 Pass |
| FR-11 | Logout and sessions | JW-02, PG-03, PG-04, IT-03, E2E-01, E2E-09 | 6 Pass |
| NFR-01 | Usability | E2E-02, E2E-03, E2E-04, E2E-05, E2E-06, E2E-07, E2E-08, E2E-09, E2E-10, E2E-11, E2E-12, E2E-13, E2E-14 | 13 Pass |
| NFR-02 | Maintainability | PG-05 | 1 Pass |
| NFR-03 | Modularity | PG-05 | 1 Pass |
| NFR-04 | Reliability | PR-05, PR-06, PR-07, PR-08, WL-11, WL-13, DP-09, SC-10, CT-02, CT-04, AN-04, AU-07, CI-01, CI-02 | 12 Pass, 2 Not Executed |
| NFR-05 | Data integrity | DP-07, DP-08, DB-01, DB-02, DB-03, DB-04, SD-03, AZ-08 | 8 Pass |
| NFR-06 | Portability | SD-01, ENV-01, CI-01 | 2 Pass, 1 Not Executed |
| NFR-07 | Traceability | This matrix | Complete |
| NFR-08 | Privacy | AU-02, AZ-03, AZ-04, AZ-05, AZ-06, AZ-07, AZ-08, IT-02, E2E-04, E2E-10, E2E-14 | 11 Pass |

NFR-01 is judged by the browser walkthrough, which completes the core workflows using only what is visible on the page. NFR-07 is met by this matrix and by the one in the SDS.

## 17. GitHub Actions

The workflow `.github/workflows/ci.yml` runs on every push and pull request. It installs the requirements, supplies a test-only secret in `CI_JWT_SECRET`, runs pytest on Python 3.11 and 3.13, and fails if any test fails. It deploys nothing.

The workflow has not run on GitHub yet, so there are no screenshots and cases CI-01 and CI-02 are reported as Not Executed. The steps are in `docs/GITHUB_GUIDE.md`.

## 18. Execution summary

125 of 127 test cases passed and 0 failed. Not Executed: CI-01, CI-02.

<!-- table: Summary of all test cases | 40,20,20,20 -->
| Group | Cases | Passed | Automated checks |
|---|---|---|---|
| Priority (unit) | 13 | 13 | 50 |
| Workload (unit) | 14 | 14 | 26 |
| Conflicts (unit) | 10 | 10 | 11 |
| Dependencies (unit) | 9 | 9 | 13 |
| Schedule (unit) | 11 | 11 | 29 |
| Courses, tasks and database (unit) | 9 | 9 | 28 |
| Demonstration data (unit) | 3 | 3 | 4 |
| Analytics (unit) | 5 | 5 | 5 |
| Authentication (unit) | 7 | 7 | 23 |
| Token validation (unit) | 9 | 9 | 26 |
| Authorization and data isolation (security) | 9 | 9 | 14 |
| Pages and structure (component) | 5 | 5 | 26 |
| Integration | 6 | 6 | 29 |
| Browser walkthrough | 14 | 14 | Separate script |
| Environment and CI | 3 | 1 | None |
| **Total** | **127** | **125** | **284** |

## 19. Known limitations

- The browser walkthrough is not part of the GitHub Actions workflow. It must be started by hand.
- Only Chromium was used for the browser walkthrough.
- The recorded runs were made on Linux. The Windows commands in the README have not been run on a Windows computer yet.
- bcrypt uses a lower cost in the tests (4 rounds instead of 12) to keep them fast. The hashing itself is real.
- The time of a failed login was not measured. The design performs the same work for known and unknown emails.
- Usability was judged by the team's own walkthrough and not with outside users.

## Appendix A. Automated tests of each case

<!-- table: Test cases and automated tests | 12,88 -->
| Case | Test functions |
|---|---|
| PR-01 | `test_normal_value_matches_hand_calculation` |
| PR-02 | `test_urgency` |
| PR-03 | `test_importance_from_minimum_to_maximum` |
| PR-04 | `test_effort_is_capped` |
| PR-05 | `test_invalid_importance_is_rejected` |
| PR-06 | `test_negative_effort_is_rejected` |
| PR-07 | `test_zero_and_unusable_effort_is_rejected` |
| PR-08 | `test_invalid_deadline_is_rejected` |
| PR-09 | `test_score_boundaries` |
| PR-10 | `test_priority_levels` |
| PR-11 | `test_tasks_are_sorted_by_priority_with_completed_last`<br>`test_equal_scores_put_the_overdue_task_before_the_one_due_today` |
| PR-12 | `test_score_is_recalculated_when_the_task_changes`<br>`test_stored_score_is_refreshed_as_days_pass` |
| PR-13 | `test_explanation_adds_up_to_the_score` |
| WL-01 | `test_total_is_spread_evenly_up_to_the_deadline` |
| WL-02 | `test_hours_of_several_tasks_are_added_together` |
| WL-03 | `test_only_remaining_hours_count` |
| WL-04 | `test_capacity_exceeded` |
| WL-05 | `test_capacity_not_exceeded` |
| WL-06 | `test_level_boundaries` |
| WL-07 | `test_empty_task_list` |
| WL-08 | `test_zero_available_hours` |
| WL-09 | `test_overdue_work_is_counted_today`<br>`test_past_days_have_no_usable_capacity` |
| WL-10 | `test_each_weekday_uses_its_own_hours` |
| WL-11 | `test_invalid_ranges_are_rejected`<br>`test_negative_hours_are_rejected` |
| WL-12 | `test_study_hours_are_saved_with_defaults_for_other_days`<br>`test_preferred_session_can_be_set_and_cleared` |
| WL-13 | `test_invalid_study_hours_are_rejected` |
| WL-14 | `test_workload_uses_stored_tasks_and_hours` |
| CF-01 | `test_overloaded_day` |
| CF-02 | `test_no_overload_at_exact_capacity` |
| CF-03 | `test_three_deadlines_within_two_days`<br>`test_two_deadlines_or_a_wider_gap_are_not_a_cluster` |
| CF-04 | `test_cluster_severity_depends_on_the_hours_left` |
| CF-05 | `test_not_enough_preparation_time` |
| CF-06 | `test_overdue_task_is_reported` |
| CF-07 | `test_prerequisite_due_after_the_dependent_task` |
| CF-08 | `test_chain_that_cannot_be_finished_in_time` |
| CF-09 | `test_completed_work_causes_no_conflict` |
| CF-10 | `test_every_conflict_is_complete_and_sorted` |
| DP-01 | `test_incomplete_prerequisite_blocks_completion` |
| DP-02 | `test_completed_prerequisite_permits_completion` |
| DP-03 | `test_self_dependency_is_rejected` |
| DP-04 | `test_direct_circle_is_rejected`<br>`test_long_circle_is_rejected` |
| DP-05 | `test_diamond_shape_is_allowed` |
| DP-06 | `test_multiple_prerequisites_must_all_be_completed` |
| DP-07 | `test_completed_task_cannot_be_reopened_while_completed_work_needs_it`<br>`test_completed_task_cannot_gain_an_incomplete_prerequisite` |
| DP-08 | `test_replacing_a_prerequisite_ignores_the_old_link`<br>`test_links_are_listed_in_both_directions_and_removed_with_the_task` |
| DP-09 | `test_rejected_edit_changes_nothing`<br>`test_unknown_prerequisite_is_rejected` |
| SC-01 | `test_task_is_split_without_exceeding_capacity` |
| SC-02 | `test_allocations_equal_the_remaining_effort` |
| SC-03 | `test_earliest_deadline_goes_first_then_priority` |
| SC-04 | `test_prerequisite_is_scheduled_before_the_dependent_task`<br>`test_completed_prerequisite_does_not_hold_up_the_task` |
| SC-05 | `test_nothing_is_scheduled_after_the_deadline` |
| SC-06 | `test_hours_of_a_rejected_task_are_given_to_others` |
| SC-07 | `test_completed_tasks_are_excluded` |
| SC-08 | `test_overdue_task_is_reported`<br>`test_task_with_a_rejected_prerequisite_is_reported`<br>`test_task_whose_prerequisite_finishes_too_late_is_reported`<br>`test_open_task_with_no_hours_left_is_reported`<br>`test_circular_data_is_reported_not_lost`<br>`test_zero_study_hours_schedules_nothing` |
| SC-09 | `test_days_without_study_hours_are_skipped`<br>`test_preferred_session_limits_one_task_per_day` |
| SC-10 | `test_rules_hold_for_generated_task_sets` |
| SC-11 | `test_saved_schedule_survives_and_goes_out_of_date` |
| CT-01 | `test_course_crud` |
| CT-02 | `test_invalid_course_is_rejected`<br>`test_duplicate_course_code_is_rejected` |
| CT-03 | `test_task_crud` |
| CT-04 | `test_invalid_task_is_rejected_and_not_saved` |
| CT-05 | `test_search_filter_and_sort` |
| DB-01 | `test_deleting_a_course_deletes_its_tasks` |
| DB-02 | `test_failed_transaction_is_rolled_back` |
| DB-03 | `test_creating_the_schema_again_keeps_the_data` |
| DB-04 | `test_sql_in_user_text_is_stored_as_text` |
| SD-01 | `test_seed_matches_the_brief` |
| SD-02 | `test_seed_demonstrates_every_conflict_and_unschedulable_work` |
| SD-03 | `test_seed_twice_adds_nothing_and_keeps_user_changes`<br>`test_refresh_replaces_only_the_demo_accounts` |
| AN-01 | `test_figures_match_the_stored_tasks` |
| AN-02 | `test_course_progress` |
| AN-03 | `test_weekly_workload_adds_up_to_the_remaining_hours` |
| AN-04 | `test_no_data_gives_zeros` |
| AN-05 | `test_figures_change_when_the_data_changes` |
| AU-01 | `test_correct_credentials_succeed` |
| AU-02 | `test_incorrect_credentials_fail_with_the_same_message` |
| AU-03 | `test_empty_credentials_fail` |
| AU-04 | `test_password_hashing_and_verification` |
| AU-05 | `test_plaintext_password_is_never_stored` |
| AU-06 | `test_duplicate_account_is_rejected` |
| AU-07 | `test_invalid_email_is_rejected`<br>`test_weak_or_oversized_password_is_rejected`<br>`test_name_and_confirmation_are_validated` |
| JW-01 | `test_claims_are_correct` |
| JW-02 | `test_token_expires_after_one_hour` |
| JW-03 | `test_missing_token_is_rejected` |
| JW-04 | `test_malformed_token_is_rejected` |
| JW-05 | `test_invalid_signature_is_rejected` |
| JW-06 | `test_tampered_payload_is_rejected`<br>`test_unsigned_token_is_rejected` |
| JW-07 | `test_every_claim_is_required`<br>`test_subject_must_be_a_user_id` |
| JW-08 | `test_token_of_a_deleted_user_is_rejected`<br>`test_role_must_match_the_stored_role` |
| JW-09 | `test_missing_or_placeholder_secret_is_replaced_by_a_random_one`<br>`test_unsafe_settings_are_refused` |
| AZ-01 | `test_student_can_use_every_student_feature` |
| AZ-02 | `test_action_outside_the_role_is_denied` |
| AZ-03 | `test_other_user_cannot_read_courses`<br>`test_other_user_cannot_change_or_delete_courses` |
| AZ-04 | `test_other_user_cannot_read_tasks`<br>`test_other_user_cannot_change_or_delete_tasks` |
| AZ-05 | `test_task_cannot_be_put_in_another_users_course`<br>`test_cross_user_dependency_is_rejected` |
| AZ-06 | `test_calculated_data_is_isolated`<br>`test_generating_a_schedule_keeps_the_other_users_schedule` |
| AZ-07 | `test_errors_do_not_reveal_other_users_records` |
| AZ-08 | `test_repositories_check_ownership_without_the_services`<br>`test_database_itself_refuses_cross_user_links` |
| AZ-09 | `test_both_users_can_use_the_same_course_code` |
| PG-01 | `test_the_eight_required_pages_exist`<br>`test_student_pages_open_without_errors` |
| PG-02 | `test_login_form_stores_a_valid_token`<br>`test_wrong_password_shows_an_error` |
| PG-03 | `test_student_pages_do_not_exist_without_a_token`<br>`test_every_page_checks_that_app_py_opened_it_before_anything_else` |
| PG-04 | `test_logout_clears_the_whole_session`<br>`test_expired_token_returns_to_the_login_page` |
| PG-05 | `test_pages_contain_no_sql_and_do_not_reach_the_database` |
| IT-01 | `test_1_register_login_token_protected_workflow` |
| IT-02 | `test_2_user_b_cannot_reach_user_a_records` |
| IT-03 | `test_3_protected_operations_need_a_valid_token` |
| IT-04 | `test_4_priority_is_calculated_saved_and_retrieved` |
| IT-05 | `test_5_prerequisite_completion_workflow` |
| IT-06 | `test_6_schedule_respects_capacity_dependencies_and_reports_the_rest` |
