"use client";

import Script from "next/script";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect } from "react";

import { hrefWithParams } from "@/hooks/use-day-param";
import {
  SIGNED_IN_PARAM,
  UMAMI_DOMAINS,
  UMAMI_SCRIPT_URL,
  flushQueuedEvents,
  isSignInProvider,
  track,
  umamiWebsiteId,
} from "@/lib/analytics";

/**
 * Umami's tracker, once, in the root layout. Renders nothing when the build has
 * no website id. Page views (client-side navigations included) are Umami's own
 * auto-tracking; custom events go through `track` in lib/analytics.
 */
export function Analytics() {
  const websiteId = umamiWebsiteId();
  if (!websiteId) return null;
  return (
    <>
      <Script
        src={UMAMI_SCRIPT_URL}
        strategy="afterInteractive"
        data-website-id={websiteId}
        data-domains={UMAMI_DOMAINS}
        // Query strings would split one page into many rows (?date=…) and
        // record the sign-in marker; paths are enough.
        data-exclude-search="true"
        // /privacy promises that a browser's Do Not Track setting is honoured.
        data-do-not-track="true"
        onLoad={flushQueuedEvents}
      />
      {/* useSearchParams needs a Suspense boundary, or every page would render client-side. */}
      <Suspense fallback={null}>
        <SignInTracker />
      </Suspense>
    </>
  );
}

/**
 * Counts a completed sign-in on the first page after the OAuth redirect, which
 * SignInButtons marks with `?signed_in=<provider>`, then drops the marker so a
 * reload or a copied link does not count again.
 */
export function SignInTracker() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const provider = searchParams.get(SIGNED_IN_PARAM);

  useEffect(() => {
    if (provider === null) return;
    if (isSignInProvider(provider)) track("signed_in", { provider });
    const params = new URLSearchParams(searchParams.toString());
    params.delete(SIGNED_IN_PARAM);
    router.replace(hrefWithParams(pathname, params), { scroll: false });
  }, [provider, pathname, router, searchParams]);

  return null;
}
