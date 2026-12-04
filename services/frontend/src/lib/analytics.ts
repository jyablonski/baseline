/**
 * Visitor analytics: self-hosted, cookieless Umami (docs/features/analytics.md).
 *
 * Off unless the build sets NEXT_PUBLIC_UMAMI_WEBSITE_ID, so local, CI and e2e
 * builds send nothing. Event data must never carry an id, a name or anything a
 * visitor typed: whoever reads the dashboard sees it, and it is kept for good.
 */

/** Must match TRACKER_SCRIPT_NAME on the umami service in docker-compose.prod.yml. */
export const UMAMI_SCRIPT_URL = "https://stats.jyablonski.dev/s.js";

/** The only host whose visits count; a local build pointed at prod never does. */
export const UMAMI_DOMAINS = "baseline.jyablonski.dev";

export function umamiWebsiteId(): string | undefined {
  return process.env.NEXT_PUBLIC_UMAMI_WEBSITE_ID || undefined;
}

/** Every custom event, so the dashboard and the code agree on the names. */
export type AnalyticsEvent =
  | "pick_saved"
  | "pick_removed"
  | "chat_asked"
  | "ask_asked"
  | "team_followed"
  | "team_unfollowed"
  | "feedback_sent"
  | "signed_in";

type EventData = Record<string, string | number | boolean>;

type Umami = { track: (event: string, data?: EventData) => void };

declare global {
  interface Window {
    umami?: Umami;
  }
}

// Events raised before the script has loaded (the sign-in event fires on the
// first render after the OAuth redirect) wait here until flushQueuedEvents.
// Capped so a blocked script cannot grow it without bound.
const MAX_QUEUED = 20;
let queued: [AnalyticsEvent, EventData | undefined][] = [];

export function track(event: AnalyticsEvent, data?: EventData): void {
  if (typeof window === "undefined" || !umamiWebsiteId()) return;
  if (window.umami) {
    window.umami.track(event, data);
  } else if (queued.length < MAX_QUEUED) {
    queued.push([event, data]);
  }
}

/** Called once the tracker script has loaded. */
export function flushQueuedEvents(): void {
  const umami = typeof window === "undefined" ? undefined : window.umami;
  if (!umami) return;
  const pending = queued;
  queued = [];
  for (const [event, data] of pending) umami.track(event, data);
}

/** Query param that marks the first page after a completed OAuth sign-in. */
export const SIGNED_IN_PARAM = "signed_in";

const SIGN_IN_PROVIDERS = ["github", "google"] as const;

export type SignInProvider = (typeof SIGN_IN_PROVIDERS)[number];

export function isSignInProvider(value: string | null): value is SignInProvider {
  return SIGN_IN_PROVIDERS.some((provider) => provider === value);
}

/**
 * The same-site `redirectTo` path with the sign-in marker added, keeping its
 * own query and hash. The marker is stripped again by SignInTracker.
 */
export function withSignInMarker(path: string, provider: string): string {
  const url = new URL(path, "http://marker.invalid");
  url.searchParams.set(SIGNED_IN_PARAM, provider);
  return `${url.pathname}${url.search}${url.hash}`;
}
