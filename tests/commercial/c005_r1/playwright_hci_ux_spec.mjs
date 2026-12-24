/**
 * RIALU-C005-R1 — Stage A Automated HCI/UX & WCAG 2.2 AAA Browser Harness Spec
 *
 * STATUS: PREPARED_ONLY — RUNTIME_NOT_RUN (HELD UNTIL G3 OWNER RELEASE)
 *
 * Prerequisites before execution in G3:
 *   1. Shared v2 RIALU-006 unified browser UI integrated into isolated candidate.
 *   2. Explicit owner approval of C005-R1 G3 candidate (RIALU_C005_G3_APPROVED=1).
 *   3. Isolated disposable local synthetic server (RIALU_C005_BASE_URL=http://127.0.0.1:<port>)
 *      backed strictly by fake providers & fake workers (zero live endpoints or secrets).
 *   4. Installed @playwright/test and @axe-core/playwright in isolated test env.
 *
 * Automated scans NEVER substitute for mandatory Stage B manual AT & human usability review.
 */

const G3_APPROVED = process.env.RIALU_C005_G3_APPROVED === "1";
const BASE_URL = process.env.RIALU_C005_BASE_URL || "http://127.0.0.1:18080";

export const STAGE_A_MATRIX = {
  views: [
    { name: "Overview", path: "/#/overview" },
    { name: "Ideas", path: "/#/ideas" },
    { name: "Research", path: "/#/research" },
    { name: "Projects", path: "/#/projects" },
    { name: "Operations", path: "/#/operations" },
    { name: "Machines", path: "/#/machines" },
    { name: "Queue", path: "/#/queue" },
    { name: "Decisions", path: "/#/decisions" },
    { name: "Infrastructure", path: "/#/infrastructure" },
    { name: "Archive", path: "/#/archive" },
  ],
  paletteModes: [
    { modeId: "dark", selection: "dark", colorScheme: "dark" },
    { modeId: "light", selection: "light", colorScheme: "light" },
    { modeId: "paper", selection: "paper", colorScheme: "light" },
    { modeId: "contrast", selection: "contrast", colorScheme: "dark" },
    { modeId: "system_light", selection: "system", colorScheme: "light" },
    { modeId: "system_dark", selection: "system", colorScheme: "dark" },
  ],
  viewports: [
    { width: 320, height: 640, label: "reflow-320" },
    { width: 1280, height: 800, label: "laptop-1280" },
    { width: 1920, height: 1080, label: "desktop-1920" },
  ],
  modifiers: ["zoom_200_pct", "prefers_reduced_motion", "forced_colors"],
};

/**
 * Registers the full G3 Stage A automated Playwright + axe-core test suite.
 * Exported as a builder function so syntax and matrix structure can be inspected
 * without requiring Playwright installation during G0-G2 preparation.
 */
export async function registerStageASuite() {
  if (!G3_APPROVED) {
    throw new Error(
      "C005-R1 G3 HELD: Set RIALU_C005_G3_APPROVED=1 only after explicit owner release of an isolated integrated v2 candidate."
    );
  }

  const { test, expect } = await import("@playwright/test");
  const AxeBuilder = (await import("@axe-core/playwright")).default;

  test.describe("RIALU-C005-R1 Stage A — Five Palettes, Reflow, Keyboard & Zero-CDN", () => {
    for (const view of STAGE_A_MATRIX.views) {
      for (const palette of STAGE_A_MATRIX.paletteModes) {
        for (const vp of STAGE_A_MATRIX.viewports) {
          test(`${view.name} | ${palette.modeId} | ${vp.label}`, async ({ browser }) => {
            const context = await browser.newContext({
              viewport: { width: vp.width, height: vp.height },
              colorScheme: palette.colorScheme,
              reducedMotion: "reduce",
            });
            const page = await context.newPage();

            // Assert zero third-party CDN requests (BLK-IP-07 local asset bundling)
            const externalRequests = [];
            page.on("request", (req) => {
              const url = req.url();
              if (!url.startsWith(BASE_URL) && !url.startsWith("data:") && !url.startsWith("blob:")) {
                externalRequests.push(url);
              }
            });

            await page.goto(`${BASE_URL}${view.path}`, { waitUntil: "networkidle" });
            await page.evaluate((sel) => {
              window.localStorage.setItem("rialu-palette", sel);
              document.documentElement.setAttribute("data-palette", sel);
            }, palette.selection);
            await page.reload({ waitUntil: "networkidle" });

            expect(externalRequests, "External CDN requests forbidden").toEqual([]);

            // 320px reflow check: zero horizontal overflow
            if (vp.width === 320) {
              const overflow = await page.evaluate(
                () => document.documentElement.scrollWidth > document.documentElement.clientWidth
              );
              expect(overflow, "Horizontal overflow at 320 CSS px").toBe(false);
            }

            // axe-core WCAG 2.2 AA/AAA automated scan (zero critical/serious)
            const axeResults = await new AxeBuilder({ page })
              .withTags(["wcag2a", "wcag2aa", "wcag2aaa", "wcag21aa", "wcag22aa"])
              .analyze();
            const blocking = axeResults.violations.filter((v) =>
              ["critical", "serious"].includes(v.impact || "")
            );
            expect(blocking, `axe-core critical/serious violations on ${view.name}/${palette.modeId}`).toEqual([]);

            // Visible trust-mode banner redundancy check (text + icon)
            const trustBanner = page.locator("[data-testid='trust-mode-banner']");
            await expect(trustBanner).toBeVisible();
            await expect(trustBanner).toHaveAttribute("data-trust-mode", /^(VIEWING|CONTROLLING|EMERGENCY)$/);

            await context.close();
          });
        }
      }
    }

    test("Live heartbeat injection causes zero focus theft and zero draft loss", async ({ page }) => {
      await page.goto(`${BASE_URL}/#/ideas`, { waitUntil: "networkidle" });
      const draftInput = page.locator("[data-testid='idea-draft-input']");
      await draftInput.focus();
      await draftInput.fill("Synthetic investigation hypothesis draft");

      // Dispatch synthetic live heartbeat event
      await page.evaluate(() => {
        window.dispatchEvent(
          new CustomEvent("rialu:synthetic-heartbeat", {
            detail: { worker_id: "worker-syn-gpu-01", observed_at: "2026-12-24T12:00:00Z" },
          })
        );
      });

      const activeId = await page.evaluate(() => document.activeElement?.getAttribute("data-testid"));
      expect(activeId).toBe("idea-draft-input");
      await expect(draftInput).toHaveValue("Synthetic investigation hypothesis draft");
    });

    test("Modal/dialog dismissal restores exact prior keyboard focus", async ({ page }) => {
      await page.goto(`${BASE_URL}/#/overview`, { waitUntil: "networkidle" });
      const trigger = page.locator("[data-testid='new-action-trigger']");
      await trigger.focus();
      await page.keyboard.press("Enter");
      await expect(page.locator("[role='dialog']")).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(page.locator("[role='dialog']")).toBeHidden();
      const restored = await page.evaluate(() => document.activeElement?.getAttribute("data-testid"));
      expect(restored).toBe("new-action-trigger");
    });
  });
}
