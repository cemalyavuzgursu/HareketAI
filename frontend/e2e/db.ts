import { execSync } from "node:child_process";

export function resetDb(stdio: "inherit" | "ignore" = "ignore") {
  execSync(
    "docker compose -f ../docker-compose.dev.yml run --rm api python -m app.cli reset-db --yes",
    { stdio },
  );
}
