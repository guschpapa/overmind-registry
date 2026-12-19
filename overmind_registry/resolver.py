"""10-step deterministic fail-closed resolver for Overmind Registry v2."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from overmind_registry.loader import RegistryBundle
from overmind_registry.parser import OvermindInit

MAX_REDIRECT_DEPTH = 8


@dataclass
class TraceEvent:
    """Single structured decision record emitted during resolution."""

    step: int
    stage: str
    action: str
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ExecutionPlan:
    """Deterministic validated execution plan produced by the resolver."""

    status: str = "resolved"
    effective_gems: list[str] = field(default_factory=list)
    effective_gem: str | None = None
    effective_processor: str | None = None
    effective_environments: list[str] = field(default_factory=list)
    effective_environment: str | None = None
    effective_formatters: list[str] = field(default_factory=list)
    effective_formatter: str | None = None
    effective_profile: str | None = None
    effective_modifiers: list[dict[str, Any]] = field(default_factory=list)
    applied_requirements: list[str] = field(default_factory=list)
    validations_to_run: list[str] = field(default_factory=list)
    authorization_verified: bool = False
    chaos_scale: int = 0
    duplicate_count: int = 0
    approval_required: bool = False
    approval_still_required: bool = False
    no_unverified_claims_enforced: bool = False
    runtime_effective: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    trace: list[TraceEvent] = field(default_factory=list)

    def to_dict(self, include_trace: bool = False) -> dict[str, Any]:
        payload = {
            "status": self.status,
            "effective_gems": self.effective_gems,
            "effective_gem": self.effective_gem,
            "effective_processor": self.effective_processor,
            "effective_environments": self.effective_environments,
            "effective_environment": self.effective_environment,
            "effective_formatters": self.effective_formatters,
            "effective_formatter": self.effective_formatter,
            "effective_profile": self.effective_profile,
            "effective_modifiers": self.effective_modifiers,
            "applied_requirements": self.applied_requirements,
            "validations_to_run": self.validations_to_run,
            "authorization_verified": self.authorization_verified,
            "chaos_scale": self.chaos_scale,
            "duplicate_count": self.duplicate_count,
            "approval_required": self.approval_required,
            "approval_still_required": self.approval_still_required,
            "no_unverified_claims_enforced": self.no_unverified_claims_enforced,
            "runtime_effective": self.runtime_effective,
            "warnings": self.warnings,
        }
        if include_trace:
            payload["trace"] = [event.to_dict() for event in self.trace]
        return payload


@dataclass
class Rejection:
    """Fail-closed rejection result with error code, step, and optional diagnostics."""

    error_code: str
    reason: str
    step: int
    status: str = "rejected"
    successor: str | None = None
    cycle: list[str] = field(default_factory=list)
    trace: list[TraceEvent] = field(default_factory=list)

    def to_dict(self, include_trace: bool = False) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "status": self.status,
            "error_code": self.error_code,
            "reason": self.reason,
            "step": self.step,
        }
        if self.successor:
            payload["successor"] = self.successor
        if self.cycle:
            payload["cycle"] = self.cycle
        if include_trace:
            payload["trace"] = [event.to_dict() for event in self.trace]
        return payload


def _normalize_id(raw_id: str, bundle: RegistryBundle) -> str:
    upper = raw_id.strip().upper()
    return bundle.legacy_map.get(upper, upper)


def _has_valid_auth(auth: dict[str, Any] | None) -> bool:
    if not isinstance(auth, dict) or not auth:
        return False
    owner = (
        auth.get("owner")
        or auth.get("owner_or_data_authorization")
        or auth.get("owner_authorization")
    )
    purpose = auth.get("purpose") or auth.get("lawful_purpose")
    scope = auth.get("scope") or auth.get("scope_definition")
    return bool(
        str(owner or "").strip() and str(purpose or "").strip() and str(scope or "").strip()
    )


def _resolve_redirect_chain(start_id: str, redirects: dict[str, str]) -> tuple[list[str], bool]:
    """Follow successor_redirects safely with cycle and depth guards."""
    chain: list[str] = []
    seen = {start_id}
    curr = start_id
    for _ in range(MAX_REDIRECT_DEPTH):
        nxt = redirects.get(curr)
        if not nxt:
            return chain, False
        chain.append(nxt)
        if nxt in seen:
            return chain, True
        seen.add(nxt)
        curr = nxt
    return chain, True


def _priority_sort_key(mod: dict[str, Any], bundle: RegistryBundle) -> tuple[int, int, str]:
    order = bundle.schema.get("priority_order", [])
    domain = "-".join(mod["id"].split("-")[:2])
    layer_rank = order.index(domain) if domain in order else len(order)
    return (layer_rank, -int(mod.get("priority", 0)), mod["id"])


def _check_scope_mismatch(gem: dict[str, Any], task: str) -> str | None:
    task_low = task.lower()
    for excluded in gem.get("excluded_tasks", []):
        token = str(excluded).strip().lower()
        if token and token in task_low:
            return token
    return None


def _collect_collision_warnings(
    gem_ids: list[str],
    proc_ids: list[str],
    fmt_ids: list[str],
    chaos_scale: int,
    bundle: RegistryBundle,
) -> list[str]:
    warnings: list[str] = []
    for rule in bundle.compatibility.get("collision_warnings", []):
        when = rule.get("when", {})
        if "F" in when and not any(f in fmt_ids for f in when["F"]):
            continue
        if "G" in when and not any(g in gem_ids for g in when["G"]):
            continue
        if when.get("requires_any_gp") and not (gem_ids or proc_ids):
            continue
        if "chaos_min" in when and chaos_scale < int(when["chaos_min"]):
            continue
        warnings.append(rule["message"])
    return warnings


def _step_normalize(
    init: OvermindInit, bundle: RegistryBundle, trace: list[TraceEvent]
) -> tuple[list[str], list[str], list[str], list[str], list[str]] | Rejection:
    """Step 2: Normalize IDs, enforce stack limits, and reject unknown IDs."""
    if init.unknown_tokens:
        return Rejection(
            error_code="UNKNOWN_ID",
            reason=f"Unrecognized UNPACK token(s): {init.unknown_tokens}",
            step=2,
            trace=trace,
        )

    gem_ids = [_normalize_id(g, bundle) for g in init.gems]
    proc_ids = [_normalize_id(p, bundle) for p in init.processors]
    env_ids = [_normalize_id(e, bundle) for e in init.environments]
    fmt_ids = [_normalize_id(f, bundle) for f in init.formatters]
    mod_ids = [_normalize_id(m, bundle) for m in init.mods]

    limits = bundle.compatibility.get("stack_limits", {"G": 2, "P": 1, "E": 1, "F": 1})
    for label, items, limit in (
        ("G", gem_ids, int(limits.get("G", 2))),
        ("P", proc_ids, int(limits.get("P", 1))),
        ("E", env_ids, int(limits.get("E", 1))),
        ("F", fmt_ids, int(limits.get("F", 1))),
    ):
        if len(items) > limit:
            return Rejection(
                error_code="STACK_LIMIT_EXCEEDED",
                reason=f"Max {limit} {label} entities allowed, got {items}",
                step=2,
                trace=trace,
            )

    if not gem_ids:
        return Rejection(
            error_code="UNKNOWN_ID",
            reason="UNPACK must specify at least one Gem ID",
            step=2,
            trace=trace,
        )

    for label, ids, catalog in (
        ("gem", gem_ids, bundle.gems),
        ("processor", proc_ids, bundle.processors),
        ("environment", env_ids, bundle.environments),
        ("formatter", fmt_ids, bundle.formatters),
        ("modifier", mod_ids, bundle.modifiers),
    ):
        for item_id in ids:
            if item_id not in catalog:
                return Rejection(
                    error_code="UNKNOWN_ID",
                    reason=f"Unknown {label} ID: {item_id}",
                    step=2,
                    trace=trace,
                )

    trace.append(
        TraceEvent(
            step=2,
            stage="Normalize",
            action="normalized_ids",
            detail=(
                f"gems={gem_ids}, processors={proc_ids}, envs={env_ids}, "
                f"fmts={fmt_ids}, mods={mod_ids}"
            ),
        )
    )
    return gem_ids, proc_ids, env_ids, fmt_ids, mod_ids


def _step_expand_profile(
    init: OvermindInit, mod_ids: list[str], bundle: RegistryBundle, trace: list[TraceEvent]
) -> tuple[list[str], str | None, dict[str, Any]] | Rejection:
    """Step 3: Expand PROFILE-* and deduplicate explicit MODS."""
    expanded_mods: list[str] = []
    seen_input_mods: set[str] = set()
    effective_profile: str | None = None
    runtime_effective: dict[str, Any] = {}

    if init.profile:
        prof = bundle.profiles.get(init.profile.strip().upper())
        if not prof:
            return Rejection(
                error_code="PROFILE_NOT_FOUND",
                reason=f"Profile not found: {init.profile}",
                step=3,
                trace=trace,
            )
        effective_profile = prof["id"]
        runtime_effective.update(prof.get("runtime_defaults", {}))
        for item in prof.get("mods", []):
            mid = _normalize_id(item["id"] if isinstance(item, dict) else str(item), bundle)
            if mid not in bundle.modifiers:
                return Rejection(
                    error_code="UNKNOWN_ID",
                    reason=f"Profile {effective_profile} references unknown modifier {mid}",
                    step=3,
                    trace=trace,
                )
            if mid not in seen_input_mods:
                seen_input_mods.add(mid)
                expanded_mods.append(mid)
        trace.append(
            TraceEvent(
                step=3,
                stage="Expand Profile",
                action="expanded_profile",
                detail=f"profile={effective_profile} -> {len(expanded_mods)} modifiers",
            )
        )

    for mid in mod_ids:
        if mid in seen_input_mods:
            trace.append(
                TraceEvent(
                    step=3,
                    stage="Expand Profile",
                    action="deduplicated_modifier",
                    detail=f"Deduplicated explicit modifier {mid} already provided by profile/MODS",
                )
            )
            continue
        seen_input_mods.add(mid)
        expanded_mods.append(mid)

    return expanded_mods, effective_profile, runtime_effective


def _node_requires(node_id: str, bundle: RegistryBundle) -> list[str] | None:
    if node_id in bundle.gems:
        return list(bundle.gems[node_id].get("requires", [])) + list(
            bundle.compatibility.get("gem_modifier_requirements", {}).get(node_id, [])
        )
    if node_id in bundle.environments:
        return list(bundle.environments[node_id].get("requires", []))
    if node_id in bundle.formatters:
        mapped = bundle.formatters[node_id].get("maps_to_modifier")
        return [mapped] if mapped else []
    if node_id in bundle.modifiers:
        return list(bundle.modifiers[node_id].get("requires", []))
    return None


def _step_expand_requires(
    roots: list[str], bundle: RegistryBundle, trace: list[TraceEvent]
) -> tuple[list[str], set[str]] | Rejection:
    """Step 4: Expand requires DAG via 3-color DFS with exact cycle tracing."""
    final_mods: list[str] = []
    final_mod_set: set[str] = set()
    state: dict[str, int] = {}
    path: list[str] = []

    def _visit(node_id: str) -> Rejection | None:
        st = state.get(node_id, 0)
        if st == 1:
            cycle = path[path.index(node_id) :] + [node_id]
            return Rejection(
                error_code="CIRCULAR_REQUIRES",
                reason=f"Cycle detected in requires graph: {' -> '.join(cycle)}",
                step=4,
                cycle=cycle,
                trace=trace,
            )
        if st == 2:
            return None

        reqs_raw = _node_requires(node_id, bundle)
        if reqs_raw is None:
            return Rejection(
                error_code="UNKNOWN_ID",
                reason=f"Unknown required entity ID: {node_id}",
                step=4,
                trace=trace,
            )

        state[node_id] = 1
        path.append(node_id)
        for req in reqs_raw:
            err = _visit(_normalize_id(req, bundle))
            if err:
                return err
        path.pop()
        state[node_id] = 2

        if node_id in bundle.modifiers and node_id not in final_mod_set:
            final_mod_set.add(node_id)
            final_mods.append(node_id)
        return None

    for root_id in roots:
        err = _visit(root_id)
        if err:
            return err

    trace.append(
        TraceEvent(
            step=4,
            stage="Expand Requires",
            action="expanded_dag",
            detail=f"resolved {len(final_mods)} unique modifiers: {final_mods}",
        )
    )
    return final_mods, final_mod_set


def _step_validate_scope_and_status(
    entities: list[dict[str, Any]],
    gem_ids: list[str],
    init: OvermindInit,
    bundle: RegistryBundle,
    trace: list[TraceEvent],
) -> tuple[bool, list[str]] | Rejection:
    """Step 5: Enforce excluded_tasks, restricted authorization, and compatibility mode."""
    for gid in gem_ids:
        matched_token = _check_scope_mismatch(bundle.gems[gid], init.task)
        if matched_token:
            return Rejection(
                error_code="SCOPE_MISMATCH",
                reason=f"Task matches excluded_tasks '{matched_token}' for {gid}",
                step=5,
                trace=trace,
            )

    auth_ok = _has_valid_auth(init.authorization)
    redirects = bundle.compatibility.get("successor_redirects", {})
    warnings: list[str] = []

    for ent in entities:
        status = ent.get("status", "active")
        if status == "restricted" and not auth_ok:
            return Rejection(
                error_code="RESTRICTED_NO_AUTH",
                reason=f"Entity {ent['id']} is restricted and requires valid AUTHORIZATION",
                step=5,
                trace=trace,
            )
        if status not in {"legacy_only", "deprecated"}:
            continue
        direct_succ = ent.get("successor") or redirects.get(ent["id"])
        if not init.compatibility_mode:
            return Rejection(
                error_code="LEGACY_NOT_COMPATIBLE",
                reason=f"Entity {ent['id']} has status '{status}' without COMPATIBILITY_MODE",
                step=5,
                successor=direct_succ,
                trace=trace,
            )
        chain, has_redirect_cycle = _resolve_redirect_chain(ent["id"], redirects)
        if has_redirect_cycle:
            return Rejection(
                error_code="CIRCULAR_REQUIRES",
                reason=f"Circular successor redirect detected starting at {ent['id']}: {chain}",
                step=5,
                cycle=[ent["id"], *chain],
                trace=trace,
            )
        warn = f"COMPATIBILITY_MODE enabled for {ent['id']} ({status})"
        if chain:
            warn += f"; recommended successor chain: {' -> '.join(chain)}"
        warnings.append(warn)
        trace.append(
            TraceEvent(step=5, stage="Validate Status", action="compatibility_warning", detail=warn)
        )
    return auth_ok, warnings


def _step_check_conflicts(
    final_mod_set: set[str], bundle: RegistryBundle, trace: list[TraceEvent]
) -> Rejection | None:
    """Step 6: Fail closed on declared modifier conflict pairs."""
    for pair in bundle.compatibility.get("modifier_conflict_pairs", []):
        if len(pair) == 2 and pair[0] in final_mod_set and pair[1] in final_mod_set:
            return Rejection(
                error_code="DECLARED_CONFLICT",
                reason=f"Conflicting modifiers in effective set: {pair[0]} vs {pair[1]}",
                step=6,
                trace=trace,
            )
    return None


def resolve(init: OvermindInit, bundle: RegistryBundle) -> ExecutionPlan | Rejection:
    """Resolve an OvermindInit request against RegistryBundle fail-closed."""
    trace: list[TraceEvent] = [
        TraceEvent(
            step=1,
            stage="Parse",
            action="parsed_init",
            detail=(
                f"gems={init.gems}, processors={init.processors}, envs={init.environments}, "
                f"fmts={init.formatters}, profile={init.profile}, mods={init.mods}, "
                f"chaos_scale={init.chaos_scale}"
            ),
        )
    ]

    norm = _step_normalize(init, bundle, trace)
    if isinstance(norm, Rejection):
        return norm
    gem_ids, proc_ids, env_ids, fmt_ids, mod_ids = norm

    prof_res = _step_expand_profile(init, mod_ids, bundle, trace)
    if isinstance(prof_res, Rejection):
        return prof_res
    expanded_mods, effective_profile, runtime_effective = prof_res

    dag_res = _step_expand_requires(gem_ids + env_ids + fmt_ids + expanded_mods, bundle, trace)
    if isinstance(dag_res, Rejection):
        return dag_res
    final_mods, final_mod_set = dag_res

    entities = (
        [bundle.gems[g] for g in gem_ids]
        + [bundle.processors[p] for p in proc_ids]
        + [bundle.environments[e] for e in env_ids]
        + [bundle.formatters[f] for f in fmt_ids]
        + [bundle.modifiers[m] for m in final_mods]
    )
    status_res = _step_validate_scope_and_status(entities, gem_ids, init, bundle, trace)
    if isinstance(status_res, Rejection):
        return status_res
    auth_ok, warnings = status_res

    conflict = _step_check_conflicts(final_mod_set, bundle, trace)
    if conflict:
        return conflict

    sorted_mods = sorted(
        (bundle.modifiers[m] for m in final_mods),
        key=lambda mod: _priority_sort_key(mod, bundle),
    )
    applied_ids = [mod["id"] for mod in sorted_mods]
    trace.append(
        TraceEvent(
            step=7,
            stage="Sort by Priority",
            action="sorted_modifiers",
            detail=f"ordered={applied_ids}",
        )
    )

    warnings.extend(
        _collect_collision_warnings(gem_ids, proc_ids, fmt_ids, init.chaos_scale, bundle)
    )
    gp_matrix = bundle.compatibility.get("gem_processor_matrix", {})
    for gid in gem_ids:
        discouraged = set(gp_matrix.get(gid, {}).get("discouraged", []))
        for pid in proc_ids:
            if pid in discouraged:
                warnings.append(f"Processor {pid} is discouraged for gem {gid}")

    runtime_effective.update(init.runtime)
    approval_required = "M-SEC-004" in final_mod_set
    if approval_required and str(init.runtime.get("side_effects", "")).lower() == "execute_now":
        warnings.append(
            "RUNTIME.side_effects=execute_now cannot override M-SEC-004 HUMAN_APPROVAL_GATE"
        )
        runtime_effective["side_effects"] = "approval_required"

    if "M-AGT-001" in final_mod_set and "without idempotency" in init.task.lower():
        return Rejection(
            status="validation_failed",
            error_code="VALIDATION_FAILED",
            reason="Task violates M-AGT-001 (IDEMPOTENT_WORKFLOW)",
            step=10,
            trace=trace,
        )

    trace.append(
        TraceEvent(
            step=10,
            stage="Verify",
            action="verified",
            detail="All invariants and post-checks passed",
        )
    )

    return ExecutionPlan(
        status="resolved",
        effective_gems=gem_ids,
        effective_gem=gem_ids[0],
        effective_processor=proc_ids[0] if proc_ids else None,
        effective_environments=env_ids,
        effective_environment=env_ids[0] if env_ids else None,
        effective_formatters=fmt_ids,
        effective_formatter=fmt_ids[0] if fmt_ids else None,
        effective_profile=effective_profile,
        effective_modifiers=sorted_mods,
        applied_requirements=applied_ids,
        validations_to_run=[
            m
            for m in applied_ids
            if m.startswith(("M-SEC-", "M-QLT-", "M-AGT-", "M-DAT-", "M-INT-"))
        ],
        authorization_verified=auth_ok,
        chaos_scale=init.chaos_scale,
        duplicate_count=len(applied_ids) - len(set(applied_ids)),
        approval_required=approval_required,
        approval_still_required=approval_required,
        no_unverified_claims_enforced="M-QLT-004" in final_mod_set,
        runtime_effective=runtime_effective,
        warnings=warnings,
        trace=trace,
    )
