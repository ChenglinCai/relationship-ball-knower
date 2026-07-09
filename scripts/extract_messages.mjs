/**
 * extract_messages.mjs — Export one iMessage conversation to the unified
 * messages.json format consumed by the analysis pipeline.
 *
 * Uses @photon-ai/imessage-kit (Photon) to read the local Messages database.
 *
 * Usage:
 *   node scripts/extract_messages.mjs --contact "+12155551234" --output data/messages.json
 *   node scripts/extract_messages.mjs --contact "iMessage;-;user@example.com" --output data/messages.json
 *
 * --contact accepts anything the kit's chat matcher accepts: a phone number,
 * an email, or a full chat id ("iMessage;-;+1...").
 *
 * Output schema (per message):
 *   sender      "me" | "them"
 *   content     text body, or a bracketed placeholder for non-text
 *   timestamp   unix seconds
 *   type        "text" | "reaction" | "attachment" | "audio" | "unsent" | "system"
 *   reaction_kind    (reactions only) love|like|dislike|laugh|emphasize|question|emoji|sticker
 *   read_at     unix seconds when the OTHER person read this me-message
 *               (present only when they share read receipts)
 *   edited      true when the message was edited after sending
 */
import { IMessageSDK } from "@photon-ai/imessage-kit";
import fs from "node:fs";
import path from "node:path";

function parseArgs(argv) {
  const args = { contact: null, output: "data/messages.json" };
  for (let i = 2; i < argv.length; i++) {
    if (argv[i] === "--contact") args.contact = argv[++i];
    else if (argv[i] === "--output") args.output = argv[++i];
  }
  if (!args.contact) {
    console.log(JSON.stringify({ error: "Missing --contact (phone, email, or chat id)" }));
    process.exit(1);
  }
  return args;
}

function fail(message) {
  console.log(JSON.stringify({ error: message }));
  process.exit(1);
}

const args = parseArgs(process.argv);

let sdk;
try {
  sdk = new IMessageSDK();
} catch (err) {
  fail(`Could not initialize iMessage SDK: ${err.message}`);
}

let rows;
try {
  rows = await sdk.getMessages({ chatId: args.contact });
} catch (err) {
  fail(
    `Could not read messages: ${err.message}\n` +
      "If this is a permission error, grant Full Disk Access to your terminal " +
      "(System Settings → Privacy & Security → Full Disk Access) and restart it."
  );
}

if (!rows || rows.length === 0) {
  fail(
    `No messages found for "${args.contact}". ` +
      "Run list_chats.mjs and pass the exact chat_id or identifier shown there."
  );
}

const sorted = [...rows].sort((a, b) => a.createdAt.getTime() - b.createdAt.getTime());

function classify(m) {
  if (m.reaction) return "reaction";
  if (m.retractedAt) return "unsent";
  if (m.isAudioMessage) return "audio";
  if (m.kind !== "text" || m.isSystem) return "system";
  if (m.text && m.text.trim()) return "text";
  if (m.hasAttachments || m.attachments.length > 0) return "attachment";
  return "system";
}

function contentFor(m, type) {
  switch (type) {
    case "text":
      return m.text.trim();
    case "reaction": {
      const verb = {
        love: "loved", like: "liked", dislike: "disliked", laugh: "laughed at",
        emphasize: "emphasized", question: "questioned",
        emoji: "reacted with an emoji to", sticker: "stickered",
      }[m.reaction.kind] ?? m.reaction.kind;
      const removed = m.reaction.isRemoval ? " (removed)" : "";
      return `[tapback: ${verb} a message${removed}]`;
    }
    case "unsent":
      return m.text && m.text.trim() ? m.text.trim() : "[unsent a message]";
    case "audio":
      return "[voice message]";
    case "attachment": {
      const mime = m.attachments[0]?.mimeType ?? "file";
      return `[attachment: ${mime}]`;
    }
    default:
      return m.text ? m.text.trim() : "[system message]";
  }
}

const messages = sorted.map((m, i) => {
  const type = classify(m);
  const out = {
    local_id: m.rowId ?? i + 1,
    sender: m.isFromMe ? "me" : "them",
    content: contentFor(m, type),
    timestamp: Math.floor(m.createdAt.getTime() / 1000),
    type,
  };
  if (type === "reaction") {
    out.reaction_kind = m.reaction.kind;
    if (m.reaction.isRemoval) out.reaction_removed = true;
    if (m.reaction.targetMessageId) out.reaction_target = m.reaction.targetMessageId;
  }
  // readAt on a from-me message = when THEY read it (read receipts shared).
  if (m.isFromMe && m.readAt) out.read_at = Math.floor(m.readAt.getTime() / 1000);
  if (m.editedAt) out.edited = true;
  if (m.id) out.guid = m.id;
  return out;
});

const first = sorted[0];
const contactDisplay = args.contact.includes(";")
  ? args.contact.split(";").pop()
  : args.contact;

const output = {
  platform: "imessage",
  contact_display: contactDisplay,
  chat_id: first.chatId ?? args.contact,
  total: messages.length,
  text_total: messages.filter((m) => m.type === "text").length,
  reaction_total: messages.filter((m) => m.type === "reaction").length,
  read_receipts_visible: messages.some((m) => m.read_at !== undefined),
  extracted_at: new Date().toISOString(),
  messages,
};

fs.mkdirSync(path.dirname(path.resolve(args.output)), { recursive: true });
fs.writeFileSync(args.output, JSON.stringify(output, null, 2));

await sdk.close?.();
console.log(
  JSON.stringify({
    status: "ok",
    output: args.output,
    total: output.total,
    text_total: output.text_total,
    reaction_total: output.reaction_total,
    read_receipts_visible: output.read_receipts_visible,
    date_range: [
      new Date(messages[0].timestamp * 1000).toISOString().slice(0, 10),
      new Date(messages[messages.length - 1].timestamp * 1000).toISOString().slice(0, 10),
    ],
  })
);
