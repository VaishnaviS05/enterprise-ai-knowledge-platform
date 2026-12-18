import { afterEach, describe, expect, it, vi } from "vitest";

import { api } from "../api";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("document search API", () => {
  it("serializes active filters and includes the bearer token", async () => {
    const fetchMock = vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) =>
      new Response(
        JSON.stringify({ items: [], total: 0, page: 2, page_size: 20 }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    await api.searchDocuments("access-token", {
      q: "retention policy",
      file_type: "pdf",
      category: "",
      page: 2,
      page_size: 20,
    });

    const [url, options] = fetchMock.mock.calls[0];
    expect(url).toBe(
      "/api/documents/search?q=retention+policy&file_type=pdf&page=2&page_size=20",
    );
    expect(new Headers(options?.headers).get("Authorization")).toBe(
      "Bearer access-token",
    );
  });
});
