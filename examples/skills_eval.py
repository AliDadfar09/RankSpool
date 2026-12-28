"""Offline grading for short generated answers. Python input is data only."""

import ast
import json
import re


class _Rejected(ValueError):
    """A supported failure reason for a generated answer."""


def _integer(text):
    if not re.fullmatch(r"[+-]?[0-9]+", text):
        raise _Rejected("invalid_format")
    if len(text.lstrip("+-")) > 32:
        raise _Rejected("limit_exceeded")
    return int(text)


def _object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise _Rejected("invalid_format")
    return result


def _nonstandard_number(_):
    raise _Rejected("invalid_format")


def _json(text, target):
    expected = json.loads(target) if isinstance(target, str) else target
    result = json.loads(text, object_pairs_hook=_object, parse_constant=_nonstandard_number)
    # This task has a flat schema. In particular, True and 1.0 must not pass for 1.
    if (type(result) is not dict or result.keys() != expected.keys()
            or any(type(result[k]) is not type(expected[k]) for k in expected)):
        raise _Rejected("invalid_format")
    return result == expected


def _value(node, x):
    if isinstance(node, ast.Name) and node.id == "x":
        return x
    if isinstance(node, ast.Constant) and type(node.value) is int:
        if node.value.bit_length() > 20:
            raise _Rejected("limit_exceeded")
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        operand = _value(node.operand, x)
        return operand if isinstance(node.op, ast.UAdd) else -operand
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult)):
        a, b = _value(node.left, x), _value(node.right, x)
        if isinstance(node.op, ast.Add):
            value = a + b
        elif isinstance(node.op, ast.Sub):
            value = a - b
        else:
            value = a * b
        if value.bit_length() > 128:
            raise _Rejected("limit_exceeded")
        return value
    raise _Rejected("unsupported_syntax")


def _behavior(text):
    fence = re.fullmatch(r"```(?:python|py)?[ \t]*\r?\n(.*?)\r?\n```", text, re.I | re.S)
    if fence:
        text = fence[1].strip()
    if not text.isascii() or "#" in text:
        raise _Rejected("unsupported_syntax")
    tree = ast.parse(text)
    if sum(1 for _ in ast.walk(tree)) > 64:
        raise _Rejected("limit_exceeded")
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        raise _Rejected("unsupported_syntax")
    fn = tree.body[0]
    args = fn.args
    if (fn.name != "solve" or fn.decorator_list or fn.returns or getattr(fn, "type_params", ())
            or args.posonlyargs or args.vararg or args.kwonlyargs or args.kwarg or args.defaults
            or len(args.args) != 1 or args.args[0].arg != "x" or args.args[0].annotation
            or len(fn.body) != 1 or not isinstance(fn.body[0], ast.Return)):
        raise _Rejected("unsupported_syntax")
    # With 64 AST nodes the allowed polynomial has degree at most 15.
    return tuple(_value(fn.body[0].value, x) for x in range(-8, 9))


def grade(skill: str, case: dict, output: str) -> dict:
    """Return format validity separately from correctness for one generated answer."""
    target = case["target"]
    if skill not in ("math", "python", "json", "control"):
        raise ValueError(f"Unknown skill: {skill}")
    try:
        if type(output) is not str or not output:
            raise _Rejected("invalid_format")
        if len(output) > 1024:
            raise _Rejected("limit_exceeded")
        text = output.strip()
        if skill == "math":
            correct = _integer(text) == _integer(str(target))
        elif skill == "python":
            correct = _behavior(text) == _behavior(target.strip())
        elif skill == "json":
            correct = _json(output, target)
        else:
            if not all(word.isalpha() for word in text.split(" ")):
                raise _Rejected("invalid_format")
            correct = text.casefold() == target.strip().casefold()
    except _Rejected as exc:
        reason = str(exc)
    except (RecursionError, OverflowError):
        reason = "limit_exceeded"
    except (SyntaxError, ValueError):
        reason = "invalid_format"
    else:
        return {"correct": correct, "valid": True, "reason": "ok" if correct else "wrong_value"}
    return {"correct": False, "valid": False, "reason": reason}
