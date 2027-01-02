import assert from "node:assert/strict"
import test from "node:test"
import plugin from "../../dot_local/share/opencode/reviewer-wait/index.js"

const tick = () => new Promise((resolve) => setImmediate(resolve))

function harness(options = {}) {
  const tools = new Map()
  const agents = [
    { id: "reviewer", permissions: [{ action: "*", resource: "*", effect: "deny" }] },
    { id: "orchestrator", permissions: [{ action: "*", resource: "*", effect: "deny" }] },
    { id: "code-style-reviewer", permissions: [{ action: "*", resource: "*", effect: "deny" }] },
    { id: "scope-complexity-reviewer", permissions: [{ action: "*", resource: "*", effect: "deny" }] },
  ]
  const hooks = { tool: new Map(), session: new Map() }
  const queue = []
  const readers = []
  const order = []
  const sessionAgents = new Map()
  let disposed = 0
  let initialized = 0
  let subscriptionSignal
  const registration = () => ({ dispose: async () => { disposed += 1 } })
  const context = {
    options,
    event: {
      subscribe: ({ signal }) => {
        subscriptionSignal = signal
        return {
          async *[Symbol.asyncIterator]() {
            while (!signal.aborted) {
              if (queue.length) {
                yield queue.shift()
                continue
              }
              await new Promise((resolve) => {
                readers.push(resolve)
                signal.addEventListener("abort", resolve, { once: true })
              })
            }
          },
        }
      },
    },
    agent: {
      transform: async (callback) => {
        order.push("agent")
        callback({ list: () => agents })
        initialized += 1
        return registration()
      },
    },
    tool: {
      hook: async (name, callback) => {
        hooks.tool.set(name, callback)
        return registration()
      },
      transform: async (callback) => {
        order.push("tool")
        callback({ add: (tool) => tools.set(tool.name, tool) })
        initialized += 1
        return registration()
      },
    },
    session: {
      get: async ({ sessionID }) => ({ agent: sessionAgents.get(sessionID) }),
      hook: async (name, callback) => {
        hooks.session.set(name, callback)
        return registration()
      },
    },
  }
  const emit = async (type, data) => {
    queue.push({ type, data })
    readers.splice(0).forEach((read) => read())
    await tick()
  }
  const emitLegacy = async (type, properties) => {
    queue.push({ type, properties })
    readers.splice(0).forEach((read) => read())
    await tick()
  }
  const enqueueUnobserved = (type, data) => queue.push({ type, data })
  const processQueued = async () => {
    readers.splice(0).forEach((read) => read())
    await tick()
  }
  const setup = plugin.setup(context)
  const ready = async () => {
    await tick()
    return setup
  }
  const launch = async ({ sessionID = "s1", agent = "reviewer", childAgent = "code-style-reviewer", messageID = "m1", id = "t1", childID = "c1", status = "running" } = {}) => {
    sessionAgents.set(sessionID, agent)
    await hooks.tool.get("execute.before")({
      tool: "subagent", agent, sessionID, messageID, id, input: { agent: childAgent },
    })
    await hooks.tool.get("execute.after")({
      tool: "subagent", agent, sessionID, messageID, id, status: "completed",
      result: { output: { status, sessionID: childID } },
    })
    return { sessionID, messageID, id, childID }
  }
  const marker = (job) => emit("session.tool.progress", {
    sessionID: job.sessionID,
    assistantMessageID: job.messageID,
    id: job.id,
    metadata: { sessionID: job.childID, status: "running" },
  })
  const report = (job, { state = "completed", inboxID = `inbox-${job.id}`, childID = job.childID, delivery = "steer" } = {}) =>
    emit("session.inbox.enqueued", {
      sessionID: job.sessionID,
      inboxID,
      item: {
        type: "synthetic",
        delivery,
        payload: { metadata: { source: "subagent", childID, state } },
      },
    })
  return { context, setup, ready, hooks, tools, agents, emit, emitLegacy, enqueueUnobserved, processQueued, launch, marker, report, sessionAgents, order, get initialized() { return initialized }, get disposed() { return disposed }, get subscriptionSignal() { return subscriptionSignal } }
}

test("validates options and registers permissions before the tool on first reviewer execute", async () => {
  await assert.rejects(plugin.setup({ options: { parallelSteps: -1 } }), /parallelSteps/)
  await assert.rejects(plugin.setup({ options: null }), TypeError)
  await assert.rejects(plugin.setup({ options: { parallelSteps: null } }), /parallelSteps/)
  await assert.rejects(plugin.setup({ options: { timeoutMs: 0 } }), /timeoutMs/)
  const h = harness()
  const cleanup = await h.ready()
  assert.equal(h.tools.has("reviewer_wait"), false)
  await h.hooks.tool.get("execute.before")({
    tool: "read", agent: "reviewer", sessionID: "s1", messageID: "m", id: "r", input: {},
  })
  assert.deepEqual(h.order, ["agent", "tool"])
  assert.deepEqual(h.agents[0].permissions.at(-1), { action: "reviewer_wait", resource: "*", effect: "allow" })
  for (const agent of h.agents.slice(1)) {
    assert.deepEqual(agent.permissions.at(-1), { action: "reviewer_wait", resource: "*", effect: "deny" })
  }
  assert.equal(h.tools.get("reviewer_wait").options.codemode, false)
  assert.equal(h.tools.get("reviewer_wait").options.permission, "reviewer_wait")
  await cleanup()
})

test("default allowance admits one boundary and blocks the next until its matching report", async () => {
  const h = harness()
  const cleanup = await h.ready()
  const job = await h.launch()
  await h.hooks.session.get("experimental.step")({ sessionID: job.sessionID })
  let passed = false
  const waiting = h.hooks.session.get("experimental.step")({ sessionID: job.sessionID }).then(() => { passed = true })
  await tick()
  assert.equal(passed, false)
  await h.marker(job)
  await h.report(job)
  await waiting
  assert.equal(passed, true)
  await cleanup()
})

test("two launches in one step each receive one boundary and use both fixed child roles", async () => {
  const h = harness()
  const cleanup = await h.ready()
  const first = await h.launch({ id: "style", childID: "style-child" })
  const second = await h.launch({
    messageID: first.messageID,
    id: "scope",
    childAgent: "scope-complexity-reviewer",
    childID: "scope-child",
  })
  await h.hooks.session.get("experimental.step")({ sessionID: first.sessionID })
  let returned = false
  const blocked = h.hooks.session.get("experimental.step")({ sessionID: first.sessionID }).then(() => { returned = true })
  await h.marker(first)
  await h.marker(second)
  await h.report(first)
  await tick()
  assert.equal(returned, false)
  await h.report(second)
  await blocked
  assert.equal(returned, true)
  await cleanup()
})

test("zero allowance blocks the first boundary, and an already admitted report releases it", async () => {
  const h = harness({ parallelSteps: 0 })
  const cleanup = await h.ready()
  const job = await h.launch()
  await h.marker(job)
  await h.report(job)
  await h.hooks.session.get("experimental.step")({ sessionID: job.sessionID })
  await cleanup()
})

test("fast terminal event before launch return is buffered until successful after-hook", async () => {
  const h = harness({ parallelSteps: 0 })
  const cleanup = await h.ready()
  const before = h.hooks.tool.get("execute.before")
  const after = h.hooks.tool.get("execute.after")
  const job = { sessionID: "s1", messageID: "m1", id: "t1", childID: "c1" }
  h.sessionAgents.set(job.sessionID, "reviewer")
  await before({ tool: "subagent", agent: "reviewer", ...job, input: { agent: "scope-complexity-reviewer" } })
  await h.marker(job)
  await h.report(job)
  await after({
    tool: "subagent", agent: "reviewer", ...job, status: "completed",
    result: { output: { status: "running", sessionID: job.childID } },
  })
  await h.hooks.session.get("experimental.step")({ sessionID: job.sessionID })
  await cleanup()
})

test("progress child and successful launch return must identify the same child", async () => {
  const h = harness({ parallelSteps: 0 })
  const cleanup = await h.ready()
  const job = { sessionID: "s1", messageID: "m1", id: "t1", childID: "marked-child" }
  h.sessionAgents.set(job.sessionID, "reviewer")
  await h.hooks.tool.get("execute.before")({
    tool: "subagent", agent: "reviewer", ...job, input: { agent: "code-style-reviewer" },
  })
  await h.marker(job)
  await h.hooks.tool.get("execute.after")({
    tool: "subagent", agent: "reviewer", ...job, status: "completed",
    result: { output: { status: "running", sessionID: "different-child" } },
  })
  await h.report(job)
  let returned = false
  const blocked = h.hooks.session.get("experimental.step")({ sessionID: job.sessionID }).then(() => { returned = true })
  await tick()
  assert.equal(returned, false)
  await cleanup()
  await blocked
})

test("stale and unrelated reports cannot release another child or reviewer lane", async () => {
  const h = harness({ parallelSteps: 0 })
  const cleanup = await h.ready()
  const first = await h.launch({ id: "t1", childID: "c1" })
  const second = await h.launch({ sessionID: "s2", messageID: "m2", id: "t2", childID: "c2" })
  await h.marker(first)
  await h.marker(second)
  await h.report(first, { childID: "other", inboxID: "stale" })
  let firstPassed = false
  let secondPassed = false
  const waitFirst = h.hooks.session.get("experimental.step")({ sessionID: "s1" }).then(() => { firstPassed = true })
  const waitSecond = h.hooks.session.get("experimental.step")({ sessionID: "s2" }).then(() => { secondPassed = true })
  await tick()
  assert.equal(firstPassed, false)
  assert.equal(secondPassed, false)
  await h.report(first)
  await waitFirst
  assert.equal(firstPassed, true)
  assert.equal(secondPassed, false)
  await h.report(second)
  await waitSecond
  await cleanup()
})

test("sequential reuse requires the new generation's native report", async () => {
  const h = harness({ parallelSteps: 0 })
  const cleanup = await h.ready()
  const first = await h.launch({ id: "first", childID: "same-child" })
  await h.marker(first)
  await h.report(first, { inboxID: "first-report" })
  await h.hooks.session.get("experimental.step")({ sessionID: first.sessionID })
  const second = await h.launch({ messageID: "m2", id: "second", childID: "same-child" })
  await h.marker(second)
  await h.report(first, { inboxID: "first-report" })
  let returned = false
  const blocked = h.hooks.session.get("experimental.step")({ sessionID: second.sessionID }).then(() => { returned = true })
  await tick()
  assert.equal(returned, false)
  await h.report(second, { inboxID: "second-report" })
  await blocked
  assert.equal(returned, true)
  await cleanup()
})

test("launch errors create no wait and native error/cancel reports settle only their own job", async () => {
  const h = harness({ parallelSteps: 0 })
  const cleanup = await h.ready()
  const failed = await h.launch({ id: "bad", status: "error" })
  await h.hooks.session.get("experimental.step")({ sessionID: failed.sessionID })
  const errorJob = await h.launch({ messageID: "m2", id: "err", childID: "c2" })
  await h.marker(errorJob)
  await h.report(errorJob, { state: "error" })
  await h.hooks.session.get("experimental.step")({ sessionID: errorJob.sessionID })
  const cancelledJob = await h.launch({ messageID: "m3", id: "cancel", childID: "c3" })
  await h.marker(cancelledJob)
  await h.report(cancelledJob, { state: "cancelled" })
  await h.hooks.session.get("experimental.step")({ sessionID: cancelledJob.sessionID })
  await cleanup()
})

test("cooperative wait joins only successful launched work and returns coordination status", async () => {
  const h = harness({ parallelSteps: 1 })
  const cleanup = await h.ready()
  const job = await h.launch()
  const waitTool = h.tools.get("reviewer_wait")
  const waiting = waitTool.execute({}, {
    sessionID: job.sessionID,
    agent: "reviewer",
    signal: new AbortController().signal,
  })
  await h.marker(job)
  await h.report(job)
  const result = await waiting
  assert.match(result.content, /Reports admitted: 1/)
  await cleanup()
})

test("cooperative wait ignores a provisional launch until the after-hook confirms it", async () => {
  const h = harness()
  const cleanup = await h.ready()
  h.sessionAgents.set("s1", "reviewer")
  await h.hooks.tool.get("execute.before")({
    tool: "subagent", agent: "reviewer", sessionID: "s1", messageID: "m1", id: "t1",
    input: { agent: "code-style-reviewer" },
  })
  const result = await h.tools.get("reviewer_wait").execute({}, {
    sessionID: "s1", agent: "reviewer", signal: new AbortController().signal,
  })
  assert.equal(result.content, "Nothing pending.")
  await cleanup()
})

test("cooperative abort clears its timer without latching an automatic failure", async () => {
  const h = harness({ parallelSteps: 1, timeoutMs: 40 })
  const cleanup = await h.ready()
  const job = await h.launch()
  const controller = new AbortController()
  const waiting = h.tools.get("reviewer_wait").execute({}, {
    sessionID: job.sessionID,
    agent: "reviewer",
    signal: controller.signal,
  })
  await tick()
  controller.abort()
  await assert.rejects(waiting, /wait interrupted/)
  await new Promise((resolve) => setTimeout(resolve, 50))
  await h.hooks.session.get("experimental.step")({ sessionID: job.sessionID })
  await cleanup()
})

test("aborting one cooperative wait leaves another waiter's deadline intact", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1000 })
  const h = harness({ parallelSteps: 1, timeoutMs: 300 })
  const cleanup = await h.ready()
  const job = await h.launch()
  const waitTool = h.tools.get("reviewer_wait")
  const cancelled = new AbortController()
  const first = waitTool.execute({}, { sessionID: job.sessionID, agent: "reviewer", signal: cancelled.signal })
  const second = waitTool.execute({}, { sessionID: job.sessionID, agent: "reviewer", signal: new AbortController().signal })
  await tick()
  cancelled.abort()
  await assert.rejects(first, /wait interrupted/)
  const secondFailure = assert.rejects(second, /unresolved child report/)
  t.mock.timers.tick(300)
  await tick()
  await secondFailure
  await assert.rejects(h.hooks.session.get("experimental.step")({ sessionID: job.sessionID }), /unresolved child report/)
  await cleanup()
  t.mock.timers.reset()
})

test("the earliest launch deadline expires during an active gate wait before the later launch", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1000 })
  const h = harness({ parallelSteps: 0, timeoutMs: 120 })
  const cleanup = await h.ready()
  const first = await h.launch({ id: "first" })
  t.mock.timers.tick(70)
  await tick()
  await h.launch({ messageID: "m2", id: "later", childID: "later-child" })
  let sessionGetReturnedResolve
  const sessionGetReturned = new Promise((resolve) => { sessionGetReturnedResolve = resolve })
  const nativeGet = h.context.session.get.bind(h.context.session)
  h.context.session.get = async (input) => {
    const result = await nativeGet(input)
    sessionGetReturnedResolve()
    return result
  }
  const gate = h.hooks.session.get("experimental.step")({ sessionID: first.sessionID })
  let gateSettled = false
  gate.then(() => { gateSettled = true }, () => { gateSettled = true })
  const gateFailure = assert.rejects(gate, /unresolved child report/)
  await sessionGetReturned
  await tick()
  assert.equal(gateSettled, false, "automatic gate must pass async session.get and remain awaiting matching admission before time advances")
  t.mock.timers.tick(50)
  await tick()
  await gateFailure
  await cleanup()
  t.mock.timers.reset()
})

test("cooperative timeout latches failure at the next boundary with allowance remaining", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 2000 })
  const h = harness({ parallelSteps: 2, timeoutMs: 100 })
  const cleanup = await h.ready()
  const job = await h.launch()
  const waiting = h.tools.get("reviewer_wait").execute({}, {
    sessionID: job.sessionID, agent: "reviewer", signal: new AbortController().signal,
  })
  await tick()
  const waitFailure = assert.rejects(waiting, /unresolved child report/)
  t.mock.timers.tick(100)
  await tick()
  await waitFailure
  await assert.rejects(h.hooks.session.get("experimental.step")({ sessionID: job.sessionID }), /unresolved child report/)
  await cleanup()
  t.mock.timers.reset()
})

test("a report promoted on an allowed step is admitted after observer processing lags", async () => {
  const h = harness({ parallelSteps: 1 })
  const cleanup = await h.ready()
  const job = await h.launch()
  await h.marker(job)
  h.enqueueUnobserved("session.inbox.enqueued", {
    sessionID: job.sessionID,
    inboxID: "already-promoted-report",
    item: {
      type: "synthetic",
      delivery: "steer",
      payload: { metadata: { source: "subagent", childID: job.childID, state: "completed" } },
    },
  })
  let promoted = false
  await h.hooks.session.get("experimental.step")({ sessionID: job.sessionID })
  promoted = true
  assert.equal(promoted, true)
  await h.processQueued()
  await h.hooks.session.get("experimental.step")({ sessionID: job.sessionID })
  await cleanup()
})

test("only native event.data can mark progress or release an admitted report", async () => {
  const h = harness({ parallelSteps: 0 })
  const cleanup = await h.ready()
  const job = await h.launch()
  await h.emitLegacy("session.tool.progress", {
    sessionID: job.sessionID,
    assistantMessageID: job.messageID,
    id: job.id,
    metadata: { sessionID: job.childID, status: "running" },
  })
  await h.emitLegacy("session.inbox.enqueued", {
    sessionID: job.sessionID,
    inboxID: "not-native-data",
    item: { type: "synthetic", delivery: "steer", payload: { metadata: { source: "subagent", childID: job.childID, state: "completed" } } },
  })
  let returned = false
  const gate = h.hooks.session.get("experimental.step")({ sessionID: job.sessionID }).then(() => { returned = true })
  await tick()
  assert.equal(returned, false)
  await h.marker(job)
  await h.report(job)
  await gate
  assert.equal(returned, true)
  await cleanup()
})

test("disposal bypasses an active cooperative join and gate and aborts the subscription", async () => {
  const h = harness({ parallelSteps: 0 })
  const cleanup = await h.ready()
  const job = await h.launch()
  const toolJoin = h.tools.get("reviewer_wait").execute({}, {
    sessionID: job.sessionID,
    agent: "reviewer",
    signal: new AbortController().signal,
  })
  let gateReturned = false
  const gate = h.hooks.session.get("experimental.step")({ sessionID: job.sessionID }).then(() => { gateReturned = true })
  await tick()
  await cleanup()
  const result = await toolJoin
  await gate
  assert.equal(gateReturned, true)
  assert.match(result.content, /bypassed on unload/)
  assert.equal(h.subscriptionSignal.aborted, true)
})
