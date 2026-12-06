import type {
  BackToBackStats,
  BoxScoreRow,
  SocialComment,
  SocialEntity,
  SocialFacet,
  SocialFanbase,
  SocialLeader,
  SocialPost,
  SocialPostDetail,
  SocialSummary,
  SocialWindowParams,
  ListSocialPostsParams,
  FeatureFlags,
  GameLogEntry,
  GameLogParams,
  ClosestGame,
  GameCollapse,
  GameDate,
  GameDay,
  LargestMarginGame,
  GameUpset,
  Transaction,
  GameFlow,
  HeadToHeadComparison,
  LeagueGame,
  ListGamesParams,
  GameDetail,
  GameInjury,
  ListScheduleParams,
  PlayByPlayEvent,
  ScheduledGame,
  ListStandingsParams,
  ListTeamsParams,
  NlpClarify,
  NlpEntity,
  NlpQueryResponse,
  PaginatedResponse,
  PlayerComparison,
  PlayerDetail,
  PlayerDirectoryEntry,
  PlayerInjury,
  PlayerSeasonStats,
  PlayerSummary,
  PlayerTrend,
  PlayerValue,
  RosterPlayer,
  CalibrationBucket,
  LiveModelWeights,
  PredictionGame,
  PredictionScorecard,
  SearchPlayersParams,
  SeasonInfo,
  StandingRow,
  TeamDetail,
  TeamGame,
  TeamGamesParams,
  TeamRecord,
  TeamSeasonGame,
  TeamStatSplit,
  TeamRecordParams,
  TeamSummary,
  WarehouseStatus,
} from "@/lib/types";
import { foldSlug, slugifyName } from "@/lib/nav";

/**
 * The browser calls the public origin. A server render goes straight to the
 * api container when INTERNAL_API_URL is set, rather than out through Caddy
 * and the public hostname and back in.
 */
function apiBase() {
  if (typeof window === "undefined" && process.env.INTERNAL_API_URL) {
    return process.env.INTERNAL_API_URL;
  }
  return process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
}

export class ApiClientError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
  }
}

function buildQuery(params: Record<string, string | number | boolean | undefined>) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === "") continue;
    search.set(key, String(value));
  }
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

/** The filters every Season notables list takes: one season, either side's team, a page. */
type NotablesParams = { season?: string; team?: string; limit?: number; offset?: number };

function notablesQuery(params: NotablesParams, extra: Record<string, string | undefined> = {}) {
  return buildQuery({
    season: params.season,
    ...extra,
    team: params.team,
    limit: params.limit,
    offset: params.offset,
  });
}

async function fetchApi<T>(path: string, options?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${apiBase()}${path}`, {
      ...options,
      signal: options?.signal ?? AbortSignal.timeout(15_000),
      headers: {
        "Content-Type": "application/json",
        ...options?.headers,
      },
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "TimeoutError") {
      throw new ApiClientError("The request timed out. Try again in a moment.", 0);
    }
    throw new ApiClientError("Unable to load data. Try again in a moment.", 0);
  }

  if (!res.ok) {
    let detail = `API error: ${res.status}`;
    try {
      const body = (await res.json()) as { detail?: unknown };
      if (typeof body.detail === "string") {
        detail = body.detail;
      } else if (body.detail != null) {
        detail = JSON.stringify(body.detail);
      }
    } catch {
      /* ignore parse errors */
    }
    throw new ApiClientError(detail, res.status);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return (await res.json()) as T;
}

function emptyMeta(length = 0) {
  return { total: length, limit: length, offset: 0 };
}

function asPaginated<T>(json: unknown): PaginatedResponse<T> {
  if (Array.isArray(json)) {
    return { data: json as T[], meta: emptyMeta(json.length) };
  }

  if (json && typeof json === "object" && "data" in json) {
    const payload = json as { data: unknown; meta?: Partial<PaginatedResponse<T>["meta"]> };
    const rows = Array.isArray(payload.data)
      ? (payload.data as T[])
      : payload.data == null
        ? []
        : [payload.data as T];
    return {
      data: rows,
      meta: {
        total: payload.meta?.total ?? rows.length,
        limit: payload.meta?.limit ?? rows.length,
        offset: payload.meta?.offset ?? 0,
      },
    };
  }

  return { data: [], meta: emptyMeta() };
}

function asData<T>(json: unknown): T {
  if (json && typeof json === "object" && "data" in json) {
    return (json as { data: T }).data;
  }
  return json as T;
}

function asSeasons(json: unknown): PaginatedResponse<SeasonInfo> {
  const page = asPaginated<string | SeasonInfo>(json);
  const data = page.data.map((item) => (typeof item === "string" ? { season: item } : item));
  return { data, meta: page.meta };
}

const NLP_ENTITY_KINDS = new Set<string>([
  "team",
  "opponent",
  "player",
  "city",
  "location",
  "topic",
] satisfies NlpEntity["kind"][]);

function isNlpEntity(value: unknown): value is NlpEntity {
  if (!value || typeof value !== "object") return false;
  const { kind, label } = value as Record<string, unknown>;
  return typeof kind === "string" && NLP_ENTITY_KINDS.has(kind) && typeof label === "string";
}

function asNlpResponse(json: unknown): NlpQueryResponse {
  if (!json || typeof json !== "object") {
    return { answer: "No answer returned." };
  }

  const obj = json as Record<string, unknown>;
  if (typeof obj.answer === "string") {
    return {
      answer: obj.answer,
      data: Array.isArray(obj.data) ? (obj.data as Record<string, unknown>[]) : null,
      sql: typeof obj.sql === "string" ? obj.sql : null,
      entities: Array.isArray(obj.entities) ? obj.entities.filter(isNlpEntity) : [],
      follow_ups: Array.isArray(obj.follow_ups)
        ? obj.follow_ups.filter((item): item is string => typeof item === "string")
        : [],
      clarify: obj.clarify && typeof obj.clarify === "object" ? (obj.clarify as NlpClarify) : null,
      show_data: obj.show_data !== false,
      highlight_row: typeof obj.highlight_row === "number" ? obj.highlight_row : null,
      value: typeof obj.value === "string" && obj.value ? obj.value : null,
    };
  }

  if (obj.data && typeof obj.data === "object" && "answer" in obj.data) {
    return asNlpResponse(obj.data);
  }

  return { answer: "No answer returned.", data: null, sql: null };
}

export function queryErrorMessage(error: unknown): string {
  if (error instanceof ApiClientError) {
    return error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Something went wrong. Try again in a moment.";
}

async function searchPlayers(
  search = "",
  params: Omit<SearchPlayersParams, "search"> = {},
  init?: RequestInit
) {
  return asPaginated<PlayerDirectoryEntry>(
    await fetchApi(
      `/api/v1/players${buildQuery({
        search,
        active: params.active,
        team_id: params.team_id,
        season: params.season,
        sort: params.sort,
        position: params.position,
        played: params.played,
        limit: params.limit,
        offset: params.offset,
      })}`,
      init
    )
  );
}

async function findPlayerBySlug(slug: string, init?: RequestInit) {
  const normalizedSlug = slugifyName(slug);
  // Unaccented spellings match too; the API search already folds accents.
  const target = foldSlug(normalizedSlug);
  const suffixes = new Set(["jr", "sr", "ii", "iii", "iv"]);
  const searchTokens = normalizedSlug
    .split("-")
    .filter((token) => token.length > 1 && !suffixes.has(token));
  const search = searchTokens.at(-1) ?? normalizedSlug.replaceAll("-", " ");
  if (!search) return null;

  const pageSize = 100;
  let offset = 0;
  let match: PlayerSummary | null = null;
  while (true) {
    const page = await searchPlayers(search, { sort: "name", limit: pageSize, offset }, init);
    for (const player of page.data) {
      if (foldSlug(slugifyName(player.full_name)) !== target) continue;
      if (match && match.player_id !== player.player_id) {
        throw new ApiClientError("This player name matches multiple players.", 409);
      }
      match = player;
    }

    const nextOffset = page.meta.offset + page.meta.limit;
    if (page.data.length === 0 || nextOffset >= page.meta.total) return match;
    offset = nextOffset;
  }
}

export const api = {
  getGameBoxScore: async (gameId: string) =>
    asPaginated<BoxScoreRow>(await fetchApi(`/api/v1/games/${gameId}/box-score`)),

  getSocialSummary: async (params: SocialWindowParams = {}) =>
    asData<SocialSummary>(await fetchApi(`/api/v1/social/summary${buildQuery({ ...params })}`)),

  listSocialPosts: async (params: ListSocialPostsParams = {}) =>
    asPaginated<SocialPost>(await fetchApi(`/api/v1/social/posts${buildQuery({ ...params })}`)),

  getSocialPost: async (id: string) =>
    asData<SocialPostDetail>(await fetchApi(`/api/v1/social/posts/${id}`)),

  listSocialPostComments: async (id: string) =>
    asPaginated<SocialComment>(await fetchApi(`/api/v1/social/posts/${id}/comments`)),

  listSocialEntities: async (
    entityType: "player" | "team",
    params: SocialWindowParams & { limit?: number } = {}
  ) =>
    asPaginated<SocialEntity>(
      await fetchApi(`/api/v1/social/entities${buildQuery({ entity_type: entityType, ...params })}`)
    ),

  listSocialFanbases: async (
    params: SocialWindowParams & { scope?: string; limit?: number } = {}
  ) =>
    asPaginated<SocialFanbase>(
      await fetchApi(`/api/v1/social/fanbases${buildQuery({ ...params })}`)
    ),

  listSocialFacets: async (params: SocialWindowParams = {}) =>
    asPaginated<SocialFacet>(await fetchApi(`/api/v1/social/facets${buildQuery({ ...params })}`)),

  listSocialBoard: async (
    board: "tags" | "sources",
    params: SocialWindowParams & { limit?: number } = {}
  ) =>
    asPaginated<SocialLeader>(
      await fetchApi(`/api/v1/social/${board}${buildQuery({ ...params })}`)
    ),

  searchPlayers,
  findPlayerBySlug,

  listPlayerValue: async (season?: string) =>
    asPaginated<PlayerValue>(await fetchApi(`/api/v1/players/value${buildQuery({ season })}`)),

  getPlayer: async (id: string, init?: RequestInit) =>
    asData<PlayerDetail>(await fetchApi(`/api/v1/players/${id}`, init)),

  getPlayerGameLog: async (id: string, params: GameLogParams = {}) =>
    asPaginated<GameLogEntry>(
      await fetchApi(
        `/api/v1/players/${id}/game-log${buildQuery({
          season: params.season,
          is_back_to_back: params.is_back_to_back,
          sort: params.sort,
          order: params.order,
          limit: params.limit,
          offset: params.offset,
        })}`
      )
    ),

  getPlayerBackToBacks: async (id: string, season?: string) =>
    asData<BackToBackStats>(
      await fetchApi(`/api/v1/players/${id}/back-to-backs${buildQuery({ season })}`)
    ),

  /** Null until the player has enough games for a trend. */
  getPlayerTrend: async (id: string) =>
    asData<PlayerTrend | null>(await fetchApi(`/api/v1/players/${id}/trend`)),

  comparePlayers: async (ids: string[], stat?: string, season?: string) =>
    asPaginated<PlayerComparison>(
      await fetchApi(
        `/api/v1/players/compare${buildQuery({
          ids: ids.join(","),
          stat,
          season,
        })}`
      )
    ),

  comparePlayersHeadToHead: async (ids: string[]) =>
    asData<HeadToHeadComparison>(
      await fetchApi(
        `/api/v1/players/compare/head-to-head${buildQuery({
          ids: ids.join(","),
        })}`
      )
    ),

  listTeams: async (params: ListTeamsParams = {}, init?: RequestInit) =>
    asPaginated<TeamSummary>(
      await fetchApi(`/api/v1/teams${buildQuery({ season: params.season })}`, init)
    ),

  getTeam: async (id: string, params: { season?: string } = {}, init?: RequestInit) =>
    asData<TeamDetail>(
      await fetchApi(`/api/v1/teams/${id}${buildQuery({ season: params.season })}`, init)
    ),

  getTeamGames: async (id: string, params: TeamGamesParams = {}) =>
    asPaginated<TeamGame>(
      await fetchApi(
        `/api/v1/teams/${id}/games${buildQuery({
          season: params.season,
          opponent_team_id: params.opponent_team_id,
          location: params.location,
          since_season: params.since_season,
          arena_city: params.arena_city,
          season_type: params.season_type,
          limit: params.limit,
          offset: params.offset,
        })}`
      )
    ),

  getTeamSeasonGames: async (id: string, params: { season?: string } = {}) =>
    asPaginated<TeamSeasonGame>(
      await fetchApi(`/api/v1/teams/${id}/season-games${buildQuery({ season: params.season })}`)
    ),

  getTeamStats: async (id: string) =>
    asPaginated<TeamStatSplit>(await fetchApi(`/api/v1/teams/${id}/stats`)),

  getTeamRoster: async (id: string) =>
    asPaginated<RosterPlayer>(await fetchApi(`/api/v1/teams/${id}/roster`)),

  getTeamTrends: async (id: string) =>
    asPaginated<PlayerTrend>(await fetchApi(`/api/v1/teams/${id}/trends`)),

  getTeamRecord: async (id: string, params: TeamRecordParams = {}) =>
    asData<TeamRecord>(
      await fetchApi(
        `/api/v1/teams/${id}/record${buildQuery({
          opponent_team_id: params.opponent_team_id,
          location: params.location,
          since_season: params.since_season,
          season: params.season,
          arena_city: params.arena_city,
          season_type: params.season_type,
        })}`
      )
    ),

  listStandings: async (params: ListStandingsParams = {}) =>
    asPaginated<StandingRow>(
      await fetchApi(
        `/api/v1/standings${buildQuery({
          season: params.season,
          conference: params.conference,
        })}`
      )
    ),

  listSeasons: async (init?: RequestInit) => asSeasons(await fetchApi("/api/v1/seasons", init)),

  getPlayerSeasonStats: async (id: string) =>
    asPaginated<PlayerSeasonStats>(await fetchApi(`/api/v1/players/${id}/season-stats`)),

  getStatus: async () => asData<WarehouseStatus>(await fetchApi("/api/v1/status")),

  getFeatures: async () => asData<FeatureFlags>(await fetchApi("/api/v1/features")),

  listGames: async (params: ListGamesParams = {}, init?: RequestInit) =>
    asPaginated<LeagueGame>(
      await fetchApi(
        `/api/v1/games${buildQuery({
          season: params.season,
          season_type: params.season_type,
          game_date: params.game_date,
          limit: params.limit ?? 10,
          offset: params.offset,
        })}`,
        init
      )
    ),

  listGameDates: async (params: { season?: string } = {}) =>
    asPaginated<GameDate>(
      await fetchApi(`/api/v1/games/dates${buildQuery({ season: params.season })}`)
    ),

  /** Dates from `from` to `to` (inclusive, at most 31 days) that have games, counted by state. */
  listGameDays: async (params: { from: string; to: string }) =>
    asPaginated<GameDay>(
      await fetchApi(`/api/v1/games/days${buildQuery({ from: params.from, to: params.to })}`)
    ),

  /** Every date with a game still to play from `from_date` (API default: today), oldest first. */
  listScheduleDates: async (params: { season?: string; from_date?: string } = {}) =>
    asPaginated<GameDate>(
      await fetchApi(
        `/api/v1/schedule/dates${buildQuery({ season: params.season, from_date: params.from_date })}`
      )
    ),

  listSchedule: async (params: ListScheduleParams = {}, init?: RequestInit) =>
    asPaginated<ScheduledGame>(
      await fetchApi(
        `/api/v1/schedule${buildQuery({
          season: params.season,
          status: params.status,
          from_date: params.from_date,
          team_id: params.team_id,
          opponent_team_id: params.opponent_team_id,
          location: params.location,
          arena_city: params.arena_city,
          limit: params.limit ?? 50,
          offset: params.offset,
        })}`,
        init
      )
    ),

  getPredictionScorecard: async (params: { season?: string } = {}) =>
    asData<PredictionScorecard>(
      await fetchApi(`/api/v1/predictions/scorecard${buildQuery({ season: params.season })}`)
    ),

  getLiveModelWeights: async () =>
    asData<LiveModelWeights | null>(await fetchApi("/api/v1/predictions/weights")),

  getPredictionCalibration: async () =>
    asData<CalibrationBucket[]>(await fetchApi("/api/v1/predictions/calibration")),

  listPredictionGames: async (params: { team?: string; limit?: number; offset?: number } = {}) =>
    asPaginated<PredictionGame>(await fetchApi(`/api/v1/predictions/games${buildQuery(params)}`)),

  listBiggestCollapses: async (params: NotablesParams = {}) =>
    asPaginated<GameCollapse>(await fetchApi(`/api/v1/games/collapses${notablesQuery(params)}`)),

  listClosestGames: async (params: NotablesParams = {}) =>
    asPaginated<ClosestGame>(await fetchApi(`/api/v1/games/closest${notablesQuery(params)}`)),

  listLargestMargins: async (params: NotablesParams = {}) =>
    asPaginated<LargestMarginGame>(
      await fetchApi(`/api/v1/games/largest-margins${notablesQuery(params)}`)
    ),

  listUpsets: async (params: NotablesParams & { season_type?: string } = {}) =>
    asPaginated<GameUpset>(
      await fetchApi(
        `/api/v1/games/upsets${notablesQuery(params, { season_type: params.season_type })}`
      )
    ),

  listTransactions: async (
    params: { team_abbreviation?: string; player_id?: string; limit?: number; offset?: number } = {}
  ) =>
    asPaginated<Transaction>(
      await fetchApi(
        `/api/v1/transactions${buildQuery({
          team_abbreviation: params.team_abbreviation,
          player_id: params.player_id,
          limit: params.limit,
          offset: params.offset,
        })}`
      )
    ),

  getGamePlayByPlay: async (gameId: string) =>
    asPaginated<PlayByPlayEvent>(await fetchApi(`/api/v1/games/${gameId}/play-by-play`)),

  getGame: async (gameId: string, init?: RequestInit) =>
    asData<GameDetail>(await fetchApi(`/api/v1/games/${gameId}`, init)),

  getGameInjuries: async (gameId: string) =>
    asPaginated<GameInjury>(await fetchApi(`/api/v1/games/${gameId}/injuries`)),

  listInjuries: async (params: { team_id?: string; notable?: boolean } = {}) =>
    asPaginated<PlayerInjury>(
      await fetchApi(
        `/api/v1/injuries${buildQuery({ team_id: params.team_id, notable: params.notable })}`
      )
    ),

  getGameFlow: async (gameId: string) =>
    asData<GameFlow>(await fetchApi(`/api/v1/games/${gameId}/flow`)),

  queryNlp: async (question: string, season?: string) => {
    let res: Response;
    try {
      res = await fetch(`${apiBase()}/api/v1/query`, {
        method: "POST",
        signal: AbortSignal.timeout(15_000),
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          ...(season ? { season } : {}),
        }),
      });
    } catch (error) {
      if (error instanceof DOMException && error.name === "TimeoutError") {
        throw new ApiClientError("The request timed out. Try again in a moment.", 0);
      }
      throw new ApiClientError("Unable to load data. Try again in a moment.", 0);
    }

    if (!res.ok) {
      let detail = `API error: ${res.status}`;
      try {
        const body = (await res.json()) as { detail?: unknown };
        if (typeof body.detail === "string") {
          detail = body.detail;
        }
      } catch {
        /* ignore */
      }
      throw new ApiClientError(detail, res.status);
    }

    return asNlpResponse(await res.json());
  },
};
