import { expect, test } from "@playwright/test";

import { SITE_URL } from "../../src/lib/site";

import {
  API_FAILURE_DETAIL,
  expectCleanHydration,
  expectPreviewImage,
  expectNo2010Range,
  mockApi,
} from "./helpers";

test("teams directory to profile walks the team tabs", async ({ page }) => {
  await mockApi(page);
  await page.goto("/teams");
  await expect(page).toHaveTitle("Teams — Baseline");
  await expect(page.getByRole("heading", { name: "Teams" })).toBeVisible();
  await expect(page.getByText(/Records shown for/)).toHaveCount(0);
  await expect(page.getByText(/30 clubs/)).toHaveCount(0);
  await expect(page.getByRole("link", { name: "GSW" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Offense vs defense" })).toBeVisible();
  await expectNo2010Range(page);

  await page.getByRole("link", { name: "GSW" }).click();
  await expect(page.getByRole("heading", { name: "Golden State Warriors" })).toBeVisible();
  const tabs = page.getByRole("navigation", { name: "Team sections" });
  await expect(tabs.getByRole("link", { name: "Overview" })).toHaveAttribute(
    "aria-current",
    "page"
  );
  await expect(tabs.getByLabel("1 out")).toBeVisible();
  await expect(page.getByTestId("team-ratings")).toContainText("Net rating");
  await expect(page.getByTestId("team-ratings")).toContainText("+9.8");
  await expect(page.getByTestId("injury-row")).toContainText("Out · Ankle");
  const trending = page.getByTestId("team-trends");
  await expect(trending.getByRole("heading", { name: "Who's trending" })).toBeVisible();
  await expect(trending.getByTestId("trend-up")).toContainText("Stephen Curry");
  await expect(trending.getByTestId("trend-up")).toContainText("Points 29.8 · was 24.1");

  await tabs.getByRole("link", { name: "Stats" }).click();
  await expect(page).toHaveURL(/tab=stats/);
  await expect(page.getByRole("row", { name: /Offensive rebound %/ })).toContainText("34.8%");
  await page.getByRole("button", { name: "Last 10" }).click();
  await expect(page.getByText(/· 10 games/)).toBeVisible();

  await tabs.getByRole("link", { name: /Roster/ }).click();
  const curry = page.getByTestId("roster-row");
  await expect(curry).toContainText("Stephen Curry");
  await expect(curry).toContainText("62.0%");
  await expect(curry).toContainText("20.4 · #9");
  await expect(curry).toContainText("Out · Ankle");

  await tabs.getByRole("link", { name: "Cap" }).click();
  await expect(page.getByText("Cap position").first()).toBeVisible();

  await tabs.getByRole("link", { name: "Moves" }).click();
  const moves = page.getByRole("region", { name: "Recent moves" });
  await expect(moves.getByText("Signed", { exact: true })).toBeVisible();
  await expect(moves.getByRole("link", { name: "Stephen Curry" })).toHaveAttribute(
    "href",
    "/players/stephen-curry"
  );
});

test("standings carry net rating", async ({ page }) => {
  await mockApi(page);
  await page.goto("/teams");
  const west = page.getByRole("region", { name: "Western Conference" });
  await expect(west.getByRole("columnheader", { name: "Net" })).toBeVisible();
  const gsw = west.getByRole("row", { name: /GSW/ });
  await expect(gsw.getByRole("cell", { name: "+9.8", exact: true })).toBeVisible();
});

test("teams page ranks both conferences without a 2010-11 range", async ({ page }) => {
  await mockApi(page);
  await page.goto("/teams");
  await expect(page.getByRole("heading", { name: "Teams", level: 1 })).toBeVisible();
  await expect(page.getByText("Eastern Conference")).toBeVisible();
  await expect(page.getByText("Western Conference")).toBeVisible();
  await expect(page.getByRole("link", { name: "CHI" })).toBeVisible();
  await expect(page.getByRole("link", { name: "GSW" })).toBeVisible();
  await expectNo2010Range(page);
});

test("teams directory empty warehouse", async ({ page }) => {
  await mockApi(page, { empty: true });
  await page.goto("/teams");
  await expect(page.getByText("No standings yet")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Offense vs defense" })).toHaveCount(0);
});

test("teams page plots each team as a bare logo marker", async ({ page }) => {
  await mockApi(page);
  await page.goto("/teams");

  const scatter = page.locator("section[aria-labelledby='team-ratings-heading']");
  await expect(scatter).toBeVisible();
  await expect(scatter.getByText("Good on both ends")).toBeVisible();
  await expect(scatter.getByText(/^League avg/)).toHaveCount(2);
  // Markers are the logo image alone until a team is highlighted.
  await expect(scatter.locator("image")).toHaveCount(3);
  await expect(scatter.locator("circle")).toHaveCount(0);
  const picker = scatter.getByRole("combobox", { name: "Highlight" });
  await picker.selectOption({ index: 1 });
  await expect(scatter.locator("circle")).toHaveCount(1);

  // GSW has been better lately: its logo moves right and up on the switch.
  const gsw = scatter.locator("a[href='/teams/golden-state-warriors'] image");
  const season = await gsw.boundingBox();
  await scatter.getByRole("button", { name: "Last 10" }).click();
  await expect(scatter.getByText(/each team's last 10/)).toBeVisible();
  const lastTen = await gsw.boundingBox();
  expect(lastTen!.x).toBeGreaterThan(season!.x);
  expect(lastTen!.y).toBeLessThan(season!.y);
  // GSW and BOS moved past their usual swings; a line shows only for a team picked or hovered.
  await expect(scatter.locator("[data-mark]")).toHaveCount(2);
  await picker.selectOption({ index: 0 });
  await expect(scatter.locator("[data-tail]")).toHaveCount(0);
  await gsw.hover();
  await expect(scatter.getByRole("row", { name: /^Net \+11\.3 .*14\.7 better$/ })).toBeVisible();
  await expect(scatter.locator("[data-tail='better']")).toHaveCount(1);
  // The tooltip leaves the line's start in view.
  const start = (await scatter.locator("[data-tail='better'] circle").boundingBox())!;
  const tip = (await scatter.locator(".recharts-tooltip-wrapper").boundingBox())!;
  const startHidden =
    start.x + start.width > tip.x &&
    start.x < tip.x + tip.width &&
    start.y + start.height > tip.y &&
    start.y < tip.y + tip.height;
  expect(startHidden).toBe(false);
  await scatter.locator("a[href='/teams/miami-heat'] image").hover();
  await expect(scatter.locator("[data-tail='steady']")).toHaveCount(1);
});

test("teams directory surfaces the API failure instead of an empty grid", async ({ page }) => {
  await mockApi(page, { fail: true });
  await page.goto("/teams");
  await expect(page.getByText(API_FAILURE_DETAIL).first()).toBeVisible();
});

test("teams page lists streak and last-ten columns for both conferences", async ({ page }) => {
  await mockApi(page);
  await page.goto("/teams");
  await expect(page.getByRole("columnheader", { name: "Strk" }).first()).toBeVisible();
  await expect(page.getByRole("cell", { name: "W5", exact: true })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "L10" }).first()).toBeVisible();
  await expect(page.getByRole("cell", { name: "8-2", exact: true })).toBeVisible();
  await expectNo2010Range(page);
});

test("team schedule tab is a season calendar whose games link to their pages", async ({ page }) => {
  await mockApi(page);
  await page.goto("/teams/golden-state-warriors?tab=schedule");
  const calendar = page.getByTestId("season-calendar");
  await expect(calendar.getByRole("heading", { name: "April 2026" })).toBeVisible();

  const win = calendar.getByRole("link", { name: /Apr 10, 2026, at CHI, won 112–104/ });
  await expect(win).toBeVisible();
  await expect(calendar.getByRole("link", { name: /Apr 11, 2026, vs LAL/ })).toContainText("B2B");

  await win.click();
  await expect(page).toHaveURL(/\/games\/0022400001/);
});

test("team profile shows the calendar on a phone too", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await mockApi(page);
  await page.goto("/teams/golden-state-warriors?tab=schedule");
  await expect(page.getByTestId("season-calendar")).toBeVisible();
});

// Served to the server render by tests/e2e/stub-api.mjs (no browser mock here).
const KINGS = "/teams/sacramento-kings";

test("a team page arrives as HTML with its own title, description and content", async ({
  request,
}) => {
  const response = await request.get(KINGS);
  expect(response.status()).toBe(200);
  const html = await response.text();
  expect(html).toContain("<title>Sacramento Kings — Baseline</title>");
  expect(html).toContain(
    '<meta name="description" content="12–9, 6th in the West. Schedule, roster, ratings and cap sheet."/>'
  );
  expect(html).toContain(`<link rel="canonical" href="${SITE_URL}${KINGS}"/>`);
  expect(html).toContain(">Sacramento Kings</h1>");
  expect(html).not.toContain("Loading team…");
});

test("a team tab names itself and keeps the tab in its canonical address", async ({ request }) => {
  const html = await (await request.get(`${KINGS}?tab=roster&season=2025-26`)).text();
  expect(html).toContain("<title>Sacramento Kings — Roster — Baseline</title>");
  expect(html).toContain(`<link rel="canonical" href="${SITE_URL}${KINGS}?tab=roster"/>`);
});

test("an abbreviation redirects to the team's full-name address, keeping the query", async ({
  request,
}) => {
  const response = await request.get("/teams/sac?tab=roster", { maxRedirects: 0 });
  expect(response.status()).toBe(308);
  expect(response.headers().location).toBe(`${KINGS}?tab=roster`);
});

test("a missing team is a real 404", async ({ page }) => {
  const response = await page.goto("/teams/seattle-supersonics");
  expect(response?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "404 — Page not found" })).toBeVisible();
});

test("the server-rendered team page hydrates without a mismatch", async ({ page }) => {
  await expectCleanHydration(page, KINGS, "Sacramento Kings");
});

test("a team page has its own preview image", async ({ request }) => {
  await expectPreviewImage(request, KINGS);
});

test("the sitemap lists every team, active player and game", async ({ request }) => {
  const response = await request.get("/sitemap.xml");
  expect(response.status()).toBe(200);
  const xml = await response.text();
  for (const path of ["/about", KINGS, "/players/domantas-sabonis"]) {
    expect(xml).toContain(`<loc>${SITE_URL}${path}</loc>`);
  }
  // A final carries its date; a game still to play carries none.
  expect(xml).toContain(
    `<loc>${SITE_URL}/games/00000000-0000-4000-8000-000000000701</loc>\n<lastmod>2025-11-20</lastmod>`
  );
  expect(xml).toContain(
    `<loc>${SITE_URL}/games/00000000-0000-4000-8000-000000000401</loc>\n</url>`
  );
});
