// Browser walkthrough of the running application (cases E2E-01 to E2E-14 in the STS).
// It drives a real Chromium browser, writes docs/evidence/browser_results.json and
// takes the screenshots in docs/screenshots. It is optional and not part of CI.
//
//   1. Use a scratch database, never your own:
//        DATABASE_PATH=/tmp/walkthrough.db python -m src.database.seed
//        DATABASE_PATH=/tmp/walkthrough.db streamlit run app.py --server.port 8601
//   2. npm install playwright && npx playwright install chromium
//   3. node tests/e2e/walkthrough.js http://localhost:8601
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "../..");
const URL = process.argv[2] || "http://localhost:8601";
const SHOTS = path.join(ROOT, "docs/screenshots");
const results = [];
const problems = [];

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({
    viewport: { width: 1360, height: 860 }, deviceScaleFactor: 2 });
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  page.on("pageerror", (e) => problems.push(String(e)));

  const seen = (text) => page.getByText(text).first().waitFor({ timeout: 10000 });
  const settle = async () => {
    await page.waitForTimeout(400);
    await page.locator('[data-testid="stApp"][data-test-script-state="notRunning"]').waitFor();
    await page.waitForTimeout(700);
  };
  const shot = async (name) => { await settle(); await page.screenshot({ path: `${SHOTS}/${name}.png` }); };
  const button = (name) => page.getByRole("button", { name, exact: true });
  const open = async (name) => {
    await page.locator('[data-testid="stSidebarNav"]').getByText(name, { exact: true }).click();
    await page.locator("h1", { hasText: name === "Dashboard" ? "Welcome" : name }).waitFor();
    await settle();
  };
  const login = async (email, password) => {
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await button("Log in").click();
  };
  const choose = async (label, text, scope = page) => {
    await scope.getByLabel(label, { exact: true }).click();
    await page.keyboard.type(text);
    await page.waitForTimeout(400);
    await page.keyboard.press("Enter");
  };
  const expect = (ok, message) => { if (!ok) throw new Error(message); };
  const step = async (id, what, run) => {
    try {
      const actual = await run();
      results.push({ id, what, status: "Pass", actual });
    } catch (e) {
      results.push({ id, what, status: "Fail", actual: String(e.message).split("\n")[0] });
      await page.screenshot({ path: `/tmp/fail-${id}.png` });
    }
    console.log(results.at(-1));
  };
  const dialog = () => page.getByRole("dialog");

  await step("E2E-01", "A protected page cannot be opened by address without logging in", async () => {
    for (const p of ["Tasks", "Analytics", "Schedule"]) {
      await page.goto(`${URL}/${p}`);
      await button("Log in").waitFor();
      expect(!(await page.locator('[data-testid="stSidebarNav"]').count()), "navigation is visible");
    }
    return "Tasks, Analytics and Schedule addresses all show the login form";
  });
  await page.goto(URL);
  await button("Log in").waitFor();
  await shot("01_login");

  await step("E2E-02", "Register a new account in the browser", async () => {
    await page.getByText("Create an account").first().click().catch(() => {});
    await page.locator("h1", { hasText: "Create your account" }).waitFor();
    await shot("02_register");
    await page.getByLabel("Full name").fill("Walkthrough Student");
    await page.getByLabel("Email").fill("walkthrough@test.com");
    await page.getByLabel("Password", { exact: true }).fill("Study2027x");
    await page.getByLabel("Repeat password").fill("Study2027x");
    await button("Create account").click();
    await seen("Account created for walkthrough@test.com");
    return "Account created message shown on the login page";
  });

  await step("E2E-03", "A wrong password is refused, the right one opens the dashboard", async () => {
    await login("walkthrough@test.com", "Wrong1234");
    await seen("The email or password is not correct.");
    await login("walkthrough@test.com", "Study2027x");
    await seen("Welcome, Walkthrough Student");
    return "Wrong password refused, then dashboard opened";
  });

  await step("E2E-04", "A new account is empty and can add its first course", async () => {
    await open("Courses");
    await seen("You have no courses yet");
    await button("Add course").first().click();
    await dialog().getByLabel("Course name").fill("Software Engineering");
    await dialog().getByLabel("Course code").fill("CSC3109");
    await dialog().getByRole("button", { name: "Add course" }).click();
    await seen("0 of 0 tasks completed");
    return "No other data visible, course CSC3109 added";
  });

  await step("E2E-05", "Add two tasks, the second needing the first", async () => {
    await open("Tasks");
    for (const [title, needs] of [["Write the SRS", null], ["Write the SDS", "Write the SRS"]]) {
      await button("Add task").first().click();
      await dialog().getByLabel("Title").fill(title);
      if (needs) await choose("Prerequisites (tasks that must be completed first)", needs, dialog());
      await page.keyboard.press("Tab");
      await dialog().getByRole("button", { name: "Add task" }).click();
      await dialog().waitFor({ state: "hidden" });
      await settle();
    }
    await seen("Showing 1 to 2 of 2 tasks");
    await seen(/Waiting for/);
    return "Both tasks listed, the second shows that it is waiting for the first";
  });

  await step("E2E-06", "The dependent task cannot be completed first", async () => {
    const sds = page.locator('[class*="st-key-task_"]').filter({ hasText: "Waiting for" });
    await sds.getByRole("button", { name: "Complete" }).click();
    const alert = page.locator('[data-testid="stAlert"]').first();
    await alert.waitFor();
    const text = (await alert.innerText()).replace(/\s+/g, " ").trim();
    await shot("06_blocked_completion");
    expect(/SRS/.test(text), text);
    return text.replace(/^error /, "");
  });

  await step("E2E-07", "Complete the prerequisite, then the dependent task", async () => {
    for (let left = 2; left > 0; left--) {
      const rows = page.locator('[class*="st-key-task_"]').filter({ hasNotText: "Waiting for" })
        .filter({ has: page.getByRole("button", { name: "Complete" }) });
      await rows.first().getByRole("button", { name: "Complete" }).click();
      await settle(); await settle();
    }
    expect((await button("Complete").count()) === 0, "a task is still open");
    return "Both tasks completed in the right order";
  });

  await step("E2E-08", "Edit and delete a task", async () => {
    await button("Edit").first().click();
    await dialog().getByLabel("Title").fill("Write the SDS, final version");
    await dialog().getByRole("button", { name: "Save changes" }).click();
    await dialog().waitFor({ state: "hidden" });
    await seen("Write the SDS, final version");
    const before = await button("Edit").count();
    await page.locator('[class*="st-key-delete_"] button').first().click();
    await dialog().getByRole("button", { name: "Delete task" }).click();
    await dialog().waitFor({ state: "hidden" });
    await settle();
    expect((await button("Edit").count()) === before - 1, "row count did not go down");
    return "Title changed, then one task removed";
  });

  await step("E2E-09", "Logging out returns to the login page and removes the pages", async () => {
    await button("Log out").click();
    await seen("You are logged out.");
    await page.goto(`${URL}/Tasks`);
    await button("Log in").waitFor();
    return "Login page shown, Tasks address no longer opens";
  });

  await step("E2E-10", "Demo user 1 sees only their own courses and tasks", async () => {
    await page.goto(URL);
    await login("demo1@test.com", "Demo1234");
    await seen("Welcome, Ayesha Khan");
    await shot("03_dashboard");
    await open("Courses");
    await shot("05_courses");
    expect((await button("Edit").count()) === 7, "expected 7 courses");
    await open("Tasks");
    await seen("of 69 tasks");
    await shot("04_tasks");
    await button("Edit").first().click();
    await dialog().waitFor();
    await shot("04b_edit_task");
    await page.keyboard.press("Escape");
    await dialog().waitFor({ state: "hidden" });
    await page.getByRole("tab", { name: "Prerequisites" }).click();
    await choose("Course to show", "CSC3109");
    await page.waitForTimeout(1500);
    await shot("07_prerequisites");
    return "7 courses and 69 tasks, none from the other accounts";
  });

  await step("E2E-11", "Search and filter the task list", async () => {
    await page.getByRole("tab", { name: "Task list" }).click();
    await page.getByPlaceholder("Title or course").fill("semester project");
    await page.keyboard.press("Enter");
    await settle();
    const text = await page.getByText(/^Showing \d+ to/).innerText();
    expect(!text.includes("of 69"), text);
    await choose("Status", "Completed");
    await settle();
    const text2 = await page.getByText(/^Showing \d+ to/).innerText();
    return `Search: ${text}. With status Completed: ${text2}`;
  });

  await step("E2E-12", "Workload, conflicts, study hours and generated schedule", async () => {
    await open("Workload");
    await page.waitForTimeout(800);
    await shot("08_workload");
    await page.getByRole("tab", { name: "Conflicts" }).click();
    const count = await page.getByText(/conflicts, most severe first/).innerText();
    await shot("09_conflicts");
    await page.getByRole("tab", { name: "Study hours" }).click();
    await shot("10_study_hours");
    await open("Schedule");
    await button("Generate schedule").click();
    await seen("Tasks scheduled");
    await page.waitForTimeout(3500);
    await shot("11_schedule");
    await page.evaluate(() => document.querySelector('[data-testid="stMain"]').scrollTo(0, 99999));
    await shot("12_unschedulable");
    return `${count}. Schedule generated`;
  });

  await step("E2E-13", "Changing study hours marks the schedule as out of date", async () => {
    await open("Workload");
    await page.getByRole("tab", { name: "Study hours" }).click();
    await page.getByLabel("Sunday").fill("2");
    await button("Save study hours").click();
    await seen("Study hours saved.");
    await open("Schedule");
    await seen("changed after this schedule was made");
    await button("Regenerate schedule").click();
    await page.getByText("changed after this schedule was made").waitFor({ state: "hidden" });
    await open("Analytics");
    await page.waitForTimeout(1200);
    await shot("13_analytics");
    return "Warning shown, and gone after regenerating";
  });

  await step("E2E-14", "Demo user 2 has separate data and sees none of user 1", async () => {
    await button("Log out").click();
    await seen("You are logged out.");
    await login("demo2@test.com", "Demo1234");
    await seen("Welcome, Bilal Ahmed");
    await shot("14_demo2_dashboard");
    await open("Schedule");
    await seen("No schedule yet");
    await open("Tasks");
    await seen("of 52 tasks");
    return "52 tasks of their own, and no schedule although user 1 generated one";
  });

  await browser.close();
  const report = { run_at: new Date().toISOString(), browser: `Chromium ${browser.version()}`,
    page_errors: problems, results };
  fs.writeFileSync(path.join(ROOT, "docs/evidence/browser_results.json"), JSON.stringify(report, null, 2));
  const failed = results.filter((r) => r.status !== "Pass").length;
  console.log(`${results.length - failed} passed, ${failed} failed, ${problems.length} page errors`);
  process.exit(failed ? 1 : 0);
})();
