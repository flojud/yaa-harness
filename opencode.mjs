/* yaah für OpenCode v2, ab 2.5.1, `/yaah:init` ab 2.7.0.

Gates, Zustand, Regeln und Anleitungen sind dieselben wie in Claude Code. Diese Datei übersetzt nur:
Befehle aus skills/, Agents aus agents/, und statt der Hooks das Werkzeug `yaah_run`, das die Schleife fährt. */

import { spawn, spawnSync } from "node:child_process"
import { existsSync, readFileSync, readdirSync, realpathSync } from "node:fs"
import { mkdir, readFile, writeFile } from "node:fs/promises"
import { basename, dirname, join, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import { python as interpreter, WINDOWS } from "./scripts/python.mjs"

const HOME = dirname(fileURLToPath(import.meta.url))
const LAW = ".yaah/memory/governance.md"
const AUTHORS = ["yaah:product-owner", "yaah:architect"] // schreiben nur unter .yaah/memory/
const TIERS = { opus: "complex", sonnet: "mid", haiku: "low" } // Modell in agents/ und gate.py → Name in der Option `models`
const ROUNDS = 8 // Notdeckel je Kind. Die echten Grenzen setzen gate.py und plan.py
const GRACE = 1500 // ms je Abbruchschritt. OpenCode lässt nach Esc 5 s zum Aufräumen
const TOO_OLD = "Vor 2.7.0 zeigt OpenCode die Frage zur Ratifizierung nicht an. Der Entwurf bleibt in .yaah/draft/ liegen, ratifiziere ihn nach dem Update oder in Claude Code mit /yaah:init."
const NEEDED = ["create", "get", "prompt", "wait", "context", "interrupt", "update", "form"]

// Global, damit ein Neuladen des Plugins ein laufendes Kind nicht zum Waisenkind macht.
const KEY = Symbol.for("yaah")
globalThis[KEY] ??= { watched: new Set(), busy: new Set(), stopped: new Set() }
const state = globalThis[KEY]
const repos = new Map()

const sleep = (ms) => new Promise((done) => setTimeout(done, ms))
const ours = (agent) => Boolean(agent?.startsWith("yaah:"))

function repo(dir) {
  if (!repos.has(dir)) {
    const r = spawnSync("git", ["rev-parse", "--show-toplevel", "--absolute-git-dir"], { cwd: dir, encoding: "utf8", windowsHide: true })
    if (r.status !== 0) return null
    const [root, git] = r.stdout.trim().split("\n")
    repos.set(dir, { root, git })
  }
  return repos.get(dir)
}

function document(file) {
  const [, head, body] = readFileSync(join(HOME, file), "utf8").match(/^---\n([\s\S]*?)\n---\n([\s\S]*)$/)
  const fields = head.split("\n").map((line) => [line.slice(0, line.indexOf(":")), line.slice(line.indexOf(":") + 1).trim()])
  return { ...Object.fromEntries(fields), body: body.trim() }
}

/** Startet ein Skript. Bei Abbruch beendet gate.py auf SIGINT sein Gate selbst, SIGKILL ist nur der Notausgang.
 * Unter Windows beendet SIGINT Python sofort, und mit Python endet dort jedes Gate. */
function python(script, args, { cwd, input = "", signal }) {
  return new Promise((done, fail) => {
    const env = { ...process.env, CLAUDE_PROJECT_DIR: cwd }
    const [name, ...fixed] = interpreter()
    // detached öffnete unter Windows ein eigenes Fenster
    const p = spawn(name, [...fixed, join(HOME, "scripts", script), ...args], { cwd, env, detached: !WINDOWS, windowsHide: true })
    const text = { out: "", err: "" }
    let timer
    const stop = () => {
      p.kill("SIGINT")
      timer = setTimeout(() => {
        try {
          process.kill(-p.pid, "SIGKILL")
        } catch {
          // schon beendet
        }
        fail(new Error("abgebrochen"))
      }, GRACE)
    }
    p.stdout.setEncoding("utf8").on("data", (d) => (text.out += d))
    p.stderr.setEncoding("utf8").on("data", (d) => (text.err += d))
    p.stdin.on("error", () => {}) // das Skript endet, ohne die Eingabe zu lesen
    p.on("error", fail)
    p.on("close", (code) => {
      clearTimeout(timer)
      signal?.removeEventListener("abort", stop)
      if (signal?.aborted) fail(new Error("abgebrochen"))
      else done({ code, ...text })
    })
    p.stdin.end(input)
    if (signal?.aborted) stop()
    else signal?.addEventListener("abort", stop, { once: true })
  })
}

/** Pfade mit `/`, damit die Muster unten auch unter Windows passen. */
const slashed = (path) => (WINDOWS ? path.replaceAll("\\", "/") : path)

/** Löst Symlinks und unter Windows Kurznamen wie GOVERN~1.MD auf, auch wenn die Datei selbst noch fehlt. */
function real(path) {
  try {
    return slashed((WINDOWS ? realpathSync.native : realpathSync)(path))
  } catch {
    return slashed(dirname(path) === path ? path : join(real(dirname(path)), basename(path)))
  }
}

/** Grund, aus dem ein Dateizugriff verboten ist. `edit` steht bei OpenCode für edit, write und patch. */
export function refusal({ agent, action, resources }, dir) {
  if (action !== "edit" && action !== "read") return
  for (const resource of resources) {
    const named = resolve(dir, resource)
    const path = real(named)
    if (ours(agent) && [slashed(named), path].some((p) => /\.env(\.(?!example$)[^/]*)?$/i.test(p))) {
      return "Dateien mit Zugangsdaten sind für yaah-Agents gesperrt. Welche Namen es gibt, steht in .env.example."
    }
    if (action === "read") continue
    if (/\/\.yaah\/memory\/governance\.md$/i.test(path)) {
      return "Die Governance ändert nur ein Mensch. Ihre Regeln gelten ausnahmslos, finde einen Weg innerhalb. Ratifiziert wird in /yaah:init mit `yaah_ratify`."
    }
    if (/\/\.yaah\/memory\/rules\.json$/i.test(path)) {
      return "rules.json schreibt nur `rules.py install`, nachdem jede Prüfung bewiesen ist."
    }
    const root = AUTHORS.includes(agent) && real(repo(dir)?.root ?? dir)
    if (root && !path.toLowerCase().startsWith(`${root}/.yaah/memory/`.toLowerCase())) {
      return "Du schreibst nur unter .yaah/memory/, keinen Code."
    }
  }
}

/** Verbote für ein Kind. Sie gehören an die Session: Rechte am Agent überstimmt die Konfiguration des Nutzers. */
function denials(phase, tools) {
  const actions = ["subagent", "question", "cd", "yaah_run", "yaah_ratify"]
  if (phase === "plan" || !tools.includes("Bash")) actions.push("shell") // kein Planungsschritt braucht sie
  if (!tools.includes("Write")) actions.push("edit")
  return [
    ...actions.map((action) => ({ action, resource: "*", effect: "deny" })),
    { action: "shell", resource: "git push *", effect: "deny" },
  ]
}

function models(options) {
  return Object.fromEntries(
    Object.entries(options?.models ?? {}).map(([tier, name]) => {
      const [, providerID, id] = String(name).match(/^([^/]+)\/(.+)$/) ?? []
      if (!id || !Object.values(TIERS).includes(tier)) {
        throw new Error(`yaah: Option models.${tier} = ${name}. Erwartet wird complex, mid oder low mit "anbieter/modell".`)
      }
      return [tier, { providerID, id }]
    }),
  )
}

/** Ersetzt in der Anleitung den Abschnitt „2. Schleife“. */
const loop = (phase) => `## 2. Schleife

Rufe genau einmal \`yaah_run\` mit \`{"phase": "${phase}"}\` auf. Das ist ein Werkzeug aus deiner Werkzeugliste, kein Befehl für die Shell. Es startet nacheinander alle Subagents, prüft ihre Arbeit und liefert am Ende den Bericht. Das dauert, warte darauf.

- Starte selbst keinen Subagent, ändere keine Datei und stelle keine Rückfragen.
- Meldet es einen Abbruch oder Fehler, nenne dem Nutzer Ursache und nächsten Schritt und beende dich.

`

const INIT = `Du arbeitest in OpenCode, die Anleitung unten ist für Claude Code geschrieben. Hier gilt:

- \`AskUserQuestion\` heißt \`question\`, \`multiSelect\` heißt \`multiple\`.
- Den Agent für die Lückensuche startest du mit \`subagent\` als \`explore\`, ohne Modellangabe. Er meldet sich von selbst zurück.
- Ratifiziert wird nicht mit \`Write\`, sondern mit dem Werkzeug \`yaah_ratify\`. Es prüft die Form, fragt den Nutzer und schreibt den Entwurf wortgleich. Danach folgt \`rules.py install\`.
- Der Punkt „Freigaben“ und \`init.py allow\` entfallen, sie gelten nur für Claude Code.

---

`

function prompt(name, sessionID, text) {
  const body = document(`skills/${name}/SKILL.md`).body
  return (name === "init" ? INIT + body : body.replace(/## 2\. Schleife\n[\s\S]*?(?=## 3\.)/, () => loop(name)))
    .replace(/\$\{CLAUDE_PLUGIN_ROOT\}/g, () => HOME)
    .replace(/\$\{CLAUDE_SESSION_ID\}/g, () => sessionID)
    .replaceAll("$ARGUMENTS", () => text)
}

/** Titel des Kindes, zum Beispiel „2/5 · T2 Suche · Versuch 2“. */
function label(phase, run, { action }) {
  if (phase === "plan") return `${run.step * 2 + (run.phase === "review" ? 2 : 1)}/6 · ${action}`
  const task = run.tasks.find((t) => t.id === run.current)
  const closed = run.tasks.filter((t) => t.status !== "open").length
  if (!task) return `${closed}/${run.tasks.length} · ${action}`
  return `${closed + 1}/${run.tasks.length} · ${task.id} ${task.title}${task.attempts ? ` · Versuch ${task.attempts + 1}` : ""}`
}

/** Was sich zwischen zwei Fassungen der Governance ändert, für die Frage an den Nutzer. */
export function changes(before, after) {
  const read = (text) => {
    const rules = new Map([...text.matchAll(/^#### ([A-Z]+-\d+):[\s\S]*?(?=^#{2,4} |(?![\s\S]))/gm)].map((m) => [m[1], m[0].trim()]))
    return { rules, rest: text.replace(/^#### [\s\S]*?(?=^#{2,3} |(?![\s\S]))/gm, "").replace(/\s+/g, " ") }
  }
  const [old, now] = [read(before), read(after)]
  const list = (title, ids) => (ids.length ? [`${title}: ${ids.join(", ")}`] : [])
  if (!before) return [`${now.rules.size} Regeln, erste Fassung`]
  return [
    `${now.rules.size} Regeln`,
    ...list("neu", [...now.rules.keys()].filter((id) => !old.rules.has(id))),
    ...list("geändert", [...now.rules.keys()].filter((id) => old.rules.has(id) && old.rules.get(id) !== now.rules.get(id))),
    ...list("gestrichen", [...old.rules.keys()].filter((id) => !now.rules.has(id))),
    ...(old.rest === now.rest ? [] : ["Text außerhalb der Regeln geändert"]),
  ]
}

/** Alles, was Sessions berührt. Ändert OpenCode seine Schnittstelle, ist nur das hier betroffen. */
function sessions(ctx) {
  const stop = (sessionID) => Promise.race([ctx.session.interrupt({ sessionID }).catch(() => {}), sleep(GRACE)])

  /** Schickt dem Kind eine Nachricht und wartet auf das Ende. Nur so lange darf es arbeiten. */
  async function ask(child, text, signal) {
    let quit
    const aborted = new Promise((_, fail) => {
      quit = () => fail(new Error("abgebrochen"))
      signal.addEventListener("abort", quit, { once: true })
      if (signal.aborted) quit()
    })
    aborted.catch(() => {})
    state.watched.add(child) // vor dem Start, sonst hielte die Aufsicht ihn selbst an
    try {
      const { id } = await Promise.race([ctx.session.prompt({ sessionID: child, text }), aborted])
      await Promise.race([ctx.session.wait({ sessionID: child }), aborted])
      const all = await ctx.session.context({ sessionID: child })
      const compacted = all.some((m) => m.type === "compaction" && m.status === "completed")
      const from = all.findIndex((m) => m.id === id) // fehlt nur, wenn der Verlauf seitdem gekürzt wurde
      const news = from < 0 && !compacted ? [] : all.slice(from + 1)
      const answer = news.findLast((m) => m.type === "assistant")
      const end = news.findLast((m) => m.type === "idle")
      if (end?.outcome !== "succeeded" || !answer || answer.error || ["error", "content-filter"].includes(answer.finish)) {
        const why = end?.error?.message ?? answer?.error?.message ?? (answer ? `Ende mit ${end?.outcome ?? answer.finish}` : "keine Antwort")
        throw new Error(`Der Agent kam nicht zu Ende: ${why}`)
      }
      return { text: answer.content.filter((c) => c.type === "text").map((c) => c.text).join("\n"), compacted }
    } catch (error) {
      state.watched.delete(child)
      await stop(child)
      throw error
    } finally {
      state.watched.delete(child)
      signal.removeEventListener("abort", quit)
    }
  }

  /** Hängt den Stand an den Titel der Hauptsession oder entfernt ihn wieder. */
  async function mark(sessionID, text) {
    try {
      const { title = "" } = await ctx.session.get({ sessionID })
      const plain = title.replace(/ · yaah \d+\/\d+: Gates$/, "")
      const wanted = text ? `${plain} · yaah ${text}: Gates` : plain
      if (wanted !== title) await ctx.session.update({ sessionID, title: wanted })
    } catch {
      // nur Anzeige
    }
  }

  return { ask, mark }
}

export default {
  id: "yaah",
  async setup(ctx) {
    const missing = NEEDED.filter((name) => !(name in ctx.session))
    if (missing.length) throw new Error(`yaah braucht OpenCode ab 2.5.1. Es fehlt: session.${missing.join(", session.")}`)
    const dir = ctx.location.directory
    const { ask, mark } = sessions(ctx)
    const tiers = models(ctx.options)
    const [major, minor] = ctx.app.version.split(".").map(Number)
    const tooOld = major === 2 && minor < 7 // Formulare aus Plugins, siehe TOO_OLD
    const agents = Object.fromEntries(
      readdirSync(join(HOME, "agents")).filter((f) => f.endsWith(".md")).map((f) => [`yaah:${basename(f, ".md")}`, document(`agents/${f}`)]),
    )

    /** Beide Werkzeuge gehören der Hauptsession. Ein Kind, das den Lauf startet, liefe in sich selbst. */
    async function here(c) {
      if (ours(c.agent) || (await ctx.session.get({ sessionID: c.sessionID })).parentID) {
        throw new Error("Das darf nur die Hauptsession.")
      }
      const found = repo(dir)
      if (!found) throw new Error("Kein Git-Repo")
      return found
    }

    const load = (phase, { git }) => {
      const file = join(git, phase === "plan" ? "yaah-plan.json" : "yaah-run.json")
      return existsSync(file) ? JSON.parse(readFileSync(file, "utf8")) : {}
    }

    async function run(phase, c, found, progress) {
      const { root } = found
      const script = phase === "plan" ? "plan.py" : "gate.py"
      // Das Modell der Sitzung steht an der Antwort, die dieses Werkzeug aufruft.
      const current = (await ctx.session.context({ sessionID: c.sessionID })).findLast((m) => m.type === "assistant")?.model

      for (;;) {
        const next = await python(script, ["next"], { cwd: root, signal: c.signal })
        if (next.code) throw new Error(next.err || next.out)
        const step = JSON.parse(next.out)
        if (step.action === "done") return next.out
        const title = label(phase, load(phase, found), step)
        progress.step = title
        const model = tiers[TIERS[step.model ?? agents[step.agent].model]] ?? current
        let child
        let text = step.prompt
        for (let round = 1; ; round++) {
          child ??= await ctx.session.create({
            parentID: c.sessionID, title, agent: step.agent, ...(model && { model }),
            permissions: denials(phase, agents[step.agent].tools),
          })
          const answer = await ask(child.id, text, c.signal)
          if (step.action === "develop") await mark(c.sessionID, title.split(" ")[0])
          const verdict = await python("plan.py", ["hook"], {
            cwd: root, signal: c.signal,
            input: JSON.stringify({
              hook_event_name: "SubagentStop", session_id: c.sessionID, agent_type: step.agent, agent_id: child.id,
              last_assistant_message: answer.text, stop_hook_active: round > 1, cwd: root,
            }),
          })
          await mark(c.sessionID)
          if (verdict.code === 0) break
          if (verdict.code !== 2 || round === ROUNDS) throw new Error(verdict.err || `Nach ${round} Runden kein Ergebnis`)
          text = verdict.err
          if (answer.compacted) {
            child = null // das alte Kind hat seinen Auftrag nur noch als Zusammenfassung
            text = `${step.prompt}\n\nDer bisherige Stand liegt im Arbeitsverzeichnis. Die letzte Prüfung ergab:\n${verdict.err}`
          }
        }
      }
    }

    await ctx.agent.transform((editor) => {
      for (const [name, { description, body }] of Object.entries(agents)) {
        editor.update(name, (a) => Object.assign(a, { description, mode: "subagent", hidden: true, system: body }))
      }
    })

    await ctx.command.transform((editor) => {
      for (const name of ["plan", "implement", "init"]) {
        editor.add({
          name: `yaah:${name}`,
          description: document(`skills/${name}/SKILL.md`).description,
          execute: async ({ sessionID, prompt: given, delivery }) => {
            const text = prompt(name, sessionID, given.text)
            const note = name === "init" && tooOld ? `Sage dem Nutzer vor dem Interview: ${TOO_OLD}\n\n` : ""
            await ctx.session.prompt({ ...given, sessionID, text: note + text, delivery })
          },
        })
      }
    })

    await ctx.permission.hook("evaluate", (event) => {
      const reason = refusal(event, dir)
      if (reason) Object.assign(event, { effect: "deny", message: reason })
    })

    // Aufsicht: Ein yaah-Agent arbeitet nur, solange `yaah_run` auf ihn wartet. Sonst liefe er am Gate vorbei,
    // etwa wenn OpenCode ihn nach einem Neustart fortsetzt oder ein Hintergrundbefehl ihn weckt.
    await ctx.session.hook("context", async (event) => {
      const halt = async (why) => {
        await ctx.session.interrupt({ sessionID: event.sessionID })
        throw new Error(why)
      }
      if (ours(event.agent)) {
        if (!state.watched.has(event.sessionID)) await halt("yaah-Agents arbeiten nur unter `yaah_run`.")
        return
      }
      // OpenCode meldet jedes beendete Kind der Hauptsession und weckt sie. `yaah_run` hat es schon ausgewertet.
      const report = (m) => m?.metadata?.source === "subagent" && ours(m.metadata.agent)
      const woken = report(event.messages.at(-1))
      event.messages = event.messages.filter((m) => !report(m))
      const last = event.messages.at(-1)?.role
      if (last === "user") state.stopped.delete(event.sessionID)
      if (woken && (last === "assistant" || state.stopped.has(event.sessionID))) await halt("Nichts Neues für die Hauptsession.")
      // OpenCode löst `@`-Verweise in AGENTS.md nicht auf, Claude Code schon.
      const root = repo(dir)?.root
      const anchored = root && ["AGENTS.md", "CLAUDE.md", ".claude/CLAUDE.md"].some(
        (f) => existsSync(join(root, f)) && readFileSync(join(root, f), "utf8").includes(`@${LAW}`))
      if (anchored && existsSync(join(root, LAW))) {
        event.system.push({ type: "text", text: `Inhalt von ${LAW}:\n\n${readFileSync(join(root, LAW), "utf8")}` })
      }
    })

    await ctx.tool.hook("execute.before", (event) => {
      if (ours(event.agent) && !state.watched.has(event.sessionID)) throw new Error("yaah-Agents arbeiten nur unter `yaah_run`.")
      // Danach wären Pfade in Rechteprüfungen relativ zu .yaah und dort nicht mehr erkennbar.
      if (event.tool === "cd" && /\/\.yaah(\/|$)/i.test(real(resolve(dir, String(event.input?.path ?? ""))))) {
        throw new Error("Wechsle nicht nach .yaah, nenne den Pfad vom Projektordner aus.")
      }
    })

    await ctx.tool.transform((editor) => {
      editor.add({
        name: "yaah_run",
        description: "Fährt nach `start` eine ganze Phase von yaah: startet nacheinander alle Subagents, prüft sie mit den Gates und liefert den Bericht. Nur auf Anweisung von /yaah:plan oder /yaah:implement.",
        options: { codemode: false },
        input: { type: "object", properties: { phase: { type: "string", enum: ["plan", "implement"] } }, required: ["phase"], additionalProperties: false },
        async execute({ phase }, c) {
          const { signal, sessionID } = c
          const found = await here(c)
          if (state.busy.has(found.root)) throw new Error("In diesem Repo läuft schon ein yaah_run.")
          if (load(phase, found).session !== sessionID) {
            throw new Error(`In dieser Sitzung läuft kein ${phase}. Führe zuerst \`start\` aus der Anleitung zu /yaah:${phase} aus.`)
          }
          state.busy.add(found.root)
          const halted = () => state.stopped.add(sessionID)
          signal.addEventListener("abort", halted, { once: true })
          const progress = { step: "Start" }
          try {
            await mark(sessionID) // Rest eines abgestürzten Laufs
            return { content: await run(phase, { sessionID, signal }, found, progress) }
          } catch (error) {
            const again = `Der Stand ist gespeichert. Weiter geht es mit einem neuen Aufruf von yaah_run oder mit /yaah:${phase}${phase === "implement" ? ", das den angefangenen Schritt in den Stash legt und neu beginnt" : ""}.`
            if (!signal.aborted) throw new Error(`Angehalten bei „${progress.step}“: ${error.message}\n${again}`)
            return { content: `Vom Nutzer abgebrochen bei „${progress.step}“. ${again} Tu das erst, wenn der Nutzer es verlangt.` }
          } finally {
            signal.removeEventListener("abort", halted)
            state.busy.delete(found.root)
            await Promise.race([mark(sessionID), sleep(GRACE)])
          }
        },
      })
      editor.add({
        name: "yaah_ratify",
        description: "Legt dem Nutzer den Entwurf der Governance zur Ratifizierung vor und schreibt ihn nach seiner Zustimmung. Nur auf Anweisung von /yaah:init.",
        options: { codemode: false },
        input: { type: "object", properties: {}, additionalProperties: false },
        async execute(_, c) {
          const { signal, sessionID } = c
          if (tooOld) throw new Error(TOO_OLD)
          const { root } = await here(c)
          const target = join(root, LAW)
          // Einmal gelesen: Geprüft, gezeigt und geschrieben wird genau dieser Text.
          const draft = await readFile(join(root, ".yaah/draft/governance.md"), "utf8")
          const check = await python("plan.py", ["hook"], {
            cwd: root, signal,
            input: JSON.stringify({ hook_event_name: "PreToolUse", session_id: sessionID, tool_name: "Write", cwd: root, tool_input: { file_path: target, content: draft } }),
          })
          if (check.code || !check.out.includes('"ask"')) throw new Error(check.err || check.out || "Die Prüfung der Form gab kein Ergebnis")
          const before = existsSync(target) ? await readFile(target, "utf8") : ""
          const form = await ctx.session.form.create({
            sessionID,
            title: "Governance ratifizieren?",
            fields: [{
              key: "answer", type: "string", required: true, custom: true, title: "Antwort",
              description: `Mit deinem Ja gilt dieser Text für alle Agents in diesem Projekt.\n\nEntwurf: .yaah/draft/governance.md\n${changes(before, draft).join("\n")}`,
              options: [{ value: "ja", label: "Ja, ratifizieren" }, { value: "nein", label: "Nein, noch nicht" }],
            }],
          })
          let answer = { status: "pending" }
          while (answer.status === "pending" && !signal.aborted) {
            await sleep(300)
            answer = (await ctx.session.form.get({ sessionID, formID: form.id })).state
          }
          if (answer.status === "pending") await Promise.race([ctx.session.form.cancel({ sessionID, formID: form.id }).catch(() => {}), sleep(GRACE)])
          if (answer.status !== "answered" || answer.answer.answer !== "ja") {
            return { content: `Nicht ratifiziert, nichts geändert. Antwort des Nutzers: ${answer.answer?.answer ?? "keine"}` }
          }
          await mkdir(dirname(target), { recursive: true })
          await writeFile(target, draft)
          return { content: `Ratifiziert und nach ${LAW} geschrieben. Weiter mit \`rules.py install\`.` }
        },
      })
    })
  },
}
