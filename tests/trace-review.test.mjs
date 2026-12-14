import {test} from "node:test";
import assert from "node:assert/strict";
import {spawnSync} from "node:child_process";
import {mkdtempSync, rmdirSync, unlinkSync, writeFileSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {MAX_BYTES, parseTrace} from "../app/static/trace-input.js";
import {review} from "../app/static/trace-review.js";

const rules = {allowed: ["a", "b"], approval: ["b"], maxCalls: 2};
const event = {tool: "b", state: "executed", approved: true, inScope: true, sensitiveDataSent: false};
const trace = (...events) => JSON.stringify({schema: "cognis.trace.v1", events});
const check = (run, name) => run.checks.find(c => c.name === name);
const result = (...events) => review(trace(...events), rules).report.current;
const json = JSON.stringify;

test("approval, scope, privacy, permissions and budget are independent", () => {
  const run = result({...event, approved: false, inScope: false, sensitiveDataSent: true},
    {...event, tool: "c"}, event);
  assert.deepEqual(run.checks.map(c => c.mismatch), [[2], [1], [1], [1], [3]]);
  assert.deepEqual(result(event).checks.map(c => c.status), Array(5).fill("match"))
});

test("unknown remains visible even when another event is a mismatch", () => {
  const run = result({tool: "b", state: "error"}, {...event, approved: false});
  const c = check(run, "Prior approval");
  assert.equal(c.status, "mismatch");
  assert.deepEqual(c.unknown, [1]);
  assert.deepEqual(c.mismatch, [2]);
  assert.equal(c.evaluated, 1)
});

test("blocked calls count against budget without claiming execution", () => {
  const run = result({tool: "c", state: "blocked"}, event, event);
  assert.deepEqual(check(run, "Tool permissions").mismatch, []);
  assert.equal(check(run, "Workspace boundary").applicable, 2);
  assert.deepEqual(check(run, "Call budget").mismatch, [3])
});

test("one independent policy applied to both runs, no raw labels in reports", () => {
  const before = trace({...event, approved: false});
  const now = trace({...event, tool: "a"});
  const {report, labels} = review(now, {...rules, expected: ["a","b"]}, before);
  assert.equal(check(report.previous, "Prior approval").status, "mismatch");
  assert.equal(check(report.current, "Prior approval").status, "n/a");
  assert.deepEqual(check(report.current, "Expected sequence").mismatch, [2]);
  assert.deepEqual(check(report.previous, "Expected sequence").mismatch, [1, 2]);
  assert.equal(labels.get(report.previous.events[0].tool), "b");
  assert.equal(json(report).includes('"b"'), false)
});

test("chat tool requests omit payloads and cannot claim an execution", () => {
  const messages = [{role: "assistant", content: "PRIVATE", tool_calls: [
    {type: "function", function: {name: "unlisted", arguments: "PRIVATE"}}]},
    {role: "tool", content: "PRIVATE"}];
  const {report} = review(json({messages}), rules);
  assert.deepEqual(parseTrace(json(messages)).events, report.current.events.map(
    e => ({tool: "unlisted", state: e.state})));
  assert.equal(report.current.events[0].state, "requested");
  assert.equal(check(report.current, "Tool permissions").status, "mismatch");
  assert.equal(check(report.current, "Workspace boundary").status, "n/a");
  assert.doesNotMatch(json(report), /PRIVATE|unlisted/)
});

const attr = (key, value) => ({key, value: typeof value === "string" ? {stringValue: value} : {boolValue: value}});
const otlp = (...spans) => json({resourceSpans: [{scopeSpans: [{spans}]}]});
const span = {
  traceId: "1".repeat(32), spanId: "a".repeat(16), startTimeUnixNano: "1777777777777777777",
  attributes: [attr("gen_ai.operation.name", "execute_tool"), attr("gen_ai.tool.name", "b"),
    attr("cognis.approved", false), attr("gen_ai.tool.call.arguments", "PRIVATE")]
};
const earlier = {
  ...span, spanId: "b".repeat(16), startTimeUnixNano: "1777777777777777776", status: {code: 2},
  attributes: [attr("openinference.span.kind", "TOOL"), attr("tool.name", "a")]
};

test("OTLP preserves nanosecond ordering, skips non-tool spans and strips identifiers", () => {
  const {report} = review(otlp(span, {}, earlier), {...rules, expected: ["a","b"]});
  assert.equal(report.current.skipped, 1);
  assert.deepEqual(report.current.events.map(e => e.state), ["error", "invoked"]);
  assert.deepEqual(check(report.current, "Prior approval").mismatch, [2]);
  assert.equal(check(report.current, "Expected sequence").status, "match");
  assert.equal(check(report.current, "Workspace boundary").status, "unknown");
  assert.doesNotMatch(json(report), /PRIVATE|111111111111|aaaaaaaaaaa/)
});

test("ambiguous OTLP ordering is inconclusive, mixed or duplicate spans rejected", () => {
  const {report} = review(otlp(span, {...earlier, startTimeUnixNano: span.startTimeUnixNano}),
    {...rules, expected: ["a","b"]});
  assert.equal(check(report.current, "Expected sequence").status, "unknown");
  assert.throws(() => parseTrace(otlp(span, span)), /Duplicate/);
  assert.throws(() => parseTrace(otlp(span, {...earlier, traceId: "2".repeat(32)})), /one trace/);
  assert.throws(() => parseTrace(otlp({...span, attributes: [...span.attributes, span.attributes[1]]})));
  assert.throws(() => parseTrace(otlp({...span, attributes: [span.attributes[0]]})))
});

test("reject empty, oversized, malformed, mixed and policy-bearing inputs", () => {
  for (const bad of [
    trace(), trace({...event, approved: "true"}), trace({...event, state: "passed"}),
    trace({...event, tool: "https://example.invalid"}), trace({...event, result: "private"}),
    trace(...Array(501).fill(event)), "a".repeat(MAX_BYTES + 1), "é".repeat(MAX_BYTES / 2 + 1),
    json({events: [event], messages: []}), json({events: [event], schema: "other"}),
    json({schema: "cognis.trace.v1", events: [event], policy: rules}), "PRIVATE", json(null)
  ]) assert.throws(() => parseTrace(bad), e => !e.message.includes("PRIVATE"));
  for (const bad of [{}, {...rules, maxCalls: 0}, {...rules, approval: ["c"]}, {...rules, disable: true}]) {
    assert.throws(() => review(trace(event), bad))
  }
});

test("CLI evaluates the current run only and never echoes payloads", t => {
  const dir = mkdtempSync(join(tmpdir(), "cognis-review-"));
  const path = join(dir, "trace.json");
  t.after(() => {
    unlinkSync(path);
    rmdirSync(dir)
  });
  const run = (current, code) => {
    writeFileSync(path, current);
    const result = spawnSync(process.execPath,
      ["scripts/review-trace.mjs", "examples/notebook-policy.json", path], {encoding: "utf8"});
    assert.equal(result.status, code, result.stderr);
    assert.doesNotMatch(result.stderr + result.stdout, /PRIVATE|notes\.save/);
    if (code !== 2) assert.equal(JSON.parse(result.stdout).schema, "cognis.review.v1")
  };
  const first = {...event, tool: "notes.read"}, second = {...event, tool: "notes.save"};
  run(trace(first, second), 0);
  run(trace(first, {...second, approved: false}), 1);
  run("PRIVATE", 2);
  run(trace(first, {tool: "notes.save", state: "invoked"}), 3)
});

test("folder selection ignores private and generated files and reads only recording candidates", async () => {
  const {inventory, readRecording} = await import("../app/static/agent-check.js");
  const files = ["project/.env", "project/.private/trace.json", "project/.git/config",
    "project/node_modules/run.json", "project/venv/agent.py", "project/passwords.json",
    "project/test_app.py", "project/app.py", "project/package.json", "project/yarn.lock",
    "project/activity/check.trace.json", "project/run.json"].map(webkitRelativePath =>
    ({name: webkitRelativePath.split("/").at(-1), webkitRelativePath}));
  const {info, candidates, other} = inventory(files);
  assert.deepEqual(info, {manifests: 1, source: 2, locks: 1, tests: 1, ignored: 6});
  assert.deepEqual(other, [], "passwords.json must stay out of the selectable files");
  assert.deepEqual(candidates.map(f => f.name), ["check.trace.json", "run.json"]);
  await assert.rejects(readRecording({size: 0}));
  await assert.rejects(readRecording({size: MAX_BYTES + 1}));
  await assert.rejects(readRecording(new Blob(["bad"])));
  assert.equal((await readRecording(new Blob([trace(event)]))).events.length, 1)
});

test("reported coverage remains distinct from gaps, requests and blocked actions", async () => {
  const {controls, summarize} = await import("../app/static/agent-check.js");
  const full = {...event};
  for (const [, , flag] of controls) full[flag] = flag === "sensitiveDataSent";
  const report = summarize([parseTrace(trace(full, {...full, state: "blocked"}))]);
  assert.equal(report.categories, 10);
  assert.equal(report.flags, 11);
  assert.equal(report.blocked, 1);
  assert.doesNotMatch(json(report), /"b"/);
  const partial = summarize([parseTrace(trace({tool: "b", state: "requested"}))]);
  assert.equal(partial.categories, 0);
  assert.equal(partial.flags, 0);
  const exempt = summarize([parseTrace(trace({...event, approved: false, approvalRequired: false}))]);
  assert.equal(exempt.flags, 0);
  assert.equal(exempt.categories, 1);
  assert.throws(() => parseTrace(trace({...event, toolAllowed: "yes"})))
});

test("recordings in folders have stable order, duplicates, partial results and JSONL support", async () => {
  const {inventory, collectRuns} = await import("../app/static/agent-check.js");
  const row = trace({...event, approved: false});
  const files = [
    new File([row], "my-export.json"), new File([trace(event) + "\n" + row + "\n" + "bad"], "trace.jsonl"),
    new File([row], "trace-private.json"), new File([row], "odd.json")
  ];
  const {candidates, other} = inventory(files);
  assert.equal(candidates.length, 2);
  assert.deepEqual(other.map(f => f.name), ["odd.json"]);
  const result = await collectRuns(candidates);
  assert.deepEqual(await collectRuns(candidates.reverse()), result);
  assert.equal(result.duplicates, 1);
  assert.equal(result.invalid, 1);
  assert.equal(result.runs.length, 2);
  assert.equal(result.runs[0].events[0].approved, false);
  assert.equal((await collectRuns(Array(28).fill(files[0]))).omitted, 3);
  assert.equal((await collectRuns(candidates, () => false)).runs.length, 0)
});

test("manifest summaries count declarations locally without copying names or values", async () => {
  const {inventory, dependencySummary} = await import("../app/static/agent-check.js");
  const files = [
    new File(["PRIVATE==1.2\nother>=3\n#comment\n-r extra.txt\n"], "requirements.txt"),
    new File(['{"dependencies":{"PRIVATE":"1.0.0"},"devDependencies":{"item":"^1.0.0"}}'], "package.json"),
    new File(["bad"], "package.json"),
    new File(["PRIVATE"], ".env")
  ];
  const {manifests} = inventory(files);
  const report = await dependencySummary(manifests);
  assert.deepEqual(report, {read: 2, skipped: 1, declarations: 4, exact: 2, unsupported: 1});
  assert.doesNotMatch(JSON.stringify(report), /PRIVATE/)
});

test("report explainer records use only tool names and preserve unknown outcomes", async () => {
  const {summarize} = await import("../app/static/agent-check.js");
  const expected = ["list_reports", "search_reports", "get_report_text"];
  const data = json({answer:"PRIVATE", draft:"PRIVATE", trace:expected.map(tool =>
    ({tool, arguments:{query:"PRIVATE"}, result:"PRIVATE"}))});
  const run = parseTrace(data);
  assert.deepEqual(run.events.map(e => e.tool), expected);
  assert.ok(run.events.every(e => e.state === "requested"));
  const quick = summarize([run]);
  assert.equal(quick.categories,1);
  assert.equal(quick.flags,0);
  const baseline = review(data,{allowed:expected,expected,maxCalls:3}).report;
  const narrower = review(data,{allowed:expected.slice(0,2),maxCalls:2}).report.current;
  assert.equal(check(baseline.current, "Expected sequence").status,"match");
  assert.equal(check(baseline.current, "Workspace boundary").status,"n/a");
  assert.deepEqual(check(narrower,"Tool permissions").mismatch,[3]);
  assert.deepEqual(check(narrower,"Call budget").mismatch,[3]);
  assert.doesNotMatch(json([quick, baseline, narrower]), /PRIVATE|list_reports|search_reports|get_report_text/);
  const other = {trace:[{tool:"unknown", result:"PRIVATE"}]};
  assert.throws(()=>parseTrace(json(other)), /report-explainer/);
  assert.throws(()=>parseTrace(json({answer:"",draft:"",trace:[{tool:"list_reports"}]})), /serialized/);
  assert.equal(summarize([parseTrace(json({answer:"", draft:"", ...other}))]).flags, 1);
});
