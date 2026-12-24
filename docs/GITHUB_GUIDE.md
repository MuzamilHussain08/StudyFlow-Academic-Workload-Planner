# GitHub and CI guide

This guide takes you from the project folder to a GitHub repository with working CI, evidence for the report and a fair record of each member's work. Do the parts in order. Commands are for PowerShell in the `study-planner` folder.

Words used here: a **commit** is a saved step, a **branch** is a separate line of work, a **pull request** asks to add a branch to `main`, and **Actions** is the part of GitHub that runs the tests.

## Part 1. Prepare your computer (each member, once)

1. Install Git from https://git-scm.com/download/win and keep the default options.
2. Create a GitHub account if you do not have one.
3. Tell Git who you are. Use your own name and the email of your own GitHub account, because this is how your work is recorded.

```powershell
git --version
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

To keep your email private, use the `noreply` address shown at GitHub, **Settings**, **Emails**.

## Part 2. Create the repository (one member)

1. On GitHub choose **+**, then **New repository**.
2. Name: `StudyFlow-Academic-Workload-Planner`. Choose **Private** or **Public**. Ask your instructor which one they can open.
3. Do **not** tick README, .gitignore or licence. The project already has them.
4. Choose **Create repository**. Keep the page open, because you need the address.

## Part 3. First commit and push (the same member)

First check that the tests pass on your computer:

```powershell
python -m pytest
```

Then:

```powershell
git init -b main
git add .
git status
```

**Stop and read the list.** It must not contain `.env`, `study_planner.db` or `.venv`. If it does, do not continue.

```powershell
git commit -m "Add StudyFlow application, tests and documentation"
git remote add origin https://github.com/USERNAME/StudyFlow-Academic-Workload-Planner.git
git push -u origin main
```

Replace `USERNAME`. A browser window asks you to log in to GitHub the first time.

## Part 4. Watch the first CI run

1. Open the repository on GitHub and choose **Actions**.
2. Choose the newest run. It has two jobs, one for Python 3.11 and one for 3.13.
3. Open a job and then the step **Run the tests**. You should see the list of tests and a last line such as `284 passed`.
4. A green tick means that the run succeeded.

**Optional: choose your own test secret.** The workflow makes a throwaway JWT secret for each run. To set one yourself, open **Settings**, **Secrets and variables**, **Actions**, **New repository secret**. Name: `CI_JWT_SECRET`. Value: any long random text made for testing. Never use the secret from your `.env`.

## Part 5. Capture the CI evidence

Take real screenshots of your own runs. Do not edit them.

1. **Success.** Screenshot the run from Part 4 with the green tick, and the step with the number of passed tests. Save them as `docs/evidence/ci_success.png` and `ci_success_log.png`.
2. **Make a branch for the failure**, so `main` stays correct:

```powershell
git switch -c demo/failing-test
```

3. Create the file `tests/test_ci_demo.py` with this content:

```python
def test_ci_detects_a_failure():
    assert 1 + 1 == 3, "Deliberate failure to show that CI works"
```

4. Commit and push it:

```powershell
git add tests/test_ci_demo.py
git commit -m "Add a deliberately failing test to demonstrate CI"
git push -u origin demo/failing-test
```

5. On GitHub choose **Compare & pull request**, then **Create pull request**. Write in the description that the failure is deliberate. **Do not merge it.**
6. Wait for the red cross. Open the job and find the failing test. Screenshot both and save them as `ci_failure.png` and `ci_failure_log.png`.
7. Remove the failure and push again:

```powershell
git rm tests/test_ci_demo.py
git commit -m "Remove the deliberately failing test"
git push
```

8. The pull request turns green. Screenshot it as `ci_fixed.png`. Then close the pull request, because it contains no lasting change.

**Put the evidence in the report.** Open `docs/evidence/other_results.json` and add the two results with your real links and dates, next to the entry that is already there. Then run `python scripts/generate_sts.py`, `python scripts/generate_reports.py` and `python scripts/generate_presentation.py`.

```json
"CI-01": {"status": "Pass", "actual": "Run on DATE succeeded: LINK"},
"CI-02": {"status": "Pass", "actual": "Run on DATE failed at test_ci_detects_a_failure: LINK"},
"CI": {"text": "The successful run is LINK and the deliberately failing run is LINK.\n\n![Successful run](evidence/ci_success.png)\n\n![Failing run](evidence/ci_failure.png)"}
```

CI-02 has the status Pass when the workflow failed as intended.

## Part 6. Add the other members

1. The owner opens **Settings**, **Collaborators**, **Add people**, and enters each GitHub username. Add the instructor in the same way if the repository is private.
2. Each member accepts the invitation in their email or notifications.
3. Each member copies the repository to their own computer:

```powershell
git clone https://github.com/USERNAME/StudyFlow-Academic-Workload-Planner.git
cd StudyFlow-Academic-Workload-Planner
```

4. Then follow Installation in the README.

**Recommended:** under **Settings**, **Branches**, add a rule for `main` that requires a pull request and passing checks. Some options need a public repository or a paid plan.

## Part 7. Everyday work

Start from the newest `main`, and use one branch for one piece of work:

```powershell
git switch main
git pull
git switch -c feature/priority-explanation
```

Work, run `python -m pytest`, then commit and push:

```powershell
git add src/services/priority_service.py tests/test_priority.py
git commit -m "Explain the three parts of the priority score"
git push -u origin feature/priority-explanation
```

Open a pull request on GitHub. Another member reads the changes, asks questions and approves. Merge when the check is green, then delete the branch.

**Good commit messages** start with a verb and say what changed.

| Good | Not useful |
|---|---|
| Reject circular prerequisites | update |
| Fix overdue tasks missing from today's workload | fixed bug |
| Add tests for expired tokens | final final 2 |

## Part 8. Solve a merge conflict

A conflict appears when two members changed the same lines.

```powershell
git switch feature/your-branch
git fetch origin
git merge origin/main
```

Git names the files with conflicts. In each file you find both versions:

```text
<<<<<<< HEAD
your version
=======
the version from main
>>>>>>> origin/main
```

1. Decide with the other member what the result should be.
2. Edit the text and delete the three marker lines.
3. Run `python -m pytest`.
4. Finish:

```powershell
git add path/to/file
git commit
git push
```

If you are lost, `git merge --abort` takes you back to the state before the merge.

## Part 9. Division of work

This is a suggested starting point. It is **not** evidence of who did what.

| Member | Main area | Files | Can be presented as |
|---|---|---|---|
| Member 1 | Authentication, database, repositories, security | `src/auth`, `src/database`, `src/repositories`, `test_auth`, `test_jwt`, `test_authorization` | How login, JWT and data isolation work |
| Member 2 | Tasks and courses, priority, dependencies, workload | `task_service`, `course_service`, `priority_service`, `dependency_service`, `workload_service`, `conflict_service` and their tests | How a score is calculated, and how circles are found |
| Member 3 | Schedule, analytics, Streamlit integration, testing and documents | `schedule_service`, `analytics_service`, `app.py`, `pages`, `src/ui`, `test_integration` | How the schedule is built, and how the tests are run |

The total work must be equal. Share testing, reviews, integration and documents. Everyone should be able to explain the whole project in the viva.

## Part 10. Record individual contributions

Each member commits their **own** work from their **own** account. Do not commit in the name of somebody else, and do not change dates or authors.

Useful work that every member can still do and commit: review and improve a module and its tests, add a test case, correct or extend a document, improve a page, or solve an issue found while trying the application.

At the end, make the record from the real history:

```powershell
git shortlog -sn --all
git log --all --pretty="format:%an | %ad | %s" --date=short
```

Copy the facts into this table:

| Member | Modules worked on | Commits | Pull requests opened | Reviews | Hours |
|---|---|---|---|---|---|
| [Member 1 name] | | | | | |
| [Member 2 name] | | | | | |
| [Member 3 name] | | | | | |

The number of commits is not the same as the amount of work, so describe the work too. If you had help, including from an AI assistant, say so in the way your university requires.

## If something goes wrong

| Problem | Solution |
|---|---|
| `remote origin already exists` | `git remote set-url origin NEW-ADDRESS` |
| Push is rejected (`fetch first`) | `git pull --rebase origin main`, then push again |
| `.env` was committed | Remove it with `git rm --cached .env`, commit, and make a new secret. The old one is still in the history |
| No run under Actions | Check that `.github/workflows/ci.yml` is in the repository, and that Actions is allowed under **Settings**, **Actions** |
| The tests pass on your computer but fail in CI | Read the step **Run the tests**. Often a file was not committed |
