import assert from "node:assert/strict"
import { spawn } from "node:child_process"
import { once } from "node:events"
import { mkdtemp, mkdir, rm, writeFile } from "node:fs/promises"
import http from "node:http"
import path from "node:path"
import { setTimeout as delay } from "node:timers/promises"
import { fileURLToPath } from "node:url"

const root = path.dirname(fileURLToPath(import.meta.url))
const pluginPath = path.resolve(root, "../../dot_local/share/opencode/reviewer-wait")
const tempBase = "/private/var/folders/2c/7brxyf_562n9x7hfvpsr7thm0000gq/T/opencode"
const PASSWORD = "reviewer-wait-disposable-runtime-secret"
const timeout = (promise, label, ms = 8000) => new Promise((resolve, reject) => {
  const timer = setTimeout(() => reject(new Error(`runtime fixture timed out waiting for ${label}`)), ms)
  promise.then((value) => { clearTimeout(timer); resolve(value) }, (error) => { clearTimeout(timer); reject(error) })
})
const deferred = () => {
  let resolve
  const promise = new Promise((done) => { resolve = done })
  return { promise, resolve }
}
const contentText = (message) => typeof message?.content === "string" ? message.content : JSON.stringify(message?.content ?? "")
const reportRefs = (messages) => (messages ?? []).flatMap((message) => {
  const content = contentText(message)
  if (!content.includes('<background-result kind="subagent"')) return []
  return [...content.matchAll(/<background-result[^>]*sessionID="([^"]+)"/g)].map((match) => match[1])
})
const metadataOf = (event) => event?.data?.item?.payload?.metadata
const optionsFor = (mode) => ({ parallelSteps: mode === "immediate" ? 0 : 1, timeoutMs: mode === "deadline" ? 350 : 300000 })

async function run(enabled, mode = "default") {
  const home = await mkdtemp(path.join(tempBase, "reviewer-wait-runtime-"))
  const configDir = path.join(home, ".config", "opencode")
  await mkdir(configDir, { recursive: true })
  const nativeEvents = []
  const eventWaiters = new Set()
  const sessions = new Map()
  const providerLog = []
  const counts = { controller: 0, reviewer: 0, child: 0, unrelated: 0, title: 0 }
  const childReleases = new Map()
  const childReleaseOrder = []
  const holdController = deferred()
  let controllerHeld = false
  let heldReviewer
  let controllerID
  let reviewerID
  let styleID
  let unrelatedID
  let childCount = 0
  let parentReportConsumed = 0
  let reviewerFinal = 0
  let negativeHeldAtReport = false
  let server
  let cli
  let cliExit
  let eventAbort
  let chat
  let fatal
  let serverText = ""
  let stdout = ""
  let stderr = ""
  const emit = (event) => {
    nativeEvents.push(event)
    if (event.type === "session.created") {
      const data = event.data ?? {}
      const info = data.info ?? data.session ?? data
      const id = info.id ?? info.sessionID ?? data.sessionID
      const agent = info.agent ?? info.agentID ?? data.agent
      if (id && agent) sessions.set(id, { id, agent, parentID: info.parentID ?? info.parentSessionID ?? data.parentID })
      if (agent === "controller") controllerID = id
      if (agent === "reviewer") reviewerID = id
      if (agent === "code-style-reviewer") {
        if (styleID && styleID !== id) throw new Error(`sequential style child session changed from ${styleID} to ${id}`)
        styleID = id
      }
      if (agent === "unrelated") unrelatedID = id
    }
    for (const waiter of eventWaiters) {
      if (waiter.predicate(event)) {
        eventWaiters.delete(waiter)
        waiter.resolve(event)
      }
    }
  }
  const waitEvent = (predicate, label, ms = 8000) => {
    const existing = nativeEvents.find(predicate)
    if (existing) return Promise.resolve(existing)
    const waiter = { predicate }
    const promise = new Promise((resolve) => { waiter.resolve = resolve; eventWaiters.add(waiter) })
    return timeout(promise, label, ms).catch((error) => {
      const eventTail = nativeEvents.filter((event) => event.type.startsWith("session.execution.") || event.type === "session.inbox.enqueued" || event.type === "session.created").slice(-30)
      throw new Error(`${error.message}; counts=${JSON.stringify(counts)} calls=${JSON.stringify(providerLog.map(({ role, number, functions, refs, allText }) => ({ role, number, functions, refs, text: allText.slice(-650) })))} events=${JSON.stringify(eventTail)} server=${serverText.slice(-5000)}`)
    }).finally(() => eventWaiters.delete(waiter))
  }
  const waitUntil = async (predicate, label, ms = 8000) => {
    const start = Date.now()
    while (!predicate()) {
      if (fatal) throw new Error(`provider fixture failed while waiting for ${label}: ${fatal.stack ?? fatal}; calls=${JSON.stringify(providerLog.map(({ role, number, functions, refs, allText }) => ({ role, number, functions, refs, text: allText.slice(-900) })))}`)
      if (Date.now() - start > ms) throw new Error(`runtime fixture timed out waiting for ${label}; calls=${JSON.stringify(providerLog.map(({ role, number, functions, refs, allText }) => ({ role, number, functions, refs, text: allText.slice(-900) })))}`)
      await delay(10)
    }
  }
  const bodyFor = (payload, content, toolCalls) => ({
    id: `fixture-${Date.now()}-${Math.random().toString(16).slice(2)}`,
    object: "chat.completion", created: Math.floor(Date.now() / 1000), model: payload.model,
    choices: [{ index: 0, message: { role: "assistant", ...(content === undefined ? {} : { content }), ...(toolCalls ? { tool_calls: toolCalls } : {}) }, finish_reason: toolCalls ? "tool_calls" : "stop" }],
  })
  const toolCall = (name, args, id) => ({ id, type: "function", function: { name, arguments: JSON.stringify(args) } })
  const stream = (response, body) => {
    response.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-cache", connection: "keep-alive" })
    const send = (chunk) => response.write(`data: ${JSON.stringify(chunk)}\n\n`)
    const choice = body.choices[0]
    send({ id: body.id, object: "chat.completion.chunk", created: body.created, model: body.model, choices: [{ index: 0, delta: { role: "assistant" }, finish_reason: null }] })
    if (choice.message.content !== undefined) send({ id: body.id, object: "chat.completion.chunk", created: body.created, model: body.model, choices: [{ index: 0, delta: { content: choice.message.content }, finish_reason: null }] })
    for (const [index, call] of (choice.message.tool_calls ?? []).entries()) send({ id: body.id, object: "chat.completion.chunk", created: body.created, model: body.model, choices: [{ index: 0, delta: { tool_calls: [{ index, id: call.id, type: call.type, function: call.function }] }, finish_reason: null }] })
    send({ id: body.id, object: "chat.completion.chunk", created: body.created, model: body.model, choices: [{ index: 0, delta: {}, finish_reason: choice.finish_reason }] })
    response.end("data: [DONE]\n\n")
  }
  const releaseChild = (generation) => {
    childReleaseOrder.push(generation)
    childReleases.get(generation)?.()
  }
  const codeInventoryCall = (id) => toolCall("execute", { code: 'return "CODE_MODE_INVENTORY:" + Object.keys(tools).sort().join(",")' }, id)
  const chatHandler = async (request, response) => {
    try {
      if (request.method !== "POST" || request.url !== "/v1/chat/completions") {
        response.writeHead(404).end()
        return
      }
      let raw = ""
      for await (const chunk of request) raw += chunk
      const payload = JSON.parse(raw)
      const messages = payload.messages ?? []
      const userText = messages.filter((message) => message.role === "user").map(contentText).join("\n")
      const allText = messages.map(contentText).join("\n")
      const functions = (payload.tools ?? []).map((item) => item.function?.name).filter(Boolean)
      const role = allText.includes("You name conversations so the user can find them later") ? "title"
        : userText.includes("STYLE_TASK_UNIQUE") ? "child"
          : userText.includes("UNRELATED_TASK_UNIQUE") ? "unrelated"
            : userText.includes("REVIEWER_TASK_UNIQUE") ? "reviewer"
              : userText.includes("CONTROLLER_ROOT_TASK_UNIQUE") ? "controller" : "unknown"
      if (role === "unknown") throw new Error(`unclassified native provider session: ${userText.slice(0, 500)}`)
      const number = ++counts[role]
      const refs = reportRefs(messages)
      const executeSchema = (payload.tools ?? []).find((item) => item.function?.name === "execute")?.function
      providerLog.push({ role, number, functions, refs, allText, at: Date.now(), executeSchema })
      if (role === "title") return stream(response, bodyFor(payload, "Disposable fixture title", undefined))
      if (role === "child") {
        const generation = ++childCount
        return await new Promise((resolve) => {
          childReleases.set(generation, () => resolve(bodyFor(payload, `STYLE_RESULT_${generation}_UNIQUE`, undefined)))
        }).then((body) => stream(response, body))
      }
      if (role === "unrelated") {
        assert.ok(executeSchema?.name === "execute", "actual Code Mode wrapper must be present for unrelated caller")
        if (number === 1) return stream(response, bodyFor(payload, undefined, [codeInventoryCall("unrelated-code-mode-inventory")]))
        if (!allText.includes("CODE_MODE_INVENTORY:")) throw new Error(`unrelated caller did not return Code Mode's actual inventory: ${allText.slice(-1200)}`)
        return stream(response, bodyFor(payload, "UNRELATED_LANE_FINISHED_UNIQUE", undefined))
      }
      if (role === "reviewer") {
        if (!enabled && functions.includes("reviewer_wait")) throw new Error(`reviewer_wait unexpectedly registered in plugin-off run; server=${serverText.slice(-2500)}`)
        assert.ok(executeSchema?.name === "execute", "actual Code Mode wrapper must be present for reviewer")
        if (number === 1) {
          const args = { agent: "code-style-reviewer", description: "First generation style review", prompt: "STYLE_TASK_UNIQUE first generation; return STYLE_RESULT_1_UNIQUE." }
          assert.ok(args.prompt.includes("STYLE_RESULT_1_UNIQUE") && !args.prompt.includes("STYLE_RESULT_2_UNIQUE"), "first sequential launch must use the original first-generation stimulus")
          if (mode === "sequential" && styleID) args.sessionID = styleID
          return stream(response, bodyFor(payload, undefined, [toolCall("subagent", args, `reviewer-child-launch-${number}`)]))
        }
        if (number === 2 && mode === "cooperative") {
          assert.ok(functions.includes("reviewer_wait"), "enabled reviewer must see direct reviewer_wait on its next turn")
          stream(response, bodyFor(payload, undefined, [toolCall("reviewer_wait", {}, `${mode}-wait`)]));
          return
        }
        if (number === 2 && mode === "immediate") {
          if (refs.length !== 1 || refs[0] !== styleID) throw new Error(`zero mode report mismatch: ${JSON.stringify({ refs, styleID })}`)
          reviewerFinal += 1
          return stream(response, bodyFor(payload, "REVIEWER_RESULT_UNIQUE", undefined))
        }
        if (number === 2) {
          return stream(response, bodyFor(payload, undefined, [
            toolCall("read", { path: path.join(home, "reviewer-independent.txt") }, "reviewer-independent-read"),
          ]))
        }
        if (mode === "stop" && number === 2) {
          return stream(response, bodyFor(payload, undefined, [toolCall("read", { path: path.join(home, "reviewer-independent.txt") }, "stop-independent-read")]));
        }
        if (mode === "negative" && number === 3) {
          heldReviewer = deferred()
          await heldReviewer.promise
          return stream(response, bodyFor(payload, undefined, [toolCall("read", { path: path.join(home, "reviewer-independent.txt") }, "negative-held-read")]))
        }
        if (mode === "sequential" && number === 3) {
          if ((allText.match(/STYLE_RESULT_1_UNIQUE/g) ?? []).length !== 1 || refs.filter((id) => id === styleID).length !== 1) throw new Error(`first reused generation report mismatch: ${JSON.stringify({ refs, styleID })}`)
          const secondGeneration = { agent: "code-style-reviewer", description: "Settled reviewer session reuse", prompt: "STYLE_TASK_UNIQUE second generation; return STYLE_RESULT_2_UNIQUE.", sessionID: styleID }
          assert.notEqual(secondGeneration.prompt, "STYLE_TASK_UNIQUE first generation; return STYLE_RESULT_1_UNIQUE.")
          return stream(response, bodyFor(payload, undefined, [toolCall("subagent", secondGeneration, "reviewer-child-launch-second-generation")]))
        }
        if (mode === "sequential" && number === 4) {
          const launches = [...allText.matchAll(/The subagent is working in the background \(sessionID: ([^)]+)\)/g)]
          if (launches.at(-1)?.[1] !== styleID) throw new Error(`sequential follow-up did not use prior child sessionID ${styleID}`)
          return stream(response, bodyFor(payload, undefined, [toolCall("read", { path: path.join(home, "reviewer-independent.txt") }, "reviewer-second-independent-read")]))
        }
        if (mode === "sequential" && number === 5) {
          if ((allText.match(/STYLE_RESULT_2_UNIQUE/g) ?? []).length !== 1 || refs.filter((id) => id === styleID).length !== 2) throw new Error(`second reused report not consumed: ${JSON.stringify({ refs, styleID })}`)
          reviewerFinal += 1
          return stream(response, bodyFor(payload, "REVIEWER_RESULT_UNIQUE", undefined))
        }
        if (mode === "deadline") {
          if (refs.includes(styleID)) {
            reviewerFinal += 1
            return stream(response, bodyFor(payload, "REVIEWER_RESULT_UNIQUE", undefined))
          }
          return stream(response, bodyFor(payload, undefined, [toolCall("read", { path: path.join(home, "reviewer-independent.txt") }, `deadline-independent-${number}`)]))
        }
        if (refs.length !== 1 || refs[0] !== styleID) throw new Error(`next reviewer input did not contain exactly the matching child report: ${JSON.stringify({ number, refs, styleID, mode })}`)
        if (mode === "negative" && number === 4) negativeHeldAtReport = true
        reviewerFinal += 1
        return stream(response, bodyFor(payload, "REVIEWER_RESULT_UNIQUE", undefined))
      }
      if (role === "controller") {
        const reviewerRefs = refs.filter((id) => id === reviewerID)
        if (number === 1) return stream(response, bodyFor(payload, undefined, [toolCall("subagent", { agent: "reviewer", description: "Nested reviewer", prompt: "REVIEWER_TASK_UNIQUE Review the fixture and return REVIEWER_RESULT_UNIQUE." }, "controller-reviewer-launch")]))
        if (number === 2) return stream(response, bodyFor(payload, undefined, [toolCall("subagent", { agent: "unrelated", description: "Independent lane", prompt: "UNRELATED_TASK_UNIQUE inventory and finish independently." }, "controller-unrelated-launch")]))
        if (parentReportConsumed > 0) return stream(response, bodyFor(payload, "CONTROLLER_REPORT_ALREADY_CONSUMED_UNIQUE", undefined))
        if (reviewerRefs.length === 1) {
          const state = mode === "deadline" ? "error" : "completed"
          const reportEvent = nativeEvents.find((event) => {
            const metadata = metadataOf(event)
            return event.type === "session.inbox.enqueued" && event.data?.sessionID === controllerID && metadata?.source === "subagent" && metadata?.childID === reviewerID && metadata?.state === state
          })
          if (!reportEvent) throw new Error(`controller model input lacks matching native reviewer ${state} report`)
          parentReportConsumed += 1
          return stream(response, bodyFor(payload, state === "error" ? "CONTROLLER_REVIEWER_ERROR_OBSERVED_UNIQUE" : "CONTROLLER_REVIEWER_RESULT_OBSERVED_UNIQUE", undefined))
        }
        if (!controllerHeld) {
          controllerHeld = true
          await holdController.promise
          return stream(response, bodyFor(payload, undefined, [toolCall("read", { path: path.join(home, "controller-independent.txt") }, "controller-held-independent-read")]))
        }
        return stream(response, bodyFor(payload, undefined, [toolCall("read", { path: path.join(home, "controller-independent.txt") }, `controller-independent-${number}`)]))
      }
    } catch (error) {
      fatal ??= error
      if (!response.headersSent) response.writeHead(500, { "content-type": "application/json" })
      response.end(JSON.stringify({ error: String(error) }))
    }
  }

  try {
    const probe = http.createServer()
    probe.listen(0, "127.0.0.1")
    await once(probe, "listening")
    const port = probe.address().port
    await new Promise((resolve) => probe.close(resolve))
    const endpoint = `http://127.0.0.1:${port}/v1`
    const config = {
      default_agent: "controller", model: "fixture/test-model",
      plugins: enabled ? [{ package: pluginPath, options: optionsFor(mode) }] : [],
      provider: { fixture: { npm: "@ai-sdk/openai-compatible", name: "Disposable fixture", options: { baseURL: endpoint, apiKey: "not-a-real-key" }, models: { "test-model": { name: "Disposable test model" } } } },
      agents: {
        controller: { mode: "primary", model: "fixture/test-model", permissions: [
          { action: "*", resource: "*", effect: "deny" }, { action: "read", resource: "*", effect: "allow" },
          { action: "execute", resource: "*", effect: "allow" }, { action: "subagent", resource: "reviewer", effect: "allow" },
          { action: "subagent", resource: "unrelated", effect: "allow" },
        ] },
        reviewer: { mode: "subagent", model: "fixture/test-model", permissions: [
          { action: "*", resource: "*", effect: "deny" }, { action: "read", resource: "*", effect: "allow" },
          { action: "execute", resource: "*", effect: "allow" }, { action: "subagent", resource: "code-style-reviewer", effect: "allow" },
          { action: "subagent", resource: "scope-complexity-reviewer", effect: "allow" }, { action: "reviewer_wait", resource: "*", effect: "deny" },
        ] },
        "code-style-reviewer": { mode: "subagent", model: "fixture/test-model", permissions: [{ action: "*", resource: "*", effect: "deny" }] },
        "scope-complexity-reviewer": { mode: "subagent", model: "fixture/test-model", permissions: [{ action: "*", resource: "*", effect: "deny" }] },
        unrelated: { mode: "subagent", model: "fixture/test-model", permissions: [
          { action: "*", resource: "*", effect: "deny" }, { action: "read", resource: "*", effect: "allow" }, { action: "execute", resource: "*", effect: "allow" },
        ] },
      },
    }
    await writeFile(path.join(configDir, "opencode.json"), JSON.stringify(config, null, 2))
    await writeFile(path.join(home, "reviewer-independent.txt"), "reviewer independent work")
    await writeFile(path.join(home, "controller-independent.txt"), "controller independent work")
    const env = {
      ...process.env, HOME: home, XDG_CONFIG_HOME: path.join(home, ".config"), XDG_DATA_HOME: path.join(home, ".local", "share"),
      XDG_STATE_HOME: path.join(home, ".local", "state"), XDG_CACHE_HOME: path.join(home, ".cache"),
      OPENCODE_CONFIG: path.join(configDir, "opencode.json"), OPENCODE_SERVER_PASSWORD: PASSWORD, OPENAI_API_KEY: "not-a-real-key",
    }
    server = spawn("opencode", ["serve", "--hostname", "127.0.0.1", "--port", "0", "--print-logs", "--log-level", "debug"], { env, cwd: home, stdio: ["ignore", "pipe", "pipe"] })
    const append = (chunk) => { serverText += String(chunk) }
    server.stdout.on("data", append)
    server.stderr.on("data", append)
    let serverURL
    await waitUntil(() => { serverURL = serverText.match(/server listening on (http:\/\/[^\s]+)/)?.[1]; return Boolean(serverURL) }, "isolated API server")
    eventAbort = new AbortController()
    const authorization = `Basic ${Buffer.from(`opencode:${PASSWORD}`).toString("base64")}`
    const eventResponse = await fetch(`${serverURL}/api/event`, { headers: { authorization }, signal: eventAbort.signal })
    assert.equal(eventResponse.status, 200, "native public event endpoint must be usable in isolated server")
    const reader = eventResponse.body.getReader()
    const eventLoop = (async () => {
      const decoder = new TextDecoder()
      let pending = ""
      try {
        while (!eventAbort.signal.aborted) {
          const { value, done } = await reader.read()
          if (done) break
          pending += decoder.decode(value, { stream: true })
          const frames = pending.split("\n\n")
          pending = frames.pop() ?? ""
          for (const frame of frames) {
            const line = frame.split("\n").find((part) => part.startsWith("data: "))
            if (line) emit(JSON.parse(line.slice(6)))
          }
        }
      } catch (error) {
        if (!eventAbort.signal.aborted) fatal ??= error
      }
    })()
    chat = http.createServer(chatHandler)
    chat.listen(port, "127.0.0.1")
    await once(chat, "listening")
    cli = spawn("opencode", ["run", "--server", serverURL, "--agent", "controller", "--model", "fixture/test-model", "--format", "json", "CONTROLLER_ROOT_TASK_UNIQUE launch reviewer and independent sibling, then consume one native reviewer report."], { env, cwd: home, stdio: ["ignore", "pipe", "pipe"] })
    cli.stdout.setEncoding("utf8").on("data", (chunk) => { stdout += chunk })
    cli.stderr.setEncoding("utf8").on("data", (chunk) => { stderr += chunk })
    cliExit = once(cli, "exit")

    await waitUntil(() => counts.reviewer >= 1 && counts.child >= 1, "native controller -> reviewer -> child provider topology")
    await waitUntil(() => counts.unrelated >= 2, "unrelated Code Mode inventory and completion")
    const unrelatedText = providerLog.filter((entry) => entry.role === "unrelated").map((entry) => entry.allText).join("\n")
    const unrelatedInventory = unrelatedText.match(/CODE_MODE_INVENTORY:([^\n"\\]*)/)?.[1] ?? ""
    assert.ok(unrelatedInventory, `actual unrelated Code Mode tool inventory missing: ${unrelatedText.slice(-1200)}`)
    assert.ok(!unrelatedInventory.split(",").includes("reviewer_wait"), `unrelated Code Mode contains reviewer_wait: ${unrelatedInventory}`)
    assert.ok(providerLog.filter((entry) => entry.role === "unrelated").every((entry) => !entry.functions.includes("reviewer_wait")), "unrelated caller must not have the direct tool")
    const codeMode = providerLog.find((entry) => entry.role === "unrelated")?.executeSchema
    assert.ok(codeMode?.name === "execute" && codeMode.description.includes("Code Mode"), "actual Code Mode tool must be present and invoked")
    await waitEvent((event) => event.type === "session.execution.succeeded" && event.data?.sessionID === unrelatedID, "unrelated native lane completion")
    const unrelatedCompletedBeforeChildRelease = childReleaseOrder.length === 0
    assert.equal(unrelatedCompletedBeforeChildRelease, true, `unrelated sibling must complete before child release (${mode}: ${JSON.stringify({ childReleaseOrder, counts })})`)

    if (mode === "deadline") {
      const nativeFailure = await waitEvent((event) => event.type === "session.execution.failed" && event.data?.sessionID === reviewerID, "native reviewer deadline failure", 6000)
      const parentError = await waitEvent((event) => {
        const metadata = metadataOf(event)
        return event.type === "session.inbox.enqueued" && event.data?.sessionID === controllerID && metadata?.source === "subagent" && metadata?.childID === reviewerID && metadata?.state === "error"
      }, "native parent error report", 6000)
      assert.ok(parentError.data.inboxID, "native error report has a real parent inbox ID")
      assert.ok(controllerHeld, "controller response must be held until native error admission is observed")
      holdController.resolve()
      await waitUntil(() => providerLog.some((entry) => entry.role === "controller" && entry.refs.filter((id) => id === reviewerID).length === 1), "controller consumes the native error report")
      const parentInput = providerLog.find((entry) => entry.role === "controller" && entry.refs.includes(reviewerID))
      assert.equal(parentInput.refs.filter((id) => id === reviewerID).length, 1, "controller receives exactly one matching reviewer report")
      assert.ok(parentInput.allText.includes(`<background-result kind="subagent" sessionID="${reviewerID}" state="error"`), `controller provider input contains the exact reviewer error state for admitted inbox ${parentError.data.inboxID}: ${parentInput.allText.slice(-1400)}`)
      const errorObservedAt = Math.max(nativeFailure.created, parentError.created)
      assert.equal(childReleaseOrder.length, 0, "style child remains withheld until controller consumes the error")
      const failedExecutionRequests = providerLog.filter((entry) => entry.role === "reviewer" && entry.at > nativeFailure.created && entry.at < parentInput.at)
      assert.equal(failedExecutionRequests.length, 0, "no reviewer provider request may follow the failed execution before later child admission")
      assert.equal(providerLog.filter((entry) => entry.role === "reviewer" && entry.at <= nativeFailure.created).length, 2, "deadline failure follows exactly the launch and one allowed reviewer turn; exclude later wakes and teardown")
      await waitEvent((event) => event.type === "session.execution.succeeded" && event.data?.sessionID === controllerID, "controller completes after consuming the matching native error")
      releaseChild(1)
      const childAdmission = await waitEvent((event) => {
        const metadata = metadataOf(event)
        return event.type === "session.inbox.enqueued" && event.data?.sessionID === reviewerID && metadata?.source === "subagent" && metadata?.childID === styleID && metadata?.state === "completed"
      }, "later native child admission after deadline failure")
      await waitUntil(() => providerLog.some((entry) => entry.role === "reviewer" && entry.refs.includes(styleID) && entry.at >= childAdmission.created), "native wake starts reviewer work after child admission")
      const laterReviewerInput = providerLog.find((entry) => entry.role === "reviewer" && entry.refs.includes(styleID) && entry.at >= childAdmission.created)
      assert.ok(laterReviewerInput.at >= errorObservedAt, "later reviewer request follows both native failure and parent error admission")
      const [exitCode] = await timeout(cliExit, "CLI completion after native error is consumed and child is released", 8000).catch((error) => { throw new Error(`${error.message}; counts=${JSON.stringify(counts)} calls=${JSON.stringify(providerLog.map(({ role, number, functions, refs, allText }) => ({ role, number, functions, refs, text: allText.slice(-800) })))} stderr=${stderr} stdout=${stdout}`) })
      assert.equal(exitCode, 0, `controller should finish after observing native error: ${stderr}\\n${stdout}`)
      if (fatal) throw fatal
      return { mode, controllerID, reviewerID, failureEvent: nativeFailure.type, failureExecutionID: nativeFailure.data?.executionID ?? nativeFailure.data?.id ?? null, parentError: { inboxID: parentError.data.inboxID, state: metadataOf(parentError).state, childID: metadataOf(parentError).childID }, reviewerRequestsAtFailure: providerLog.filter((entry) => entry.role === "reviewer" && entry.at <= nativeFailure.created).length, laterReviewerWakeAfterChildAdmission: laterReviewerInput.at >= childAdmission.created, parentReportConsumed: 1, descendantReleasedAfterFailure: childReleaseOrder.includes(1) }
    }

    if (mode === "stop") {
      await waitUntil(() => counts.reviewer >= 1, "reviewer launched child before stop")
      cli.kill("SIGINT")
      await waitEvent((event) => event.type === "session.execution.interrupted" && event.data?.sessionID === reviewerID, "native reviewer interruption")
      releaseChild(1)
      const [exitCode] = await timeout(cliExit, "stopped runtime exit", 8000)
      assert.equal(exitCode, 130)
      return { mode, reviewerID, nativeInterrupted: true, exitCode, reviewerFinal }
    }

    if (mode === "immediate") {
      await delay(200)
      assert.equal(counts.reviewer, 1, "zero allowance holds the first post-launch provider request")
      releaseChild(1)
    } else if (mode === "sequential") {
      await waitUntil(() => counts.reviewer >= 2 && childReleases.has(1), "first sequential launch and independent reviewer step")
      releaseChild(1)
    } else {
      await waitUntil(() => counts.reviewer >= 2, "reviewer independent or cooperative step")
      if (mode === "enabled" || mode === "cooperative") {
        const nextTurn = providerLog.find((entry) => entry.role === "reviewer" && entry.number === 2)
        assert.ok(nextTurn?.functions.includes("reviewer_wait"), "reviewer_wait must be available on the enabled next turn")
      }
      if (mode === "negative") {
        await waitUntil(() => Boolean(heldReviewer), "negative-control provider generation held")
        releaseChild(1)
        const childPending = await waitEvent((event) => {
          const metadata = metadataOf(event)
          return event.type === "session.inbox.enqueued" && event.data?.sessionID === reviewerID && metadata?.source === "subagent" && metadata?.childID === styleID && metadata?.state === "completed"
        }, "style report enqueued during held reviewer provider request")
        assert.ok(heldReviewer && childPending.data.inboxID, "native child report must be pending while the negative generation is held")
        negativeHeldAtReport = true
        heldReviewer.resolve()
      } else if (mode === "cooperative") {
        assert.equal(childReleaseOrder.length, 0, "cooperative child must remain withheld until the independent sibling completion is observed")
        releaseChild(1)
      } else {
        assert.equal(counts.reviewer, 2, "enabled next reviewer request must remain undispatched before child report")
        releaseChild(1)
      }
    }

    if (mode === "sequential") {
      await waitUntil(() => counts.reviewer >= 3, "first child report consumed before reuse")
      const firstInput = providerLog.find((entry) => entry.role === "reviewer" && entry.number === 3)
      assert.equal((firstInput.allText.match(/STYLE_RESULT_1_UNIQUE/g) ?? []).length, 1)
      await waitUntil(() => counts.reviewer >= 4 && childReleases.has(2), "second invocation in same child session")
      const requestFour = providerLog.find((entry) => entry.role === "reviewer" && entry.number === 4)
      assert.ok(requestFour.allText.includes(styleID), "settled child sessionID must be reused by the follow-up subagent call")
      releaseChild(2)
    }

    if (fatal) throw fatal
    const parentReport = await waitEvent((event) => {
      const metadata = metadataOf(event)
      return event.type === "session.inbox.enqueued" && event.data?.sessionID === controllerID && metadata?.source === "subagent" && metadata?.childID === reviewerID && metadata?.state === "completed"
    }, "native controller report from reviewer")
    const childReports = nativeEvents.filter((event) => {
      const metadata = metadataOf(event)
      return event.type === "session.inbox.enqueued" && event.data?.sessionID === reviewerID && metadata?.source === "subagent" && metadata?.childID === styleID && metadata?.state === "completed"
    })
    const childReportCount = mode === "sequential" ? 2 : 1
    assert.equal(childReports.length, childReportCount)
    assert.ok(childReports.every((event) => event.data.inboxID), "native child reports must have inbox identities")
    assert.equal(new Set(childReports.map((event) => event.data.inboxID)).size, childReportCount, "same-child generations must have distinct inbox IDs")
    assert.ok(parentReport.data.inboxID, "parent reviewer report must have native inbox ID")
    if (mode === "negative") assert.equal(negativeHeldAtReport, true)
    if (controllerHeld) holdController.resolve()
    await waitUntil(() => parentReportConsumed === 1, "controller consumes native reviewer report")
    const parentInput = providerLog.find((entry) => entry.role === "controller" && entry.refs.includes(reviewerID))
    assert.ok(parentInput, "real controller model input must contain the reviewer report")
    assert.equal(parentInput.refs.filter((id) => id === reviewerID).length, 1, "controller receives exactly one reviewer report")
    assert.equal(reviewerFinal, 1)
    if (mode === "enabled" || mode === "default") {
      assert.equal(counts.reviewer, 3)
      assert.deepEqual(providerLog.find((entry) => entry.role === "reviewer" && entry.number === 3)?.refs, [styleID])
    }
    if (mode === "negative") {
      assert.equal(counts.reviewer, 4)
      assert.deepEqual(providerLog.find((entry) => entry.role === "reviewer" && entry.number === 4)?.refs, [styleID])
    }
    if (mode === "cooperative") {
      assert.equal(counts.reviewer, 3)
      const cooperativeInput = providerLog.find((entry) => entry.role === "reviewer" && entry.number === 3)
      assert.ok(cooperativeInput?.allText.includes("Reports admitted: 1."), `cooperative wait must complete successfully, not merely be attempted: ${cooperativeInput?.allText.slice(-1200)}`)
    }
    if (mode === "immediate") assert.equal(counts.reviewer, 2)
    if (mode === "sequential") {
      assert.equal(counts.reviewer, 5)
      assert.equal((providerLog.find((entry) => entry.role === "reviewer" && entry.number === 5)?.allText.match(/STYLE_RESULT_2_UNIQUE/g) ?? []).length, 1)
    }
    const [exitCode] = await timeout(cliExit, "native hierarchy completion")
    assert.equal(exitCode, 0, `native CLI error: ${stderr}\n${stdout}`)
    assert.equal(sessions.get(reviewerID)?.parentID, controllerID, "reviewer session must be a native child of controller")
    assert.equal(sessions.get(styleID)?.parentID, reviewerID, "style session must be a native child of reviewer")
    assert.equal(sessions.get(unrelatedID)?.parentID, controllerID, "unrelated caller must be a native sibling lane")
    if (fatal) throw fatal
    return {
      enabled, mode, controllerID, reviewerID, styleID, unrelatedID, counts,
      childReportInboxIDs: childReports.map((event) => event.data.inboxID),
      parentReport: { inboxID: parentReport.data.inboxID, childID: metadataOf(parentReport).childID, state: metadataOf(parentReport).state },
      parentReportConsumed, reviewerDirectWaitVisible: providerLog.some((entry) => entry.role === "reviewer" && entry.functions.includes("reviewer_wait")),
      unrelatedDirectWaitVisible: providerLog.some((entry) => entry.role === "unrelated" && entry.functions.includes("reviewer_wait")),
      unrelatedCodeModeInventory: unrelatedInventory, actualCodeModeWrapperPresent: Boolean(codeMode),
      negativeGenerationHeldAtChildAdmission: negativeHeldAtReport, unrelatedLaneCompletedBeforeRelease: unrelatedCompletedBeforeChildRelease,
    }
  } finally {
    for (const release of childReleases.values()) release()
    heldReviewer?.resolve()
    holdController.resolve()
    if (cli && cli.exitCode === null && cli.signalCode === null) {
      cli.kill("SIGTERM")
      await Promise.race([cliExit ?? once(cli, "exit"), delay(1000)])
    }
    eventAbort?.abort()
    if (chat) await new Promise((resolve) => chat.close(resolve))
    if (server && server.exitCode === null && server.signalCode === null) {
      server.kill("SIGTERM")
      await Promise.race([once(server, "exit"), delay(1500)])
    }
    await rm(home, { recursive: true, force: true })
  }
}

try {
  const off = await run(false, "negative")
  const on = await run(true, "enabled")
  const negative = await run(false, "negative")
  const cooperative = await run(true, "cooperative")
  const immediate = await run(true, "immediate")
  const sequential = await run(true, "sequential")
  const stop = await run(true, "stop")
  const deadline = await run(true, "deadline")
  const removed = await run(false, "negative")
  assert.equal(removed.mode, off.mode, "cold removal must be compared with the same held negative-control scenario")
  assert.deepEqual(removed.counts, off.counts, "plugin removal restores the same native request shape as plugin-off")
  assert.equal(removed.unrelatedCodeModeInventory, off.unrelatedCodeModeInventory, "plugin removal restores the native Code Mode inventory")
  console.log(JSON.stringify({ off, on, negative, cooperative, immediate, sequential, stop, deadline, removed }, null, 2))
} catch (error) {
  console.error(error)
  process.exitCode = 1
}
