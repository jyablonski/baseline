type Point = { x: number; y: number };
type Size = { width: number; height: number };

/** How many of the line's evenly spaced samples fall inside the box. */
function coveredSamples(box: Point & Size, from: Point, to: Point, samples = 40) {
  let covered = 0;
  for (let step = 0; step <= samples; step += 1) {
    const x = from.x + ((to.x - from.x) * step) / samples;
    const y = from.y + ((to.y - from.y) * step) / samples;
    if (x >= box.x && x <= box.x + box.width && y >= box.y && y <= box.y + box.height) covered += 1;
  }
  return covered;
}

/**
 * Top-left corner for a tooltip beside a marker, where it hides the least of a
 * line ending at that marker. Ties go to the right, then below. It stays inside
 * the chart unless every spot there hides something, as on a phone, where it is
 * nearly as wide as the plot: then it goes past the line's far end, over the edge.
 */
export function placeBesideLine({
  marker,
  lineStart,
  tooltip,
  chart,
  gap,
}: {
  marker: Point;
  lineStart: Point;
  tooltip: Size;
  chart: Size;
  /** Clear space from the marker's center. */
  gap: number;
}): Point {
  const right = marker.x + gap;
  const left = marker.x - gap - tooltip.width;
  const below = marker.y + gap;
  const above = marker.y - gap - tooltip.height;
  const midX = marker.x - tooltip.width / 2;
  const midY = marker.y - tooltip.height / 2;
  const spots: Point[] = [
    { x: right, y: below },
    { x: right, y: above },
    { x: right, y: midY },
    { x: left, y: below },
    { x: left, y: above },
    { x: left, y: midY },
    { x: midX, y: below },
    { x: midX, y: above },
  ];
  const clamp = (value: number, max: number) => Math.min(Math.max(value, 0), Math.max(max, 0));
  let best: Point = spots[0];
  let bestCost = Infinity;
  for (const spot of spots) {
    const x = clamp(spot.x, chart.width - tooltip.width);
    const y = clamp(spot.y, chart.height - tooltip.height);
    const hidesMarker =
      marker.x > x - gap / 2 &&
      marker.x < x + tooltip.width + gap / 2 &&
      marker.y > y - gap / 2 &&
      marker.y < y + tooltip.height + gap / 2;
    // Hiding the marker outweighs hiding the whole line.
    const cost = coveredSamples({ x, y, ...tooltip }, lineStart, marker) + (hidesMarker ? 1000 : 0);
    if (cost < bestCost) {
      best = { x, y };
      bestCost = cost;
    }
  }
  if (bestCost > 0) {
    const pastTop = Math.min(marker.y - gap, lineStart.y - gap / 2) - tooltip.height;
    const pastBottom = Math.max(marker.y + gap, lineStart.y + gap / 2);
    const overTop = Math.max(-pastTop, 0);
    const overBottom = Math.max(pastBottom + tooltip.height - chart.height, 0);
    return {
      x: clamp(midX, chart.width - tooltip.width),
      y: overBottom <= overTop ? pastBottom : pastTop,
    };
  }
  return best;
}
