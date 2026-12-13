import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { readFile } from "node:fs/promises";
test("six chapters, keyboard focus, layout, contrast and private PNG downloads", async ({
  page,
}, info) => {
  test.setTimeout(90000);
  await page.goto("./");
  await page.getByText("Ou voir un profil d’exemple").click();
  const story = page.locator(".story"),
    title = story.getByRole("heading", { level: 1 });
  const outbound: string[] = [];
  page.on("request", (r) => {
    if (
      /^https?:/.test(r.url()) &&
      new URL(r.url()).origin !== new URL(page.url()).origin
    )
      outbound.push(r.url());
  });
  for (let i = 0; i < 6; i++) {
    await expect(story).toHaveAttribute("data-chapter", String(i));
    await expect(title).toBeFocused();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    const issues = await new AxeBuilder({ page })
      .include(".story")
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(
      issues.violations.map((v) => [v.id, v.nodes.map((n) => n.target)]),
    ).toEqual([]);
    const body = await story.locator(".story-body").boundingBox(),
      nav = await story.locator(".story-controls").boundingBox();
    expect(body!.y + body!.height).toBeLessThanOrEqual(nav!.y);
    if (i === 0) {
      await expect(story).toContainText("0,4 %");
      await page.screenshot({ path: info.outputPath("portrait.png") });
    }
    if (i === 4) {
      await story.getByRole("combobox").selectOption("94");
      await expect(story).toContainText("Estimation régionale indisponible");
    }
    if (i < 5)
      await story.getByRole("button", { name: "Suite" }).press("Enter");
  }
  const boxes = story.getByRole("checkbox");
  expect(await boxes.count()).toBe(6);
  await expect(boxes.first()).not.toBeChecked();
  for (const checkbox of await boxes.all()) await checkbox.check();
  await expect(story.locator("canvas")).toHaveAccessibleName(/0,4 %/);
  for (const [format, height] of [
    ["Carré", 1080],
    ["Portrait", 1350],
    ["Story", 1920],
  ] as const) {
    await story.getByRole("combobox").selectOption(format);
    const download = page.waitForEvent("download");
    await story.getByText("Télécharger le PNG").click();
    const png = await readFile((await (await download).path())!);
    expect(png.readUInt32BE(16)).toBe(1080);
    expect(png.readUInt32BE(20)).toBe(height);
  }
  await boxes.first().uncheck();
  await expect(story.locator("canvas")).not.toHaveAccessibleName(/0,4 %/);
  expect(new URL(page.url()).search + new URL(page.url()).hash).toBe("");
  expect(outbound).toEqual([]);
  await story.getByText("Vue analytique").click();
  await expect(page.locator(".map-card")).toBeVisible();
  await page.getByText("Retour au récit").click();
  await expect(title).toBeFocused();
  await expect(story).toHaveAttribute("data-chapter", "5");
});

test("dwelling is optional, national, and independent of the profile", async ({
  page,
}, info) => {
  await page.goto("./");
  await page.getByText("Ou voir un profil d’exemple").click();
  const story = page.locator(".story");
  await story
    .getByRole("button", { name: /Explorer « Votre logement »/ })
    .press("Enter");
  await expect(
    story.getByRole("heading", { name: "Votre logement." }),
  ).toBeFocused();
  for (const [name, rate] of [
    ["Maison", "60,9"],
    ["Appartement", "38,3"],
    ["Autre logement ordinaire", "0,7"],
  ]) {
    const option = story.getByRole("radio", {
      name: new RegExp(name + " " + rate),
    });
    await option.check();
    await expect(option).toBeChecked();
  }
  expect(
    (
      await new AxeBuilder({ page })
        .include(".story")
        .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
        .analyze()
    ).violations,
  ).toEqual([]);
  await page.screenshot({ path: info.outputPath("dwelling.png") });
  await story.getByRole("button", { name: "Retour" }).click();
  await expect(story).toContainText("0,4 %");
  await story.getByRole("button", { name: "Suite" }).click();
  await expect(story).toHaveAttribute("data-chapter", "1");
  expect(new URL(page.url()).search + new URL(page.url()).hash).toBe("");
});
