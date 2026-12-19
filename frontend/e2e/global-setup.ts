import { resetDb } from "./db";

export default function globalSetup() {
  if (process.env.SKIP_RESET === "1") return;
  resetDb("inherit");
}
