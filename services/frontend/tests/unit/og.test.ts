// @vitest-environment node
import { createElement } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { readFile, ImageResponse } = vi.hoisted(() => ({
  readFile: vi.fn(),
  ImageResponse: vi.fn(),
}));

vi.mock("node:fs/promises", () => ({ readFile }));
vi.mock("next/og", () => ({ ImageResponse }));

beforeEach(() => {
  vi.resetModules();
  readFile.mockReset();
  ImageResponse.mockReset();
});

describe("ogImage", () => {
  it("draws at the preview size with both weights of the site font, read once", async () => {
    readFile.mockImplementation(async (path: string) => Buffer.from(path));
    const { OG_SIZE, ogImage } = await import("@/lib/og");
    const card = createElement("div", null, "card");
    await ogImage(card);
    await ogImage(card);

    expect(readFile).toHaveBeenCalledTimes(2);
    expect(ImageResponse).toHaveBeenCalledTimes(2);
    const [element, options] = ImageResponse.mock.calls[0];
    expect(element).toBe(card);
    expect(options).toMatchObject(OG_SIZE);
    expect(
      options.fonts.map((font: { name: string; weight: number; data: Buffer }) => [
        font.name,
        font.weight,
        String(font.data).split("/").pop(),
      ])
    ).toEqual([
      ["IBM Plex Sans", 400, "IBMPlexSans-Regular.ttf"],
      ["IBM Plex Sans", 600, "IBMPlexSans-SemiBold.ttf"],
    ]);
  });

  it("tries the fonts again after a failed read", async () => {
    readFile.mockRejectedValueOnce(new Error("EACCES"));
    readFile.mockImplementation(async () => Buffer.from("font"));
    const { ogImage } = await import("@/lib/og");
    const card = createElement("div");
    await expect(ogImage(card)).rejects.toThrow("EACCES");
    await ogImage(card);
    expect(ImageResponse).toHaveBeenCalledTimes(1);
  });
});
