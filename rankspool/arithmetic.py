"""Optional exact arithmetic for a narrow grammar, independent of model inference."""

import operator
import re
from fractions import Fraction

_OPS = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv}
_INVERSE = {"+": "-", "-": "+", "*": "/", "/": "*"}
_SYMBOLS = str.maketrans({"×": "*", "÷": "/", "−": "-"})
_INT = r"[+-]?[0-9]{1,16}"

# Match the entire request. Only allow ordinary calculation instructions and
# answer-format hints around the expression. Never discard unknown prose.
_REQUEST = re.compile(
    r"(?:please )?"
    r"(?:(?:calculate|compute|evaluate|what is|only (?:the )?(?:integer|number|answer)"
    r"|(?P<equation>if|which (?:integer )?x satisfies|find x|solve for x)|solve)(?: *: *| ))?"
    rf"(?:(?P<before>{_INT}) *= *)?"
    rf"(?P<left>{_INT}|x) *(?P<op>[+*/-]) *(?P<right>{_INT}|x)"
    rf"(?: *= *(?P<after>{_INT}))?"
    r"(?:(?P<ask> *= *\?)| *, *x *= *\?)?"
    r"(?:[.,?!]? (?:only x|x only|"
    r"(?:(?:give|return|output|reply with|respond with) )?(?:(?:only|just) )?"
    r"(?:(?:one|an?|the) )?(?:integer|number|answer|result|value of x)(?: only)?))?"
    r"[.?!]?"
)


def solve(text: str) -> int | None:
    """Return an exact integer for one binary operation or linear equation.

    Inputs are bounded to 256 characters and 16 digits per signed integer.
    Unsupported requests, noninteger answers and nonunique solutions return None.
    """
    if not isinstance(text, str) or len(text) > 256:
        return None
    request = " ".join(text.translate(_SYMBOLS).lower().split())
    match = _REQUEST.fullmatch(request)
    if not match or (match["before"] and match["after"]):
        return None
    left, op, right = match["left"], match["op"], match["right"]
    total = match["before"] or match["after"]
    if total is None:
        if "x" in request or match["equation"]:
            return None
        a, b = int(left), int(right)
    else:
        if (left == "x") == (right == "x") or match["ask"]:
            return None
        # A variable denominator is outside the linear grammar. x/0 is invalid
        # even though blindly inverting that operation would yield zero.
        if op == "/" and (right == "x" or int(right) == 0):
            return None
        a, b = int(total), int(right if left == "x" else left)
        if right == "x" and op == "-":
            a, b = b, a
        else:
            op = _INVERSE[op]
    if op == "/" and b == 0:
        return None
    result = _OPS[op](Fraction(a), Fraction(b))
    return result.numerator if result.denominator == 1 else None
