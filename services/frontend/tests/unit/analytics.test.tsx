import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const nav = vi.hoisted(() => ({
  pathname: "/picks",
  search: "",
  replace: vi.fn(),
}));
const sendFeedback = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  usePathname: () => nav.pathname,
  useRouter: () => ({ push: vi.fn(), replace: nav.replace }),
  useSearchParams: () => new URLSearchParams(nav.search),
}));
// next/script injects the tag after hydration; render its props instead.
vi.mock("next/script", () => ({
  default: ({
    onLoad,
    src,
    strategy,
    ...data
  }: Record<string, unknown> & { onLoad?: () => void; src?: string; strategy?: string }) => (
    <button
      data-testid="umami"
      data-src={src}
      data-strategy={strategy}
      {...data}
      onClick={onLoad}
    />
  ),
}));
vi.mock("@/lib/api", () => ({ api: { getFeatures: async () => ({ feedback: true }) } }));
// The real action imports NextAuth, which cannot load under jsdom.
vi.mock("@/app/feedback/actions", () => ({ sendFeedbackAction: sendFeedback }));

import { Analytics, SignInTracker } from "@/components/analytics/analytics";
import { FeedbackForm } from "@/components/feedback/feedback-form";
import { Providers } from "@/components/providers";
import {
  UMAMI_SCRIPT_URL,
  flushQueuedEvents,
  isSignInProvider,
  track,
  withSignInMarker,
} from "@/lib/analytics";

const umami = { track: vi.fn() };

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_UMAMI_WEBSITE_ID", "site-1");
  // Drain anything an earlier test left queued.
  window.umami = { track: () => {} };
  flushQueuedEvents();
  window.umami = umami;
  umami.track.mockReset();
  nav.pathname = "/picks";
  nav.search = "";
  nav.replace.mockReset();
  sendFeedback.mockReset();
});

afterEach(() => {
  vi.unstubAllEnvs();
  delete window.umami;
});

describe("track", () => {
  it("sends the event to Umami", () => {
    track("pick_saved");
    track("chat_asked", { answered: true });
    expect(umami.track.mock.calls).toEqual([
      ["pick_saved", undefined],
      ["chat_asked", { answered: true }],
    ]);
  });

  it("sends nothing in a build without a website id", () => {
    vi.stubEnv("NEXT_PUBLIC_UMAMI_WEBSITE_ID", "");
    track("pick_saved");
    delete window.umami;
    track("pick_saved");
    window.umami = umami;
    flushQueuedEvents();
    expect(umami.track).not.toHaveBeenCalled();
  });

  it("holds events raised before the script loads, up to a cap, and sends them once", () => {
    delete window.umami;
    track("signed_in", { provider: "github" });
    for (let i = 0; i < 30; i += 1) track("pick_saved");
    flushQueuedEvents();
    window.umami = umami;
    flushQueuedEvents();
    expect(umami.track).toHaveBeenCalledTimes(20);
    expect(umami.track).toHaveBeenNthCalledWith(1, "signed_in", { provider: "github" });
    flushQueuedEvents();
    expect(umami.track).toHaveBeenCalledTimes(20);
  });
});

describe("sign-in marker", () => {
  it("adds the provider to the return path and keeps its query and hash", () => {
    expect(withSignInMarker("/picks", "github")).toBe("/picks?signed_in=github");
    expect(withSignInMarker("/games?date=2026-12-01#late", "google")).toBe(
      "/games?date=2026-12-01&signed_in=google#late"
    );
  });

  it("knows only the two providers", () => {
    expect(isSignInProvider("github")).toBe(true);
    expect(isSignInProvider("google")).toBe(true);
    expect(isSignInProvider("evil")).toBe(false);
    expect(isSignInProvider(null)).toBe(false);
  });
});

describe("Analytics", () => {
  it("loads the tracker for this site only, without query strings, honouring Do Not Track", () => {
    render(<Analytics />);
    const script = screen.getByTestId("umami");
    expect(script).toHaveAttribute("data-src", UMAMI_SCRIPT_URL);
    expect(script).toHaveAttribute("data-strategy", "afterInteractive");
    expect(script).toHaveAttribute("data-website-id", "site-1");
    expect(script).toHaveAttribute("data-domains", "baseline.jyablonski.dev");
    expect(script).toHaveAttribute("data-exclude-search", "true");
    expect(script).toHaveAttribute("data-do-not-track", "true");
  });

  it("sends events queued before the script loaded once it has", () => {
    render(<Analytics />);
    delete window.umami;
    track("feedback_sent", { kind: "bug" });
    window.umami = umami;
    fireEvent.click(screen.getByTestId("umami"));
    expect(umami.track).toHaveBeenCalledExactlyOnceWith("feedback_sent", { kind: "bug" });
  });

  it("renders nothing in a build without a website id", () => {
    vi.stubEnv("NEXT_PUBLIC_UMAMI_WEBSITE_ID", "");
    const { container } = render(<Analytics />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("SignInTracker", () => {
  it("counts the sign-in once and drops the marker, keeping the rest of the URL", () => {
    nav.pathname = "/games";
    nav.search = "date=2026-12-01&signed_in=google";
    render(<SignInTracker />);
    expect(umami.track).toHaveBeenCalledExactlyOnceWith("signed_in", { provider: "google" });
    expect(nav.replace).toHaveBeenCalledWith("/games?date=2026-12-01", { scroll: false });
  });

  it("drops an unknown provider without counting it", () => {
    nav.search = "signed_in=evil";
    render(<SignInTracker />);
    expect(umami.track).not.toHaveBeenCalled();
    expect(nav.replace).toHaveBeenCalledWith("/picks", { scroll: false });
  });

  it("does nothing on an ordinary page", () => {
    nav.search = "date=2026-12-01";
    render(<SignInTracker />);
    expect(umami.track).not.toHaveBeenCalled();
    expect(nav.replace).not.toHaveBeenCalled();
  });
});

describe("feedback event", () => {
  async function send() {
    render(
      <Providers>
        <FeedbackForm kind="bug" pagePath={null} />
      </Providers>
    );
    fireEvent.change(screen.getByLabelText("What happened?"), {
      target: { value: "The box score is missing a quarter." },
    });
    fireEvent.submit(screen.getByLabelText("What happened?").closest("form") as HTMLFormElement);
    await waitFor(() => expect(sendFeedback).toHaveBeenCalled());
  }

  it("counts a sent report by its kind", async () => {
    sendFeedback.mockResolvedValue({ status: "sent" });
    await send();
    expect(await screen.findByText("Thanks, got it.")).toBeInTheDocument();
    expect(umami.track).toHaveBeenCalledExactlyOnceWith("feedback_sent", { kind: "bug" });
  });

  it("counts nothing when the report is refused", async () => {
    sendFeedback.mockResolvedValue({ status: "error", message: "Try again." });
    await send();
    expect(await screen.findByText("Try again.")).toBeInTheDocument();
    expect(umami.track).not.toHaveBeenCalled();
  });
});
