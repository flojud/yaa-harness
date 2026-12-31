/* Tests für opencode.mjs: node --test scripts/test_opencode.mjs
OpenCode ist nachgebaut, die Python-Skripte, Git und die Gates sind echt. */

import assert from "node:assert/strict"
import { execFileSync, spawn, spawnSync } from "node:child_process"
import { chmodSync, cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, symlinkSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { delimiter, dirname, join } from "node:path"
import { after, test } from "node:test"
import { fileURLToPath, pathToFileURL } from "node:url"
import { python, WINDOWS } from "./python.mjs"

const SOURCE = dirname(dirname(fileURLToPath(import.meta.url)))
const TMP = realpathSync.native(mkdtempSync(join(tmpdir(), "yaah-")))
after(() => rmSync(TMP, { recursive: true, force: true, maxRetries: 5 }))

// Kopie ohne Werkzeuge und ein PATH mit dem Nötigsten, damit nichts vom Rechner abhängt oder ins Netz geht.
const HOME = join(TMP, "plugin")
for (const name of ["opencode.mjs", "scripts", "agents", "skills", "conventions", "package.json", "requirements.txt"]) {
  cpSync(join(SOURCE, name), join(HOME, name), { recursive: true, filter: (f) => !f.includes("__pycache__") })
}
mkdirSync(join(HOME, ".tools"))
cpSync(join(HOME, "requirements.txt"), join(HOME, ".tools/requirements.txt")) // gilt als installiert
mkdirSync(join(HOME, "node_modules/.bin"), { recursive: true })
writeFileSync(join(HOME, "node_modules/.bin/ocr"), "#!/bin/sh\necho Regel\n")
chmodSync(join(HOME, "node_modules/.bin/ocr"), 0o755)
const BIN = join(TMP, "bin")
mkdirSync(BIN)
const which = (tool) => execFileSync(WINDOWS ? "where" : "which", [tool], { encoding: "utf8" }).split(/\r?\n/)[0]
const [PYTHON, ...FIXED] = python()
const EXE = execFileSync(PYTHON, ["-c", "import sys; print(sys.executable)"], { encoding: "utf8" }).trim()
let paths = [BIN, "/bin"]
if (WINDOWS) {
  // Git findet seine Teile nur am eigenen Ort, sleep bringt Git Bash mit.
  writeFileSync(join(BIN, "make"), `#!/bin/sh\nexec "${which("make").replaceAll("\\", "/")}" "$@"\n`)
  paths = [BIN, dirname(which("git")), dirname(EXE)]
} else {
  for (const tool of ["git", "make", "sleep"]) symlinkSync(which(tool), join(BIN, tool))
  symlinkSync(EXE, join(BIN, "python3"))
}
Object.assign(process.env, { PATH: paths.join(delimiter), GIT_CONFIG_GLOBAL: WINDOWS ? "nul" : "/dev/null", PYTHONDONTWRITEBYTECODE: "1" })
const run = (args, options) => spawnSync(PYTHON, [...FIXED, ...args], { encoding: "utf8", ...options })
for (const role of ["AUTHOR", "COMMITTER"]) for (const key of ["NAME", "EMAIL"]) process.env[`GIT_${role}_${key}`] = "t@example.com"

const { default: plugin, refusal, changes } = await import(pathToFileURL(join(HOME, "opencode.mjs")))
const LAW = run(["-c", "import sys; sys.path.insert(0, sys.argv[1]); import test_gate; print(test_gate.LAW, end='')", join(HOME, "scripts")]).stdout.replaceAll("\r\n", "\n")
const sleep = (ms) => new Promise((done) => setTimeout(done, ms))
const until = async (check) => {
  for (let i = 0; i < 100; i++) {
    if (await check()) return
    await sleep(50)
  }
  assert.fail("Zeit abgelaufen")
}

let count = 0
function project() {
  const dir = join(TMP, `repo${++count}`)
  mkdirSync(join(dir, ".yaah/memory/demo"), { recursive: true })
  mkdirSync(join(dir, ".yaah/draft"))
  const git = (...args) => execFileSync("git", args, { cwd: dir, encoding: "utf8" })
  git("init", "-q", "-b", "main")
  writeFileSync(join(dir, "Makefile"), "test:\n\t@test -f a.txt\n")
  git("add", "Makefile")
  git("commit", "-qm", "init")
  writeFileSync(join(dir, ".yaah/memory/demo/tasks.json"), JSON.stringify({ tasks: [{ id: "T1", title: "Suche", description: "x" }] }))
  return { dir, git, state: () => JSON.parse(readFileSync(join(dir, ".git/yaah-run.json"), "utf8")) }
}

/** Subagents, die alles richtig machen. */
const good = ({ agent, text, dir }) => {
  if (agent === "yaah:developer") writeFileSync(join(dir, "a.txt"), "a")
  if (text.includes("Schritt audit")) writeFileSync(join(dir, ".yaah/memory/audit.md"), "# Audit\nNichts.\n")
  return { text: `${text}\n- a.txt\n${{ "yaah:simplifier": "SIMPLIFY", "yaah:code-reviewer": "REVIEW", "yaah:product-owner": "ABNAHME" }[agent]}: ok` }
}

/** Nachbau der Teile von OpenCode, die der Adapter benutzt. */
async function host(dir, play = good, { version = "2.7.0", options, deaf } = {}) {
  const [all, forms, titles] = [new Map(), new Map(), []]
  const [hooks, tools, commands, agents] = [{}, {}, {}, {}]
  const pick = ({ sessionID }) => all.get(sessionID)
  async function turn(s, text) {
    const end = (outcome, error) => s.messages.push({ type: "idle", outcome, error })
    const stopped = new Promise((done) => (s.stop = () => done("stopped")))
    try {
      await hooks.context({ sessionID: s.id, agent: s.agent, system: [], messages: [{ role: "user" }] })
    } catch {
      return end("interrupted")
    }
    const r = await Promise.race([play({ agent: s.agent, text, dir, round: ++s.rounds }), stopped])
    if (r === "stopped") return end("interrupted")
    if (r.silent) return
    if (r.compact) s.messages = [{ type: "compaction", status: "completed" }]
    s.messages.push({ type: "assistant", finish: r.error ? "error" : "stop", error: r.error, content: [{ type: "text", text: r.text ?? "" }] })
    end(r.outcome ?? (r.error ? "failed" : "succeeded"), r.error)
  }
  const session = {
    hook: async (name, run) => (hooks[name] = run),
    create: async (s) => {
      const made = { ...s, id: `ses_${++count}`, messages: [], rounds: 0 }
      all.set(made.id, made)
      return made
    },
    get: async (s) => pick(s),
    update: async ({ title, ...s }) => titles.push((pick(s).title = title)),
    context: async (s) => [...pick(s).messages],
    prompt: async ({ text, ...s }) => {
      const message = { id: `msg_${++count}`, type: "user", text }
      pick(s).messages.push(message)
      if (pick(s).agent) pick(s).running = turn(pick(s), text)
      return message
    },
    wait: (s) => pick(s).running,
    interrupt: (s) => (deaf ? new Promise(() => {}) : Promise.resolve(pick(s).stop?.())),
    form: {
      create: async (f) => forms.set("f", { ...f, id: "f", state: { status: "pending" } }).get("f"),
      get: async () => forms.get("f"),
      cancel: async () => (forms.get("f").state = { status: "cancelled" }),
    },
  }
  await plugin.setup({
    app: { version }, location: { directory: dir }, options, session,
    agent: { transform: async (run) => run({ update: (name, change) => change((agents[name] = {})) }) },
    command: { transform: async (run) => run({ add: (c) => (commands[c.name] = c) }) },
    permission: { hook: async (name, run) => (hooks[name] = run) },
    tool: { hook: async (name, run) => (hooks[name] = run), transform: async (run) => run({ add: (t) => (tools[t.name] = t) }) },
  })
  const main = await session.create({ title: "Mein Titel" })
  main.messages.push({ type: "assistant", model: { providerID: "sitzung", id: "modell" } })
  const call = (name, input = {}, more = {}) =>
    tools[name].execute(input, { sessionID: main.id, agent: "build", signal: new AbortController().signal, ...more })
  const start = () => {
    const r = run([join(HOME, "scripts/gate.py"), "start", main.id, "demo"], { cwd: dir })
    assert.equal(r.status, 0, r.stderr)
  }
  return { main, hooks, commands, agents, forms, titles, session, call, start, kids: () => [...all.values()].filter((s) => s.parentID) }
}

const implement = async (h, more) => (await h.call("yaah_run", { phase: "implement" }, more)).content

test("ein Lauf: rot geht zurück ans Kind, grün weiter bis zum Merge", async () => {
  const { dir, git } = project()
  const h = await host(dir, (p) => (p.agent === "yaah:developer" && p.round === 1 ? { text: "" } : good(p)), { options: { models: { mid: "a/b/c" } } })
  h.start()
  assert.equal(JSON.parse(await implement(h)).result, "abgenommen")
  const [first] = h.kids()
  assert.equal(first.rounds, 2)
  assert.match(first.messages.filter((m) => m.type === "user")[1].text, /Gate `.*` rot/)
  assert.deepEqual(first.model, { providerID: "a", id: "b/c" })
  assert.deepEqual(h.kids().at(-1).model, { providerID: "sitzung", id: "modell" })
  assert.deepEqual(h.kids().map((k) => k.title.replace(/^\S+ · /, "")).slice(1), ["T1 Suche", "simplify", "code-review", "acceptance", "audit"])
  assert.ok(h.titles.includes("Mein Titel · yaah 1/2: Gates"))
  assert.equal(h.main.title, "Mein Titel")
  assert.equal(git("branch", "--show-current").trim(), "main")
  assert.ok(existsSync(join(dir, "a.txt")))
})

test("Verbote hängen an der Session des Kindes", async () => {
  const { dir } = project()
  const h = await host(dir)
  h.start()
  await implement(h)
  const denied = (agent) => h.kids().find((k) => k.agent === agent).permissions.filter((p) => p.resource === "*" && p.effect === "deny").map((p) => p.action)
  assert.deepEqual(denied("yaah:developer"), ["subagent", "question", "cd", "yaah_run", "yaah_ratify"])

  const plan = project()
  writeFileSync(join(plan.dir, ".yaah/memory/demo/request.md"), "Baue a.")
  rmSync(join(plan.dir, ".yaah/memory/demo/tasks.json"))
  const p = await host(plan.dir, () => ({ error: { message: "genug" } }))
  assert.equal(run([join(HOME, "scripts/plan.py"), "start", p.main.id, "demo"], { cwd: plan.dir }).status, 0)
  await assert.rejects(p.call("yaah_run", { phase: "plan" }), /1\/6 · user stories.*genug/s)
  assert.ok(p.kids()[0].permissions.some((r) => r.action === "shell" && r.resource === "*" && r.effect === "deny"))
})

test("nach einer Kompaktierung beginnt ein frisches Kind mit Auftrag und Meldung", async () => {
  const { dir } = project()
  let kids = 0
  const h = await host(dir, (p) => (p.agent === "yaah:developer" && kids++ === 0 ? { text: "", compact: true } : good(p)))
  h.start()
  assert.equal(JSON.parse(await implement(h)).result, "abgenommen")
  const [, second] = h.kids()
  assert.match(second.messages[0].text, /^Setze Task .*Gate `.*` rot/s)
})

test("der Notdeckel hält eine endlose Schleife an", async () => {
  const { dir } = project()
  const h = await host(dir)
  h.start()
  const script = join(HOME, "scripts/plan.py")
  const kept = readFileSync(script)
  writeFileSync(script, "import sys\nprint('nein', file=sys.stderr)\nsys.exit(2)\n")
  try {
    await assert.rejects(implement(h), /nein/)
  } finally {
    writeFileSync(script, kept)
  }
  assert.equal(h.kids()[0].rounds, 8)
})

test("nur die Hauptsession, nur ihr Lauf, nur einer zugleich", async () => {
  const { dir } = project()
  const h = await host(dir, async (p) => {
    await sleep(300)
    return good(p)
  })
  await assert.rejects(implement(h), /zuerst `start`/)
  h.start()
  await assert.rejects(implement(h, { agent: "yaah:developer" }), /nur die Hauptsession/)
  const child = await h.session.create({ parentID: h.main.id })
  await assert.rejects(implement(h, { sessionID: child.id }), /nur die Hauptsession/)
  const other = await h.session.create({ title: "fremd" })
  await assert.rejects(implement(h, { sessionID: other.id }), /zuerst `start`/)
  const running = implement(h)
  await sleep(100)
  await assert.rejects(implement(h), /läuft schon/)
  assert.equal(JSON.parse(await running).result, "abgenommen")
})

test("Esc, während ein Agent arbeitet, auch wenn das Stoppen hängt", async () => {
  const { dir, state } = project()
  const h = await host(dir, () => new Promise(() => {}), { deaf: true })
  h.start()
  const esc = new AbortController()
  const running = implement(h, { signal: esc.signal })
  await until(() => h.kids()[0]?.rounds)
  const from = Date.now()
  esc.abort()
  assert.match(await running, /Vom Nutzer abgebrochen bei „1\/2 · B1/)
  assert.ok(Date.now() - from < 5000)
  assert.equal(state().tasks[0].attempts, undefined)
})

test("Esc, während ein Gate läuft, das SIGINT ignoriert", async () => {
  const { dir, state } = project()
  const h = await host(dir)
  h.start() // probiert die Gates aus, deshalb hängt das Gate erst danach
  writeFileSync(join(dir, "Makefile"), "test:\n\t@trap '' INT TERM; while :; do echo x >> beat; sleep 0.1; done\n")
  const esc = new AbortController()
  const running = implement(h, { signal: esc.signal })
  await until(() => existsSync(join(dir, "beat")))
  assert.equal(h.main.title, "Mein Titel · yaah 1/2: Gates")
  const from = Date.now()
  esc.abort()
  assert.match(await running, /Vom Nutzer abgebrochen/)
  assert.ok(Date.now() - from < 5000)
  const beat = readFileSync(join(dir, "beat"), "utf8")
  await sleep(500)
  assert.equal(readFileSync(join(dir, "beat"), "utf8"), beat, "das Gate läuft weiter")
  rmSync(join(dir, "beat"))
  assert.equal(h.main.title, "Mein Titel")
  assert.equal(state().tasks[0].attempts, undefined)
  // Danach geht es am selben Schritt weiter.
  writeFileSync(join(dir, "Makefile"), "test:\n\t@test -f a.txt\n")
  assert.equal(JSON.parse(await implement(h)).result, "abgenommen")
})

test("Modellfehler, fehlende Antwort und ein unterbrochenes Kind halten an, ohne einen Versuch zu kosten", async () => {
  for (const [answer, why] of [[{ error: { message: "Kontingent erschöpft" } }, /Kontingent erschöpft/], [{ silent: true }, /keine Antwort/], [{ text: "halb", outcome: "interrupted" }, /interrupted/]]) {
    const { dir, state } = project()
    const h = await host(dir, () => answer)
    h.start()
    await assert.rejects(implement(h), why)
    assert.equal(state().tasks[0].attempts, undefined)
    assert.equal(h.main.title, "Mein Titel")
  }
})

test("Aufsicht: ohne yaah_run arbeitet kein yaah-Agent", async () => {
  const { dir } = project()
  let worked = false
  const h = await host(dir, () => {
    worked = true
    return { text: "" }
  })
  const orphan = await h.session.create({ parentID: h.main.id, agent: "yaah:developer" })
  await h.session.prompt({ sessionID: orphan.id, text: "weiter" })
  await orphan.running
  assert.equal(worked, false)
  assert.equal(orphan.messages.at(-1).outcome, "interrupted")
  assert.throws(() => h.hooks["execute.before"]({ agent: "yaah:developer", sessionID: orphan.id, tool: "write" }), /yaah_run/)
  h.hooks["execute.before"]({ agent: "build", sessionID: h.main.id, tool: "write", input: {} })
  assert.throws(() => h.hooks["execute.before"]({ agent: "build", sessionID: h.main.id, tool: "cd", input: { path: ".yaah/memory" } }), /yaah/)
})

test("Hauptsession: Meldungen der Kinder verschwinden und wecken sie nicht", async () => {
  const { dir } = project()
  const h = await host(dir, () => new Promise(() => {}))
  const report = { role: "user", metadata: { source: "subagent", agent: "yaah:developer" } }
  const foreign = { role: "user", metadata: { source: "subagent", agent: "explore" } }
  const see = async (...messages) => {
    const event = { sessionID: h.main.id, agent: "build", system: [], messages }
    await h.hooks.context(event)
    return event
  }
  const tool = [{ role: "user" }, { role: "assistant" }, { role: "tool" }]
  assert.deepEqual((await see(...tool, report)).messages, tool) // yaah_run ist fertig, der Bericht folgt
  assert.deepEqual((await see(...tool, foreign)).messages, [...tool, foreign])
  await assert.rejects(see({ role: "user" }, { role: "assistant" }, report), /Nichts Neues/)
  h.start()
  const esc = new AbortController()
  const running = implement(h, { signal: esc.signal })
  await until(() => h.kids()[0]?.rounds)
  esc.abort()
  await running
  await assert.rejects(see(...tool, report), /Nichts Neues/) // sonst arbeitete sie nach Esc ungefragt weiter
  await see(...tool, report, { role: "user" })
  await see(...tool, report)
})

test("die Governance gilt in normalen Sitzungen, wenn AGENTS.md auf sie verweist", async () => {
  const { dir } = project()
  const h = await host(dir)
  const system = async () => {
    const event = { sessionID: h.main.id, agent: "build", system: [], messages: [{ role: "user" }] }
    await h.hooks.context(event)
    return event.system.map((s) => s.text).join()
  }
  writeFileSync(join(dir, ".yaah/memory/governance.md"), LAW)
  assert.equal(await system(), "")
  writeFileSync(join(dir, "AGENTS.md"), "Es gilt @.yaah/memory/governance.md.")
  assert.ok((await system()).includes(LAW))
})

test("gesperrte Dateien, egal wie der Pfad geschrieben ist", () => {
  const { dir } = project()
  symlinkSync(".yaah/memory", join(dir, "link"))
  mkdirSync(join(dir, "sub"))
  writeFileSync(join(dir, ".env"), "")
  symlinkSync(".env", join(dir, "harmlos.txt"))
  const no = (agent, action, resource, from = dir) => Boolean(refusal({ agent, action, resources: ["ok.txt", resource].slice(agent === "yaah:architect" ? 1 : 0) }, from))
  for (const name of ["governance.md", "GOVERNANCE.md", "rules.json"]) {
    for (const path of [`.yaah/memory/${name}`, `./sub/../.yaah/memory/${name}`, join(dir, ".yaah/memory", name), `link/${name}`]) {
      for (const agent of ["build", undefined, "yaah:developer"]) assert.ok(no(agent, "edit", path), `${agent} ${path}`)
    }
  }
  assert.ok(no("build", "edit", "../.yaah/memory/governance.md", join(dir, "sub")))
  assert.ok(!no("build", "read", ".yaah/memory/governance.md"))
  assert.ok(!no("build", "edit", "docs/governance.md"))
  for (const path of [".env", "apps/web/.env.local", "prod.env", ".env.production.local", "harmlos.txt"]) {
    for (const action of ["read", "edit"]) assert.ok(no("yaah:developer", action, path), path)
  }
  assert.ok(!no("build", "read", ".env"))
  for (const path of ["apps/.env.example", "src/env.ts", ".envrc"]) assert.ok(!no("yaah:developer", "edit", path), path)
  assert.ok(no("yaah:architect", "edit", "src/a.py"))
  assert.ok(no("yaah:architect", "edit", ".yaah/memory/../../src/a.py"))
  assert.ok(!no("yaah:architect", "edit", ".yaah/memory/demo/architecture.md"))
  assert.ok(!no("yaah:architect", "edit", "../.yaah/memory/demo/architecture.md", join(dir, "sub")))
})

test("Ratifizierung: nur mit Ja, und geschrieben wird der geprüfte Text", async () => {
  const { dir } = project()
  const target = join(dir, ".yaah/memory/governance.md")
  const draft = join(dir, ".yaah/draft/governance.md")
  const h = await host(dir)
  const ask = async (text, answer, meanwhile, signal) => {
    writeFileSync(draft, text)
    h.forms.clear()
    const running = h.call("yaah_ratify", {}, signal && { signal })
    await Promise.race([running, until(() => h.forms.size)])
    if (meanwhile) meanwhile()
    if (answer) h.forms.get("f").state = { status: "answered", answer: { answer } }
    return (await running).content
  }
  await assert.rejects(ask("# Governance\n"), /Es fehlt/)
  assert.match(await ask(LAW, "SEC-1 ist zu streng"), /Nicht ratifiziert.*SEC-1 ist zu streng/)
  const esc = new AbortController()
  assert.match(await ask(LAW, null, () => esc.abort(), esc.signal), /Nicht ratifiziert/)
  assert.equal(h.forms.get("f").state.status, "cancelled")
  assert.ok(!existsSync(target))
  assert.match(await ask(LAW, "ja", () => writeFileSync(draft, "untergeschoben")), /Ratifiziert/)
  assert.equal(readFileSync(target, "utf8"), LAW)
  await assert.rejects(h.call("yaah_ratify", {}, { agent: "yaah:architect" }), /nur die Hauptsession/)
  const old = await host(dir, good, { version: "2.6.7" })
  await assert.rejects(old.call("yaah_ratify"), /Vor 2\.7\.0/)
})

test("die Frage zur Ratifizierung nennt, was sich ändert", () => {
  const text = "## Regeln\n### SEC S\n#### SEC-1: A\nNIE x.\n#### SEC-2: B\nNIE y.\n### UX U\n#### UX-1: C\nIMMER z.\n"
  const next = `Neu.\n${text.replace("NIE y", "NIE q").replace("UX-1: C", "UX-2: C")}`
  assert.deepEqual(changes("", text), ["3 Regeln, erste Fassung"])
  assert.deepEqual(changes(text, text), ["3 Regeln"])
  assert.deepEqual(changes(text, next), ["3 Regeln", "neu: UX-2", "geändert: SEC-2", "gestrichen: UX-1", "Text außerhalb der Regeln geändert"])
})

test("Befehle und Agents kommen aus skills/ und agents/", async () => {
  const { dir } = project()
  const h = await host(dir, good, { version: "2.5.1" })
  assert.deepEqual(Object.keys(h.commands), ["yaah:plan", "yaah:implement", "yaah:init"])
  assert.equal(Object.keys(h.agents).length, 6)
  for (const agent of Object.values(h.agents)) assert.ok(agent.system && agent.description && agent.mode === "subagent")
  for (const command of Object.values(h.commands)) {
    await command.execute({ sessionID: h.main.id, prompt: { text: "Baue $& und $1" }, delivery: "steer" })
    const { text } = h.main.messages.at(-1)
    assert.doesNotMatch(text, /\$\{CLAUDE|\$ARGUMENTS/)
    assert.equal(text.includes("Baue $& und $1"), command.name !== "yaah:init")
    assert.equal(text.includes("Vor 2.7.0"), command.name === "yaah:init")
    assert.ok(text.includes(`node "${HOME}/scripts/python.mjs" `))
    if (command.name !== "yaah:init") {
      assert.match(text, /## 1\.[\s\S]* start "ses_[\s\S]*## 2\.[\s\S]*`yaah_run` mit[\s\S]*## 3\. Bericht/)
      assert.doesNotMatch(text, /\.py" next|agent` und `prompt/)
    }
  }
  for (const models of [{ complex: "ohne-anbieter" }, { opus: "a/b" }]) await assert.rejects(host(dir, good, { options: { models } }), /yaah: Option models/)
})

test("python.mjs reicht Eingabe, Ausgabe, Exit-Code und Umlaute durch", () => {
  const launch = (...args) => spawnSync(process.execPath, [join(HOME, "scripts/python.mjs"), ...args], { encoding: "utf8", input: "ä✓" })
  writeFileSync(join(HOME, "scripts/echo.py"), "import sys\nprint(sys.argv[1:], sys.stdin.read())\nprint('rot', file=sys.stderr)\nsys.exit(2)\n")
  const r = launch("echo.py", "a b", 'c"d')
  assert.deepEqual([r.status, r.stdout.trim(), r.stderr.trim()], [2, `['a b', 'c"d'] ä✓`, "rot"])
})

test("ein Abbruch erreicht das Gate auch über python.mjs", { skip: WINDOWS && "Windows kennt keine Signale, dort beendet der Job das Gate" }, async () => {
  const { dir } = project()
  writeFileSync(join(dir, "Makefile"), "test:\n\t@trap '' INT TERM; while :; do echo x >> beat; sleep 0.1; done\n")
  const p = spawn(process.execPath, [join(HOME, "scripts/python.mjs"), "gate.py", "check"], { cwd: dir, stdio: "ignore" })
  await until(() => existsSync(join(dir, "beat")))
  p.kill("SIGTERM")
  await new Promise((done) => p.on("exit", done))
  const beat = readFileSync(join(dir, "beat"), "utf8")
  await sleep(500)
  assert.equal(readFileSync(join(dir, "beat"), "utf8"), beat)
})
