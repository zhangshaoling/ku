# KU-A1: Tool / Thought Contract

> Status: Proposal (RFC)
> Depends on: KU-A0 Agent lifecycle state machine (PR #35)
> Scope: Python Agent boundary and the existing Thought-backed Ku runtime
> Non-goal: changing the Ku bytecode format or C VM ABI in this phase

## 1. Why this phase exists

KU-A0 establishes explicit Agent lifecycle and separates tool execution from goal completion. The next missing boundary is the tool contract. Today an Agent registers a name and a Thought, then invokes the module entry point as an `i64` function with no declared argument mapping, output contract, capability requirement, timeout, retry semantics, or version identity.

That is acceptable for a small prototype, but it is not a safe or stable foundation for multi-agent execution, persistent tasks, MCP adapters, or external tools. KU-A1 makes the invocation boundary explicit while preserving the existing Thought and Runtime model.

## 2. Design principles

1. **Identity is not a display name.** A tool has a stable identifier and an explicit version. The registry name remains a human-facing alias.
2. **Validate before execution.** Validate the invocation envelope, input values, policy, and declared capability before loading executable bytes.
3. **Validate after execution.** A successful VM return is an execution result, not proof that the declared output contract or user goal was satisfied.
4. **No implicit side effects.** Tools declare whether they are read-only, idempotent, or non-idempotent.
5. **Retry is policy, not a loop default.** Non-idempotent operations must not be retried automatically unless an explicit idempotency strategy makes that safe.
6. **Fail closed.** Missing metadata, unknown capability, malformed input, or unresolved policy must not silently grant execution.
7. **Keep the kernel small.** Tool metadata and orchestration policy belong in the Agent Runtime / adapter layer, not in the VM instruction set.
8. **Preserve compatibility.** Existing `Thought` objects remain valid; a compatibility adapter supplies a conservative legacy contract.

## 3. Contract model

The first implementation should use immutable Python dataclasses (or equivalent validated value objects) in `bindings/python/dao_kernel/tool_spec.py`. Do not serialize arbitrary Python callables as durable tool metadata.

### 3.1 Tool identity

```python
@dataclass(frozen=True)
class ToolId:
    namespace: str
    name: str
    version: str                 # SemVer, e.g. "1.2.0"
    digest: str | None = None    # sha256:<hex> of module bytes
```

Rules:
- `namespace` and `name` are non-empty normalized identifiers.
- `version` is a validated SemVer string; do not compare versions lexicographically.
- `digest` is optional for legacy/in-memory tools, but required before loading an untrusted or remotely supplied module.
- FNV-1a symbol IDs remain an ABI lookup mechanism; they are not artifact identity or a security digest.

### 3.2 Input and output schema

Start with a deliberately small schema vocabulary instead of claiming full JSON Schema support:

- scalar: `i64`, `bool`, `string`, `bytes`
- collection: bounded `list[T]`
- record: named fields with required/optional status
- constraints: integer min/max, string length, collection length

The schema validator must reject unknown types and unsupported constraints. It must not coerce values silently. A future adapter may translate JSON Schema to this internal subset, but KU-A1 should not implement the entire JSON Schema standard.

The current C ABI path supports integer arguments and an i64 result in the Agent's direct invocation. For the first adapter, schema fields map to positional ABI arguments strictly in schema declaration order; dictionary iteration order is never used. The adapter accepts only exact Python `int` values in the signed i64 range for `i64` fields (rejecting `bool`, despite its Python integer subtype), and an i64 result. Unsupported schema types or nested values are rejected before module load.

### 3.3 Side-effect classification

```python
class SideEffectClass(Enum):
    READ_ONLY = "read_only"
    IDEMPOTENT = "idempotent"
    NON_IDEMPOTENT = "non_idempotent"
```

- `READ_ONLY`: no externally observable state change.
- `IDEMPOTENT`: may change state, but repeating the same invocation with the same idempotency key has the same intended effect.
- `NON_IDEMPOTENT`: repetition may produce additional effects; no automatic retry.

The classification is a declaration, not a sandbox. Runtime enforcement and external side-effect isolation are later security work.

### 3.4 Capability and policy references

A ToolSpec declares required capabilities, for example `fs.read:workspace`, `net.http:allowlisted`, or `vm.execute:module`. A policy evaluator receives the caller identity, tool identity, requested capabilities, and invocation context, then returns an explicit allow/deny decision with a reason.

Do not embed secrets or bearer tokens in ToolSpec. Credentials must be resolved at execution time by a credential provider and must never be written into history, event logs, or memory records.

### 3.5 Resource and retry policy

```python
@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 1
    retryable_errors: frozenset[str] = frozenset()

@dataclass(frozen=True)
class ResourceBudget:
    timeout_ms: int | None = None
    max_memory_bytes: int | None = None
    max_output_bytes: int | None = None
```

Validation rules:
- `max_attempts >= 1`.
- Default is one attempt.
- Automatic retry is permitted only for explicitly listed transient error classes and only when side-effect semantics allow it.
- `NON_IDEMPOTENT` tools require `max_attempts == 1` in KU-A1.
- Timeout and memory limits are metadata until an enforcing runtime exists. The API must not claim they are enforced merely because values are present.

## 4. Proposed public API

The initial public surface should be small:

```python
@dataclass(frozen=True)
class ToolSpec:
    id: ToolId
    description: str
    input_schema: Schema
    output_schema: Schema
    side_effect: SideEffectClass
    required_capabilities: frozenset[str]
    retry_policy: RetryPolicy
    resource_budget: ResourceBudget
    entrypoint: str = "main"

@dataclass(frozen=True)
class ToolInvocation:
    tool_id: ToolId
    arguments: Mapping[str, object]
    invocation_id: str
    idempotency_key: str | None = None

@dataclass(frozen=True)
class ToolExecutionResult:
    invocation_id: str
    tool_id: ToolId
    status: ToolExecutionStatus
    value: object | None = None
    error: ToolError | None = None
    attempts: int = 1
```

Suggested enums and errors:

- Status: `SUCCEEDED`, `REJECTED`, `FAILED`, `TIMED_OUT`, `CANCELLED`.
- Error categories: `VALIDATION`, `PERMISSION`, `NOT_FOUND`, `VERSION_MISMATCH`, `TIMEOUT`, `RUNTIME`, `BUSINESS`, `TRANSPORT`, `INTERNAL`.
- Error values should contain a stable code, safe message, retryable flag, and optional structured details. They must not expose secrets or raw credentials.

Keep these separate:
- `ToolSpec`: what a tool is allowed and expected to do.
- `ToolInvocation`: one request to run it.
- `ToolExecutionResult`: what happened during that invocation.
- Agent `Outcome`: whether the higher-level goal was achieved.

## 5. Legacy Thought adapter

KU-A1 must not break existing code that calls `Agent.register_tool(name, thought)`.

Add a conservative adapter, conceptually:

```python
ToolSpec.from_legacy_thought(
    name=name,
    thought=thought,
    side_effect=SideEffectClass.NON_IDEMPOTENT,
    input_schema=LegacyI64ArgsSchema(...),
    output_schema=I64Schema(),
)
```

Compatibility rules:
- Preserve the old registration method for one transition period.
- Legacy tools receive no capabilities by default only in an explicitly trusted local-runtime mode; remote or untrusted execution requires explicit capabilities and policy.
- Mark legacy tools as non-idempotent unless the caller explicitly declares otherwise.
- Keep the current `i64` execution path as a named adapter, not as the universal tool ABI.
- Deprecation warnings should be introduced only after a replacement API and migration example exist.

## 6. Invocation pipeline

The runtime should execute in this order:

1. Resolve ToolSpec by exact ToolId (never by fuzzy display-name matching).
2. Verify version and, when required, SHA-256 digest of module bytes.
3. Validate the invocation envelope and input schema.
4. Resolve caller identity and evaluate required capabilities against policy.
5. Check side-effect and idempotency rules before any execution attempt.
6. Enforce supported resource limits; reject unsupported hard-limit requests rather than pretending to enforce them.
7. Load the module and invoke the declared entrypoint through the appropriate ABI adapter.
8. Validate the returned value against the output schema.
9. Produce a typed ToolExecutionResult with attempt count and safe error details.
10. Emit an execution event suitable for later trace / EventLog integration.

No tool should be loaded before input and permission validation completes.

## 7. Error and retry semantics

| Error | Default retry | Notes |
|---|---:|---|
| VALIDATION | No | Caller must fix the input |
| PERMISSION | No | Requires an explicit policy change |
| NOT_FOUND | No | Registry/configuration error |
| VERSION_MISMATCH | No | Resolve the requested version |
| TIMEOUT | Conditional | Only if side-effect policy permits |
| RUNTIME | No | Retry only for a classified transient subtype |
| BUSINESS | No | Domain-specific failure |
| TRANSPORT | Conditional | Must also satisfy idempotency rules |
| INTERNAL | No | Preserve trace ID; do not create retry storms |

Retries must preserve invocation identity and record each attempt. For non-idempotent tools, a timeout is ambiguous: the operation may have completed remotely even when the response was lost. Do not retry without an idempotency key and a provider guarantee.

## 8. Security boundary

ToolSpec is declarative metadata, not a security boundary by itself.

- Ku Verifier validates module structure and bytecode safety properties; it is not an operating-system sandbox.
- Capability checks authorize requested operations; they do not isolate a compromised native extension.
- A future executor must isolate untrusted code, credentials, filesystem, network, CPU, memory, and process lifetime.
- Tool descriptions and tool output are untrusted data. They must never be interpreted as policy or privileged instructions.
- Log hashes and identifiers, not secrets. Apply output-size limits before persisting tool results.

## 9. Test matrix and acceptance criteria

KU-A1 is complete only when tests demonstrate:

### Contract validation
- Reject empty or malformed ToolId fields and invalid versions.
- Reject unknown schema types, invalid constraints, missing required fields, and extra fields when strict mode is enabled.
- Reject type mismatches without silent coercion.
- Verify deterministic serialization and stable digest formatting.

### Registry and invocation
- Resolve only exact ToolId/version identities.
- Reject missing tools, mismatched versions, and digest mismatches before module load.
- Reject invalid arguments before module load.
- Map named i64 fields to ABI arguments in schema order; reject bool, overflow, and unsupported shapes before module load.
- Confirm that policy denial prevents module load and tool side effects.
- Confirm output-schema validation is independent of VM execution success.

### Retry and side effects
- Default to one attempt.
- Reject retry configurations for non-idempotent tools.
- Retry only explicitly retryable error classes for eligible tools.
- Preserve invocation ID and record each attempt.
- Never retry an ambiguous non-idempotent timeout.

### Compatibility
- Existing `register_tool(name, thought)` callers continue to work through the legacy adapter.
- Existing i64 Thought execution remains covered.
- Public exports and documentation match the implementation.

### Required test command
Use the repository's CI-defined Python test command. Record the exact command and environment in the PR. A green CI run is required before claiming the implementation is validated.

## 10. Implementation sequence

1. Add validated value objects and enums in `tool_spec.py`.
2. Add schema validation with no external dependency.
3. Add a ToolRegistry keyed by ToolId, while retaining a legacy-name adapter.
4. Add a ToolExecutor that validates input and policy before loading the module.
5. Add the i64 Thought adapter and typed result/error mapping.
6. Integrate Agent registration and execution without changing the KU-A0 state machine contract.
7. Add unit tests using a fake runtime to prove pre-load rejection, plus a small real-kernel integration test.
8. Add migration examples and update exports.

## 11. Explicitly deferred

- Full JSON Schema implementation.
- Arbitrary Python function execution as a first-class tool ABI.
- MCP and A2A network adapters.
- Durable EventLog, checkpoint, and resume.
- OS/container sandbox implementation.
- Distributed scheduling and multi-agent delegation.
- Automatic semantic tool selection or an LLM planner.

These should build on the contract rather than be mixed into the first implementation.

## 12. Decision

KU-A1 should introduce a typed, versioned, policy-aware invocation boundary above the existing VM. It should not enlarge the VM ABI prematurely. The first deliverable is a deterministic local ToolSpec/ToolRegistry/ToolExecutor implementation with explicit i64 compatibility, testable validation, and no implicit retry or privilege escalation.
