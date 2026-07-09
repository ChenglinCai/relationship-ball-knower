/**
 * setup_check.mjs — One-shot environment check so a first-time user knows
 * they're ready before running the pipeline. Run with: npm run check
 *
 * Verifies: macOS, Node version, that the iMessage kit installed correctly,
 * that python3 is available, and that the Messages database is readable
 * (i.e. Full Disk Access is granted).
 */
import { existsSync, accessSync, constants } from "node:fs";
import { homedir } from "node:os";
import { execSync } from "node:child_process";
import path from "node:path";

const ok = (m) => console.log(`  \x1b[32m✓\x1b[0m ${m}`);
const bad = (m) => console.log(`  \x1b[31m✗\x1b[0m ${m}`);
const info = (m) => console.log(`  \x1b[2m•\x1b[0m ${m}`);

let failures = 0;
console.log("\nRelationship Ball Knower — setup check\n");

// 1. macOS
if (process.platform === "darwin") ok("Running on macOS");
else { bad(`This tool needs macOS (found: ${process.platform})`); failures++; }

// 2. Node version
const major = Number(process.versions.node.split(".")[0]);
if (major >= 18) ok(`Node ${process.versions.node}`);
else { bad(`Node 18+ required (found ${process.versions.node})`); failures++; }

// 3. iMessage kit installed
try {
  await import("@photon-ai/imessage-kit");
  ok("@photon-ai/imessage-kit is installed");
} catch {
  bad("iMessage kit not found — run `npm install`");
  failures++;
}

// 4. python3 present
try {
  const v = execSync("python3 --version", { stdio: ["ignore", "pipe", "pipe"] }).toString().trim();
  ok(v);
} catch {
  bad("python3 not found — install Python 3.9+ (e.g. `brew install python`)");
  failures++;
}

// 5. Messages database readable (Full Disk Access)
const dbPath = path.join(homedir(), "Library", "Messages", "chat.db");
if (!existsSync(dbPath)) {
  info("No Messages database found yet — have you ever used iMessage on this Mac?");
} else {
  try {
    accessSync(dbPath, constants.R_OK);
    ok("Messages database is readable (Full Disk Access looks good)");
  } catch {
    bad(
      "Messages database exists but can't be read.\n" +
        "    → Grant Full Disk Access to your terminal:\n" +
        "      System Settings → Privacy & Security → Full Disk Access → add your terminal → quit & reopen it."
    );
    failures++;
  }
}

console.log("");
if (failures === 0) {
  console.log("\x1b[32mAll set.\x1b[0m Next: `npm run list` to see your conversations.\n");
} else {
  console.log(`\x1b[31m${failures} issue(s) to fix\x1b[0m before you can run the pipeline (see above).\n`);
  process.exit(1);
}
