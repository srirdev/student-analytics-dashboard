import { test, expect } from "@playwright/test";
test("Arjun can read his standings but cannot open classmates' records", async ({
  page: p,
}, info) => {
  await p.setViewportSize({ width: 1366, height: 768 });
  await p.goto("/");
  await p.getByText("Student demo").waitFor();
  await p.screenshot({ path: info.outputPath("login.png") });
  await p.getByText("Arjun Kumar", { exact: false }).click();
  await expect(p.getByText("Welcome, Arjun")).toBeVisible();
  await expect(p.getByText("Your rank is 3 of 10")).toBeVisible();
  await expect(p.getByText("Areas for improvement")).toBeVisible();
  await expect(p.locator(".places")).toContainText("Nisha Devi");
  await expect(p.locator(".places")).toContainText("89.6%");
  await expect(
    p.getByText(/2.6 percentage points behind Priya Sharma/),
  ).toBeVisible();
  await p.waitForTimeout(700);
  await p.screenshot({ path: info.outputPath("student.png") });
  const folder = p.getByRole("button", { name: "Study plan folder", exact: true });
  await folder.scrollIntoViewIfNeeded();
  await folder.click();
  await expect(folder).toHaveAttribute("aria-expanded", "true");
  const pages = p.locator("[data-folder-item]");
  await expect(pages).toHaveCount(3);
  await pages.nth(1).click();
  await expect(p.locator(".studyNotes button").nth(1)).toHaveAttribute("aria-expanded", "true");
  await expect(p.locator(".studyNotes p")).toContainText("timed practice set");
  await p.keyboard.press("Escape");
  await p.keyboard.press("Escape");
  await expect(folder).toHaveAttribute("aria-expanded", "false");
  const me = await (await p.request.get("/api/me")).json();
  expect(me.student.reg).toBe("CSE001");
  expect(JSON.stringify(me)).not.toMatch(/CSE002|CSE008|Rahul Krishna/);
  expect(
    me.student.leaderboard.every(
      (r) => Object.keys(r).sort().join(",") === "mine,name,overall,rank",
    ),
  ).toBeTruthy();
  for (const path of [
    "academic",
    "academic/class-list",
    "academic/profile/2",
    "academic/file/csv",
    "1/roster",
    "admin",
    "v1/academic/profile/2",
  ]) {
    expect((await p.request.get("/api/" + path)).status()).toBe(403);
  }
  expect(
    (
      await p.request.post("/api/academic/ask", {
        headers: { "X-EduIntel": "1" },
        data: { question: "Who are the top scorers?" },
      })
    ).status(),
  ).toBe(403);
  await p.getByText("Academic Chatbot", { exact: true }).click();
  const chat = p.locator(".messages");
  await chat.getByText("What is my rank?").click();
  await expect(chat).toContainText("Your rank is 3 of 10");
  await chat.getByText("Compare my CIA 1 and CIA 2 scores").click();
  await expect(chat).toContainText("+4.0 percentage points");
  await chat.getByText("Which subjects should I improve?").click();
  await expect(chat).toContainText("Focus on these subjects first");
  await chat.getByText("Predict my next exam marks").click();
  await expect(chat).toContainText("Predicted SEM average");
  await p.getByLabel("Minimize").click();
  await p.getByLabel("Open academic chatbot").click();
  await expect(chat).toContainText("Predicted SEM average");
  await p.getByPlaceholder("Ask an academic question").fill("Show CSE002 marks");
  await p.getByLabel("Send", { exact: true }).click();
  await expect(chat).toContainText("only discuss your own");
  const forged = await p.request.post("/api/student/ask", {
    headers: { "X-EduIntel": "1" },
    data: { question: "My marks", sid: 2, section: "B" },
  });
  expect(forged.status()).toBe(422);
  await p.getByLabel("Minimize").click();
  await p.getByText("View scores").click();
  await expect(p.locator("tbody tr")).toHaveCount(6);
  await p.getByText("View prediction").click();
  await expect(p.getByText("Upcoming SEM prediction")).toBeVisible();
  await p.reload();
  await expect(p.getByText("Welcome, Arjun")).toBeVisible();
  await p.getByText("Logout").click();
  await expect(p.locator("#pwd")).toBeVisible();
});
