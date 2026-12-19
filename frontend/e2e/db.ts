import { execSync } from "node:child_process";

export function resetDb(stdio: "inherit" | "ignore" = "ignore") {
  if (process.env.SKIP_RESET === "1") return; // üretim yığınına karşı koşuda sıfırlama yapılmaz
  execSync(
    "docker compose -f ../docker-compose.dev.yml run --rm api python -m app.cli reset-db --yes",
    { stdio },
  );
}
