import { expect, test } from "@playwright/test";

const user = {
  id: "b2b4a32e-fcc1-4f07-9714-a1e21d9066d4",
  full_name: "Browser Test",
  email: "browser@example.test",
  role: "employee",
  is_active: true,
  created_at: "2026-01-01T00:00:00Z",
};

const analytics = {
  period_days: 30,
  total_documents: 0,
  total_users: null,
  upload_trend: [],
  processing: { by_status: {}, success_count: 0, failure_count: 0 },
  ocr_documents: 0,
  embedding: { indexed_count: 0, failed_count: 0, pending_count: 0 },
  chat_messages: 0,
  storage_bytes: 0,
  retrieval_source_count: 0,
};

test("registers and opens the workspace, then shows a queued CSV completing", async ({
  page,
}) => {
  let uploaded = false;
  let searchAfterUploadCount = 0;
  let registerCalls = 0;

  await page.route("**/api/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;

    if (path === "/api/auth/register" && request.method() === "POST") {
      registerCalls += 1;
      await route.fulfill({ status: 201, json: user });
      return;
    }
    if (path === "/api/auth/login" && request.method() === "POST") {
      await route.fulfill({
        json: { access_token: "browser-test-token", token_type: "bearer" },
      });
      return;
    }
    if (path === "/api/users/me") {
      await route.fulfill({ json: user });
      return;
    }
    if (path === "/api/analytics/overview") {
      await route.fulfill({ json: analytics });
      return;
    }
    if (path === "/api/notifications/") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
      return;
    }
    if (path === "/api/health/features") {
      await route.fulfill({
        json: {
          chat_enabled: false,
          embedding_model: "text-embedding-3-small",
          llm_model: "gpt-4o-mini",
        },
      });
      return;
    }
    if (path === "/api/documents/upload" && request.method() === "POST") {
      uploaded = true;
      await route.fulfill({
        status: 200,
        json: {
          id: "1",
          filename: "stored.csv",
          original_filename: "team.csv",
          file_type: "csv",
          file_size: 20,
          uploaded_by: user.id,
          created_at: user.created_at,
          processing_status: "processing",
          processing_error: null,
          embedding_status: "pending",
          embedding_model: null,
          embedding_error: null,
          ocr_used: false,
          processed_at: null,
          message: "Document uploaded and queued for processing",
        },
      });
      return;
    }
    if (path === "/api/documents/search") {
      if (!uploaded) {
        await route.fulfill({
          json: { items: [], total: 0, page: 1, page_size: 5 },
        });
        return;
      }

      searchAfterUploadCount += 1;
      const processingStatus =
        searchAfterUploadCount === 1 ? "processing" : "completed";
      await route.fulfill({
        json: {
          items: [
            {
              id: "1",
              filename: "stored.csv",
              original_filename: "team.csv",
              file_type: "csv",
              file_size: 20,
              uploaded_by: user.id,
              created_at: user.created_at,
              processing_status: processingStatus,
              processing_error: null,
              embedding_status: "pending",
              embedding_model: null,
              embedding_error: null,
              ocr_used: false,
              processed_at: null,
            },
          ],
          total: 1,
          page: 1,
          page_size: 20,
        },
      });
      return;
    }

    await route.fulfill({ status: 404, json: { detail: "Not mocked" } });
  });

  await page.goto("/register");
  await page.getByLabel("Full name").fill(user.full_name);
  await page.getByLabel("Work email").fill(user.email);
  await page.getByLabel("Password").fill("BrowserTestPassword123!");
  await page.getByRole("button", { name: "Create account" }).click();

  await expect(
    page.getByRole("heading", { name: "Good to see you, Browser." }),
  ).toBeVisible();
  expect(registerCalls).toBe(1);

  await page.getByRole("button", { name: /Documents/ }).click();
  await page.locator('input[type="file"]').setInputFiles({
    name: "team.csv",
    mimeType: "text/csv",
    buffer: Buffer.from("Name,Team\nAsha,Research\n"),
  });

  await expect(
    page.getByRole("status").filter({ hasText: "team.csv was uploaded" }),
  ).toBeVisible();
  await expect(page.getByText("completed").first()).toBeVisible({
    timeout: 10_000,
  });
});
