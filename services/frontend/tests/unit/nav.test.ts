import { describe, expect, it } from "vitest";

import {
  decodeRouteSlug,
  findTeamBySlug,
  isNavActive,
  PRIMARY_NAV,
  resolveSeason,
  foldSlug,
  slugifyName,
  toSearchParams,
  withQuery,
  withSeason,
} from "@/lib/nav";

describe("nav", () => {
  it("lists primary tabs including Ask", () => {
    expect(PRIMARY_NAV.map((item) => item.label)).toEqual([
      "Home",
      "Games",
      "Teams",
      "Players",
      "Social",
      "Ask",
    ]);
  });

  it("keeps profiles and compare under the Players tab", () => {
    expect(isNavActive("/players/202695", "/players")).toBe(true);
    expect(isNavActive("/players/compare", "/players")).toBe(true);
    expect(isNavActive("/", "/")).toBe(true);
    expect(isNavActive("/ask", "/ask")).toBe(true);
    expect(isNavActive("/teams/1", "/teams")).toBe(true);
    expect(isNavActive("/games/0022400001", "/games")).toBe(true);
    expect(isNavActive("/games", "/games")).toBe(true);
  });

  it("shows the requested season only when it is loaded, else the latest", () => {
    expect(resolveSeason("2025-26", ["2026-27", "2025-26"])).toBe("2025-26");
    expect(resolveSeason("2019-20", ["2026-27", "2025-26"])).toBe("2026-27");
    expect(resolveSeason("", ["2026-27"])).toBe("2026-27");
    expect(resolveSeason("2026-27", [])).toBe("2026-27");
  });

  it("turns a server page's searchParams into a query string a redirect keeps", () => {
    const params = toSearchParams({ tab: "roster", ids: ["a", "b"], empty: undefined });
    expect(params.toString()).toBe("tab=roster&ids=a&ids=b");
    expect(withQuery("/teams/golden-state-warriors", params)).toBe(
      "/teams/golden-state-warriors?tab=roster&ids=a&ids=b"
    );
    expect(withQuery("/teams/x", new URLSearchParams())).toBe("/teams/x");
  });

  it("finds a team by its name slug or abbreviation", () => {
    const teams = [
      { team_name: "Golden State Warriors", abbreviation: "GSW" },
      { team_name: "Philadelphia 76ers", abbreviation: "PHI" },
    ];
    expect(findTeamBySlug(teams, "golden-state-warriors")).toBe(teams[0]);
    expect(findTeamBySlug(teams, "Philadelphia-76ers")).toBe(teams[1]);
    expect(findTeamBySlug(teams, "phi")).toBe(teams[1]);
    expect(findTeamBySlug(teams, "seattle")).toBeUndefined();
  });

  it("decodes a route slug so an accented name still matches its player", () => {
    const fromRoute = decodeRouteSlug("nikola-joki%C4%87");
    expect(fromRoute).toBe("nikola-jokić");
    expect(slugifyName(fromRoute)).toBe(slugifyName("Nikola Jokić"));
    expect(decodeRouteSlug("stephen-curry")).toBe("stephen-curry");
    // Not a valid escape: left as written instead of throwing.
    expect(decodeRouteSlug("100%")).toBe("100%");
  });

  it("folds a slug's accents for matching a plain spelling", () => {
    expect(foldSlug(slugifyName("Nikola Jokić"))).toBe("nikola-jokic");
    expect(foldSlug(slugifyName("Luka Dončić"))).toBe("luka-doncic");
    expect(foldSlug("stephen-curry")).toBe("stephen-curry");
  });

  it("appends season to links", () => {
    expect(withSeason("/players", "2025-26")).toBe("/players?season=2025-26");
    expect(withSeason("/players?search=kawhi", "2025-26")).toBe(
      "/players?search=kawhi&season=2025-26"
    );
    expect(withSeason("/ask", "")).toBe("/ask");
  });
});
