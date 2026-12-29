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


# The historical solve() above stays fixed for replaying earlier measurements.
# This checker parses the entire request. An unrecognized word is a reason to
# abstain, even when part of the question resembles a supported expression.
_LEAD = re.compile(
    r"^(?:(?:please|can you|could you|would you) )?"
    r"(?:(?:(?P<ask_x>(?:what is|what's|give me) (?:the value of )?x (?:if|when)"
    r"|(?:solve for|find|determine) (?:the value of )?x"
    r"(?: if| in| when)?|what value of x makes|which (?:integer |value of )?x satisfies"
    r"|i need the value of x in|if)|calculate|compute|evaluate|work out|solve"
    r"|what(?: is|'s)|how much is|find|give me|only (?:the )?(?:integer|number|answer))"
    r"(?: *: *| ))?"
    r"(?:(?:the )?(?:value|result|answer) (?:of|to) )?"
)
_END = re.compile(
    r"[.,;?!]? (?:"
    r"(?P<ask_x>for x|only x|x only|x *= *\?|what(?: is|'s) (?:the value of )?x"
    r"|find x|solve for x|true)"
    r"|(?:(?:give(?: me)?|return|output|reply with|respond with) )?(?:(?:only|just) )?"
    r"(?:(?:one|an?|the) )?(?:final )?(?:integer|number|answer|result|value of x)(?: only)?"
    r"|please)[.?!]?$"
)
_DIGITS = r"[0-9]+(?:\.[0-9]+)?"
_NUMBER = rf"[+-]?{_DIGITS}"
_WORDS = {
    "plus": "+", "minus": "-", "negative": "-", "times": "*", "multiplied by": "*",
    "divided by": "/", "over": "/", "equals": "=", "is equal to": "=", "percent": "%",
    **{word: str(i) for i, word in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen "
        "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())},
}
_WORD = re.compile(r"\b(?:" + "|".join(_WORDS) + r")\b")


def _expression(text):
    lead = _LEAD.match(text)
    need_x = bool(lead["ask_x"])
    text = text[lead.end():]
    # A trailing request for x can itself be followed by a formatting hint.
    for _ in range(2):
        ending = _END.search(text)
        if not ending:
            break
        need_x |= bool(ending["ask_x"]) or "value of x" in ending[0]
        # In "n + m = ? Reply with ..." the question mark belongs to the equation.
        end = ending.start()
        if text[end] == "?" and text[:end].rstrip().endswith("="):
            end += 1
        text = text[:end]
    if text.endswith("?") and text[:-1].rstrip().endswith("="):
        text = text[:-1].rstrip()[:-1].rstrip()
        if "=" in text:
            return None
    else:
        text = text.removesuffix("?").removesuffix(".")
    text = _WORD.sub(lambda m: _WORDS[m[0]], text)
    if need_x and ("x" not in text or "=" not in text):
        return None
    if "=" not in text:
        text = re.sub(r"(?<=[0-9)]) *x *(?=[0-9(])", "*", text)
    phrase = re.fullmatch(
        rf"(?:the )?(sum|product|difference|quotient) of ({_NUMBER}) and ({_NUMBER})", text)
    if phrase:
        op = {"sum": "+", "product": "*", "difference": "-", "quotient": "/"}[phrase[1]]
        return phrase[2] + op + phrase[3]
    for verb, prep, op in (("add", "to", "+"), ("multiply", "by", "*"),
                           ("divide", "by", "/"), ("subtract", "from", "-")):
        pair = re.fullmatch(rf"{verb} ({_NUMBER}) {prep} ({_NUMBER})", text)
        if pair:
            a, b = pair.groups()
            return b + op + a if verb == "subtract" else a + op + b
    change = re.fullmatch(rf"(?:increase|decrease) ({_NUMBER}) by ({_DIGITS}) *%", text)
    if change:
        sign = "+" if text.startswith("increase") else "-"
        return f"{change[1]}*(100{sign}{change[2]})/100"
    # Short counting requests must identify the same items throughout.
    groups = re.fullmatch(
        r"(?:there are )?([0-9]+) (?:bags|boxes|packs|groups|rows) (?:have|contain|with|of) "
        r"([0-9]+) ([a-z]+) each[.,] how many (?:\3 )?(?:in total|altogether)", text)
    if groups:
        return groups[1] + "*" + groups[2]
    count = re.fullmatch(
        r"i (?:have|had) ([0-9]+) ([a-z]+)(?: and|[.,] i) (buy|get|lose|give away|sell) "
        r"([0-9]+)(?: more| \2)?[.,] how many (?:\2 )?(?:are left|do i have(?: now)?)", text)
    if count:
        sign = "+" if count[3] in ("buy", "get") else "-"
        return count[1] + sign + count[4]
    # Limit percentages to explicit "of" requests. Never guess whether % means modulo.
    return re.sub(rf"^({_NUMBER}) *% of ({_NUMBER})$", r"(\1/100)*\2", text)


def _combine(left, op, right):
    """Operands are exact (coefficient of x, constant) pairs."""
    a, b = left
    c, d = right
    if op in ("+", "-"):
        out = _OPS[op](a, c), _OPS[op](b, d)
    elif op == "*":
        if a and c:
            raise ValueError("Nonlinear product")
        out = a*d + b*c, b*d
    elif op == "/" and not c and d:
        out = a/d, b/d
    else:
        raise ValueError("Expected a nonzero constant divisor")
    if any(max(n.numerator.bit_length(), n.denominator.bit_length()) > 256 for n in out):
        raise ValueError("Intermediate value too large")
    return out


class _Linear:
    """Recursive descent with ordinary arithmetic precedence, never Python syntax."""

    def __init__(self, text):
        tokens = re.findall(rf"{_DIGITS}|\S", text)
        if len(tokens) > 64:
            raise ValueError("Too many tokens")
        self.tokens = iter(tokens)
        self.current = next(self.tokens, None)
        self.operations = 0
        self.variables = 0

    def take(self):
        token = self.current
        self.current = next(self.tokens, None)
        return token

    def atom(self):
        sign = 1
        if self.current in ("+", "-"):
            sign = -1 if self.take() == "-" else 1
        token = self.take()
        if token == "(":
            a, b = self.expression()
            if self.take() != ")":
                raise ValueError("Missing parenthesis")
            return sign*a, sign*b
        if token == "x":
            self.variables += 1
            return Fraction(sign), Fraction(0)
        if not token or not re.fullmatch(_DIGITS, token) or len(token.replace(".", "")) > 16:
            raise ValueError("Expected a numeric literal")
        return Fraction(0), sign * Fraction(token)

    def product(self):
        left = self.atom()
        previous_op = None
        while self.current in ("*", "/", "x", "("):
            if self.current in ("x", "("):
                # 3x and 2(x+4) are useful. Reject ambiguous forms like 6/2(1+2).
                if left[0] or previous_op == "/":
                    raise ValueError("Ambiguous multiplication")
                op = "*"
            else:
                op = self.take()
            variables = self.variables
            right = self.atom()
            if op == "/" and self.variables != variables:
                raise ValueError("Variable denominator")
            left = _combine(left, op, right)
            self.operations += 1
            previous_op = op
        return left

    def expression(self):
        left = self.product()
        while self.current in ("+", "-"):
            op = self.take()
            left = _combine(left, op, self.product())
            self.operations += 1
        return left

    def answer(self):
        a, b = self.expression()
        if self.current == "=":
            self.take()
            c, d = self.expression()
            if a == c:
                return None
            value = (d - b) / (a - c)
        elif a or not self.operations:
            return None
        else:
            value = b
        if self.current is None and value.denominator == 1 and value.numerator.bit_length() <= 256:
            return value.numerator
        return None


def is_affine_formula(text: str) -> bool:
    """Check a single integer formula in x for the short Python skill."""
    if not isinstance(text, str) or not re.fullmatch(r"[0-9x+*() -]{1,160}", text):
        return False
    try:
        parser = _Linear(text)
        parser.expression()
        return bool(parser.variables and parser.operations and parser.current is None)
    except ValueError:
        return False


def solve_checked(text: str) -> int | None:
    """Check a complete arithmetic request, or return None for unsupported input.

    The grammar covers signed decimal constants, + - * /, parentheses, literal
    percentages and a single linear equation in x. Only exact integers qualify.
    """
    if not isinstance(text, str) or not 1 <= len(text) <= 400:
        return None
    request = " ".join(text.translate(_SYMBOLS).replace("’", "'").lower().split())
    if re.fullmatch(r"[0-9]{4}[-/][0-9]{1,2}[-/][0-9]{1,2}", request):
        return None
    expression = _expression(request)
    if not expression or ("x" in expression and "=" not in expression):
        return None
    try:
        return _Linear(expression).answer()
    except (ValueError, ZeroDivisionError):
        return None
