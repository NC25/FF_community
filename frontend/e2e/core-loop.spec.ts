import { expect, test, type Page } from "@playwright/test";

/** PLAN.md Phase 3 "Done when": two users complete the core loop on a phone-sized screen. */

async function logIn(page: Page, username: string) {
  await page.getByRole("link", { name: "Log in" }).click();
  await page.getByRole("button", { name: new RegExp(username) }).click();
  await expect(page.getByRole("link", { name: `Your profile: ${username}` })).toBeVisible();
}

async function logOut(page: Page) {
  await page.getByRole("link", { name: /Your profile/ }).click();
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page.getByRole("link", { name: "Log in" })).toBeVisible();
}

test("ask → answer → upvote → pick best answer", async ({ page }) => {
  const title = `Puka Nacua or Ja'Marr Chase rest of season? (${Date.now()})`;

  // 1. waiver_wire_wizard asks a question, tagging a player.
  await page.goto("/");
  await logIn(page, "waiver_wire_wizard");
  await page.getByRole("link", { name: "Ask" }).click();
  await page.getByLabel("Question").fill(title);
  await page.getByLabel("Details").fill("Full PPR, need a WR1 for the playoffs.");
  await page.getByLabel("Search players").fill("puka");
  await page.getByRole("option", { name: /Puka Nacua/ }).click();
  await page.getByRole("button", { name: "#trade" }).click();
  await page.getByRole("button", { name: "Post question" }).click();
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
  await expect(page.locator(".chip", { hasText: "Puka Nacua" })).toBeVisible(); // the player tag
  const questionUrl = page.url();
  await logOut(page);

  // 2. ppr_prophet finds it in the feed and answers.
  await logIn(page, "ppr_prophet");
  await page.getByRole("tab", { name: "Unanswered" }).click();
  await page.getByRole("link", { name: title }).click();
  await page.getByLabel("Your answer").fill("Chase. His target share is elite.");
  await page.getByRole("button", { name: "Post answer" }).click();
  await expect(page.getByText("Chase. His target share is elite.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Pick as best answer" })).toHaveCount(0); // not the asker
  await logOut(page);

  // 3. The asker upvotes the answer and picks it as best.
  await logIn(page, "waiver_wire_wizard");
  await page.goto(questionUrl);
  const answer = page.getByRole("article", { name: "Answer" });
  await answer.getByRole("button", { name: "Upvote answer" }).click();
  await expect(answer.getByLabel("answer score")).toHaveText("1");
  await answer.getByRole("button", { name: "Pick as best answer" }).click();
  const best = page.getByRole("article", { name: "Best answer" });
  await expect(best.getByText("✓ Best answer")).toBeVisible();
  await expect(page.getByText("✓ Answered")).toBeVisible();

  // 4. The feed shows it answered, and fits the phone screen (no sideways scrolling).
  await page.getByRole("link", { name: "← Questions" }).click();
  const card = page.locator("article", { has: page.getByRole("link", { name: title }) });
  await expect(card.getByText("1 answer")).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
});
