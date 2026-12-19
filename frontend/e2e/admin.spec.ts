import { expect, test, type Page } from "@playwright/test";
import { resetDb } from "./db";

const ADMIN = "admin@example.com";
const PASSWORD = "guclu-parola-1";
const HEADERS = { "X-Requested-With": "hareket-ai" };

test.beforeEach(async ({ page, request }) => {
  resetDb();
  const res = await request.post("/api/setup/admin", {
    headers: HEADERS,
    data: { email: ADMIN, full_name: "Admin Kişi", password: PASSWORD },
  });
  expect(res.status()).toBe(201);
  await login(page, ADMIN);
});

async function login(page: Page, email: string) {
  await page.goto("/login");
  await page.waitForLoadState("networkidle"); // dev modunda hidrasyon bitmeden gönderme yapılmasın
  await page.getByLabel("E-posta").fill(email);
  await page.getByLabel("Şifre").fill(PASSWORD);
  await page.getByRole("button", { name: "Giriş yap" }).click();
  await page.waitForURL((url) => url.pathname !== "/login"); // oturum çerezi yerleşmeden devam etme
}

async function open(page: Page, path: string) {
  await page.goto(path);
  await page.waitForLoadState("networkidle");
}

test("departman ve rol ekleme, çakışma uyarısı", async ({ page }) => {
  await open(page, "/admin/org");
  const departments = page.getByRole("region", { name: "Departmanlar" });
  const roles = page.getByRole("region", { name: "Roller" });

  await departments.getByLabel("Yeni departman").fill("Satış");
  await departments.getByRole("button", { name: "Ekle" }).click();
  await expect(departments.getByText("Satış", { exact: true })).toBeVisible();

  await departments.getByLabel("Yeni departman").fill("SATIŞ");
  await departments.getByRole("button", { name: "Ekle" }).click();
  await expect(departments.getByText("Bu ad zaten kullanılıyor.")).toBeVisible();

  await roles.getByLabel("Yeni rol").fill("Müdür");
  await roles.getByRole("button", { name: "Ekle" }).click();
  await expect(roles.getByText("Müdür", { exact: true })).toBeVisible();
});

test("test kullanıcısı oluşturup departman ve rol atama", async ({ page, request }) => {
  await request.post("/api/admin/departments", { headers: HEADERS, data: { name: "Satış" } });
  await request.post("/api/admin/roles", { headers: HEADERS, data: { name: "Müdür" } });

  await open(page, "/admin/users");
  const form = page.getByRole("region", { name: "Test kullanıcısı ekle" });
  await form.getByLabel("Ad Soyad").fill("Satış Kişi");
  await form.getByLabel("E-posta").fill("satis@example.com");
  await form.getByLabel("Şifre").fill(PASSWORD);
  await form.getByLabel("Departman").selectOption({ label: "Satış" });
  await form.getByLabel("Rol").selectOption({ label: "Müdür" });
  await form.getByRole("button", { name: "Ekle" }).click();

  const row = page.getByRole("row", { name: /satis@example\.com/ });
  await expect(row).toContainText("Satış Kişi");
  await expect(row).toContainText("Satış");
  await expect(row).toContainText("Müdür");

  await page.getByRole("button", { name: "Çıkış yap" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await login(page, "satis@example.com");
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByText("Hoş geldiniz")).toBeVisible();

  await page.goto("/admin");
  await expect(page).toHaveURL(/\/$/);
});

test("son admin kendini pasif yapamaz", async ({ page }) => {
  await open(page, "/admin/users");
  await page.getByRole("row", { name: /admin@example\.com/ }).getByRole("button", { name: "Düzenle" }).click();
  const panel = page.getByRole("region", { name: "Kullanıcıyı düzenle" });
  await panel.getByLabel("Durum").selectOption("passive");
  await panel.getByRole("button", { name: "Kaydet" }).click();
  await expect(panel.getByText("Kendi hesabınızı pasif yapamazsınız.")).toBeVisible();
});

test("AI anahtarı kaydedilir, maskelenir, boş kaydetmek silmez", async ({ page }) => {
  await open(page, "/admin/integrations");
  const claude = page.getByRole("region", { name: "Claude (AI)" });
  const key = claude.getByLabel("API anahtarı");
  await key.fill("sk-ant-test-0000a3F9");
  await claude.getByRole("button", { name: "Kaydet" }).click();

  await page.reload();
  await page.waitForLoadState("networkidle");
  await expect(key).toHaveAttribute("placeholder", /••••a3F9/);
  await expect(key).toHaveValue("");

  await claude.getByLabel("Model").selectOption("claude-opus-5-5");
  await claude.getByRole("button", { name: "Kaydet" }).click();
  await expect(claude.getByLabel("Model")).toHaveValue("claude-opus-5-5");

  await page.reload();
  await page.waitForLoadState("networkidle");
  await expect(key).toHaveAttribute("placeholder", /••••a3F9/);
  await expect(claude.getByLabel("Model")).toHaveValue("claude-opus-5-5");

  await open(page, "/admin");
  const card = page.getByRole("region", { name: "Claude (AI)" });
  await expect(card.getByText("Yapılandırıldı", { exact: true })).toBeVisible();
});
