import assert from "node:assert/strict"
import test from "node:test"
import plugin from "./plugins/agent-workflow/index.js"

// Exercise both hook boundaries with the real Python policy, without executing the commands.
async function check(command, workdir) {
  let before, evaluate
  let result = "allow"
  await plugin.setup({
    location: { directory: process.cwd() },
    tool: { hook(name, fn) { assert.equal(name, "execute.before"); before = fn } },
    permission: {
      hook(name, fn) { assert.equal(name, "evaluate"); evaluate = fn },
      async assert(input) {
        const event = { ...input, effect: "allow" }
        await evaluate(event)
        assert.ok(event.message)
        result = event.effect
      },
    },
  })
  await before({ tool: "shell", input: { command, workdir } })
  return result
}

test("normal inspection is permitted", async () => {
  assert.equal(await check("git status", "tests"), "allow")
})
test("hook bypass is denied even with a default allow", async () => {
  assert.equal(await check("git push --no-verify"), "deny")
})
test("destructive git operations require confirmation", async () => {
  assert.equal(await check("git reset --hard"), "ask")
})
test("an invalid shell request cannot silently pass", async () => {
  assert.equal(await check(undefined), "deny")
})

test("a failed Git scan cannot be mistaken for a clean index", async () => {
  assert.equal(await check("git commit -m check", "tests/nonexistent-workdir"), "deny")
})
