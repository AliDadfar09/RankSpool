"""Development cases for the extended router, separate from the language evaluation."""

import unittest

from rankspool.arithmetic import is_affine_formula
from rankspool.math_phrasing import solve_request
from rankspool.routing import recognize


class LanguageRoutes(unittest.TestCase):
    def test_arithmetic_identity_across_localized_operators(self):
        # Use the same arithmetic and signs across grammars, including one
        # noninteger quotient. Expected results are independent of the parser.
        for ask, add, subtract, multiply, divide in (
            ("Calculate", "plus", "minus", "times", "divided by"),
            ("احسب", "زائد", "ناقص", "ضرب", "مقسوم على"),
            ("Calcula", "más", "menos", "por", "dividido entre"),
            ("Calcule", "plus", "moins", "fois", "divisé par"),
        ):
            for a, b in ((-10, 2), (7, -7), (16, 5), (0, -3)):
                for op, expected in ((add, a+b), (subtract, a-b), (multiply, a*b),
                                     (divide, a//b if a % b == 0 else None)):
                    question = f"{ask} {a} {op} {b}"
                    with self.subTest(question=question):
                        self.assertEqual(solve_request(question), expected)
                        if expected is not None:
                            self.assertEqual(recognize(question).task, "math")

    def test_full_question_arithmetic(self):
        pairs = (
            ("كم يساوي ٨ + ١٠؟", 18),
            ("ما ناتج ٤ × (٣ − ٧)؟", -16),
            ("احسب ۱۲٫۵٪ من ۸۰", 10),
            ("حل المعادلة: ٢س + ٣ = ١١", 4),
            ("¿Cuánto es 34 menos 9?", 25),
            ("Resuelve para x: 4x + 16 = -4.", -5),
            ("Combien font 6 fois 9 ?", 54),
            ("Calcule 3 divisé par 4 × 8.", 6),
            ("Résous l’équation 4x - 1 = 11.", 3),
            ("What is half of 36?", 18),
            ("Double 0.5.", 1),
            ("Please triple -75.", -225),
            ("I bought 4 bottles at 7 dollars each. How much did I pay?", 28),
        )
        for question, expected in pairs:
            with self.subTest(question=question):
                self.assertEqual(solve_request(question), expected)
                self.assertEqual(recognize(question).task, "math")

    def test_no_guessing_or_discarding_clauses(self):
        for text in (
            "احسب ٨ + ٢ ثم أضف ٣", "اشرح ٣ + ٩", "ما ناتج ٢٠٢٦-١٢-١٠؟",
            "أوجد س إذا كان ٧-٤", "Résous pour x: 4 + 6", "Calcule 1,333 + 7",
            "¿Cuánto es 2 + 2 en inglés?", "Explica el resultado de 8 / 2",
            "Calcula 3 * 4 y 5 * 6", "Explique 4x+2=10", "4/0", "8/3", "6/2(1+2)",
            "Solve x/0=7", "x+2=x+3", "8x=5", "١٤ ÷ ٣", "٥ + ٢²",
        ):
            with self.subTest(question=text):
                self.assertIsNone(solve_request(text))
                self.assertEqual(recognize(text).task, "unknown")
        for text in ("Half of 11", "Double 2 + 4", "What is half of 12 less 1?",
                     "I bought 5 cups for 6 euros. How much did I pay?"):
            with self.subTest(question=text):
                self.assertIsNone(solve_request(text))

    def test_exact_output_requests(self):
        for text in (
            "Écris la fonction solve(x) en Python qui renvoie 4*x-8.",
            "Escribe en Python solve(x) que devuelva 8*x + 5.",
            "اكتب دالة بايثون solve(x) تعيد ٢*x + ٣",
            "solve(x) → 3*(5-x)", "Python: solve(x) -> -2*x - 7",
        ):
            with self.subTest(question=text):
                self.assertEqual(recognize(text).task, "python")
        for text in (
            "استخرج الطلب بصيغة JSON: ٦ كتب", "حوّل إلى JSON: 12 أقلام",
            "Convierte a JSON: 5 bolígrafos.", "Mets en JSON: 9 chaises",
        ):
            with self.subTest(question=text):
                self.assertEqual(recognize(text).task, "json")

    def test_abstain_on_mixed_or_unrelated_requests(self):
        for text in (
            "اكتب دالة بايثون solve(x) تعيد ٢*x ثم اطبع ٣", "Écris solve(x) pour x*x",
            "Python: solve(x) -> 10 / x", "¿Qué significa solve(x) en Python?",
            "Explique le format JSON pour 2 objets.", "حوّل إلى JSON: ٥ كتب و ٣ أقلام",
            "Convierte a JSON: 4 plumas y 3 lápices.", "Mets en JSON: 3.5 cartes",
        ):
            with self.subTest(question=text):
                self.assertEqual(recognize(text).task, "unknown")

    def test_only_small_affine_formulas(self):
        for text in ("x+0", "-19*x+123", "3*(x-12)", "2x + 1"):
            self.assertTrue(is_affine_formula(text), text)
        for text in (None, 4, "77", "x", "x*x", "x / 2", "0.3*x", "3x+",
                     "x + 3 ; print(5)", "(x+6", "x=10", "x**2", "2*" * 60 + "x"):
            self.assertFalse(is_affine_formula(text), text)
