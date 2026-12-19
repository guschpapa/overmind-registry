"""Unified machine-readable CLI for Overmind Registry v2 (validate, resolve, test)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from overmind_registry.compiler import SUPPORTED_TARGETS, compile_payload, compile_prompt
from overmind_registry.docs_gen import write_catalog_reference
from overmind_registry.loader import load_registry
from overmind_registry.parser import OvermindInit, parse_init
from overmind_registry.resolver import Rejection, resolve
from overmind_registry.test_runner import run_integration_suite
from overmind_registry.validate import validate_registry


def _cmd_validate(args: argparse.Namespace) -> int:
    result = validate_registry(strict_tests=args.strict_tests)
    if args.json:
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    else:
        status = "OK" if result.ok else "FAILED"
        passed = result.checks["integration_tests_passed"]
        total = result.checks["integration_tests_total"]
        print(
            f"validate: {status} | errors={len(result.errors)} warnings={len(result.warnings)} "
            f"| tests={passed}/{total} | error_codes={result.checks['error_codes_covered']}"
        )
        for err in result.errors:
            print(f"  ERROR: {err}")
        for warn in result.warnings:
            print(f"  WARN:  {warn}")
    return 0 if result.ok else 1


def _init_from_args(args: argparse.Namespace) -> OvermindInit:
    if args.init_file:
        raw_input = Path(args.init_file).read_text(encoding="utf-8")
        return parse_init(raw_input)
    if args.init_json:
        return parse_init(args.init_json)
    payload: dict[str, Any] = {
        "UNPACK": args.unpack or "",
        "TASK": args.task or "",
        "CHAOS_SCALE": args.chaos,
        "COMPATIBILITY_MODE": args.compatibility_mode,
    }
    if args.profile:
        payload["PROFILE"] = args.profile
    if args.env:
        payload["ENV"] = args.env
    if args.format:
        payload["FORMAT"] = args.format
    if args.mods:
        payload["MODS"] = args.mods
    if args.auth_json:
        payload["AUTHORIZATION"] = json.loads(args.auth_json)
    if args.runtime_json:
        payload["RUNTIME"] = json.loads(args.runtime_json)
    return parse_init(payload)


def _cmd_resolve(args: argparse.Namespace) -> int:
    bundle = load_registry()
    init_obj = _init_from_args(args)
    res = resolve(init_obj, bundle)
    if args.json:
        print(json.dumps(res.to_dict(include_trace=args.explain), indent=2, ensure_ascii=False))
    else:
        if isinstance(res, Rejection):
            print(f"REJECTED [{res.error_code}] (step {res.step}): {res.reason}")
            if res.successor:
                print(f"  successor: {res.successor}")
            if res.cycle:
                print(f"  cycle: {' -> '.join(res.cycle)}")
        else:
            print(
                f"RESOLVED: gem={res.effective_gem} proc={res.effective_processor} "
                f"env={res.effective_environment} fmt={res.effective_formatter} "
                f"profile={res.effective_profile} mods={res.applied_requirements}"
            )
            for warn in res.warnings:
                print(f"  WARN: {warn}")
        if args.explain:
            print("TRACE:")
            for ev in res.trace:
                print(f"  [step {ev.step} | {ev.stage}] {ev.action}: {ev.detail}")
    return 1 if isinstance(res, Rejection) else 0


def _cmd_compile(args: argparse.Namespace) -> int:
    bundle = load_registry()
    init_obj = _init_from_args(args)
    res = resolve(init_obj, bundle)
    if isinstance(res, Rejection):
        if args.json:
            print(json.dumps(res.to_dict(include_trace=args.explain), indent=2, ensure_ascii=False))
        else:
            print(f"REJECTED [{res.error_code}] (step {res.step}): {res.reason}")
        return 1
    if args.json:
        out = compile_payload(res, init_obj, bundle, target=args.target)
        if args.explain:
            out["trace"] = [ev.to_dict() for ev in res.trace]
        print(json.dumps(out, indent=2, ensure_ascii=False))
    else:
        print(compile_prompt(res, init_obj, bundle, target=args.target))
    return 0


def _cmd_gen_docs(args: argparse.Namespace) -> int:
    target = write_catalog_reference(
        output_path=Path(args.output) if args.output else None,
    )
    if args.json:
        print(json.dumps({"status": "ok", "output": str(target)}, ensure_ascii=False))
    else:
        print(f"Generated docs: {target}")
    return 0


def _cmd_test(args: argparse.Namespace) -> int:
    suite = run_integration_suite()
    if args.json:
        print(json.dumps(suite.to_dict(), indent=2, ensure_ascii=False))
    else:
        status = "OK" if suite.ok else "FAILED"
        err_total = len(suite.covered_error_codes) + len(suite.uncovered_error_codes)
        mod_total = len(suite.covered_modifiers) + len(suite.uncovered_modifiers)
        print(
            f"test: {status} | passed={suite.passed}/{suite.total} "
            f"| error_codes={len(suite.covered_error_codes)}/{err_total} "
            f"| modifiers={len(suite.covered_modifiers)}/{mod_total}"
        )
        for failure in suite.failures:
            print(f"  FAIL: {failure}")
    return 0 if suite.ok else 1


def _add_init_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--unpack", help="Gem/Processor/Env/Fmt expression, e.g. 'G-007 + P-059'")
    parser.add_argument("--env", help="Optional Environment ID or legacy alias, e.g. E-008 or E106")
    parser.add_argument(
        "--format", help="Optional Formatter ID or legacy alias, e.g. F-008 or F117"
    )
    parser.add_argument("--profile", help="Profile ID or name, e.g. N8N_PRODUCTION")
    parser.add_argument("--mods", nargs="*", help="Explicit modifier IDs")
    parser.add_argument("--task", default="", help="Task description")
    parser.add_argument("--chaos", type=int, default=0, help="CHAOS_SCALE (0..3)")
    parser.add_argument("--auth-json", help="AUTHORIZATION object as JSON string")
    parser.add_argument("--runtime-json", help="RUNTIME object as JSON string")
    parser.add_argument(
        "--compatibility-mode", action="store_true", help="Enable legacy compatibility mode"
    )
    parser.add_argument("--init-json", help="Full OvermindInit payload as JSON string")
    parser.add_argument("--init-file", help="Path to JSON or [OVERMIND_INIT] text file")
    parser.add_argument(
        "--explain", action="store_true", help="Include step-by-step decision trace"
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="overmind-registry", description="Overmind Registry v2 CLI"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate registry schemas, refs, secrets, and drift")
    p_val.add_argument(
        "--strict-tests", action="store_true", help="Fail if any error code is uncovered"
    )
    p_val.add_argument("--json", action="store_true", help="Emit JSON output")
    p_val.set_defaults(func=_cmd_validate)

    p_res = sub.add_parser("resolve", help="Resolve an OvermindInit specification")
    _add_init_args(p_res)
    p_res.set_defaults(func=_cmd_resolve)

    p_cmp = sub.add_parser("compile", help="Resolve and compile a layered runtime prompt")
    _add_init_args(p_cmp)
    p_cmp.add_argument(
        "--target",
        choices=SUPPORTED_TARGETS,
        default="xml_frontier",
        help="Target prompt layout (xml_frontier or compact_local)",
    )
    p_cmp.set_defaults(func=_cmd_compile)

    p_gen = sub.add_parser("gen-docs", help="Generate docs/catalog-reference.md from YAML")
    p_gen.add_argument("--output", help="Optional custom output path")
    p_gen.add_argument("--json", action="store_true", help="Emit JSON output")
    p_gen.set_defaults(func=_cmd_gen_docs)

    p_test = sub.add_parser("test", help="Run integration test suite and coverage report")
    p_test.add_argument("--json", action="store_true", help="Emit JSON output")
    p_test.set_defaults(func=_cmd_test)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
