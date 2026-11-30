/**
 * A stand-in for the FastAPI service, for the signed-in e2e specs.
 *
 * Those flows run through server actions, which call the API from the Next.js
 * server: the window.fetch mock the other specs use cannot reach them. This
 * keeps the same contract in memory (bearer tokens, the X-Baseline-User
 * header, quota, feature flags) so the browser, the session, the
 * server actions and the HTTP client are all exercised for real. The API's own
 * behaviour is covered against Postgres in services/api/tests.
 */
import { createServer } from "node:http";
import { randomUUID } from "node:crypto";

const PORT = Number(process.env.STUB_API_PORT ?? 8100);
const ACCOUNTS_TOKEN = process.env.ACCOUNTS_API_TOKEN;
const ADMIN_TOKEN = process.env.ADMIN_API_TOKEN;
const DAILY_LIMIT = 3;
const MAX_TURNS = 3;

const TEAMS = {
  GSW: "7bf8726a-a852-452d-b81f-14839127c5fb",
  LAL: "8cbd46d2-8092-4b1e-8b24-f31c7692cadd",
  MIA: "3cd9c269-597b-4eab-acb3-2d434f8b1280",
  MIL: "3cbdd44d-e2b2-458a-81cd-b3008d5ebb5b",
};

// The four teams the schedule uses, as GET /teams lists them.
const TEAM_ROWS = [
  ["GSW", "Golden State Warriors", "West", "Pacific"],
  ["LAL", "Los Angeles Lakers", "West", "Pacific"],
  ["MIA", "Miami Heat", "East", "Southeast"],
  ["MIL", "Milwaukee Bucks", "East", "Central"],
].map(([abbreviation, team_name, conference, division]) => ({
  team_id: TEAMS[abbreviation],
  abbreviation,
  team_name,
  conference,
  division,
}));

const GAMES = [
  {
    game_id: "00000000-0000-4000-8000-000000000401",
    season: "2025-26",
    game_date: "2099-10-22",
    start_time_et: "19:30:00",
    status: "Scheduled",
    home_team_id: TEAMS.GSW,
    away_team_id: TEAMS.LAL,
    home_team_abbreviation: "GSW",
    away_team_abbreviation: "LAL",
    home_team_name: "Golden State Warriors",
    away_team_name: "Los Angeles Lakers",
    arena: "Chase Center",
    home_moneyline: -150,
    away_moneyline: 130,
  },
  {
    // No odds posted: a pick is allowed, a stake is not.
    game_id: "00000000-0000-4000-8000-000000000402",
    season: "2025-26",
    game_date: "2099-10-22",
    start_time_et: "20:00:00",
    status: "Scheduled",
    home_team_id: TEAMS.MIA,
    away_team_id: TEAMS.MIL,
    home_team_abbreviation: "MIA",
    away_team_abbreviation: "MIL",
    home_team_name: "Miami Heat",
    away_team_name: "Milwaukee Bucks",
    arena: "Kaseya Center",
    home_moneyline: null,
    away_moneyline: null,
  },
];

// Server renders. Playwright points INTERNAL_API_URL at `/server` on this
// stub, so the reads a page makes on the Next.js server arrive here apart from
// the browser's. The specs that mock window.fetch can't reach the server, so
// anything not listed below answers 503: the page then renders unseeded and
// the browser loads it through their mock, the way it does when the API fails
// in production. The fixtures here exercise the server render itself, and use
// teams and players those mocks never open.
const SERVER_GAMES = new Map([
  [
    GAMES[0].game_id,
    {
      ...GAMES[0],
      home_team_nickname: "Warriors",
      away_team_nickname: "Lakers",
      national_tv: "ESPN",
      home_win_probability: 0.62,
      away_win_probability: 0.38,
      home_score: null,
      away_score: null,
      home_wins: 3,
      home_losses: 1,
      away_wins: 1,
      away_losses: 3,
      home_streak: null,
      home_last_10: null,
      away_streak: null,
      away_last_10: null,
      lead_highlight: null,
      lead_highlight_detail: null,
    },
  ],
]);
const MISSING_GAME_ID = "00000000-0000-4000-8000-000000000404";

const KINGS = {
  team_id: "00000000-0000-4000-8000-000000000501",
  abbreviation: "SAC",
  team_name: "Sacramento Kings",
  conference: "West",
  division: "Pacific",
};
// Golden State is listed so the mocked specs' slug resolves; its detail then
// answers 503 like any other team but the Kings.
const SERVER_TEAMS = [...TEAM_ROWS, KINGS];
const KINGS_DETAIL = {
  ...KINGS,
  season: "2025-26",
  wins: 12,
  losses: 9,
  arena_name: "Golden 1 Center",
  season_record: {
    team_id: KINGS.team_id,
    team_name: KINGS.team_name,
    wins: 12,
    losses: 9,
    win_pct: 0.571,
    games: 21,
  },
  standing: {
    season: "2025-26",
    season_type: "Regular Season",
    conference: "West",
    conference_rank: 6,
    wins: 12,
    losses: 9,
    games_back: 4,
    streak: "W2",
    last_10: "6-4",
  },
};

const SABONIS = {
  player_id: "00000000-0000-4000-8000-000000000601",
  full_name: "Domantas Sabonis",
  position: "C",
  team_abbreviation: "SAC",
  is_active: true,
  career_games_played: 21,
  career_ppg: 19.4,
  career_rpg: 13.1,
  career_apg: 6.2,
};
const SABONIS_DETAIL = {
  ...SABONIS,
  first_name: "Domantas",
  last_name: "Sabonis",
  team_id: KINGS.team_id,
  height: "6-10",
  weight: 240,
  birth_date: "1996-05-03",
  seasons_played: 1,
};

// Only resolved, never opened: the redirect to an accented address is the test.
const JOKIC = {
  player_id: "00000000-0000-4000-8000-000000000602",
  full_name: "Nikola Jokić",
  is_active: true,
};

const page = (data) => [200, { data, meta: { total: data.length, limit: 100, offset: 0 } }];

// The sitemap's lists: one final, and the server game as the one still to play.
const SITEMAP_FINAL = { game_id: "00000000-0000-4000-8000-000000000701", game_date: "2025-11-20" };
const SITEMAP_UPCOMING = [...SERVER_GAMES.values()].map(({ game_id, game_date }) => ({
  game_id,
  game_date,
}));

function serverApi(path, search) {
  if (path === "/seasons") return page([{ season: "2025-26" }]);
  if (path === "/teams") return page(SERVER_TEAMS);
  if (path === `/teams/${KINGS.team_id}`) return [200, { data: KINGS_DETAIL }];
  if (path === "/players") {
    // findPlayerBySlug searches the slug's last name.
    if (search.get("search") === "sabonis") return page([SABONIS]);
    if (search.get("search") === "nobody") return page([]);
    if (search.get("search") === "jokic") return page([JOKIC]);
    if (search.get("active") === "true" && !search.has("search")) return page([SABONIS]);
  }
  if (path === "/games") return page([SITEMAP_FINAL]);
  if (path === "/schedule") return page(SITEMAP_UPCOMING);
  if (path === `/players/${SABONIS.player_id}`) return [200, { data: SABONIS_DETAIL }];
  const gameId = path.match(/^\/games\/([^/]+)$/)?.[1];
  if (gameId && SERVER_GAMES.has(gameId)) return [200, { data: SERVER_GAMES.get(gameId) }];
  if (gameId === MISSING_GAME_ID) return [404, { detail: "Game not found" }];
  return [503, { detail: "Not served to the server render; the browser mock serves it." }];
}

const flags = new Map([
  ["chatbot", { enabled: true, description: "Signed-in chat at /chat.", updated_by: null }],
  ["picks", { enabled: true, description: "Signed-in game picks.", updated_by: null }],
  ["feedback", { enabled: true, description: "The public /feedback form.", updated_by: null }],
]);
// Reports from /feedback, newest last. The hourly limit is per client address.
const FEEDBACK_IP_LIMIT = 2;
const feedback = [];
function accountUser(userId, user) {
  return {
    user_id: userId,
    display_name: user.name,
    status: "active",
    timezone: user.timezone,
    created_at: "2026-10-03T12:00:00Z",
  };
}

/** user id -> { provider, subject, name, picks: Map<gameId, pick>, asked, blocked } */
const users = new Map();
const subjects = new Map();
/** Every /account request, so a spec can assert on what the server sent. */
const requests = [];

function userFor(id) {
  if (!users.has(id)) {
    users.set(id, {
      name: null,
      timezone: null,
      picks: new Map(),
      follows: [],
      asked: 0,
      blocked: false,
    });
  }
  return users.get(id);
}

/** The profile's follows in the account's order, named from TEAM_ROWS as the API names them from gold. */
function follows(user) {
  return user.follows.map((teamId) => {
    const team = TEAM_ROWS.find((row) => row.team_id === teamId);
    return {
      entity_type: "team",
      entity_id: teamId,
      name: team.team_name,
      abbreviation: team.abbreviation,
      created_at: "2026-11-01T00:00:00Z",
    };
  });
}

function sheet(user) {
  const picks = [...user.picks.values()];
  return {
    data: {
      summary: {
        wins: 0,
        losses: 0,
        pending: picks.length,
        net: 0,
        staked_open: picks.reduce((sum, pick) => sum + (pick.stake ?? 0), 0),
        vs_model: 0,
        model_games: 0,
        market_games: 0,
        expected_wins: 0,
        vs_market: 0,
      },
      picks,
    },
  };
}

function quota(user) {
  return {
    daily_limit: DAILY_LIMIT,
    remaining: Math.max(0, DAILY_LIMIT - user.asked),
    resets_at: "2099-10-23T04:00:00Z",
    max_turns: MAX_TURNS,
  };
}

function flagRows() {
  return [...flags.entries()].map(([flag_key, flag]) => ({
    flag_key,
    enabled: flag.enabled,
    description: flag.description,
    updated_at: "2099-10-22T12:00:00Z",
    updated_by: flag.updated_by,
  }));
}

const HEALTH = {
  pipeline: {
    enabled: true,
    season_active: true,
    season_start: null,
    season_end: null,
    scrape_mode: "daily",
    target_season: null,
    last_success_at: new Date().toISOString(),
    last_scrape_date: null,
    reason: null,
    updated_at: null,
    action_today: "daily",
    reddit_would_run: true,
    hours_since_success: 1,
    is_stale: false,
  },
  sources: [],
  freshness: [],
  dbt: {
    last_dbt_exit: 0,
    last_dbt_failed_nodes: null,
    last_dbt_run_at: new Date().toISOString(),
    last_dbt_run_id: 1,
    gold_tables: [],
    gold_table_count: 0,
  },
  ml: [],
  recent_runs: [],
  recent_runs_total: 0,
  jobs: [],
  diagnostics: {
    snapshot: null,
    database: {
      max_connections: 100,
      total_connections: 1,
      database_size_bytes: 1000,
      connections: [],
    },
  },
};

function bearer(request) {
  const header = request.headers.authorization ?? "";
  return header.startsWith("Bearer ") ? header.slice(7) : null;
}

async function readJson(request) {
  const chunks = [];
  for await (const chunk of request) chunks.push(chunk);
  if (chunks.length === 0) return {};
  try {
    return JSON.parse(Buffer.concat(chunks).toString());
  } catch {
    return {};
  }
}

function account(request, path, body) {
  if (bearer(request) !== ACCOUNTS_TOKEN) return [401, { detail: "Invalid credentials." }];
  requests.push({
    method: request.method,
    path,
    user: request.headers["x-baseline-user"] ?? null,
    body,
  });

  if (path === "/users" && request.method === "POST") {
    const key = `${body.provider}:${body.provider_subject}`;
    if (!subjects.has(key)) subjects.set(key, randomUUID());
    const userId = subjects.get(key);
    userFor(userId).name = body.display_name;
    return [200, { data: { user_id: userId, status: "active" } }];
  }

  const userId = request.headers["x-baseline-user"];
  if (!userId) return [400, { detail: "Missing or malformed user id." }];
  // Like the API: an id with no row behind it is not quietly created.
  if (!users.has(userId)) return [404, { detail: "Account not found." }];
  const user = userFor(userId);
  if (user.blocked) return [403, { detail: "This account has been blocked." }];

  if (path === "/me" && request.method === "GET") {
    return [
      200,
      { data: { user: accountUser(userId, user), chat: quota(user), follows: follows(user) } },
    ];
  }
  if (path === "/me/follows/team" && request.method === "PUT") {
    const ids = body.entity_ids ?? [];
    const same = ids.length === user.follows.length && ids.every((id) => user.follows.includes(id));
    if (!same) return [409, { detail: "The list of teams has changed. Reload and try again." }];
    user.follows = [...ids];
    return [200, { data: follows(user) }];
  }
  if (path.startsWith("/me/follows/team/")) {
    const teamId = path.slice("/me/follows/team/".length);
    if (!TEAM_ROWS.some((team) => team.team_id === teamId)) {
      return [404, { detail: "That team is not in the league." }];
    }
    // Following one already followed keeps its place, as the API does.
    if (request.method === "DELETE") user.follows = user.follows.filter((id) => id !== teamId);
    else if (!user.follows.includes(teamId)) user.follows.push(teamId);
    return [200, { data: follows(user) }];
  }
  if (path === "/me/timezone" && request.method === "PUT") {
    user.timezone = body.timezone;
    return [200, { data: accountUser(userId, user) }];
  }
  if (path === "/me" && request.method === "DELETE") {
    users.delete(userId);
    return [204, null];
  }

  if (path === "/chat" && request.method === "POST") {
    if (!flags.get("chatbot").enabled) return [503, { detail: "Chat is turned off right now." }];
    if (user.asked >= DAILY_LIMIT) {
      return [429, { detail: "You have used all of today's questions." }];
    }
    user.asked += 1;
    const question = body.messages.at(-1).content;
    const turns = body.messages.filter((message) => message.role === "user").length;
    return [
      200,
      {
        answer: `Answer ${turns}: ${question}`,
        data: [{ team_abbreviation: "OKC", wins: 60 }],
        source: "cube tool get_standings",
        backend: "rules",
        quota: quota(user),
      },
    ];
  }

  if (path.startsWith("/picks")) {
    if (!flags.get("picks").enabled) return [503, { detail: "Picks is turned off right now." }];
    if (path === "/picks" && request.method === "GET") return [200, sheet(user)];

    const gameId = decodeURIComponent(path.slice("/picks/".length));
    const game = GAMES.find((item) => item.game_id === gameId);
    if (!game) return [409, { detail: "That game is not on the schedule." }];
    if (request.method === "DELETE") {
      user.picks.delete(gameId);
      return [200, sheet(user)];
    }
    if (request.method === "PUT") {
      const home = body.picked_team_id === game.home_team_id;
      if (!home && body.picked_team_id !== game.away_team_id) {
        return [409, { detail: "That team is not playing in this game." }];
      }
      const moneyline = home ? game.home_moneyline : game.away_moneyline;
      const stake = body.stake ?? null;
      if (stake !== null && moneyline === null) {
        return [409, { detail: "No moneyline is posted for this game yet, so it takes no stake." }];
      }
      user.picks.set(gameId, {
        game_id: gameId,
        picked_team_id: body.picked_team_id,
        stake,
        moneyline,
        result: "pending",
        profit: null,
        model_correct: null,
        game_date: game.game_date,
        start_time_et: game.start_time_et,
        game_status: game.status,
        home_team_id: game.home_team_id,
        home_team_abbreviation: game.home_team_abbreviation,
        home_score: null,
        away_team_id: game.away_team_id,
        away_team_abbreviation: game.away_team_abbreviation,
        away_score: null,
        created_at: "2099-10-22T12:00:00Z",
        updated_at: "2099-10-22T12:00:00Z",
      });
      return [200, sheet(user)];
    }
  }
  return [404, { detail: "Not found." }];
}

let liveModel = "elo-v1";

function modelReview() {
  const row = (version, logloss) => ({
    season: "2026-27",
    model_name: "elo",
    model_version: version,
    is_champion: version === liveModel,
    n: 2,
    logloss,
    brier: 0.2,
    accuracy: 0.5,
    home_always_accuracy: 0.5,
    calibration_error: 0.1,
    market_n: 2,
    market_logloss: 0.6,
    market_brier: 0.2,
  });
  return {
    season: "2026-27",
    live_model_version: liveModel,
    serving_model_version: "elo-v1",
    models: ["elo-v1", "elo-v2"].map((version) => ({
      model_version: version,
      model_name: "elo",
      is_champion: version === liveModel,
      promoted_at: null,
      promoted_by: null,
    })),
    rows: [row("elo-v1", 0.62), row("elo-v2", 0.61)],
    games: [
      {
        game_id: "00000000-0000-4000-8000-000000000001",
        game_date: "2026-10-29",
        home_team_abbreviation: "POR",
        away_team_abbreviation: "MEM",
        home_won: false,
        market_wp: 0.4,
        predictions: { "elo-v1": 0.38, "elo-v2": 0.35 },
      },
    ],
  };
}

function admin(request, path, body) {
  if (bearer(request) !== ADMIN_TOKEN) return [401, { detail: "Invalid credentials." }];
  if (path === "/health") return [200, { data: HEALTH }];
  if (path === "/models") return [200, { data: modelReview() }];
  if (path === "/models/champion" && request.method === "PUT") {
    liveModel = body.model_version;
    return [
      200,
      {
        data: {
          model_version: liveModel,
          promoted_at: new Date().toISOString(),
          promoted_by: body.updated_by,
          rebuild_queued: Boolean(body.queue_rebuild),
        },
      },
    ];
  }
  if (path === "/feedback" && request.method === "GET") {
    const all = new URL(request.url, "http://stub").searchParams.get("include_resolved") === "true";
    const data = feedback
      .filter((report) => all || !report.resolved_at)
      .toReversed()
      .sort((left, right) => Number(Boolean(left.resolved_at)) - Number(Boolean(right.resolved_at)))
      .map(publicReport);
    return [200, { data, meta: { total: data.length, limit: 50, offset: 0 } }];
  }
  if (path.startsWith("/feedback/") && request.method === "PUT") {
    const report = feedback.find((row) => row.feedback_id === path.slice("/feedback/".length));
    if (!report) return [404, { detail: "Unknown report." }];
    report.resolved_at = body.resolved ? (report.resolved_at ?? new Date().toISOString()) : null;
    return [200, { data: publicReport(report) }];
  }
  if (path === "/flags" && request.method === "GET") return [200, flagRows()];
  if (path.startsWith("/flags/") && request.method === "PUT") {
    const flag = flags.get(decodeURIComponent(path.slice("/flags/".length)));
    if (!flag) return [404, { detail: "Unknown feature flag." }];
    flag.enabled = Boolean(body.enabled);
    flag.updated_by = body.updated_by;
    return [200, { data: flagRows().find((row) => flags.get(row.flag_key) === flag) }];
  }
  return [404, { detail: "Not found." }];
}

/** A report as the admin API returns it: never the address. */
function publicReport(report) {
  const shown = { ...report };
  delete shown.ip;
  return shown;
}

/** POST /feedback: the guards in the API's order, minus the daily cap. */
function sendFeedback(request, body) {
  if (bearer(request) !== ACCOUNTS_TOKEN) return [401, { detail: "Invalid credentials." }];
  if (!flags.get("feedback").enabled) return [503, { detail: "Feedback is turned off right now." }];
  if (body.website) return [201, { data: { received: true } }];
  const ip = request.headers["x-baseline-client-ip"];
  if (!ip) return [400, { detail: "Missing client address." }];
  if (feedback.filter((report) => report.ip === ip).length >= FEEDBACK_IP_LIMIT) {
    return [429, { detail: "That is a lot of feedback in one hour. Try again a little later." }];
  }
  feedback.push({
    feedback_id: randomUUID(),
    kind: body.kind,
    message: body.message,
    reply_email: body.reply_email ?? null,
    page_path: body.page_path ?? null,
    signed_in: Boolean(request.headers["x-baseline-user"]),
    created_at: new Date().toISOString(),
    resolved_at: null,
    ip,
  });
  return [201, { data: { received: true } }];
}

/** Test-only controls. The real API has nothing like them. */
function control(path, body) {
  if (path === "/reset") {
    for (const flag of flags.values()) Object.assign(flag, { enabled: true, updated_by: null });
    liveModel = "elo-v1";
    users.clear();
    subjects.clear();
    requests.length = 0;
    feedback.length = 0;
    return [200, { ok: true }];
  }
  if (path === "/requests") return [200, requests];
  if (path === "/feedback") return [200, feedback];
  if (path === "/seed") {
    userFor(body.user_id);
    return [200, { ok: true }];
  }
  if (path === "/block") {
    userFor(body.user_id).blocked = true;
    return [200, { ok: true }];
  }
  return [404, {}];
}

function publicApi(path) {
  if (path === "/features") {
    return [
      200,
      { data: Object.fromEntries([...flags].map(([key, flag]) => [key, flag.enabled])) },
    ];
  }
  if (path === "/status") {
    return [200, { data: { last_scraped_at: "2099-10-22T08:00:00Z", next_scrape_at: null } }];
  }
  if (path === "/seasons") {
    return [200, { data: [{ season: "2025-26" }], meta: { total: 1, limit: 1, offset: 0 } }];
  }
  if (path === "/schedule/dates") {
    // One row per day, oldest first, the way the API counts them.
    const counts = new Map();
    for (const game of GAMES) counts.set(game.game_date, (counts.get(game.game_date) ?? 0) + 1);
    const data = [...counts]
      .sort(([left], [right]) => left.localeCompare(right))
      .map(([game_date, game_count]) => ({ game_date, season: "2025-26", game_count }));
    return [200, { data, meta: { total: data.length, limit: data.length, offset: 0 } }];
  }
  if (path === "/schedule") {
    return [200, { data: GAMES, meta: { total: GAMES.length, limit: 50, offset: 0 } }];
  }
  if (path === "/teams") {
    return [200, { data: TEAM_ROWS, meta: { total: TEAM_ROWS.length, limit: 30, offset: 0 } }];
  }
  // Single-object player reads the server-render spec's page makes from the browser.
  if (/^\/players\/[^/]+\/(trend|back-to-backs)$/.test(path)) return [200, { data: null }];
  const team = TEAM_ROWS.find((row) => path === `/teams/${row.team_id}`);
  if (team) return [200, { data: team }];
  if (path === "/query") {
    return [200, { answer: "Rules answer.", data: [], sql: null }];
  }
  return [200, { data: [], meta: { total: 0, limit: 0, offset: 0 } }];
}

const server = createServer(async (request, response) => {
  // The browser reads the public endpoints from another origin (the Next dev
  // server), as it does from the Tilt stack.
  response.setHeader("Access-Control-Allow-Origin", "*");
  response.setHeader("Access-Control-Allow-Headers", "*");
  response.setHeader("Access-Control-Allow-Methods", "*");
  if (request.method === "OPTIONS") {
    response.writeHead(204).end();
    return;
  }

  const { pathname, searchParams } = new URL(request.url, "http://stub");
  const body = await readJson(request);
  let result;
  if (pathname.startsWith("/__stub")) {
    result = control(pathname.slice("/__stub".length), body);
  } else if (pathname.startsWith("/server/api/v1")) {
    result = serverApi(pathname.slice("/server/api/v1".length), searchParams);
  } else if (pathname.startsWith("/api/v1/account")) {
    result = account(request, pathname.slice("/api/v1/account".length), body);
  } else if (pathname === "/api/v1/feedback" && request.method === "POST") {
    result = sendFeedback(request, body);
  } else if (pathname.startsWith("/api/v1/admin")) {
    result = admin(request, pathname.slice("/api/v1/admin".length), body);
  } else if (pathname.startsWith("/api/v1")) {
    result = publicApi(pathname.slice("/api/v1".length));
  } else {
    result = [200, { status: "ok" }];
  }

  const [status, payload] = result;
  if (payload === null) {
    response.writeHead(status).end();
    return;
  }
  response.writeHead(status, { "Content-Type": "application/json" });
  response.end(JSON.stringify(payload));
});

server.listen(PORT, "127.0.0.1", () => {
  console.log(`stub api listening on ${PORT}`);
});
