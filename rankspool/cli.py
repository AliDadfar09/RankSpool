"""RankSpool's command line. No model runtime is imported until inference."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from .package import model_id, pack, standard_model_config, verify
from .store import Store, label


def run(model, adapter, prompt, tokens):
    standard_model_config(model)
    os.environ["HF_HUB_OFFLINE"] = "1"
    try:
        from mlx_lm import generate, load
        from mlx_lm.sample_utils import make_sampler
    except ImportError as exc:
        raise ValueError(f"MLX-LM needs Apple silicon with Metal and the mlx extra: {exc}") from exc
    weights, tokenizer = load(str(model.resolve()), adapter_path=str(adapter) if adapter else None)
    inputs = tokenizer.apply_chat_template(
        [{"role": "user", "content": prompt}], tokenize=True,
        enable_thinking=False, add_generation_prompt=True,
    )
    return generate(weights, tokenizer, prompt=inputs, max_tokens=tokens,
                    sampler=make_sampler(temp=0.0), verbose=False)


def parser():
    root = argparse.ArgumentParser(prog="rankspool", description="Local MLX LoRA package manager")
    root.add_argument("--home", type=Path, default=os.getenv("RANKSPOOL_HOME", "~/.rankspool"),
                      help="store directory (default ~/.rankspool)")
    actions = root.add_subparsers(dest="action", required=True)
    actions.add_parser("demo", help="install, activate and roll back a disposable sample offline")
    for action, help_text in (
        ("route", "recognize the task in a prompt without a model"),
        ("model-id", "hash local weights, config and tokenizer"),
        ("pack", "build a skill directory from native MLX adapter files"),
        ("resolve", "build an isolated skill plan from measured validation scores"),
        ("compose", "combine two compatible local LoRA packages into a new candidate"),
        ("verify", "validate a package and optionally check its base model"),
        ("install", "copy a checked package into the local store"),
        ("list", "show installed versions (* marks active versions)"),
        ("activate", "select one installed name@version for an exact model"),
        ("current", "print the verified active adapter path or 'base'"),
        ("rollback", "restore the preceding adapter or the base model"),
        ("remove", "unregister an inactive version, retaining cached files"),
        ("run", "generate from a fresh local MLX model with the active adapter"),
    ):
        cmd = actions.add_parser(action, help=help_text)
        if action not in ("list", "remove", "route"):
            cmd.add_argument("--model", type=Path, required=action != "verify")
        if action == "route":
            cmd.add_argument("prompt")
        if action == "pack":
            cmd.add_argument("adapter", type=Path)
        if action == "resolve":
            cmd.add_argument("validation", type=Path)
            cmd.add_argument("--packages", type=Path, required=True)
            cmd.add_argument("--output", type=Path, required=True)
        if action == "compose":
            cmd.add_argument("first", type=Path)
            cmd.add_argument("second", type=Path)
            cmd.add_argument("--weights", nargs=2, type=float, default=(1.0, 1.0), metavar=("A", "B"))
        if action in ("pack", "compose"):
            cmd.add_argument("--output", required=True, type=Path)
            cmd.add_argument("--name", required=True)
            cmd.add_argument("--version", required=True)
        if action in ("install", "verify"):
            cmd.add_argument("package", type=Path)
        if action == "list":
            cmd.add_argument("--json", action="store_true", help="show package keys and active flags as JSON")
        if action in ("activate", "remove"):
            cmd.add_argument("key", metavar="NAME@VERSION")
        if action == "run":
            cmd.add_argument("prompt")
            cmd.add_argument("--tokens", type=int, default=128)
    from . import discovery, registry
    registry.add_parser(actions)
    cmd = actions.add_parser("discover", help="search public GitHub repositories by stars")
    cmd.add_argument("query", nargs="?", default=discovery.DEFAULT)
    cmd.add_argument("--offline", action="store_true", help="read the last complete search")
    cmd = actions.add_parser("inspect-repo", help="look for adapter layouts in a public GitHub repository")
    cmd.add_argument("name", metavar="OWNER/REPO")
    cmd.add_argument("--offline", action="store_true", help="read the last complete tree inspection")
    cmd = actions.add_parser("mine", help="look for adapter files across up to five public repositories")
    cmd.add_argument("names", nargs="*", metavar="OWNER/REPO")
    cmd.add_argument("--query", help="inspect the first five GitHub search results")
    cmd.add_argument("--offline", action="store_true", help="use only cached search results and trees")
    studio = actions.add_parser("studio", help="open the RankSpool desktop app on macOS")
    studio.add_argument("--build-only", action="store_true", help="build the Mac app without opening it")
    return root


def execute(args):
    if args.action == "demo":
        from .demo import run_demo
        return run_demo()
    store = Store(args.home)
    match args.action:
        case "registry":
            from . import registry
            return registry.execute(args)
        case "discover":
            from .discovery import search
            return json.dumps(search(args.home, args.query, offline=args.offline), indent=2)
        case "inspect-repo":
            from .inspection import inspect_repo
            return json.dumps(inspect_repo(args.home, args.name, offline=args.offline), indent=2)
        case "mine":
            from .inspection import mine
            return json.dumps(mine(args.home, args.names, query=args.query, offline=args.offline), indent=2)
        case "studio":
            from .desktop import launch
            return launch(store.home, args.build_only)
        case "route":
            from .routing import recognize
            route = recognize(args.prompt)
            return json.dumps({"task": route.task, "reason": route.reason}, ensure_ascii=False)
        case "model-id":
            return model_id(args.model)
        case "pack":
            return label(pack(args.adapter, args.model, args.output, args.name, args.version))
        case "resolve":
            from .plan import build
            report = json.loads(args.validation.read_text())
            plan = build(report, args.model, args.packages, args.output)
            return json.dumps({k: plan[k] for k in ("decision", "conflicts", "confirmation",
                                                    "installed") if k in plan}, indent=2)
        case "compose":
            from .compose import compose
            info = compose(args.first, args.second, args.model, args.output, args.name,
                           args.version, tuple(args.weights))
            return f"Created {label(info)}. Check both tasks before activating this package."
        case "verify":
            return "Verified " + label(verify(args.package, args.model))
        case "install":
            return "Installed " + store.install(args.package, args.model)
        case "list":
            installed = store.installed()
            if args.json:
                return json.dumps([{"key": key, "active": active} for key, active in installed])
            return "\n".join(("* " if active else "  ") + key
                             for key, active in installed) or "No packages installed"
        case "activate":
            return "Active " + store.activate(args.key, args.model)
        case "current":
            return store.current(args.model) or "base"
        case "rollback":
            return "Restored " + (store.rollback(args.model) or "base")
        case "remove":
            store.remove(args.key)
            return "Unregistered " + args.key
        case "run":
            if args.tokens < 1:
                raise ValueError("--tokens must be positive")
            return run(args.model, store.current(args.model), args.prompt, args.tokens)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        print(execute(args))
        return 0
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"rankspool: {exc}", file=sys.stderr)
        return 1
