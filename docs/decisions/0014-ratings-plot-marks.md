# 0014: The ratings plot marks a team's move from its earlier games, only past its usual swings

**Status:** Accepted. **Decided:** 2026-12-12. Applies [0007](0007-trends-against-earlier-games.md) and [0008](0008-trend-baseline-and-noise.md) to teams.

## Context

The Last 10 view of the offense-vs-defense plot moved the logos but did not show where each team came from. Most moves over ten games are noise. A first version drew a line for every team past the noise test; even seven lines pulled the eye off the teams. The season average includes the last 10, so on 2026-12-12 the typical move measured against it (3.1 points) was little more than half the move against the games before them (5.4).

## Decision

- **A move gets a small mark on the logo; its line shows only on hover or highlight.**
- **The line starts at the earlier games**, the up to 20 before the last 10, not at the season spot. A team needs 5 of them.
- **A team is marked when offense, defense or net passes the noise test** (`trend_noise_z`), not net alone. On 2026-12-12 Memphis's offense was 11.6 worse and its defense 5.1 better: a big change that a net test misses.
- **Color is net's direction, gray under 2 points**, so a team that got better at one end and worse at the other does not read as improving.
- **The switch is not animated.** Logos would slide from the season spot while the lines start somewhere else.

## Consequences

- With three tests on 30 teams, a few marks on any day are luck. The copy says "past its usual swings", never that a team is improving.
- The axes fit the logos, not the earlier games, so a line that starts outside the plot is cut off at its edge. The tooltip has the numbers.
- The team Overview tiles still compare with the season by fixed cutoffs, so their change is smaller than the plot's. The per-game ratings to run the same test there now exist.
