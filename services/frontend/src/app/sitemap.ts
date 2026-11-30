import type { MetadataRoute } from "next";
import { connection } from "next/server";

import { buildSitemap } from "@/lib/sitemap";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  // A sitemap is prerendered at build by default, and the image build has no
  // API to list from. Rendering per request keeps the fetches' hour-long data
  // cache (`force-dynamic` would turn it off) without baking in an empty list.
  await connection();
  return buildSitemap();
}
