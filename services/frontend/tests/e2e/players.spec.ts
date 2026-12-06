import { expect, test } from "@playwright/test";

import { SITE_URL } from "../../src/lib/site";

import {
  API_FAILURE_DETAIL,
  expectCleanHydration,
  expectPreviewImage,
  expectNo2010Range,
  lastApiCall,
  mockApi,
  waitForApiCall,
} from "./helpers";

test("players directory to profile shows remaining-contract snapshot and B2B", async ({ page }) => {
  await mockApi(page);
  await page.goto("/players");
  await expect(page.getByRole("heading", { name: "Players" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Kawhi Leonard" }).first()).toBeVisible();
  await expectNo2010Range(page);

  await page.getByRole("link", { name: "Kawhi Leonard" }).first().click();
  await expect(page.getByRole("heading", { name: "Kawhi Leonard" })).toBeVisible();
  await expect(page.getByText("Back-to-back splits", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Remaining contract" })).toBeVisible();
  await expect(page.getByText(/Basketball-Reference remaining-year snapshot/)).toBeVisible();
  await expect(page.getByText(/Unmatched names show/)).toHaveCount(0);

  const trend = page.getByTestId("player-trend");
  await expect(trend.getByRole("heading", { name: "Form" })).toBeVisible();
  await expect(trend).toContainText("Trending up");
  await expect(trend.getByTestId("trend-tile").nth(1)).toContainText("Points");
  await expect(trend.getByTestId("trend-tile").nth(1)).toContainText("+5.7");
  await trend.getByText("All stats").click();
  await expect(trend.getByRole("row", { name: /^REB/ })).toContainText("steady");
});

test("players directory tags who is trending and sorts by it", async ({ page }) => {
  await mockApi(page);
  await page.goto("/players");
  const curry = page.getByRole("row").filter({ hasText: "Stephen Curry" });
  await expect(curry.getByRole("img", { name: /^Trending up\. Last 10: 28\.1/ })).toBeVisible();
  await expect(curry).toContainText("64.1%");
  await expect(curry.getByTestId("injury-pill")).toContainText("Out");

  await page
    .getByRole("group", { name: "Sort players" })
    .getByRole("button", { name: "Trending" })
    .click();
  // The page itself, not the one-row probe that decides whether Trending shows.
  await expect
    .poll(async () => (await lastApiCall(page, "limit=10")) ?? "")
    .toMatch(/sort=trend.*played=true/);
});

test("players directory can compare two selected names", async ({ page }) => {
  await mockApi(page);
  await page.goto("/players");
  await page.getByRole("row").filter({ hasText: "Kawhi Leonard" }).getByRole("checkbox").click();
  await page.getByRole("row").filter({ hasText: "Stephen Curry" }).getByRole("checkbox").click();
  await page.getByRole("button", { name: "Compare selected →" }).click();
  await expect(page).toHaveURL(/\/players\/compare/);
  await expect(page.getByRole("link", { name: "Kawhi Leonard" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Stephen Curry" })).toBeVisible();
});

test("players directory empty warehouse", async ({ page }) => {
  await mockApi(page, { empty: true });
  await page.goto("/players");
  await expect(page.getByText("No players yet")).toBeVisible();
});

test("player game log keeps the PBP link in the last column", async ({ page }) => {
  await mockApi(page);
  await page.goto("/players");
  await page.getByRole("link", { name: "Kawhi Leonard" }).first().click();
  await expect(page).toHaveURL(/\/players\//);

  const log = page
    .getByRole("table")
    .filter({ has: page.getByRole("columnheader", { name: "PBP" }) });
  const headers = log.getByRole("columnheader");
  await expect(headers.last()).toHaveText("PBP");
  await expect(headers.first()).toContainText("Date");
});

test("players search debounces into the URL and sends a fuzzy query", async ({ page }) => {
  await mockApi(page);
  await page.goto("/players");
  await expect(page.getByRole("link", { name: "Kawhi Leonard" }).first()).toBeVisible();

  await page.getByPlaceholder("Search players").fill("kawh");
  // The badge only shows for a non-blank query, so it proves the state landed.
  await expect(page.getByText("fuzzy", { exact: true })).toBeVisible();
  await expect(page).toHaveURL(/[?&]search=kawh/);
  const searched = await waitForApiCall(page, "search=kawh");
  expect(searched.some((url) => url.includes("/players"))).toBe(true);
});

test("players team filter narrows the request to one team", async ({ page }) => {
  await mockApi(page);
  await page.goto("/players");
  await expect(page.getByRole("link", { name: "Stephen Curry" }).first()).toBeVisible();

  // The directory's own team filter, not the plot's highlight menu above it.
  await page.locator("select").filter({ hasText: "Team All" }).selectOption("1610612744");
  const filtered = await waitForApiCall(page, "team_id=1610612744");
  expect(filtered.some((url) => url.includes("/players"))).toBe(true);
});

test("players pagination reports the match range and pins Prev on page one", async ({ page }) => {
  await mockApi(page);
  await page.goto("/players");
  await expect(page.getByText("1–2 of 2 matches")).toBeVisible();
  // Both buttons are dead ends on a single page of results.
  await expect(page.getByRole("button", { name: "← Prev" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Next →" })).toBeDisabled();
});

test("players directory ranks by MVP by default and can sort by name", async ({ page }) => {
  await mockApi(page);
  await page.goto("/players");
  await waitForApiCall(page, "sort=mvp");
  await expect(page.getByRole("columnheader", { name: "MVP" })).toBeVisible();
  await expect(page.getByRole("row").filter({ hasText: "Stephen Curry" })).toContainText("24.9");

  await page
    .getByRole("group", { name: "Sort players" })
    .getByRole("button", { name: "Name" })
    .click();
  await waitForApiCall(page, "sort=name");
});

test("players directory surfaces the API failure instead of an empty table", async ({ page }) => {
  await mockApi(page, { fail: true });
  await page.goto("/players");
  // Both the plot and the directory report it.
  await expect(page.getByText(API_FAILURE_DETAIL)).toHaveCount(2);
  await expect(page.getByText("No players yet")).toHaveCount(0);
});

test("players page plots production vs salary and highlights a picked team", async ({ page }) => {
  await mockApi(page);
  await page.goto("/players");
  await expect(page.getByRole("heading", { name: "Production vs Salary" })).toBeVisible();
  // Folded to a summary line until asked for, so the directory leads the page.
  await expect(page.getByText("2 MVP candidates · 1 undervalued · 1 overpaid")).toBeVisible();
  await page.getByRole("button", { name: /Show chart/ }).click();
  // Candidates are named on the plot without being asked for.
  await expect(page.locator("svg text", { hasText: "Jokic" })).toBeVisible();
  await expect(page.locator("svg text", { hasText: "Wing" })).toHaveCount(0);
  // Legend entries carry their counts: one bargain and one overpay in the fixture.
  await expect(page.getByText(/^Undervalued\s*1$/)).toBeVisible();
  await expect(page.getByText(/^Overpaid\s*1$/)).toBeVisible();

  // "How it's scored" opens the steps and the colour rules inline.
  await page.getByRole("button", { name: /How it's scored/ }).click();
  await expect(page.getByText("How MVP score works")).toBeVisible();

  // The dashed lines say what they are, and nobody is ringed until picked.
  await expect(page.locator("svg text", { hasText: /^Median salary \$/ })).toBeVisible();
  await expect(page.locator("svg text", { hasText: /^Median MVP score / })).toBeVisible();
  await expect(page.getByTestId("pick-ring")).toHaveCount(0);

  await page.getByLabel("Highlight a team").selectOption("LAL");
  await expect(page.getByRole("list", { name: "Highlighted" })).toContainText("LAL");
  await expect(page.getByTestId("pick-ring").first()).toBeVisible();
  // Now the picked team is named instead.
  await expect(page.locator("svg text", { hasText: "Wing" })).toBeVisible();
  await expect(page.locator("svg text", { hasText: "Jokic" })).toHaveCount(0);

  await page.getByRole("button", { name: "Clear" }).click();
  await expect(page.locator("svg text", { hasText: "Jokic" })).toBeVisible();
  // The directory table is still below the plot.
  await expect(page.getByPlaceholder("Search players")).toBeVisible();
});

test("typing in the player highlight box does not redraw the plot", async ({ page }) => {
  await mockApi(page);
  await page.goto("/players");
  await page.getByRole("button", { name: /Show chart/ }).click();
  await expect(page.locator("svg text", { hasText: "Jokic" })).toBeVisible();

  // Count every change inside the chart while a partial name is typed. Redrawing
  // hundreds of dots per keystroke is what made this box lag.
  await page.evaluate(() => {
    const chart = document.querySelector(".recharts-wrapper") as Element;
    const state = window as unknown as { __PLOT_MUTATIONS__: number };
    state.__PLOT_MUTATIONS__ = 0;
    new MutationObserver((records) => {
      state.__PLOT_MUTATIONS__ += records.length;
    }).observe(chart, { subtree: true, childList: true, attributes: true, characterData: true });
  });
  await page.getByLabel("Highlight a player").pressSequentially("Bargain Gu");
  await expect(page.getByLabel("Highlight a player")).toHaveValue("Bargain Gu");
  const whileTyping = await page.evaluate(
    () => (window as unknown as { __PLOT_MUTATIONS__: number }).__PLOT_MUTATIONS__
  );
  expect(whileTyping).toBe(0);

  // Finishing the name does change the plot: that player is now the labelled one.
  await page.getByLabel("Highlight a player").pressSequentially("ard");
  await expect(page.locator("svg text", { hasText: "Guard" })).toBeVisible();
  await expect(page.getByLabel("Highlight a player")).toHaveValue("");
});

// Served to the server render by tests/e2e/stub-api.mjs (no browser mock here).
const SABONIS = "/players/domantas-sabonis";

test("a player page arrives as HTML with its own title, description and content", async ({
  request,
}) => {
  const response = await request.get(SABONIS);
  expect(response.status()).toBe(200);
  const html = await response.text();
  expect(html).toContain("<title>Domantas Sabonis — Baseline</title>");
  expect(html).toContain(
    '<meta name="description" content="SAC · 19.4 PTS, 13.1 REB, 6.2 AST in 21 games this season. Game log, trends and contract."/>'
  );
  expect(html).toContain(`<link rel="canonical" href="${SITE_URL}${SABONIS}"/>`);
  expect(html).toContain(">Domantas Sabonis</h1>");
  expect(html).not.toContain("Loading player…");
});

test("a loosely spelled player slug redirects to the canonical one", async ({ request }) => {
  const response = await request.get("/players/Domantas-Sabonis?season=2025-26", {
    maxRedirects: 0,
  });
  expect(response.status()).toBe(308);
  expect(response.headers().location).toBe(`${SABONIS}?season=2025-26`);
});

test("a plain spelling of an accented name redirects to the accented address", async ({
  request,
}) => {
  const response = await request.get("/players/nikola-jokic?tab=log", { maxRedirects: 0 });
  expect(response.status()).toBe(308);
  // Percent-encoded: a raw "ć" is not a valid Location header.
  expect(response.headers().location).toBe("/players/nikola-joki%C4%87?tab=log");
});

test("a missing player is a real 404", async ({ page }) => {
  const response = await page.goto("/players/nobody");
  expect(response?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "404 — Page not found" })).toBeVisible();
});

test("the server-rendered player page hydrates without a mismatch", async ({ page }) => {
  await expectCleanHydration(page, SABONIS, "Domantas Sabonis");
});

test("a player page has its own preview image", async ({ request }) => {
  await expectPreviewImage(request, SABONIS);
});
