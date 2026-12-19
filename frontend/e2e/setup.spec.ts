import { expect, test } from "@playwright/test";
import { resetDb } from "./db";

const EMAIL = "admin@example.com";
const PASSWORD = "guclu-parola-1";

test.describe.configure({ mode: "serial" });
test.beforeAll(() => resetDb());

test("ilk açılışta sihirbaz, admin zorunlu, diğer adımlar atlanabilir", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveURL(/\/setup$/);
  await page.waitForLoadState("networkidle"); // dev modunda hidrasyon bitmeden gönderme yapılmasın
  await expect(page.getByRole("button", { name: "Atla" })).toHaveCount(0);

  await page.getByLabel("Ad Soyad").fill("Admin Kişi");
  await page.getByLabel("E-posta").fill(EMAIL);
  await page.getByLabel("Şifre", { exact: true }).fill(PASSWORD);
  await page.getByLabel("Şifre (tekrar)").fill(PASSWORD);
  await page.getByRole("button", { name: "Kurulumu başlat" }).click();
  await expect(page).toHaveURL(/\/setup\/microsoft$/);

  await page.getByRole("button", { name: "Atla" }).click();
  await expect(page).toHaveURL(/\/setup\/ai$/);

  await page.getByRole("button", { name: "Atla" }).click();
  await expect(page).toHaveURL(/\/admin$/);
});

test("kurulumdan sonra sihirbaz kapanır", async ({ page }) => {
  await page.goto("/setup");
  await expect(page).toHaveURL(/\/login$/);
});

test("giriş ve çıkış", async ({ page }) => {
  await page.goto("/login");
  await page.waitForLoadState("networkidle");
  await page.getByLabel("E-posta").fill(EMAIL);
  await page.getByLabel("Şifre").fill("yanlis-parola-99");
  await page.getByRole("button", { name: "Giriş yap" }).click();
  await expect(page.getByText("E-posta veya şifre hatalı.")).toBeVisible();

  await page.getByLabel("Şifre").fill(PASSWORD);
  await page.getByRole("button", { name: "Giriş yap" }).click();
  await expect(page).toHaveURL(/\/admin$/);

  await page.goto("/");
  await expect(page.getByText("Hoş geldiniz, Admin Kişi")).toBeVisible();
  await page.getByRole("button", { name: "Çıkış yap" }).click();
  await expect(page).toHaveURL(/\/login$/);
});
