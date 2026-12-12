import { describe, expect, it } from "vitest";

import { placeBesideLine } from "@/lib/tooltip-placement";

const chart = { width: 1200, height: 500 };
const tooltip = { width: 340, height: 200 };
const gap = 26;

function place(marker: { x: number; y: number }, lineStart: { x: number; y: number }) {
  return placeBesideLine({ marker, lineStart, tooltip, chart, gap });
}

describe("placeBesideLine", () => {
  it("sits below when the line runs up and to the right", () => {
    expect(place({ x: 300, y: 200 }, { x: 500, y: 100 })).toEqual({ x: 326, y: 226 });
  });

  it("moves above when the line runs down and to the right", () => {
    expect(place({ x: 300, y: 250 }, { x: 500, y: 400 })).toEqual({ x: 326, y: 24 });
  });

  it("goes to the other side when the bottom edge would push it onto the line", () => {
    // Near the bottom, with the line up and to the right through both right-hand spots.
    const spot = place({ x: 600, y: 440 }, { x: 760, y: 300 });
    expect(spot.x + tooltip.width).toBeLessThan(600);
  });

  it("stays inside a chart barely wider than itself, clear of the marker", () => {
    const spot = placeBesideLine({
      marker: { x: 180, y: 90 },
      lineStart: { x: 240, y: 60 },
      tooltip,
      chart: { width: 360, height: 360 },
      gap,
    });
    expect(spot.x).toBeGreaterThanOrEqual(0);
    expect(spot.x + tooltip.width).toBeLessThanOrEqual(360);
    expect(spot.y).toBe(116);
  });

  it("spills past the chart rather than cover the line when nothing inside is clear", () => {
    const spot = placeBesideLine({
      marker: { x: 180, y: 180 },
      lineStart: { x: 200, y: 260 },
      tooltip: { width: 340, height: 170 },
      chart: { width: 360, height: 320 },
      gap,
    });
    // Above the marker, since the line runs down.
    expect(spot).toEqual({ x: 10, y: -16 });
  });
});
