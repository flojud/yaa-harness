/* Startet ein Skript aus diesem Ordner mit Python: node python.mjs gate.py next

Claude Code und OpenCode brauchen ein echtes Programm, und Node.js heißt überall gleich. Python heißt unter Windows mal
python, mal python3, mal nur py, und oft öffnet der Name bloß den Microsoft Store. */

import { spawn, spawnSync } from "node:child_process"
import { basename, dirname, join } from "node:path"

export const WINDOWS = process.platform === "win32"
let found

/** Programm und feste Argumente. Ohne `utf8` nähme Python unter Windows die alte Codepage und scheiterte an Umlauten. */
export function python() {
  if (WINDOWS && !found) {
    const probe = "import sys; print(sys.executable if sys.version_info >= (3, 11) else '')"
    for (const [name, ...args] of [["python"], ["python3"], ["py", "-3"]]) {
      const r = spawnSync(name, [...args, "-X", "utf8", "-c", probe], { encoding: "utf8", windowsHide: true })
      if (r.status === 0 && (found = r.stdout.trim())) break
    }
    if (!found) throw new Error("Python 3.11 oder neuer fehlt. Installiere es von python.org und öffne das Terminal neu.")
  }
  return [found || "python3", "-X", "utf8"]
}

if (basename(process.argv[1] ?? "") === "python.mjs") {
  try {
    const [name, ...fixed] = python()
    const [script, ...args] = process.argv.slice(2)
    const p = spawn(name, [...fixed, join(dirname(process.argv[1]), script), ...args], { stdio: "inherit" })
    // Python räumt bei einem Abbruch sein Gate auf, also muss es davon erfahren.
    for (const signal of ["SIGINT", "SIGTERM", "SIGHUP"]) process.on(signal, () => p.kill(signal))
    p.on("error", (error) => {
      console.error(`yaah: Python startet nicht: ${error.message}`)
      process.exit(1)
    })
    p.on("exit", (code) => process.exit(code ?? 1))
  } catch (error) {
    console.error(`yaah: ${error.message}`)
    process.exit(1)
  }
}
