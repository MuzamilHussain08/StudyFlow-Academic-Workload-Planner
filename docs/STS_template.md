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
| Date of the pytest run | {{DATE}} |
| Clean installation | {{ENVIRONMENT}} |
| Browser walkthrough | {{BROWSER_RUN}} |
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

{{CASES}}

### 13.14 Browser walkthrough (system)

Script: `tests/e2e/walkthrough.js`. It uses a separate database with the demonstration data. "Actual result" is the text recorded by the script.

{{BROWSER}}

### 13.15 Environment and CI

These cases cannot be run by pytest. Their results are recorded in `docs/evidence/other_results.json`.

{{OTHER}}

<!-- portrait -->

## 14. Actual results of the automated test run

<!-- table: Totals reported by pytest | 50,50 -->
| Item | Result |
|---|---|
| Total tests | {{TOTAL}} |
| Passed | {{PASSED}} |
| Failed | {{FAILED}} |
| Skipped | {{SKIPPED}} |
| Duration | {{TIME}} seconds |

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

{{MATRIX}}

NFR-01 is judged by the browser walkthrough, which completes the core workflows using only what is visible on the page. NFR-07 is met by this matrix and by the one in the SDS.

## 17. GitHub Actions

The workflow `.github/workflows/ci.yml` runs on every push and pull request. It installs the requirements, supplies a test-only secret in `CI_JWT_SECRET`, runs pytest on Python 3.11 and 3.13, and fails if any test fails. It deploys nothing.

{{CI}}

## 18. Execution summary

{{VERDICT}}

{{SUMMARY}}

## 19. Known limitations

- The browser walkthrough is not part of the GitHub Actions workflow. It must be started by hand.
- Only Chromium was used for the browser walkthrough.
- The recorded runs were made on Linux. The Windows commands in the README have not been run on a Windows computer yet.
- bcrypt uses a lower cost in the tests (4 rounds instead of 12) to keep them fast. The hashing itself is real.
- The time of a failed login was not measured. The design performs the same work for known and unknown emails.
- Usability was judged by the team's own walkthrough and not with outside users.

## Appendix A. Automated tests of each case

{{MAPPING}}
