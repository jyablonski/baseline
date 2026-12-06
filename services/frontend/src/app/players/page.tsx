"use client";

import { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";

import { InjuryPill } from "@/components/injuries/injury-list";
import { PlayerValuePlot } from "@/components/players/value-plot";
import { Checkbox } from "@/components/ui/checkbox";
import { EmptyState, ErrorState, LoadingState } from "@/components/query-state";
import { useDebounce } from "@/hooks/use-debounce";
import { useSeason } from "@/hooks/use-season";
import { api, queryErrorMessage } from "@/lib/api";
import { formatNumber, formatStat } from "@/lib/format";
import { playerHref, withSeason } from "@/lib/nav";
import { directoryTrendTag } from "@/lib/player-trends";
import type { PlayerDirectoryEntry, PlayerSort } from "@/lib/types";
import { cn } from "@/lib/utils";

const PAGE_SIZE = 10;

const SORT_OPTIONS: { value: PlayerSort; label: string }[] = [
  { value: "mvp", label: "MVP rank" },
  { value: "trend", label: "Trending" },
  { value: "name", label: "Name" },
];

// The five labels every current player carries; the odd hybrid ("Guard-Forward")
// shows under All only.
const POSITIONS = ["Point Guard", "Shooting Guard", "Small Forward", "Power Forward", "Center"];

const formatTsPct = (value: number | null | undefined) =>
  value == null ? "—" : `${(value * 100).toFixed(1)}%`;

// Stat columns, each sorting by its own value (highest first) on click.
const STAT_COLUMNS: {
  label: string;
  sort: PlayerSort;
  value: (player: PlayerDirectoryEntry) => string;
}[] = [
  { label: "GP", sort: "games", value: (player) => formatNumber(player.career_games_played) },
  { label: "MIN", sort: "mpg", value: (player) => formatStat(player.career_mpg) },
  { label: "PPG", sort: "ppg", value: (player) => formatStat(player.career_ppg) },
  { label: "RPG", sort: "rpg", value: (player) => formatStat(player.career_rpg) },
  { label: "APG", sort: "apg", value: (player) => formatStat(player.career_apg) },
  { label: "TS%", sort: "ts_pct", value: (player) => formatTsPct(player.career_ts_pct) },
];

export default function PlayersPage() {
  return (
    <Suspense fallback={<LoadingState label="Loading players…" />}>
      <PlayersDirectory />
    </Suspense>
  );
}

function PlayersDirectory() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { season, isLoading: seasonLoading } = useSeason();
  const [search, setSearch] = useState(() => searchParams.get("search") ?? "");
  const [teamId, setTeamId] = useState("");
  const [teamAbbreviation, setTeamAbbreviation] = useState("");
  const [position, setPosition] = useState("");
  const [sort, setSort] = useState<PlayerSort>("mvp");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [page, setPage] = useState(0);
  const debounced = useDebounce(search, 300);

  const togglePlayer = useCallback((playerId: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(playerId)) next.delete(playerId);
      else next.add(playerId);
      return next;
    });
  }, []);

  useEffect(() => {
    const next = debounced.trim();
    const current = searchParams.get("search") ?? "";
    if (next === current) return;
    const params = new URLSearchParams(searchParams.toString());
    if (next) params.set("search", next);
    else params.delete("search");
    router.replace(params.toString() ? `/players?${params}` : "/players");
  }, [debounced, router, searchParams]);

  // Whether anyone is trending up or down: until then the Trending sort is not
  // offered at all, as trends show nothing before a player qualifies.
  const trendingProbe = useQuery({
    queryKey: ["players-trending-probe", season],
    queryFn: () =>
      api.searchPlayers("", {
        season: season || undefined,
        played: true,
        sort: "trend",
        limit: 1,
      }),
    enabled: !seasonLoading,
  });
  const hasTrending = (trendingProbe.data?.meta.total ?? 0) > 0;
  // The header's count ignores the filters below it; the footer counts matches.
  const seasonCountQuery = useQuery({
    queryKey: ["players-season-count", season],
    queryFn: () => api.searchPlayers("", { season: season || undefined, played: true, limit: 1 }),
    enabled: !seasonLoading,
  });
  const seasonTotal = seasonCountQuery.data?.meta.total;
  const activeSort: PlayerSort = sort === "trend" && !hasTrending ? "mvp" : sort;
  const sortOptions = SORT_OPTIONS.filter((option) => option.value !== "trend" || hasTrending);

  const playersQuery = useQuery({
    queryKey: ["players", debounced, teamId, position, season, activeSort, page],
    queryFn: () =>
      api.searchPlayers(debounced.trim(), {
        team_id: teamId || undefined,
        position: position || undefined,
        season: season || undefined,
        // Only players with a game this season; slug lookups and the sitemap
        // still see everyone.
        played: true,
        sort: activeSort,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      }),
    // The MVP ladder follows the season, so wait for it instead of fetching twice.
    enabled: !seasonLoading,
  });
  const teamsQuery = useQuery({
    queryKey: ["teams"],
    queryFn: () => api.listTeams(),
  });

  const changeSort = (next: PlayerSort) => {
    setSort(next);
    setPage(0);
  };

  const players = playersQuery.data?.data ?? [];
  const teamOptions = [...(teamsQuery.data?.data ?? [])].sort((a, b) =>
    a.abbreviation.localeCompare(b.abbreviation)
  );
  // One team filter for both: the directory filters by id, the plot highlights
  // by abbreviation. Both are kept so a plot pick still shows while the teams
  // list is loading.
  const changeTeam = (next: { teamId: string; abbreviation: string }) => {
    setTeamId(next.teamId);
    setTeamAbbreviation(next.abbreviation);
    setPage(0);
  };
  const total = playersQuery.data?.meta.total ?? 0;
  const from = total === 0 ? 0 : page * PAGE_SIZE + 1;
  const to = Math.min(total, (page + 1) * PAGE_SIZE);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="type-page">Players</h1>
        <p className="mt-1 text-sm text-ink-2">
          {seasonTotal != null
            ? `${formatNumber(seasonTotal)} ${seasonTotal === 1 ? "player" : "players"} this season. `
            : null}
          Select two or more to compare them side by side.
        </p>
      </div>

      <PlayerValuePlot
        season={season}
        enabled={!seasonLoading}
        team={teamAbbreviation}
        onTeamChange={(abbreviation) =>
          changeTeam({
            teamId: teamOptions.find((team) => team.abbreviation === abbreviation)?.team_id ?? "",
            abbreviation,
          })
        }
      />

      <div className="flex flex-wrap items-center gap-3">
        <input
          value={search}
          onChange={(event) => {
            setSearch(event.target.value);
            setPage(0);
          }}
          placeholder="Search players"
          className={cn("field w-48", search.trim() && "field-query")}
        />
        {search.trim() ? (
          <span className="border border-border px-1.5 py-0.5 text-[11px] text-muted-foreground">
            fuzzy
          </span>
        ) : null}
        <select
          className={cn("field", teamId && "field-query")}
          aria-label="Team"
          value={teamId}
          onChange={(event) =>
            changeTeam({
              teamId: event.target.value,
              abbreviation:
                teamOptions.find((team) => team.team_id === event.target.value)?.abbreviation ?? "",
            })
          }
        >
          <option value="">Team All</option>
          {teamOptions.map((team) => (
            <option key={team.team_id} value={team.team_id}>
              {team.abbreviation}
            </option>
          ))}
        </select>
        <select
          className={cn("field", position && "field-query")}
          aria-label="Position"
          value={position}
          onChange={(event) => {
            setPosition(event.target.value);
            setPage(0);
          }}
        >
          <option value="">Position All</option>
          {POSITIONS.map((label) => (
            <option key={label} value={label}>
              {label}
            </option>
          ))}
        </select>
        <div className="flex border border-border" role="group" aria-label="Sort players">
          {sortOptions.map((option) => (
            <button
              key={option.value}
              type="button"
              aria-pressed={activeSort === option.value}
              onClick={() => changeSort(option.value)}
              className={cn("seg-btn", activeSort === option.value && "seg-btn-active")}
            >
              {option.label}
            </button>
          ))}
        </div>
        <div className="ml-auto flex items-center gap-3">
          {selected.size > 0 ? (
            <span className="text-sm text-muted-foreground">{selected.size} selected</span>
          ) : null}
          <button
            type="button"
            disabled={selected.size < 2}
            onClick={() =>
              router.push(withSeason(`/players/compare?ids=${[...selected].join(",")}`, season))
            }
            className="btn-fill"
          >
            Compare selected →
          </button>
        </div>
      </div>

      {playersQuery.isPending ? (
        <LoadingState label="Searching players…" />
      ) : playersQuery.isError ? (
        <ErrorState message={queryErrorMessage(playersQuery.error)} />
      ) : players.length === 0 ? (
        <EmptyState
          title={debounced ? "No players match" : "No players yet"}
          message={debounced ? "Try a different name." : "Nothing to show yet."}
        />
      ) : (
        <div className="space-y-2">
          <div className="overflow-x-auto">
            <table className="data-table">
              <thead>
                <tr>
                  <th className="w-8" />
                  <th className="text-right">#</th>
                  <th>Name</th>
                  <th>Team</th>
                  <th>Pos</th>
                  <SortHead sort="mvp" active={activeSort} onSort={changeSort}>
                    MVP
                  </SortHead>
                  {STAT_COLUMNS.map((column) => (
                    <SortHead
                      key={column.sort}
                      sort={column.sort}
                      active={activeSort}
                      onSort={changeSort}
                    >
                      {column.label}
                    </SortHead>
                  ))}
                </tr>
              </thead>
              <tbody>
                {players.map((player) => (
                  <tr
                    key={player.player_id}
                    className={selected.has(player.player_id) ? "bg-row-selected" : undefined}
                  >
                    <td>
                      <Checkbox
                        checked={selected.has(player.player_id)}
                        onCheckedChange={() => togglePlayer(player.player_id)}
                      />
                    </td>
                    <td className="tabular text-right text-muted-foreground">
                      {player.mvp_rank ?? "—"}
                    </td>
                    <td>
                      <span className="flex items-center gap-2">
                        <Link
                          href={playerHref(player.full_name)}
                          className="whitespace-nowrap text-primary hover:underline"
                        >
                          {player.full_name}
                        </Link>
                        {player.injury_status ? (
                          <InjuryPill status={player.injury_status} detail={player.injury_detail} />
                        ) : null}
                      </span>
                    </td>
                    <td className="font-semibold">{player.team_abbreviation ?? "—"}</td>
                    <td className="whitespace-nowrap">{player.position ?? "—"}</td>
                    <td className="tabular whitespace-nowrap text-right">
                      <TrendTag player={player} />
                      {formatStat(player.mvp_score)}
                    </td>
                    {STAT_COLUMNS.map((column) => (
                      <td key={column.sort} className="tabular text-right">
                        {column.value(player)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {total > 0 ? (
        <div className="flex items-center justify-between text-sm">
          <p className="text-muted-foreground">
            {from}–{to} of {formatNumber(total)} matches
          </p>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page === 0}
              onClick={() => setPage((current) => Math.max(0, current - 1))}
              className="btn-ghost"
            >
              ← Prev
            </button>
            <button
              type="button"
              disabled={to >= total}
              onClick={() => setPage((current) => current + 1)}
              className="btn-ghost"
            >
              Next →
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}

/** A column header that sorts by its stat, highest first. */
function SortHead({
  sort,
  active,
  onSort,
  children,
}: {
  sort: PlayerSort;
  active: PlayerSort;
  onSort: (sort: PlayerSort) => void;
  children: string;
}) {
  const isActive = active === sort;
  return (
    <th
      className="text-right"
      data-active={isActive ? "true" : undefined}
      aria-sort={isActive ? "descending" : "none"}
    >
      <button type="button" onClick={() => onSort(sort)} className="hover:text-primary">
        {children}
        {isActive ? <span className="ml-1">↓</span> : null}
      </button>
    </th>
  );
}

/** ▲ / ▼ for a player trending up or down; steady and unqualified players get nothing. */
function TrendTag({ player }: { player: PlayerDirectoryEntry }) {
  const tag = directoryTrendTag(player);
  if (!tag) return null;
  return (
    <span
      role="img"
      title={tag.title}
      aria-label={`${tag.label}. ${tag.title}`}
      className={cn("mr-1.5 text-xs", tag.direction === "up" ? "text-primary" : "text-destructive")}
    >
      {tag.direction === "up" ? "▲" : "▼"}
    </span>
  );
}
