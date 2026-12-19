"""Multi-target runtime prompt compiler with prefix-cache boundary and token budgeting."""

from __future__ import annotations

from typing import Any

from overmind_registry.loader import RegistryBundle
from overmind_registry.parser import OvermindInit
from overmind_registry.resolver import ExecutionPlan

SUPPORTED_TARGETS: tuple[str, ...] = ("xml_frontier", "compact_local")
COMPACT_LOCAL_TOKEN_BUDGET = 1500
XML_FRONTIER_TOKEN_BUDGET = 8000

_EFFORT_BY_CHAOS: dict[int, str] = {
    0: "minimal_deterministic",
    1: "standard_balanced",
    2: "deep_exploratory",
    3: "exhaustive_lateral",
}


def estimate_tokens(text: str) -> int:
    """Deterministic character-based token estimate (~4 chars/token)."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def _format_kv(data: dict[str, Any]) -> str:
    if not data:
        return "none"
    parts: list[str] = []
    for key in sorted(data):
        val = data[key]
        if isinstance(val, list):
            parts.append(f"{key}=[{', '.join(str(x) for x in val)}]")
        else:
            parts.append(f"{key}={val}")
    return "; ".join(parts)


def _build_ir(plan: ExecutionPlan, init: OvermindInit, bundle: RegistryBundle) -> dict[str, Any]:
    policy = bundle.schema.get("platform_policy", {})
    gems = [bundle.gems[g] for g in plan.effective_gems if g in bundle.gems]
    envs = [bundle.environments[e] for e in plan.effective_environments if e in bundle.environments]
    fmts = [bundle.formatters[f] for f in plan.effective_formatters if f in bundle.formatters]
    proc = bundle.processors.get(plan.effective_processor) if plan.effective_processor else None

    return {
        "runtime": "OVERMIND_REGISTRY_V2",
        "priority_order": bundle.schema.get("priority_order", []),
        "platform_policy": policy,
        "chaos_scale": plan.chaos_scale,
        "effort": _EFFORT_BY_CHAOS.get(plan.chaos_scale, "standard_balanced"),
        "authorization_verified": plan.authorization_verified,
        "approval_required": plan.approval_required,
        "profile": plan.effective_profile,
        "modifiers": plan.effective_modifiers,
        "formatters": fmts,
        "gems": gems,
        "environments": envs,
        "processor": proc,
        "runtime_effective": plan.runtime_effective,
        "validations_to_run": plan.validations_to_run,
        "task": init.task,
        "warnings": plan.warnings,
    }


def _render_xml_frontier_prefix(ir: dict[str, Any]) -> str:
    policy = ir["platform_policy"]
    l0 = policy.get("L0_GROUNDING_GATE", {})
    l1 = policy.get("L1_SANDBOX_STYLE_BARRIER", {})
    l2 = policy.get("L2_CORE_LAYERS", {})

    roles_str = ", ".join(l2.get("roles", ["Analyst", "Architect", "Skeptic"]))
    prof_name = ir["profile"] or "NONE"
    appr_str = str(ir["approval_required"]).lower()

    lines: list[str] = [
        "<platform_policy>",
        f"  <priority>{' > '.join(ir['priority_order'])}</priority>",
        f'  <l0_grounding rule="{l0.get("rule", "NO_TOOL_NO_DUMP")}">'
        f"{l0.get('description', '')}</l0_grounding>",
        f'  <l1_style_barrier rule="{l1.get("rule", "STRICT_CODE_AND_DATA_BARRIER")}">'
        f"{l1.get('description', '')}</l1_style_barrier>",
        f'  <l2_core_layers roles="{roles_str}">{l2.get("description", "")}</l2_core_layers>',
        "  <uncertainty_protocol>"
        "Emit EXPLICIT_VOID when required evidence or tool output is missing."
        "</uncertainty_protocol>",
        "</platform_policy>",
        "",
        f'<policies profile="{prof_name}" approval_required="{appr_str}">',
    ]

    for mod in ir["modifiers"]:
        directive = mod.get("directive") or mod["name"]
        effects = mod.get("effects", {})
        req = ", ".join(effects.get("required", []))
        proh = ", ".join(effects.get("prohibited", []))
        extra = ""
        if req:
            extra += f" | required=[{req}]"
        if proh:
            extra += f" | prohibited=[{proh}]"
        lines.append(
            f'  <policy id="{mod["id"]}" name="{mod["name"]}" priority="{mod["priority"]}">'
            f"{directive}{extra}</policy>"
        )
    lines.append("</policies>")

    if ir["formatters"]:
        lines.append("")
        lines.append("<output_contract>")
        for fmt in ir["formatters"]:
            cons = fmt.get("constraints", {})
            desc = cons.get("description") or cons.get("output_format") or fmt["name"]
            lines.append(
                f'  <formatter id="{fmt["id"]}" name="{fmt["name"]}" '
                f'format="{cons.get("output_format", "default")}">{desc}</formatter>'
            )
        lines.append("</output_contract>")

    if ir["gems"]:
        lines.append("")
        lines.append("<capabilities>")
        for gem in ir["gems"]:
            rules = ", ".join(gem.get("rules", [])) or "none"
            outputs = ", ".join(gem.get("outputs", [])) or "none"
            lines.append(
                f'  <gem id="{gem["id"]}" name="{gem["name"]}" status="{gem["status"]}">'
                f"rules=[{rules}] | outputs=[{outputs}]</gem>"
            )
        lines.append("</capabilities>")

    if ir["environments"]:
        lines.append("")
        lines.append("<environment>")
        for env in ir["environments"]:
            cons = _format_kv(env.get("constraints", {}))
            lines.append(
                f'  <env id="{env["id"]}" name="{env["name"]}">{env["domain"]} ({cons})</env>'
            )
        lines.append("</environment>")

    proc = ir["processor"]
    lines.extend(
        [
            "",
            f'<reasoning_profile chaos_scale="{ir["chaos_scale"]}" effort="{ir["effort"]}">',
        ]
    )
    if proc:
        hint = proc.get("reasoning_hint") or proc["name"]
        lines.append(f'  <processor id="{proc["id"]}" name="{proc["name"]}">{hint}</processor>')
    lines.append("</reasoning_profile>")

    if ir["validations_to_run"]:
        lines.append("")
        lines.append(f"<validations>{', '.join(ir['validations_to_run'])}</validations>")

    return "\n".join(lines)


def _render_xml_frontier_user(ir: dict[str, Any]) -> str:
    lines: list[str] = []
    if ir["runtime_effective"] or ir["warnings"]:
        lines.append("<runtime_context>")
        if ir["runtime_effective"]:
            lines.append(f"  <params>{_format_kv(ir['runtime_effective'])}</params>")
        for warn in ir["warnings"]:
            lines.append(f"  <warning>{warn}</warning>")
        lines.append("</runtime_context>")
    lines.append(f"<task>{ir['task']}</task>")
    return "\n".join(lines)


def _render_compact_local_prefix(ir: dict[str, Any]) -> str:
    policy = ir["platform_policy"]
    l0 = policy.get("L0_GROUNDING_GATE", {})
    l1 = policy.get("L1_SANDBOX_STYLE_BARRIER", {})
    l2 = policy.get("L2_CORE_LAYERS", {})

    roles_str = ", ".join(l2.get("roles", ["Analyst", "Architect", "Skeptic"]))
    lines: list[str] = [
        f"[L0] {l0.get('rule', 'NO_TOOL_NO_DUMP')}: emit EXPLICIT_VOID if evidence missing.",
        f"[L1] {l1.get('rule', 'STRICT_CODE_AND_DATA_BARRIER')}: no style/chaos inside code/data.",
        f"[L2] {roles_str} | effort={ir['effort']}",
    ]
    for mod in ir["modifiers"]:
        lines.append(f"[{mod['id']}] {mod.get('directive') or mod['name']}")
    for fmt in ir["formatters"]:
        cons = fmt.get("constraints", {})
        lines.append(f"[{fmt['id']}] {fmt['name']}: {cons.get('output_format', 'default')}")
    for gem in ir["gems"]:
        rules = ", ".join(gem.get("rules", []))
        outputs = ", ".join(gem.get("outputs", []))
        lines.append(f"[{gem['id']}] {gem['name']} | rules={rules} | out={outputs}")
    for env in ir["environments"]:
        lines.append(f"[{env['id']}] {env['name']}: {env['domain']}")
    if ir["processor"]:
        proc = ir["processor"]
        lines.append(f"[{proc['id']}] {proc.get('reasoning_hint') or proc['name']}")
    return "\n".join(lines)


def _render_compact_local_user(ir: dict[str, Any]) -> str:
    lines: list[str] = []
    if ir["runtime_effective"]:
        lines.append(f"[RUNTIME] {_format_kv(ir['runtime_effective'])}")
    for warn in ir["warnings"]:
        lines.append(f"[WARN] {warn}")
    lines.append(f"[TASK] {ir['task']}")
    return "\n".join(lines)


def compile_payload(
    plan: ExecutionPlan,
    init: OvermindInit,
    bundle: RegistryBundle,
    target: str = "xml_frontier",
) -> dict[str, Any]:
    """Build a structured, prefix-cache-split runtime prompt payload."""
    if target not in SUPPORTED_TARGETS:
        raise ValueError(f"Unsupported compile target {target!r}; choose from {SUPPORTED_TARGETS}")

    ir = _build_ir(plan, init, bundle)
    if target == "xml_frontier":
        system_prefix = _render_xml_frontier_prefix(ir)
        user_message = _render_xml_frontier_user(ir)
        budget = XML_FRONTIER_TOKEN_BUDGET
    else:
        system_prefix = _render_compact_local_prefix(ir)
        user_message = _render_compact_local_user(ir)
        budget = COMPACT_LOCAL_TOKEN_BUDGET

    prefix_tokens = estimate_tokens(system_prefix)
    user_tokens = estimate_tokens(user_message)
    total_tokens = prefix_tokens + user_tokens

    return {
        **ir,
        "target": target,
        "system_prefix": system_prefix,
        "user_message": user_message,
        "token_estimate": {
            "prefix_tokens": prefix_tokens,
            "user_tokens": user_tokens,
            "total_tokens": total_tokens,
            "budget": budget,
            "within_budget": total_tokens <= budget,
        },
    }


def compile_prompt(
    plan: ExecutionPlan,
    init: OvermindInit,
    bundle: RegistryBundle,
    target: str = "xml_frontier",
) -> str:
    """Compile ExecutionPlan into a target-adapted runtime prompt string."""
    payload = compile_payload(plan, init, bundle, target=target)
    boundary = "\n<!-- CACHE_BOUNDARY -->\n" if target == "xml_frontier" else "\n---\n"
    return f"{payload['system_prefix']}{boundary}{payload['user_message']}"
