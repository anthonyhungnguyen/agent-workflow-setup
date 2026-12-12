import { execFile } from "node:child_process"
import { resolve } from "node:path"
import { fileURLToPath } from "node:url"

const gate = fileURLToPath(new URL("./safety-gate.py", import.meta.url))
const action = "agent-workflow.shell"

function inspect(command, cwd) {
  const toolCall = { name: "run_command", args: { CommandLine: command } }
  return new Promise((accept, reject) => {
    const child = execFile("python3", ["-I", gate, "--require-scan"], { timeout: 30000 }, (error, stdout) => {
      if (error) reject(error)
      else accept(stdout)
    })
    child.stdin.on("error", reject)
    child.stdin.end(JSON.stringify({ cwd, toolCall }))
  })
}

export default {
  id: "agent-workflow",
  async setup(ctx) {
    // Re-evaluate confirmations even when the session has an existing allow rule.
    await ctx.permission.hook("evaluate", event => {
      if (event.action !== action) return
      event.effect = event.metadata?.confirm ? "ask" : "deny"
      event.message = event.metadata?.reason || "Workflow policy unavailable"
    })
    await ctx.tool.hook("execute.before", async event => {
      if (event.tool !== "shell") return
      const { command, workdir } = event.input ?? {}
      let result
      try {
        if (typeof command !== "string") throw new Error("Missing shell command")
        const cwd = resolve(ctx.location.directory, workdir ?? ".")
        result = JSON.parse(await inspect(command, cwd))
        if (result?.decision === "allow") return
      } catch (error) {
        result = { reason: `Workflow check failed: ${error.message}` }
      }
      await ctx.permission.assert({
        sessionID: event.sessionID,
        agent: event.agent,
        source: { type: "tool", messageID: event.messageID, id: event.id },
        action,
        resources: [String(command)],
        save: [],
        metadata: {
          confirm: ["ask", "force_ask"].includes(result?.decision),
          reason: result?.reason || "Invalid workflow policy response",
        },
      })
    })
  },
}
