"""Runtime prompt compiler and structured payload builder for Overmind ExecutionPlan."""

from __future__ import annotations

import json
from typing import Any

from overmind_registry.loader import RegistryBundle
from overmind_registry.parser import OvermindInit
from overmind_registry.resolver import ExecutionPlan


def compile_payload(
    plan: ExecutionPlan, init: OvermindInit, bundle: RegistryBundle
) -> dict[str, Any]:
    """Build a structured, deterministic runtime prompt payload from ExecutionPlan."""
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


def compile_prompt(plan: ExecutionPlan, init: OvermindInit, bundle: RegistryBundle) -> str:
    """Compile a resolved ExecutionPlan into a layered Markdown runtime prompt."""
    payload = compile_payload(plan, init, bundle)
    policy = payload["platform_policy"]
    l0 = policy.get("L0_GROUNDING_GATE", {})
    l1 = policy.get("L1_SANDBOX_STYLE_BARRIER", {})
    l2 = policy.get("L2_CORE_LAYERS", {})

    lines = [
        "# OVERMIND RUNTIME // REGISTRY V2",
        (
            f"PROFILE: {plan.effective_profile or 'NONE'} | "
            f"CHAOS_SCALE: {plan.chaos_scale} | "
            f"AUTH_VERIFIED: {plan.authorization_verified} | "
            f"APPROVAL_REQUIRED: {plan.approval_required}"
        ),
        f"PRIORITY: {' > '.join(payload['priority_order'])}",
        "",
        f"## L0 GROUNDING_GATE ({l0.get('rule', 'NO_TOOL_NO_DUMP')})",
        f"- {l0.get('description', '')}",
        f"## L1 SANDBOX_STYLE_BARRIER ({l1.get('rule', 'STRICT_CODE_AND_DATA_BARRIER')})",
        f"- {l1.get('description', '')}",
        f"## L2 CORE_LAYERS ({', '.join(l2.get('roles', ['Analyst', 'Architect', 'Skeptic']))})",
        f"- {l2.get('description', '')}",
        "",
        "## ACTIVE_STACK",
        f"MODIFIERS (M-*): {json.dumps(plan.applied_requirements, ensure_ascii=False)}",
        f"FORMATTER (F-*): {json.dumps(payload['formatters'], ensure_ascii=False)}",
        f"GEMS (G-*): {json.dumps(payload['gems'], ensure_ascii=False)}",
        f"ENVIRONMENT (E-*): {json.dumps(payload['environments'], ensure_ascii=False)}",
        f"PROCESSOR (P-*): {json.dumps(payload['processor'], ensure_ascii=False)}",
        f"RUNTIME_EFFECTIVE: {json.dumps(payload['runtime_effective'], ensure_ascii=False)}",
        f"VALIDATIONS_TO_RUN: {json.dumps(payload['validations_to_run'], ensure_ascii=False)}",
    ]

    if init.task:
        lines.extend(["", f"## TASK\n{init.task}"])
    if plan.warnings:
        lines.extend(["", "## WARNINGS", *[f"- {w}" for w in plan.warnings]])
    return "\n".join(lines)
