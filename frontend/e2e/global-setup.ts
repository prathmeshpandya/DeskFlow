// Runs once before all end-to-end tests: bring the database tables up to date, then put the demo
// data back into its known starting state, so every run starts from the same tickets no matter
// what earlier runs changed.
import { execSync } from "node:child_process";

const django = "uv run --project ../backend python ../backend/manage.py";

export default function globalSetup() {
  execSync(`${django} migrate --noinput`, { stdio: "inherit" });
  execSync(`${django} seed_demo --reset`, { stdio: "inherit" });
}
