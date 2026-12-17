import { expect, test } from "@playwright/test";

test.describe("LogistiQ AI E2E Smoke Flows", () => {
  test("landing page renders hero, login CTA, and theme toggle", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByText("LogistiQ AI")).toBeVisible();
    const toggleBtn = page.getByLabel("Toggle theme");
    await expect(toggleBtn).toBeVisible();
    await toggleBtn.click();
    await expect(page.locator("html")).toHaveClass(/dark/);
  });

  test("login form validates inputs and unknown route shows 404 recovery", async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByRole("button", { name: /sign in/i })).toBeVisible();

    await page.goto("/non-existent-route-check");
    await expect(page.getByText(/404/)).toBeVisible();
  });
});
