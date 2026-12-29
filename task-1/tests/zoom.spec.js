import { test, expect } from "@playwright/test";
test("Only clicking opens interactive chart details at 75 percent", async ({
  page: p,
}, info) => {
  await p.setViewportSize({ width: 1360, height: 768 });
  await p.goto("/");
  await p.getByText("Demo Login").click();
  const tiles = p.locator(".driftTile");
  await expect(tiles).toHaveCount(5);
  const popup = p.getByRole("dialog");
  for (let i = 0; i < 5; i++) {
    await tiles.nth(i).scrollIntoViewIfNeeded();
    await tiles.nth(i).hover();
    await p.waitForTimeout(500);
    await expect(popup).toHaveCount(0);
    if (i === 4) await tiles.nth(i).getByRole("button").click();
    else await tiles.nth(i).locator(".plotPanel canvas").click();
    await expect(popup).toBeVisible();
    await expect(popup.locator(".largePlot canvas")).toBeVisible();
    await expect(popup).toHaveCSS("width", "1020px");
    await expect(popup).toHaveCSS("height", "576px");
    await p.waitForTimeout(600);
    await popup.locator(".largePlot canvas").hover();
    await expect(popup.locator(".driftDetails")).toContainText(
      ["69.0%", "Data Structures", "10 students", "70.0%", "10 students"][i],
    );
    if (i === 1) await p.screenshot({ path: info.outputPath("zoom.png") });
    await p.mouse.move(10, 10);
    await expect(popup).toBeVisible();
    if (i === 0) await p.mouse.click(10, 10);
    else if (i === 1) await p.keyboard.press("Escape");
    else await p.getByRole("button", { name: "Close chart" }).click();
    await expect(popup).toHaveCount(0);
  }
});
