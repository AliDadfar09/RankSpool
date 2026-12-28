"""An offline comparison of the original model, all packages and a verified plan."""

import argparse
import json
import sys
from pathlib import Path

from rankspool.arithmetic import solve
from rankspool.plan import select
from rankspool.resolver import from_validation
from .measure_skills import LIMIT, load_sources
from .skills_runtime import PREFILL, Runtime, weighted

SAMPLES = {
    "math": "Find x: x + 7 = 19",
    "python": "Write Python solve(x) for x times 3 plus 5. One line only.",
    "json": "Update mugs from 8 to 4. JSON item,qty only.",
}


def play(model, run):
    print("Loading Qwen3 on this Mac…", flush=True)
    rt = Runtime(model)
    adapters, packages = load_sources(rt, run)
    folder = run / "checked"
    report = json.loads((folder / "valid.json").read_text())
    policy = from_validation(report)
    plan = json.loads((folder / "resolved/plan.json").read_text())
    installed = plan.pop("installed")
    if (plan != policy or packages != policy["packages"] or report.get("prefill") != PREFILL
            or report.get("limits") != LIMIT):
        raise ValueError("The saved plan, packages or generation settings changed")
    print("\nRankSpool   /   Three skills")
    print("Plan  ", plan["decision"], "    •    No generated code is run.")
    for i, (skill, sample) in enumerate(SAMPLES.items(), 1):
        print(f"  {i}   {skill:8} {sample}")
    print("Choose a task. Press Return at the next prompt for the example.")
    while True:
        try:
            choice = input("\n1, 2, 3 or Q to quit  ›  ").strip().lower()
            if choice in ("q", "quit", "exit"):
                return
            if choice not in ("1", "2", "3"):
                continue
            skill = tuple(SAMPLES)[int(choice)-1]
            question = input("Question  ›  ").strip() or SAMPLES[skill]
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if len(question) > 400:
            print("Use a question of 400 characters or fewer.")
            continue
        selected = select(folder / "resolved", skill, rt.path)
        auto = rt.load_adapter(selected) if selected else None
        variants = {"Original": None, "All three": weighted(adapters, (1, 1, 1)), "Automatic": auto}
        answers = rt.generate([rt.answer_prompt(skill, question)], variants, LIMIT[skill])
        print("\n", question, "\n  Route   ", installed[skill] or "original")
        for label, ((answer, capped),) in answers.items():
            # Quote control characters from model output before sending it to a terminal.
            print(f"  {label:12}", repr(answer), "[cut short]" if capped else "")
        check = solve(question) if skill == "math" else None
        if check is not None:
            print(f"  Calculator   {check}  (separate exact check, excluded from AI scores)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--run", required=True, type=Path)
    args = parser.parse_args()
    try:
        play(args.model, args.run)
    except (OSError, KeyError, ValueError) as exc:
        sys.exit(f"Could not load experiment: {exc}")
