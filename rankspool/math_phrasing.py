"""Whole-request arithmetic wrappers. Unknown words must not be discarded."""

import re

from .arithmetic import solve_checked


# Arabic and Persian decimal digits are unambiguous. Avoid NFKC on raw
# arithmetic, which would turn a superscript into a second ordinary digit.
_NUMERALS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫٪؟−×÷", "01234567890123456789.%?-*/")


def normalize_numbers(text: str) -> str:
    return text.translate(_NUMERALS)


_LOCAL_ASK = re.compile(
    r"^(?:¿?)(?:(?:من فضلك|por favor|s'il te plaît)[،,]? )?"
    r"(?:(?P<equation>حل(?: المعادلة)?|أوجد (?:قيمة )?[سx](?: إذا كان)?|"
    r"resuelve(?: la ecuación| para x)?|halla x(?: si)?|"
    r"résous(?: l'équation| pour x)?|trouve x(?: si)?)"
    r"|احسب(?: ناتج)?|ما (?:هو )?(?:ناتج|حاصل)|كم (?:يساوي|تساوي)|"
    r"calcula|cuánto (?:es|da)|cuál es el resultado de|"
    r"calcule(?: le résultat de)?|combien (?:font|vaut|fait)|que vaut)(?: *: *| )"
)
_LOCAL_OPERATORS = {
    "زائد": "+", "ناقص": "-", "ضرب": "*", "في": "*", "مقسوم على": "/", "يساوي": "=",
    "más": "+", "menos": "-", "por": "*", "dividido entre": "/", "igual a": "=",
    "plus": "+", "moins": "-", "fois": "*", "divisé par": "/", "égale": "=",
}
_LOCAL_WORD = re.compile(r"\b(?:" + "|".join(_LOCAL_OPERATORS) + r")\b")


def _localized(text):
    """Map a small vocabulary to a numeric expression, then reuse the parser."""
    lead = _LOCAL_ASK.match(text)
    body = text[lead.end():] if lead else text
    body = _LOCAL_WORD.sub(lambda m: _LOCAL_OPERATORS[m[0]], body).replace("س", "x")
    if not lead and body == text:
        return None
    body = body.removesuffix("?").removesuffix(".")
    if lead and lead["equation"] and ("x" not in body or "=" not in body):
        return None
    percentage = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?) *% (?:من|de) ([0-9]+)", body)
    if percentage:
        return solve_checked(f"{percentage[1]}% of {percentage[2]}")
    if re.fullmatch(r"[0-9x+*/()=. -]+", body):
        return solve_checked(body)
    return None


# Full phrases only. Never search for a loose calculation inside other prose.
_POLITE = re.compile(
    r"^(?:(?:quick )?(?:math|calculation|check|question|arithmetic|algebra)(?: question)?[,:] )?"
    r"(?:(?:please|kindly) )?(?:(?:can|could|will|would) you (?:please )?)?"
)
_X = r"(?:the )?(?:(?:missing |unknown )?x|(?:value|solution) (?:of|for) x)"
_X_START = re.compile(
    rf"^(?:(?:find|get|give me|work out|isolate|determine|solve for|calculate|i need|i want) {_X}"
    rf"(?: in| for| if| when| from| given| where)?|"
    rf"(?:which|what) (?:{_X}|number|integer|value) (?:makes|satisfies|solves|works(?: here)?)"
    rf"|(?:what(?: is|'s)|how (?:big|large) is) {_X} (?:if|when|given)|"
    r"rearrange|solve the equation|given|if)(?:[.,?:] | )"
)
_X_END = re.compile(
    rf"(?:[.,;] | )(?:to )?(?:(?:what(?: is|'s)|how (?:big|large) is|solve for|find|"
    rf"isolate|give me|determine) {_X}|for x|true)$"
)
_PREFIX = re.compile(
    r"^(?:(?:help me )?(?:simplify|evaluate|work out|calculate|compute|check|try|take|find"
    r"|figure out|solve|get|tell me|give me|show me|i need|i want|i get|i got stuck on"
    r"|what does|how much does|what is|what's|how much is|(?:what|how much) do (?:i|you) get"
    r" (?:if i calculate|for|from|when calculating|when i|if i))(?:[,:]? ))?"
    r"(?:(?:the )?(?:value|answer|result|total|outcome) (?:for|to|of) )?"
)
_TAIL = re.compile(
    r"(?:[.,]? )(?:for me|please|come to|work out to|give(?: me)?|equal|evaluate to"
    r"|amount to|what(?: is|'s) left|just the (?:answer|number|result)|answer only)$"
)
_DATE = re.compile(
    r"(?<![0-9])(?:[0-9]{4}[-/][0-9]{1,2}[-/][0-9]{1,2}|[0-9]{1,2}[-/][0-9]{1,2}[-/][0-9]{4}"
    r"|(?:19|20)[0-9]{2} *- *(?:19|20)[0-9]{2})(?![0-9])"
)


def _wrapped(text):
    for _ in range(2):
        text = _TAIL.sub("", text)
    left = _X_START.match(text)
    right = _X_END.search(text)
    if left or right:
        if right:
            text = text[:right.start()]
        if left:
            text = text[left.end():]
        text = text.removeprefix("for ")
        if "x" not in text or "=" not in text:
            return None
    expression = _PREFIX.sub("", text, count=1)
    scale = re.fullmatch(
        r"(half of|double|twice|triple) ([+-]?[0-9]+(?:\.[0-9]+)?)", expression)
    if scale:
        operation = {"half of": "/2", "double": "*2", "twice": "*2", "triple": "*3"}[scale[1]]
        return solve_checked(scale[2] + operation)
    # "Add A + B" is redundant, but "add A * B" needs another operand.
    if re.fullmatch(r"add -?[0-9]+ *\+ *-?[0-9]+", expression):
        expression = expression[4:]
    return solve_checked(expression)


# Story grammar. The two placeholders @ are quantities in their original order.
# A question must specify the same unit as the facts or request an overall count.
_NOUN = r"[a-z]{1,24}"
_OWNER = rf"(?:i|we|there|(?:the|a|an|my|our) (?:{_NOUN} )?{_NOUN}|{_NOUN})"
_HAVE = rf"(?:{_OWNER} (?:have|has|had|held|contains?|were|are|ordered|bought|brought|packed|saved|collected|earned|made) )?"
_UNIT = rf"(?P<unit>{_NOUN})"
_CONTAINER = r"(?:boxes|rows|packs|packets|cases|sets|groups|bags|batches|trays|shelves|teams|cartons|crates|bundles|bins|stacks)"
_MORE = r"(?:add|added|buy|bought|gain|gained|get|got|receive|received|collect|collected|save|saved|earn|earned)"
_LESS = r"(?:lose|lost|use|used|remove|removed|give away|gave away|spend|spent|sell|sold|eat|ate|donate|donated|take away|took away)"
_JOIN = r"(?: and | before |, |\. )(?:then )?(?:(?:i|we|they) )?"
_DAY = r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
_TOTAL = (r"how (?:many|much)(?: (?P=unit))? (?:are there(?: now)?|in total|altogether|in all|now"
          r"|is that|are left|remain|are remaining|do (?:we|i) have(?: now| left)?|did (?:we|i) order)")
_SHARE = r"(?:how many(?: (?P=unit))? (?:per|in each|for each) (?P=group)|how many does each get)"

# Rules are full matches on a fact and its question. An unmatched or extra clause
# must never be silently discarded. All arithmetic goes through the same checker.
_RULES = tuple((op, re.compile(f"{fact}[.,] {question}")) for op, fact, question in (
    ("+", rf"{_HAVE}@ {_UNIT}(?: on {_DAY})?(?:{_JOIN}(?:{_MORE}|another) | and )@"
          rf"(?: more| (?P=unit))?(?: on {_DAY})?", _TOTAL),
    ("+", rf"{_HAVE}@ {_NOUN} and @ {_NOUN}", r"how many items (?:are there|in total|altogether|in all)"),
    ("-", rf"{_HAVE}@ {_UNIT}{_JOIN}{_LESS} @(?: (?P=unit))?", _TOTAL),
    ("-", rf"{_HAVE}@ {_UNIT}[.,] @(?: (?P=unit))? (?:left|were removed|were sold|were used)", _TOTAL),
    ("-", rf"(?:we|i) need @ {_UNIT} (?:but|and) (?:only )?have @(?: (?P=unit))?",
          r"how many more(?: (?P=unit))? do (?:we|i) need"),
    ("*", rf"{_HAVE}@ {_CONTAINER} (?:of|each hold|each contain) @ {_UNIT}(?: each)?", _TOTAL),
    ("*", rf"{_HAVE}@ {_CONTAINER} (?:with|have|hold|contain) @ {_UNIT} each", _TOTAL),
    ("*", rf"each of @ {_NOUN} (?:has|gets|receives|sent|holds|contains) @ {_UNIT}", _TOTAL),
    ("*", rf"each (?P<unit>{_NOUN}) costs? @(?: {_NOUN})?", r"what do @ (?P=unit)s cost"),
    ("*", rf"(?:i |we )?(?:buy|bought|ordered|paid for) @ {_UNIT} (?:at|for) @"
          rf" (?:{_NOUN} )?(?:each|apiece)",
          r"(?:what(?:'s| is) the total(?: cost)?|how much did (?:i|we) (?:pay|spend))"),
    ("*", rf"{_OWNER} (?:walked|ran|drove|read|made|packed|sold|earned) @ {_UNIT}"
          rf" (?:each|per) (?P<period>{_NOUN}) for @ (?P=period)s",
          r"how (?:many|much)(?: (?P=unit))? (?:was that|in total|in all)"),
    ("/", rf"(?:(?:i|we) )?(?:share|split|divide|distribute) @ {_UNIT} equally"
          rf" (?:among|between|into) @ (?P<group>{_NOUN})(?:es|s)", _SHARE),
    ("/", rf"{_OWNER} (?:splits?|divides?|distributes?|finished|read) @ {_UNIT}"
          rf" (?:into|over|across) @ equal (?P<group>{_NOUN})(?:es|s)", _SHARE),
    ("/", rf"(?:pack|split|divide|put) @ {_NOUN} into (?P<containers>{_CONTAINER}) of @(?: each)?",
          r"how many (?P=containers) (?:will (?:we|i) fill|are needed|do (?:we|i) need)"),
    ("reverse_division", rf"(?:if )?@ (?P<unit>{_NOUN})s cost @(?: {_NOUN})?(?: in total)?",
          r"what does (?:one|a) (?P=unit) cost"),
))


def _story(text):
    if "@" in text or re.search(r"\b(?:percent|times|twice|half|more than|less than)\b", text):
        return None
    quantities = re.findall(r"\b[0-9]+\b", text)
    if len(quantities) != 2:
        return None
    frame = re.sub(r"\b[0-9]+\b", "@", text)
    frame = re.sub(r"(among|between|into) @ people\b", r"\1 @ persons", frame)
    for op, pattern in _RULES:
        if pattern.fullmatch(frame):
            a, b = quantities
            if op == "reverse_division":
                a, b, op = b, a, "/"
            return solve_checked(f"{a} {op} {b}")
    return None


def solve_request(text: str) -> int | None:
    """Check an isolated arithmetic request or a supported two-quantity story."""
    if not isinstance(text, str) or not 1 <= len(text) <= 400:
        return None
    text = " ".join(normalize_numbers(text).lower().replace("’", "'").split())
    if _DATE.search(text) or re.search(
            r"\b(?:dozen|hundred|thousand|million|not|never|ignore|except|unless"
            r"|approximately|estimate|calendar|meeting|appointment|schedule|reminder)\b", text):
        return None
    direct = solve_checked(text)
    if direct is not None:
        return direct
    localized = _localized(text)
    if localized is not None:
        return localized
    body = _POLITE.sub("", text, count=1).removesuffix("?").removesuffix(".")
    checked = _wrapped(body)
    return checked if checked is not None else _story(body)
