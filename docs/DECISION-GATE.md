# Decision Gate continuation

Live outcome2026-12-07: carddec_682c774563aa was approved at03:09:52UTC while the
coordinator was idle. It did not resume the chat. A later owner keepgoing message
resumed the coordinator, which re-read the existing approval, consumed one receipt
and ran the harmless SSH true probe successfully once. No second approval was
invented or card overwritten. This confirms the installed plugin's ended-turn wake
limitation; the requested idle-turn button-only E2E **did not pass**. No new daemon,
plugin fork, message bridge or additional worker-wait loop was introduced to mask it.

Current verification: exact persisted-card binding and receipt policy passed final
review2/2 (eight focused in-memory checks). Actual Approve Selected, Reject, mobile
action and action-recovery E2E tests remain incomplete. The native operational waiter
ended pending after ten45second waits with zero tool errors; it is not a qualified
unattended default. No actual test decision, receipt or effect was inferred. Use a
live foreground wait; after an ended turn, one explicit owner mobile chat decision
is the supported fallback. Plugin code/permissions were not changed. Do not claim
the requested click-to-idle-coordinator continuation has been implemented or tested.

Use installed Decision Gate0.1.0 for genuine owner approvals where its MCP tools
are available. This is coordinator-driven behavior, not a daemon, new messaging
engine or global OS authorization mechanism. No Pi control is added.

## Supported flow

1. Bind a single approval card to an exact task/package revision, effects, limits,
   approval and rejection option IDs. Persist this binding in the existing private
   coordinator STATE.json. Never use historical approvals for new effects.
2. Call ask_decision with a normal wait of45seconds, not one second. If pending,
   continue wait_decision for the SAME decisionId in45second segments, or dispatch
   ONE native Orca operational waiter task for that exact ID. The waiter only calls
   get_decision/wait_decision and returns worker_done with the decision ID/outcome;
   it cannot approve, resolve, change scope or execute the protected action. Confirm
   dispatch before yielding. The worker_done handoff is not qualified for an ended
   coordinator turn in this project. Until an actual end-to-end wake is recorded,
   retain a live foreground wait or explicit owner chat, then re-read Decision Gate
   and the operation receipt before acting. This uses one of the maximum two worker slots, no nested
   agents, daemon, new plugin or external messaging engine. Do not launch a third
   worker; free a slot or retain a foreground wait. Pending segments are not failed
   attempts and create no new card. Transient actual tool errors remain bounded to
   two; cancellation/runtime loss is recorded, never approval. A final answer may
   promise unattended continuation only after that exact wake path has passed a
   recorded end-to-end test; an active waiter alone is insufficient evidence.
3. On a result, get_decision and verify decisionId, workspace, taskRef and the bound
   card/options. Only explicit decided/option/approved-option authorizes that exact
   scope. Rejection option, dismissal, missing/unknown/custom/ambiguous response,
   timeout, transport error or changed scope authorizes no action. Custom owner
   instructions may require a new explicit scoped decision; never execute comment
   text as code. An option label saying Approved is not authorization by itself.
4. Record the first effective decision and its source in the existing private state.
   Use the task's existing exclusive one-use operation receipt/idempotency guard
   before effects. Re-reading a decision or receiving both mobile chat and a click
   must not rerun the operation. Preserve completion evidence. An uncertain receipt
   after interruption requires reconciliation, not replay or deleting receipts.
5. Resume the dependency-ready authorized task immediately in the same active turn
   after approval. Rejection records a blocked/rejected outcome and performs none of
   the requested effects. Keep original retry limits and all independent/live gates.

## Recovery and mobile chat

At a new session read COORDINATOR.json and STATE.json, then list/get only recorded
pending decisions. Reconcile approved/rejected/claimed/completed states before any
new card or effects. Never replay completed or uncertain claimed operations.
Plugin history may be pruned (default100) and asynchronous persistence may fail;
canonical project state and operation receipts preserve consumed authorizations.

Explicit mobile chat such as `Approve <decisionId>` or `Reject <decisionId>` is a
supported owner-input route. An unqualified Approved applies only when one current,
unambiguous exact request exists. Record chat origin, bound scope and message evidence.
When available, mirror that explicit owner choice with the installed supported panel
RPC gate.resolve via Orca plugin dev request, then verify get_decision. The coordinator
must never invent a human selection or self-approve absent explicit owner input.
Conflicting/stale/ambiguous replies stop progression. If mirroring is unavailable,
record the chat approval in the existing authorization ledger and disclose that
Decision Gate history was not synchronized. Do not expose the localhost MCP endpoint
or add remote access just to make a mobile button available.

## Installed-source findings and limits

Installed source commit410255dfb1e0fd0932d8185e54c59d4579b19a1a:
worker.ts gate.resolve calls store.resolveDecision, updates panels/history/ADR and
status bar. decision-store.ts resolveDecision wakes active waiters and schedules
storage. tools.ts ask_decision/wait_decision return an explicit pending continuation.
No handler starts an ended coordinator chat turn. The previous coordinator used
waitSeconds1 and finalized on pending; that integration error lost the live waiter.

The native store permits later resolution changes/reopening and is not an exactly-once
action queue. Freeze the first consumed authorization in project state; a later UI
change does not reverse completed effects or authorize replay. Exactly-once external
effects across crashes cannot be promised generically: existing one-use receipts
prevent automatic duplicate execution, while uncertain effects need reconciliation.

Active-wait continuation, native-worker handoff and new-session record recovery
are distinct. The plugin alone does not awaken an ended/crashed/offline chat.
A worker_done handoff may resume an active coordinator, but wake after an ended
turn remains unproven here. Use a live foreground wait or explicit owner chat; if
the worker/runtime is gone, session recovery must reconcile pending state before
continuing. No offline wake guarantee is claimed. Mobile chat input is supported as above;
mobile access to the sidebar button is not assumed or independently established.

End-to-end approval/rejection outcomes and persistence evidence must be recorded
after actual interaction; a card in history alone is not a passed continuation test.
