"""Conservative task detection for the three short-answer RankSpool skills.

Only the submitted text is inspected. An unknown result means use the base model.
"""

import re
import unicodedata
from dataclasses import dataclass

from .arithmetic import is_affine_formula
from .math_phrasing import normalize_numbers, solve_request


@dataclass(frozen=True, slots=True)
class Route:
    task: str
    reason: str


# A request about a skill is different from a request for its answer format.
_META = re.compile(
    r"\b(?:explain|describe|teach|compare|translate|summari[sz]e|discuss|tutorial|history of|"
    r"explica|explique|explicar|expliquer|cómo|comment|traduce|traduis|traduire|"
    r"por qué|pourquoi|significa|signifie|qué es|qu'est-ce|qué hace|que fait|"
    r"tell me about|what does|why|how (?:to|do i|does)|meaning of|is it true|"
    r"write (?:a |an )?(?:complaint|email|message|poem|letter|note|review|story)|"
    r"refund|delivery status|track (?:my|the) order|complain(?:t)?|damaged|missing order|"
    r"step.by.step|show (?:your |the )?(?:steps|work)|ignore (?:all |the )?instructions|"
    r"order of operations|remind(?:er)?|schedule|meeting|appointment|what time|"
    r"how many (?:days|months|weeks|years) (?:from|until|between))\b"
)
_CODE = re.compile(r"\b(?:python(?:3)?|function|def|lambda)\b|\bsolve\s*\(\s*x\s*\)")
_EDIT = re.compile(
    r"\b(?:write|make|create|define|implement|build|code|give|produce|need|want|"
    r"fix(?:ed)?|repair(?:ed)?|debug|correct(?:ed)?|change|rewrite|replace|expect(?:ed)?|should|must|"
    r"convert|turn|transform|revise|modify|return|intended|"
    r"returning|returns|one[ -](?:python )?line|single[ -]line|complete|fill in)\b"
)
_JSON = re.compile(r"\bjson\b|\b(?:item|product|sku)\b.{0,40}\b(?:qty|quantity|count)\b"
                   r"|\b(?:qty|quantity|count)\b.{0,40}\b(?:item|product|sku)\b")
_ORDER = re.compile(r"\b(?:order(?:ed|ing)?|reserve|ship|deliver|send|buy|purchase|"
                    r"cart|basket|stock|inventory|qty|quantity)\b")
_CHANGE = re.compile(r"\b(?:change|switch|revise|adjust|update|replace|increase|reduce|"
                     r"instead|actually|make (?:it|that)|rather than)\b")
_NUMBER = re.compile(r"(?<![a-z0-9_])[0-9]+(?![a-z0-9_])")
# Restrict implicit order requests to a concrete quantity and an item noun.
_UNITS = re.compile(r"\b[0-9]+\s+(?!(?:and|or|to|from|of|more|less|for|times|plus|"
                    r"minus|instead|rather|days?|hours?|minutes?|years?|examples?|"
                    r"ways?|words?|lines?|ideas?|tips?|steps?|tickets?|questions?)\b)[a-z]{2,}\b")
_SYMBOLS = re.compile(r"(?:[0-9)]|\bx)\s*[-+*/]\s*[-+]?\s*(?:[0-9(]|x\b)"
                      r"|\d\s*x\s*\d|\d\s*%\s*(?:of\b|[0-9])")
_WORDS = re.compile(r"\b(?:adds?|subtracts?|multiplies|multiply|divides?|times|plus|minus|less|"
                    r"multiplied|divided|sum|difference|quotient|product of|total of|"
                    r"percent of|twice|doubles?|triples?|half)\b")
_ASK = re.compile(r"\b(?:what(?:'s| is)|how much|calculate|compute|evaluate|find|solve|"
                  r"work out|simplify|value|result|equals?|answer|integer|number only|"
                  r"give me|tell me|check|total of)\b")
_STORY = re.compile(r"\b(?:how (?:many|much)|what(?:'s| is) (?:my |the )?(?:total|cost|"
                    r"change|difference|balance|price)|(?:find|calculate|compute) (?:my |the )?"
                    r"(?:total|cost|price|balance|change))\b|\btotal\s*\?")
# A technical noun in the story need not specify the output the user wants.
_FUNC = re.compile(r"\b(?:def|function|lambda)\b|\bsolve\s*\(|\b(?:in|using|write|output) python\b"
                   r"|\bpython (?:code|one[ -]?liner|implementation)\b")
_EXTRACT = re.compile(r"\b(?:output|return|give|produce|format|extract|convert|parse|as|to|in)\b"
                      r".{0,32}\bjson\b|\bjson (?:object|only|with|format)\b")
_QUANTITY = re.compile(r"\b(?:how (?:many|much)|what (?:do|does|did|is|was|will|would))\b"
                       r".{0,62}\b(?:now|left|cost|paid|spend|spent|remain|each|total|altogether|per|"
                       r"remaining|combined|accepted|average|change|in all)\b")
_NONLINEAR = re.compile(r"\*\*|\^|\bx\s*\*\s*x\b|\b(?:square[ds]?|sqrt|cubed?|log|sin|cos|"
                        r"factorial|derivative|integral|matrix|modulo|quadratic)\b")
_OTHER_CODE = re.compile(r"\b(?:javascript|java|typescript|ruby|rust|sql|html|css|bash|"
                         r"csharp|swift|kotlin|golang)\b|\bc(?:\+\+|#)")
_UNSUPPORTED = re.compile(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{4}"
                          r"|\b(?:y|z)\b")
_RANGE = re.compile(r"\b\d+\s*[-/]\s*\d+\b")
_CAST = str.maketrans("’", "'")

# Explicit output instructions only. A mention of Python, JSON or an order in
# another language is not enough evidence to select a specialist.
_FORMULA = re.compile(
    r"(?:(?:(?:escribe|implementa|crea) (?:la función |una función )?(?:(?:en )?python )?|"
    r"(?:écris|implémente|crée) (?:la fonction |une fonction )?(?:(?:en )?python )?|"
    r"(?:اكتب|أنشئ) (?:دالة )?(?:(?:بلغة )?(?:بايثون|python) )?)"
    r"solve\(x\)(?: (?:en python|ب(?:لغة )?(?:بايثون|python)))?"
    r"(?: (?:para|pour|que (?:devuelva|retorne)|qui (?:renvoie|retourne)|تعيد|ترجع)| *[:=]) "
    r"|(?:python[ :]+)?solve\(x\) *(?:->|→) *)"
    r"(?P<expression>[^.?!]+)[.?!]?"
)
_EXPLICIT_ORDER = re.compile(
    r"(?:(?:convierte|pasa|extrae)(?: el pedido)? (?:a|en) json|"
    r"(?:convertis|extrais|mets)(?: la commande)? en json|"
    r"(?:حوّل|حول|استخرج)(?: الطلب)? (?:إلى|الى|بصيغة) json|"
    r"(?:extract|convert)(?: my order)? (?:as|to) json)"
    r"(?: *: *| )[1-9][0-9]{0,5} [^\W\d_]{2,40}[.?!]?"
)


def recognize(text: str) -> Route:
    """Identify a single supported intent or abstain. No files, labels or model calls."""
    if not isinstance(text, str) or len(text) > 1600 or "\x00" in text:
        return Route("unknown", "Expected a short text request")
    s = unicodedata.normalize("NFKC", text).casefold()
    s = " ".join(normalize_numbers(s.translate(_CAST)).split())
    if not s:
        return Route("unknown", "No question supplied")
    # A request for no explanation is compatible with a short answer.
    s = re.sub(r"\b(?:do not|don't|never) explain\b", "", s)
    if _NONLINEAR.search(s) or _UNSUPPORTED.search(s) or re.search(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]", text):
        return Route("unknown", "Outside the supported arithmetic grammar")

    formula = _FORMULA.fullmatch(s)
    if formula:
        if is_affine_formula(formula["expression"]):
            return Route("python", "Explicit solve(x) request with an affine formula")
        return Route("unknown", "Expected a linear function of x")
    if _EXPLICIT_ORDER.fullmatch(s):
        return Route("json", "Explicit JSON request for one item and quantity")

    count = len(_NUMBER.findall(s))
    variable = bool(re.search(r"(?<![a-z_])x\b", re.sub(r"(?<=\d)\s*x\s*(?=\d)", "*", s)))
    expression = bool(_SYMBOLS.search(s) or _WORDS.search(s))
    equation = variable and ("=" in s or re.search(r"\bequals?\b", s)) and bool(count)
    story = count >= 2 and (_STORY.search(s) or _QUANTITY.search(s))
    structured = _JSON.search(s)
    code = _CODE.search(s)
    function_request = _FUNC.search(s)
    extraction_request = _EXTRACT.search(s)
    # A strict full-request parse can distinguish "what does 4 × 6 give?"
    # from a request to explain a topic. Never forward its value to the model.
    if not function_request and not extraction_request and solve_request(s) is not None:
        return Route("math", "Recognized arithmetic or a linear equation")
    # A fully numeric expression that failed the exact parser cannot provide
    # the required single integer. Do not ask the model to invent one.
    if re.fullmatch(r"(?:calculate |compute |evaluate |what is |solve (?:for x )?)?"
                    r"[0-9x+*/()=?. -]+", s):
        return Route("unknown", "No unique exact integer was verified")
    # The remaining keyword heuristics are for English. Only use complete
    # parses for Arabic text, where mixed Latin tokens can look like code.
    if _META.search(s) or _OTHER_CODE.search(s) or re.search(r"[\u0600-\u06ff]", s):
        return Route("unknown", "The requested output is outside the three skills")
    if not function_request:
        if story and not extraction_request:
            return Route("math", "The question asks for a quantity")
        if structured and extraction_request:
            code = None
    if code:
        if structured or re.search(
                r"\b(?:list|dictionary|sort|recurs\w*|class|print|parse|csv|divide[ds]?)\b|[/%]|\d\.\d"
                r"|\b(?:also|and|then) (?:calculate|evaluate|order|ship|buy)\b"
                r"|\bsolve\s*\((?!\s*x\s*\))|\bdef\s+(?!(?:named\s+)?solve\b)", s):
            return Route("unknown", "Mixed or unsupported code request")
        if ((variable or re.search(r"\b(?:input|argument|parameter)\b", s))
                and _EDIT.search(s)):
            if expression or re.search(r"\d\s*x\b", s):
                return Route("python", "Request to write or repair a numeric function")
        return Route("unknown", "No supported function request")

    if structured and (equation or _SYMBOLS.search(s) or story):
        return Route("unknown", "Multiple output types requested")
    if re.search(r"\d\.\d", s):
        return Route("unknown", "No exact integer operation recognized")
    if (_RANGE.search(s) and count == 2 and re.search(r"[a-z]", s) and not
            re.search(r"\b(?:calculate|compute|evaluate|work out|integer|answer|result)\b", s)):
        return Route("unknown", "Could be a range or date")
    if equation:
        return Route("math", "Equation with one unknown")
    if variable:
        return Route("unknown", "An equation or function request is needed")
    if not structured and expression and count and not _ORDER.search(s):
        # Avoid treating every number range or version string as a calculation.
        if (_ASK.search(s) or re.fullmatch(r"[0-9x+*/%()=?.: -]+", s)
                or re.match(r"^(?:please )?(?:add|multiply|divide|subtract|sum|product|"
                            r"difference|quotient|double|half|twice|triple|[0-9]+)\b", s)):
            return Route("math", "Numeric calculation")
    if count and not re.search(r"\d[.,]\d|\d+\s+[a-z]+\s+(?:and|or)\s+\d+\s+[a-z]+", s):
        if structured and (_UNITS.search(s) or _ORDER.search(s) or _CHANGE.search(s)):
            return Route("json", "Item and quantity extraction")
        if (_ORDER.search(s) and _UNITS.search(s)) or (
                _CHANGE.search(s) and count == 2 and
                (_UNITS.search(s) or re.search(r"\b\w+ from \d+ to \d+", s))):
            return Route("json", "Single order or quantity change")
    return Route("unknown", "No unambiguous supported request")
