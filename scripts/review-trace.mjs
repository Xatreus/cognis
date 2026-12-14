// Node 22.12+ from a checkout. Reads regular local JSON files only.
import {closeSync, fstatSync, openSync, readSync} from "node:fs";
import {MAX_BYTES, parseJSON} from "../app/static/trace-input.js";
import {review} from "../app/static/trace-review.js";

function input(path) {
  const fd = openSync(path, "r");
  try {
    const info = fstatSync(fd);
    if (!info.isFile() || info.size > MAX_BYTES) throw Error("Expected a regular file of at most 1 MiB.");
    const buffer = Buffer.alloc(MAX_BYTES + 1);
    let n = 0;
    while (n < buffer.length) {
      const count = readSync(fd, buffer, n, buffer.length - n);
      if (!count) break;
      n += count
    }
    if (!n || n > MAX_BYTES) throw Error("Empty or oversized input.");
    const text = new TextDecoder("utf-8", {fatal: true}).decode(buffer.subarray(0, n));
    if (!text.trim()) throw Error("Empty input.");
    return text
  } finally {
    closeSync(fd)
  }
}

try {
  const args = process.argv.slice(2);
  if (args.length < 2 || args.length > 3) {
    throw Error("Usage: node scripts/review-trace.mjs policy.json current.json [previous.json]")
  }
  const [policy, current, previous] = args.map(input);
  const {report} = review(current, parseJSON(policy), previous);
  process.stdout.write(JSON.stringify(report, null, 2) + "\n");
  const {checks, events} = report.current;
  if (checks.some(c => c.status === "mismatch")) process.exitCode = 1;
  else if (checks.some(c => c.unknown.length) || events.every(e => ["requested", "blocked"].includes(e.state))) {
    process.exitCode = 3
  }
} catch (err) {
  console.error(err.code ? "Cannot read the supplied JSON files." : err.message);
  process.exitCode = 2
}
