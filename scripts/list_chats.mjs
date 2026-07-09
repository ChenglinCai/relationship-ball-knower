/**
 * list_chats.mjs — List iMessage DM conversations, sorted by message count.
 *
 * Uses @photon-ai/imessage-kit (Photon) to enumerate chats, plus a direct
 * read-only query on chat.db for per-chat message counts (the kit does not
 * expose counts, and fetching every message just to count would be slow).
 *
 * Usage:
 *   node scripts/list_chats.mjs [--top 30] [--search "text"]
 *
 * Output: JSON to stdout:
 *   { "chats": [ { "chat_id", "name", "identifier", "service",
 *                  "message_count", "last_message_at" } ] }
 *
 * Requires: macOS + Full Disk Access for your terminal
 * (System Settings → Privacy & Security → Full Disk Access).
 */
import { IMessageSDK, getDefaultDatabasePath } from "@photon-ai/imessage-kit";
import Database from "better-sqlite3";

function parseArgs(argv) {
  const args = { top: 30, search: null };
  for (let i = 2; i < argv.length; i++) {
    if (argv[i] === "--top") args.top = parseInt(argv[++i], 10);
    else if (argv[i] === "--search") args.search = argv[++i];
  }
  return args;
}

function fail(message) {
  console.log(JSON.stringify({ error: message }));
  process.exit(1);
}

const args = parseArgs(process.argv);
const dbPath = getDefaultDatabasePath();

let sdk;
try {
  sdk = new IMessageSDK();
} catch (err) {
  fail(`Could not initialize iMessage SDK: ${err.message}`);
}

let chats;
try {
  chats = await sdk.listChats({
    kind: "dm",
    sortBy: "recent",
    ...(args.search ? { search: args.search } : {}),
  });
} catch (err) {
  fail(
    `Could not read the Messages database: ${err.message}\n` +
      "Most likely fix: grant Full Disk Access to your terminal app in " +
      "System Settings → Privacy & Security → Full Disk Access, then restart the terminal."
  );
}

// Per-chat message counts via a direct read-only query (fast: pure SQL count).
const counts = new Map();
try {
  const db = new Database(dbPath, { readonly: true, fileMustExist: true });
  const rows = db
    .prepare(
      `SELECT c.guid AS guid, c.chat_identifier AS identifier, COUNT(j.message_id) AS n
       FROM chat c
       LEFT JOIN chat_message_join j ON j.chat_id = c.ROWID
       WHERE c.style = 45
       GROUP BY c.ROWID`
    )
    .all();
  db.close();
  for (const r of rows) {
    counts.set(r.guid, r.n);
    // Also key by bare identifier so we can match normalized chat ids.
    counts.set(r.identifier, Math.max(counts.get(r.identifier) ?? 0, r.n));
  }
} catch {
  // Counts are best-effort; the list still works without them.
}

function countFor(chat) {
  if (counts.has(chat.chatId)) return counts.get(chat.chatId);
  // Normalized chat ids look like "iMessage;-;+12155551234"; try the tail.
  const tail = chat.chatId.split(";").pop();
  return counts.get(tail) ?? null;
}

const list = chats
  .map((c) => ({
    chat_id: c.chatId,
    name: c.name, // often null for DMs; identifier is the phone/email
    identifier: c.chatId.split(";").pop(),
    service: c.service,
    message_count: countFor(c),
    last_message_at: c.lastMessageAt ? c.lastMessageAt.toISOString() : null,
  }))
  .sort((a, b) => (b.message_count ?? 0) - (a.message_count ?? 0))
  .slice(0, args.top);

await sdk.close?.();
console.log(JSON.stringify({ database: dbPath, chats: list }, null, 2));
