"""Overmind Registry v2: loader, parser, fail-closed resolver, validator, and CLI."""

from overmind_registry.compiler import compile_payload, compile_prompt
from overmind_registry.docs_gen import generate_catalog_reference, write_catalog_reference
from overmind_registry.loader import RegistryBundle, find_repo_root, load_registry
from overmind_registry.parser import OvermindInit, parse_init, parse_init_dict, parse_init_text
from overmind_registry.resolver import ExecutionPlan, Rejection, TraceEvent, resolve

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "RegistryBundle",
    "find_repo_root",
    "load_registry",
    "OvermindInit",
    "parse_init",
    "parse_init_dict",
    "parse_init_text",
    "ExecutionPlan",
    "Rejection",
    "TraceEvent",
    "resolve",
    "compile_payload",
    "compile_prompt",
    "generate_catalog_reference",
    "write_catalog_reference",
]
