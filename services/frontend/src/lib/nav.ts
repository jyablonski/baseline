export const PRIMARY_NAV = [
  { href: "/", label: "Home" },
  { href: "/games", label: "Games" },
  { href: "/teams", label: "Teams" },
  { href: "/players", label: "Players" },
  { href: "/social", label: "Social" },
  { href: "/ask", label: "Ask" },
] as const;

/**
 * The primary tabs for this visitor. Ask and Chat share one slot: Chat when
 * the chatbot is available, the rules-based Ask otherwise. Never both.
 */
export function primaryNav(chatbot: boolean) {
  return PRIMARY_NAV.map((item) =>
    item.href === "/ask" && chatbot ? { href: "/chat", label: "Chat" } : item
  );
}

export function isNavActive(pathname: string, href: string) {
  if (href === "/") return pathname === "/";
  if (href === "/players") return pathname === "/players" || pathname.startsWith("/players/");
  if (href === "/teams") return pathname === "/teams" || pathname.startsWith("/teams/");
  if (href === "/games") return pathname === "/games" || pathname.startsWith("/games/");
  return pathname === href || pathname.startsWith(`${href}/`);
}

/**
 * The season a page shows: the one asked for in `?season=` when it is loaded,
 * else the latest. Shared by `useSeason` and the server renders, which must
 * agree or the data they seed lands under a different query key.
 */
export function resolveSeason(requested: string, seasons: string[]) {
  return requested && seasons.includes(requested) ? requested : (seasons[0] ?? requested);
}

export function withSeason(href: string, season: string) {
  if (!season) return href;
  const [path, existing] = href.split("?");
  const params = new URLSearchParams(existing);
  params.set("season", season);
  return `${path}?${params.toString()}`;
}

export function slugifyName(name: string) {
  return name
    .normalize("NFC")
    .toLowerCase()
    .replace(/[.'’]/gu, "")
    .replace(/[^\p{L}\p{N}]+/gu, "-")
    .replace(/^-|-$/g, "");
}

/**
 * A slug with its accents dropped ("nikola-jokić" → "nikola-jokic"), for
 * matching what someone typed. Addresses keep the accents; this only lets the
 * plain spelling find the player and redirect there.
 */
export function foldSlug(slug: string) {
  return slug.normalize("NFD").replace(/\p{M}/gu, "").normalize("NFC");
}

/**
 * A dynamic segment as typed, not as sent. `useParams` hands back the
 * percent-encoded form, so "nikola-jokić" arrives as "nikola-joki%C4%87" and
 * would slugify into something no player matches.
 */
export function decodeRouteSlug(slug: string) {
  try {
    return decodeURIComponent(slug);
  } catch {
    // A stray "%" that is not an escape: use it as written.
    return slug;
  }
}

export function playerHref(name: string) {
  return `/players/${slugifyName(name)}`;
}

export function teamHref(name: string) {
  return `/teams/${slugifyName(name)}`;
}

/** The team a /teams/ slug names: its full name ("golden-state-warriors") or abbreviation ("gsw"). */
export function findTeamBySlug<T extends { team_name: string; abbreviation: string }>(
  teams: T[],
  slug: string
): T | undefined {
  const target = slugifyName(slug);
  return teams.find(
    (team) => slugifyName(team.team_name) === target || slugifyName(team.abbreviation) === target
  );
}

/** A server page's `searchParams` as URLSearchParams; a repeated key keeps every value. */
export function toSearchParams(query: Record<string, string | string[] | undefined>) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    for (const item of Array.isArray(value) ? value : value == null ? [] : [value]) {
      params.append(key, item);
    }
  }
  return params;
}

/** `path` with the query string a redirect should carry over. */
export function withQuery(path: string, params: URLSearchParams) {
  const query = params.toString();
  return query ? `${path}?${query}` : path;
}
