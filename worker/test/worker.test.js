import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import worker, { parseLines, parseBrainstorm, validate, validateBrainstorm, buildMessages, buildBrainstorm, lastWord, modelText, parseJudge, _resetRate, corsHeaders } from "../src/index.js";
import { keepText, filterLines, filterBrainstorm } from "../src/filter.js";
import { LEX } from "../src/lex.js";
const ORIGIN = "https://christophbria-ship-it.github.io";
const env = (resp, opts = {}) => { const e = { ...opts, calls: 0 }; e.inputs = []; e.AI = { run: async (model, input) => { e.calls++; e.inputs.push({ model, input }); e.last = e.inputs[0];
  if (/strict, experienced lyric editor/.test(input.messages[0].content)) { const n = (input.messages[1].content.match(/^\d+\. /gm) || []).length; return { response: JSON.stringify(Array.from({ length: n }, (_, i) => 9 - i)) }; } if (resp instanceof Error) throw resp; return typeof resp === "object" ? resp : { response: resp }; } }; return e; };
const req = (body, { origin = ORIGIN, method = "POST", path = "/lines", ip = "1.1.1.1" } = {}) =>
  new Request("https://rhymer-ai.example.workers.dev" + path, { method, headers: { "Content-Type": "application/json", ...(origin ? { Origin: origin } : {}), "CF-Connecting-IP": ip },
    body: method === "POST" ? (typeof body === "string" ? body : JSON.stringify(body)) : undefined });
const get = (path, body, opts = {}) => req(null, { ...opts, method: "GET", path: path + "?q=" + encodeURIComponent(JSON.stringify(body)) });
const LINES = '["The world is hushed and white below", "Our footprints fading as we go", "I feel the winter wind blow", "Your hand in mine, the embers glow", "Here are lines", "The world is hushed and white below"]';

test("happy path returns cleaned, deduped lines with CORS for the Pages origin; prompt carries the craft rules", async () => {
  _resetRate(); const e = env(LINES);
  const r = await worker.fetch(req({ line: "walking through the falling snow", mood: "love", syllables: 8, count: 24, rhymes: ["glow", "go"], rhythm: "DUM-da DUM da DUM-da DUM",
    echo: { word: "falling", words: ["calling", "crawling"] } }), e);
  assert.equal(r.status, 200); assert.equal(r.headers.get("Access-Control-Allow-Origin"), ORIGIN); assert.equal(r.headers.get("Cache-Control"), "no-store");
  const d = await r.json(); assert.deepEqual(d.lines, ["The world is hushed and white below", "Our footprints fading as we go", "I feel the winter wind blow", "Your hand in mine, the embers glow"]);
  const u = e.last.input.messages[1].content;
  assert.match(u, /truly rhymes with "snow"/); assert.match(u, /HARD LIMIT 7-9 syllables/); assert.match(u, /multi-syllable rhymes .* "falling snow"/);
  assert.match(u, /glow, go/); assert.match(u, /love/); assert.match(u, /calling, crawling/); assert.match(u, /DUM-da DUM/); assert.match(u, /Never end on filler/);
  assert.match(u, /Write 24 different/); assert.equal(e.last.model, "@cf/meta/llama-3.3-70b-instruct-fp8-fast");
  assert.deepEqual(d.sense, [9, 8, 7, 6]); assert.equal(e.calls, 2);   // editor pass scores every candidate
  const e2 = env(LINES); await worker.fetch(req({ line: "walking through snow again", judge: false }), e2); assert.equal(e2.calls, 1);
});
test("lyric lines are never cached, including legacy GET calls", async () => {
  _resetRate(); const e = env(LINES);
  const r1 = await worker.fetch(get("/lines", { line: "walking through the falling snow", count: 12 }), e);
  assert.equal(r1.status, 200); assert.equal(r1.headers.get("Cache-Control"), "no-store");
  const r2 = await worker.fetch(get("/lines", { line: "walking through the falling snow", count: 12 }), e);
  assert.equal((await r2.json()).cached, undefined); assert.equal(e.calls, 4);
  assert.equal((await worker.fetch(req(null, { method: "GET" }), e)).status, 405);
  const bad = await worker.fetch(get("/lines", { line: "" }), e); assert.equal(bad.status, 400); assert.equal(bad.headers.get("Cache-Control"), "no-store");
});
test("brainstorm returns grouped, cleaned rhymes", async () => {
  _resetRate();
  const e = env('Sure! {"perfect":["glow","Flow","snow","<b>"],"multi":["let it go","below"],"slant":["cold"],"phrases":["white glow", 5, "' + "x".repeat(70) + '"]}');
  const r = await worker.fetch(get("/brainstorm", { word: "snow", mood: "night" }), e);
  assert.equal(r.status, 200); const d = await r.json();
  assert.deepEqual(d.perfect, ["glow", "flow"]); assert.deepEqual(d.multi, ["let it go", "below"]); assert.deepEqual(d.slant, ["cold"]); assert.deepEqual(d.phrases, ["white glow"]);
  assert.match(e.last.input.messages[1].content, /Word: "snow"/); assert.match(e.last.input.messages[1].content, /night/);
  assert.equal((await worker.fetch(get("/brainstorm", { word: "Not A Word!" }), e)).status, 400);
  assert.equal((await worker.fetch(get("/brainstorm", { word: "snow" }), env("no json here"))).status, 502);
});
test("foreign origin and missing origin are rejected; preflight", async () => {
  _resetRate();
  assert.equal((await worker.fetch(req({ line: "x y" }, { origin: "https://evil.example" }), env(LINES))).status, 403);
  assert.equal((await worker.fetch(get("/lines", { line: "x y" }, { origin: "https://evil.example" }), env(LINES))).status, 403);
  assert.equal((await worker.fetch(req({ line: "x y" }, { origin: "" }), env(LINES))).status, 403);
  assert.equal((await worker.fetch(req({ line: "x y" }, { origin: "" }), Object.assign(env(LINES), { PROXY_KEY: "k" }))).status, 403);
  const pre = await worker.fetch(new Request("https://w/lines", { method: "OPTIONS", headers: { Origin: ORIGIN } }), env(LINES));
  assert.equal(pre.status, 204); assert.equal(pre.headers.get("Access-Control-Allow-Methods"), "POST, OPTIONS, GET");
  assert.equal((await worker.fetch(new Request("https://w/lines", { method: "OPTIONS", headers: { Origin: "https://evil.example" } }), env(LINES))).status, 403);
  assert.equal(corsHeaders("https://evil.example", {})["Access-Control-Allow-Origin"], undefined);
});
test("input validation and caps", async () => {
  _resetRate();
  for (const [b, code] of [[{}, 400], [{ line: "" }, 400], [{ line: "x".repeat(201) }, 400], [{ line: "a", mood: "bogus" }, 400],
    [{ line: "a", count: 31 }, 400], [{ line: "a", rhymes: ["<script>"] }, 400], [{ line: "a", context: "x".repeat(601) }, 400], ["not json", 400],
    [{ line: "a", exclude: Array(61).fill("x") }, 400], [{ line: "a", rhythm: "<x>" }, 400], [{ line: "a", echo: { word: "x", words: ["<"] } }, 400],
    [{ line: "a", seed: 5000 }, 400], [{ line: "a", judge: "yes" }, 400], ["x".repeat(13000), 413]])
    assert.equal((await worker.fetch(req(b, { ip: "9.9.9." + code + Math.random() }), env(LINES))).status, code, JSON.stringify(b).slice(0, 40));
  assert.equal((await worker.fetch(req(null, { method: "GET", path: "/health" }), env(LINES))).status, 200);
  assert.equal((await worker.fetch(req(null, { method: "GET", path: "/nope" }), env(LINES))).status, 404);
  assert.equal((await worker.fetch(req({ line: "a" }, { method: "PUT" }), env(LINES))).status, 405);
});
test("rate limiting per IP", async () => {
  _resetRate(); const codes = [];
  for (let i = 0; i < 22; i++) codes.push((await worker.fetch(req({ line: "falling snow " + i }, { ip: "7.7.7.7" }), env(LINES))).status);
  assert.deepEqual(codes.slice(0, 20), Array(20).fill(200)); assert.equal(codes[20], 429);
  assert.equal((await worker.fetch(req({ line: "falling snow" }, { ip: "8.8.8.8" }), env(LINES))).status, 200);
});
test("forced rhymes and invented spellings are removed before the response", async () => {
  _resetRate();
  const junkLines = ["every step I take is through the woe", "the city streets are empty as the tow",
    "frosty mornings turn to let it grow", "memories of you begin to bestow", "my footsteps quiet on the forest flow",
    "footsteps quiet on the frozen tow", "night air whispering a soft bestow",
    "The world is hushed and white below", "Our footprints fading as we go", "I feel the winter wind blow"];
  const e = env(JSON.stringify(junkLines));
  const r = await worker.fetch(req({ line: "walking through the falling snow", count: 6, judge: false }), e);
  assert.equal(r.status, 200);
  const d = await r.json();
  assert.deepEqual(d.lines, ["The world is hushed and white below", "Our footprints fading as we go", "I feel the winter wind blow"]);
  assert.equal(e.calls, 1);
  const bs = await worker.fetch(get("/brainstorm", { word: "snow" }, { ip: "4.4.4.4" }), env(JSON.stringify({
    perfect: ["glow", "soo"], multi: ["let it go", "let it grow"], slant: ["forso", "beho", "kno", "cold"],
    phrases: ["all about the woe", "white glow", "the tow", "forest flow"],
  })));
  assert.equal(bs.status, 200);
  const b = await bs.json();
  const flat = [...b.perfect, ...b.multi, ...b.slant, ...b.phrases];
  assert.deepEqual(b.perfect, ["glow"]);
  assert.deepEqual(b.multi, ["let it go"]);
  assert.deepEqual(b.slant, ["cold"]);
  assert.deepEqual(b.phrases, ["white glow"]);
  for (const bad of ["soo", "forso", "beho", "kno", "all about the woe", "let it grow", "the tow", "forest flow"]) assert.equal(flat.includes(bad), false, bad);
  assert.equal(keepText("let it go"), true);
  assert.equal(keepText("soo"), false);
  assert.equal(keepText("footsteps quiet on the frozen tow", "walking through the falling snow"), false);
  assert.equal(keepText("night air whispering a soft bestow"), false);
  assert.equal(keepText("The world is hushed and white below"), true);
  assert.equal(keepText("stalling in the cold below"), true);
  assert.equal(keepText("call someone for a tow"), true);
  assert.equal(keepText("still stuck on the frozen tow", "wheels locked in the frozen tow"), true);
  assert.equal(keepText("a soft bestow", "a soft bestow"), false);
  assert.equal(LEX.get("tow"), undefined);
  assert.equal(LEX.get("bestow") & 3, 2);
  assert.equal(LEX.get("glow") & 3, 1);
  assert.equal(LEX.get("below") & 3, 0);
  assert.equal(LEX.get("frozen") & 4, 4);
  assert.deepEqual(filterLines(["through the woe", "as we go"]), ["as we go"]);
  assert.deepEqual(filterBrainstorm({ perfect: ["soo", "glow"], multi: [], slant: [], phrases: [] }).perfect, ["glow"]);
});
test("fewer than three keepers is rewritten once", async () => {
  _resetRate();
  const first = JSON.stringify(["footsteps quiet on the frozen tow", "night air whispering a soft bestow", "The world is hushed and white below"]);
  const second = JSON.stringify(["Our footprints fading as we go", "I feel the winter wind blow", "Your hand in mine, the embers glow"]);
  let n = 0;
  const e = { calls: 0, AI: { run: async (_model, input) => {
    e.calls++;
    if (/strict, experienced lyric editor/.test(input.messages[0].content)) {
      const k = (input.messages[1].content.match(/^\d+\. /gm) || []).length;
      return { response: JSON.stringify(Array.from({ length: k }, () => 8)) };
    }
    n++; e.rewrite = input;
    return { response: n === 1 ? first : second };
  } } };
  const r = await worker.fetch(req({ line: "walking through the falling snow", count: 6, judge: false }), e);
  assert.equal(r.status, 200);
  const d = await r.json();
  assert.equal(e.calls, 2);
  assert.equal(d.lines.length >= 3, true);
  assert.deepEqual(d.lines, ["The world is hushed and white below", "Our footprints fading as we go", "I feel the winter wind blow", "Your hand in mine, the embers glow"]);
  assert.match(e.rewrite.messages[1].content, /frozen tow/);
  assert.match(e.rewrite.messages[1].content, /soft bestow/);
});
test("brainstorm prompt asks for a short list so a cold call stays small", () => {
  const u = buildBrainstorm({ word: "snow" })[1].content;
  assert.match(u, /"perfect": 12/);
  assert.match(u, /"phrases": 10/);
  assert.doesNotMatch(u, /"perfect": 30/);
});
test("a stalled editor pass still returns the written lines", async () => {
  _resetRate();
  const e = { calls: 0, JUDGE_MS: 40, AI: { run: async (_model, input) => {
    e.calls++;
    if (/strict, experienced lyric editor/.test(input.messages[0].content)) return new Promise(() => {});
    return { response: LINES };
  } } };
  const r = await worker.fetch(req({ line: "walking through the falling snow" }), e);
  assert.equal(r.status, 200);
  const d = await r.json();
  assert.ok(d.lines.length >= 2);
  assert.equal(d.sense, undefined);
  assert.equal(e.calls, 2);
});
test("AI failures map to 502 / 429 quota", async () => {
  _resetRate();
  assert.equal((await worker.fetch(req({ line: "a b" }), env(new Error("boom")))).status, 502);
  assert.equal((await worker.fetch(req({ line: "a c" }), env(new Error("4006: you have used up your daily free allocation of 10,000 neurons")))).status, 429);
  assert.equal((await worker.fetch(req({ line: "a d" }), env("Under the moon we glow"))).status, 200);
  assert.equal((await worker.fetch(req({ line: "a e" }), env(""))).status, 502);
});
test("parsers and model output shapes", () => {
  assert.deepEqual(parseLines('Sure! Here are some:\n1. "Under the moon we glow"\n2) Down the road we go\n- [Chorus]\n3. Down the road we go', "x"), ["Under the moon we glow", "Down the road we go"]);
  assert.equal(parseLines(JSON.stringify(Array.from({ length: 40 }, (_, i) => "line number " + i)), "x").length, 30);
  assert.equal(lastWord("Walking through the falling snow!"), "snow"); assert.equal(lastWord("rock'n'roll"), "rock'n'roll");
  assert.equal(validate({ line: "ok", exclude: ["a"], rhymes: ["go", "let it go"], count: 24, syllables: 9, mood: "night", end_word: "snow" }), null);
  assert.equal(validateBrainstorm({ word: "snow" }), null);
  assert.equal(buildMessages({ line: "hi there" }).length, 2); assert.equal(buildBrainstorm({ word: "snow" }).length, 2);
  assert.equal(modelText({ choices: [{ message: { content: "[\"a\"]" } }] }), "[\"a\"]");
  assert.equal(modelText({ output: [{ content: [{ type: "output_text", text: "hi" }] }] }), "hi");
  assert.deepEqual(parseJudge("scores: [7, 11, -2]", 3), [7, 10, 0]); assert.equal(parseJudge("[1,2]", 3), null); assert.equal(parseJudge("nope", 1), null);
  assert.deepEqual(parseBrainstorm('{"perfect":["a b c d e f g"]}', "x").perfect, []);
  assert.deepEqual(parseBrainstorm('{"perfect":["glow",],"multi":["let it go",], "phrases":["<b>","in the glow"]}', "snow"),
    { perfect: ["glow"], multi: ["let it go"], slant: [], phrases: ["in the glow"] });
});

test("obvious filler padding is rejected without blocking meaningful particles or deliberate ad-libs", () => {
  const source = "I know I will never go";
  const padded = ["I can not let go so so", "Oh oh oh oh", "I wanted to go and", "I will go yeah oh"];
  const useful = ["I just wanted to know", "I saw the gentle glow", "I watch the river flow though", "I know that too"];
  for (const line of padded) assert.equal(keepText(line, source), false, line);
  for (const line of useful) assert.equal(keepText(line, source), true, line);
  assert.equal(keepText("I still believe in you too","I never thought I'd see you"), true);
  assert.equal(keepText("yeah oh yeah","oh yeah oh"), true);
  assert.equal(keepText("I remember seeing you and","I came to see you and"), true);
  assert.deepEqual(filterLines([...padded,...useful],source),useful);
});

test("continuation and editor use the author's vocabulary and bounded context without stock imagery", async ()=>{
  _resetRate();
  const e=env(LINES);
  const context="I ain't ashamed of my vernacular\nUnapologetically verbose";
  const r=await worker.fetch(req({line:"walking through the falling snow",context,count:6}),e);
  assert.equal(r.status,200);
  assert.equal(e.calls,2);
  const [writer,editor]=e.inputs.map(x=>x.input.messages);
  assert.match(writer[0].content,/author's own vocabulary, register/);
  assert.match(writer[0].content,/dialect, contractions, and deliberate nonstandard language/);
  assert.match(writer[0].content,/not rewrite their existing lyrics/);
  assert.ok(writer[1].content.includes(context));
  assert.ok(editor[1].content.includes(context));
  assert.match(writer[1].content,/Do not impose objects, settings, stock metaphors/);
  assert.match(editor[1].content,/Reward continuity with the writer’s vocabulary/);
  assert.doesNotMatch(writer[0].content,/broken door|kitchen floor|city lights/);
  assert.match(writer[1].content,/same stressed vowel AND same ending sound/);
});


test("author punctuation and intentional unfamiliar internal words survive continuation without admitting new invented rhyme endings", async ()=>{
  _resetRate();
  const context="I’m not ashamed of xylovance";
  const kept=["'Cause I won't let that go", "I ain’t ready to let go", "Xylovance is all I know",
    "I keep my xylovance, and watch it flow"];
  const rejected=["I keep blarxovance and watch it flow","I know xylovance","I keep my hope\nthen let it go"];
  const input="I refuse to let the memories go";
  const mixed=[...kept,...rejected];
  assert.deepEqual(parseLines(JSON.stringify(mixed),input),[...kept,...rejected.slice(0,2)]);
  assert.deepEqual(parseLines(JSON.stringify(["I keep on talkin’","'Cause I'm still here,","I know,  I know"]),input),
    ["I keep on talkin’","'Cause I'm still here,","I know,  I know"]);
  assert.deepEqual(parseLines("1. \"I keep on talkin’\"\n2. 'Cause I won't go",input),
    ["I keep on talkin’","'Cause I won't go"]);
  assert.deepEqual(filterLines([...kept,...rejected.slice(0,2)],input,context),kept);
  assert.equal(keepText("I know xylovance",input,context),false);
  assert.equal(keepText("I keep blarxovance and watch it flow",input,context),false);
  assert.equal(keepText("'Cause I ain’t lettin’ xylovance go","I keep on lettin’ the memories flow",context),true);
  assert.equal(lastWord("I can’t"),"can't");
  assert.equal(lastWord("I’m still here"),"here");
  const e=env(JSON.stringify(mixed));
  const r=await worker.fetch(req({line:input,context,count:8}),e);
  assert.equal(r.status,200);
  const reply=await r.json();
  assert.deepEqual(reply.lines,kept);
  assert.deepEqual(reply.sense,[9,8,7,6]);
  assert.equal(e.calls,2);
  const [writer,judge]=e.inputs.map(x=>x.input.messages);
  assert.match(writer[0].content,/Do not reverse an explicit denial/);
  assert.match(judge[1].content,/reversed negation/);
  assert.ok(writer[1].content.includes(context) && judge[1].content.includes(context));
  for(const line of kept)assert.ok(judge[1].content.includes(line));
  assert.equal(filterBrainstorm({perfect:["xylovance"]}, "snow").perfect.length,0);
});

test("deployment allowlist preserves the public app and exactly one owner-private preview", async () => {
  _resetRate();
  const config = readFileSync(new URL("../wrangler.toml", import.meta.url), "utf8");
  const configured = config.match(/^ALLOWED_ORIGINS\s*=\s*"([^"]+)"$/m)?.[1];
  const preview = "https://sound-similar-chris-preview.christophbria.chatgpt.site";
  assert.deepEqual(configured?.split(","), [ORIGIN,preview]);
  const e=env(LINES,{ALLOWED_ORIGINS:configured});
  for (const origin of [ORIGIN,preview]) {
    const p=await worker.fetch(req(null,{method:"OPTIONS",origin}),e);
    assert.equal(p.status,204);
    assert.equal(p.headers.get("Access-Control-Allow-Origin"),origin);
    assert.equal(p.headers.get("Vary"),"Origin");
  }
  for(const origin of ["https://evil.example",preview+".evil.example",preview+"/", "null"]) {
    const p=await worker.fetch(req(null,{method:"OPTIONS",origin}),e);
    assert.equal(p.status,403);
    assert.equal(p.headers.get("Access-Control-Allow-Origin"),null);
  }
  assert.equal(e.calls,0);
  const r=await worker.fetch(req({line:"walking through the falling snow",count:4,judge:false},{origin:preview}),e);
  assert.equal(r.status,200);
  assert.equal(r.headers.get("Access-Control-Allow-Origin"),preview);
  assert.equal(r.headers.get("Cache-Control"),"no-store");
  assert.equal((await r.json()).lines.length,4);
  assert.equal(e.calls,1);
});
