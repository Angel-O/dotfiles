const REVIEWER = "reviewer"
const CHILDREN = new Set(["code-style-reviewer", "scope-complexity-reviewer"])
const TOOL_NAME = "reviewer_wait"
const UNRESOLVED = "reviewer_wait: unresolved child report"
const GUIDANCE =
  "A reviewer subagent is still running. Continue independent review work, or call reviewer_wait before relying on its result. Do not poll for the result."

const keyOf = (sessionID, messageID, id) => `${sessionID}\0${messageID}\0${id}`
const deferred = () => {
  let resolve
  const promise = new Promise((done) => {
    resolve = done
  })
  return { promise, resolve }
}

function optionsOf(options) {
  const parallelSteps = options.parallelSteps === undefined ? 1 : options.parallelSteps
  const timeoutMs = options.timeoutMs === undefined ? 300000 : options.timeoutMs
  if (!Number.isInteger(parallelSteps) || parallelSteps < 0) {
    throw new TypeError("reviewer-wait: parallelSteps must be a nonnegative integer")
  }
  if (!Number.isInteger(timeoutMs) || timeoutMs <= 0) {
    throw new TypeError("reviewer-wait: timeoutMs must be a positive integer")
  }
  return { parallelSteps, timeoutMs }
}

export default {
  id: "reviewer-wait",
  async setup(ctx) {
    const { parallelSteps, timeoutMs } = optionsOf(ctx.options === undefined ? {} : ctx.options)
    const sessions = new Map()
    const slots = new Map()
    const consumed = new Map()
    const activeWaits = new Set()
    const registrations = []
    const abort = new AbortController()
    let active = true
    let initialization

    const stateFor = (sessionID) => {
      let state = sessions.get(sessionID)
      if (!state) {
        state = { sessionID, jobs: new Set(), failed: false }
        sessions.set(sessionID, state)
      }
      return state
    }

    const clearTimer = (job) => {
      if (job.timer !== undefined) {
        clearTimeout(job.timer)
        job.timer = undefined
      }
    }

    const finishJob = (job, status) => {
      if (job.settled) return
      job.settled = status
      clearTimer(job)
      job.done.resolve(status)
      const state = sessions.get(job.sessionID)
      state?.jobs.delete(job)
      slots.delete(job.key)
    }

    const retireSession = (sessionID, status = "bypassed") => {
      const state = sessions.get(sessionID)
      if (state) {
        for (const job of [...state.jobs]) finishJob(job, status)
        sessions.delete(sessionID)
      }
      for (const [key, job] of slots) {
        if (job.sessionID === sessionID) slots.delete(key)
      }
      consumed.delete(sessionID)
    }

    const expire = (job) => {
      if (job.settled || !active) return
      const state = sessions.get(job.sessionID)
      if (state) state.failed = true
      finishJob(job, "expired")
    }

    const waitForJob = (job, signal) => {
      if (job.settled) {
        if (job.settled === "expired") return Promise.reject(new Error(UNRESOLVED))
        return Promise.resolve(job.settled)
      }
      const remaining = job.deadline - Date.now()
      if (remaining <= 0) {
        expire(job)
        return Promise.reject(new Error(UNRESOLVED))
      }
      let waiter
      return new Promise((resolve, reject) => {
        waiter = {
          job,
          timer: undefined,
          abortHandler: undefined,
          cleaned: false,
          cleanup() {
            if (this.cleaned) return
            this.cleaned = true
            if (this.timer !== undefined) clearTimeout(this.timer)
            if (this.abortHandler) signal?.removeEventListener("abort", this.abortHandler)
            activeWaits.delete(this)
          },
        }
        activeWaits.add(waiter)
        waiter.timer = setTimeout(() => {
          expire(job)
          reject(new Error(UNRESOLVED))
        }, remaining)
        waiter.abortHandler = () => reject(new Error(`${TOOL_NAME}: wait interrupted`))
        if (signal?.aborted) waiter.abortHandler()
        else signal?.addEventListener("abort", waiter.abortHandler, { once: true })
        job.done.promise.then(
          (status) => { waiter.cleanup(); resolve(status) },
          (error) => { waiter.cleanup(); reject(error) },
        )
      }).then((status) => {
        if (status === "expired") throw new Error(UNRESOLVED)
        return status
      }).finally(() => waiter.cleanup())
    }

    const waitForJobs = async (jobs, signal) => {
      const group = new AbortController()
      const cancelGroup = () => group.abort()
      if (signal?.aborted) group.abort()
      else signal?.addEventListener("abort", cancelGroup, { once: true })
      try {
        return await Promise.all(jobs.map((job) => waitForJob(job, group.signal)))
      } catch (error) {
        group.abort()
        throw error
      } finally {
        signal?.removeEventListener("abort", cancelGroup)
      }
    }

    const settleTerminal = (job, record) => {
      if (!job.marker || !job.launched || job.markedChildID !== job.childID || !record) return
      if (record.childID !== job.markedChildID) return
      if (!["completed", "error", "cancelled"].includes(record.state)) return
      finishJob(job, record.state)
    }

    const findJobForTerminal = (sessionID, properties) => {
      const used = consumed.get(sessionID) ?? new Set()
      consumed.set(sessionID, used)
      if (used.has(properties.inboxID)) return
      const item = properties.item
      if (
        item?.type !== "synthetic" ||
        item.delivery !== "steer" ||
        item.payload?.metadata?.source !== "subagent"
      ) {
        return
      }
      const metadata = item.payload.metadata
      for (const job of slots.values()) {
        if (
          job.sessionID === sessionID &&
          job.marker &&
          job.markedChildID === metadata.childID &&
          ["completed", "error", "cancelled"].includes(metadata.state)
        ) {
          used.add(properties.inboxID)
          return { job, record: { inboxID: properties.inboxID, childID: metadata.childID, state: metadata.state } }
        }
      }
    }

    const processEvent = (event) => {
      if (!active) return
      const p = event.data
      if (!p) return
      if (event.type === "session.tool.progress") {
        const job = slots.get(keyOf(p.sessionID, p.assistantMessageID, p.id))
        if (job && p.metadata?.sessionID) {
          job.marker = true
          job.markedChildID = p.metadata.sessionID
          if (job.terminal) settleTerminal(job, job.terminal)
        }
        return
      }
      if (event.type === "session.inbox.enqueued") {
        const matched = findJobForTerminal(p.sessionID, p)
        if (matched) {
          const { job, record } = matched
          if (job.launched) settleTerminal(job, record)
          else job.terminal = record
        }
        return
      }
      if (event.type === "session.agent.selected") {
        if (p.agent !== REVIEWER) retireSession(p.sessionID)
        return
      }
      if (
        event.type === "session.deleted" ||
        event.type === "session.execution.succeeded" ||
        event.type === "session.execution.failed" ||
        event.type === "session.execution.interrupted"
      ) {
        retireSession(p.sessionID)
      }
    }

    const subscribe = async () => {
      try {
        for await (const event of ctx.event.subscribe({
          types: [
            "session.tool.progress",
            "session.inbox.enqueued",
            "session.agent.selected",
            "session.deleted",
            "session.execution.succeeded",
            "session.execution.failed",
            "session.execution.interrupted",
          ],
          signal: abort.signal,
        })) {
          processEvent(event)
        }
      } catch (error) {
        if (active && !abort.signal.aborted) throw error
      }
    }
    void subscribe()

    const initialize = () => {
      if (initialization) return initialization
      initialization = (async () => {
        if (!active) return
        registrations.push(
          await ctx.agent.transform((editor) => {
            for (const agent of editor.list()) {
              agent.permissions.push({
                action: TOOL_NAME,
                resource: "*",
                effect: agent.id === REVIEWER ? "allow" : "deny",
              })
            }
          }),
        )
        if (!active) return
        registrations.push(
          await ctx.tool.transform((editor) => {
            editor.add({
              name: TOOL_NAME,
              description: "Wait cooperatively for this reviewer's outstanding named subagent reports.",
              input: { type: "object", properties: {}, additionalProperties: false },
              options: { codemode: false, permission: TOOL_NAME },
              execute: async (_input, call) => {
                if (!active) return { content: "Wait bypassed because the plugin was unloaded." }
                if (call.agent !== REVIEWER) throw new Error(`${TOOL_NAME}: reviewer-only tool`)
                const session = await ctx.session.get({ sessionID: call.sessionID })
                if (session?.agent !== REVIEWER) throw new Error(`${TOOL_NAME}: caller is not reviewer`)
                const state = sessions.get(call.sessionID)
                if (!state) return { content: "Nothing pending." }
                const pending = [...state.jobs].filter((job) => job.launched && !job.settled)
                if (pending.length === 0) return { content: "Nothing pending." }
                const outcomes = await waitForJobs(pending, call.signal)
                if (!active || outcomes.includes("bypassed")) return { content: "Wait bypassed on unload." }
                return { content: `Reports admitted: ${outcomes.length}.` }
              },
            })
          }),
        )
      })()
      return initialization
    }

    registrations.push(
      await ctx.tool.hook("execute.before", async (event) => {
        if (!active || event.agent !== REVIEWER) return
        await initialize()
        if (event.tool !== "subagent" || !CHILDREN.has(event.input?.agent)) return
        const key = keyOf(event.sessionID, event.messageID, event.id)
        const state = stateFor(event.sessionID)
        const job = {
          key,
          sessionID: event.sessionID,
          childAgent: event.input.agent,
          remaining: parallelSteps,
          deadline: undefined,
          marker: false,
          launched: false,
          terminal: undefined,
          settled: undefined,
          done: deferred(),
        }
        slots.set(key, job)
        state.jobs.add(job)
      }),
    )

    registrations.push(
      await ctx.tool.hook("execute.after", async (event) => {
        if (!active || event.agent !== REVIEWER || event.tool !== "subagent") return
        const job = slots.get(keyOf(event.sessionID, event.messageID, event.id))
        if (!job) return
        if (
          event.status !== "completed" ||
          event.result?.output?.status !== "running" ||
          typeof event.result?.output?.sessionID !== "string"
        ) {
          finishJob(job, "launch-failed")
          return
        }
        job.launched = true
        job.childID = event.result.output.sessionID
        job.deadline = Date.now() + timeoutMs
        if (job.terminal) settleTerminal(job, job.terminal)
      }),
    )

    registrations.push(
      await ctx.session.hook("context", async (context) => {
        if (!active || context.agent !== REVIEWER) return
        const state = sessions.get(context.sessionID)
        if ([...(state?.jobs ?? [])].some((job) => !job.settled)) {
          context.system.push({ type: "text", text: GUIDANCE })
        }
      }),
    )

    registrations.push(
      await ctx.session.hook("experimental.step", async (step) => {
        if (!active) return
        const state = sessions.get(step.sessionID)
        if (!state) return
        const session = await ctx.session.get({ sessionID: step.sessionID })
        if (session?.agent !== REVIEWER) {
          retireSession(step.sessionID)
          return
        }
        if (state.failed) throw new Error(UNRESOLVED)
        if (state.jobs.size === 0) return
        const due = []
        for (const job of state.jobs) {
          if (job.settled || !job.launched) continue
          if (job.remaining > 0) {
            job.remaining -= 1
            continue
          }
          if (Date.now() >= job.deadline) {
            expire(job)
            throw new Error(UNRESOLVED)
          }
          due.push(job)
        }
        if (due.length === 0) return
        await waitForJobs(due)
      }),
    )

    return async () => {
      if (!active) return
      active = false
      for (const state of sessions.values()) {
        for (const job of [...state.jobs]) finishJob(job, "bypassed")
      }
      sessions.clear()
      slots.clear()
      consumed.clear()
      for (const waiter of activeWaits) waiter.cleanup()
      abort.abort()
      for (const registration of registrations.reverse()) await registration.dispose()
    }
  },
}
