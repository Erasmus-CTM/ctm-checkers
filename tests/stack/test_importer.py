import unittest
from pathlib import Path

from ctm_checkers.stack.importer import UnsupportedQuestion, import_xml
from ctm_checkers.stack.engine import instantiate


ROOT = Path(__file__).resolve().parents[2]


class ImporterTests(unittest.TestCase):
    def test_unmodified_stack_exports(self):
        for path in (ROOT / "examples/stack/upstream/algmap-6-1.xml",
                     ROOT / "examples/stack/upstream/bodmas.xml",
                     ROOT / "examples/stack/upstream/rounding-three-dp.xml"):
            with self.subTest(path=path.name):
                question, = import_xml(path)
                self.assertTrue(question["inputs"])
                self.assertTrue(question["prts"])
                self.assertTrue(question["qtests"])

    def test_insertstars_modes_and_unsupported_diagnostic(self):
        xml = (ROOT / "examples/stack/polynomial-expansion.xml").read_text()
        self.assertEqual(import_xml(xml)[0]["inputs"][0]["insertstars"], 1)
        strict = xml.replace("<insertstars>1</insertstars>", "<insertstars>0</insertstars>")
        self.assertEqual(import_xml(strict)[0]["inputs"][0]["insertstars"], 0)
        for mode in ("2", "3", "4", "6", "bogus"):
            with self.subTest(mode=mode), self.assertRaisesRegex(
                    UnsupportedQuestion, r"input\[ans\]/insertstars.*only 0.*and 1"):
                import_xml(xml.replace("<insertstars>1</insertstars>", f"<insertstars>{mode}</insertstars>"))

    def test_reject_unsupported_answer_test_with_location(self):
        path = ROOT / "examples/stack/upstream/bodmas.xml"
        xml = path.read_text().replace("<answertest>NumRelative</answertest>",
                                       "<answertest>Diff</answertest>")
        with self.assertRaisesRegex(UnsupportedQuestion, r"1\.1\.4\.T2 BODMAS: prt\[prt1\]/node\[0\]/answertest"):
            import_xml(xml)

    def test_reject_cycle_and_dangling_node(self):
        path = ROOT / "examples/stack/upstream/bodmas.xml"
        xml = path.read_text().replace("<truenextnode>-1</truenextnode>", "<truenextnode>0</truenextnode>")
        with self.assertRaisesRegex(UnsupportedQuestion, "cycle in response tree"):
            import_xml(xml)
        xml = path.read_text().replace("<truenextnode>-1</truenextnode>", "<truenextnode>99</truenextnode>")
        with self.assertRaisesRegex(UnsupportedQuestion, "dangling next node"):
            import_xml(xml)

    def test_first_node_is_the_only_root_whatever_its_name(self):
        # questiontype.php:380-402: the first node of a tree is the one node that no branch leads to; names need not start at 0.
        path = ROOT / "examples/stack/upstream/bodmas.xml"
        xml = path.read_text()
        self.assertEqual(xml.count("<node>\n        <name>0</name>"), 1, "the fixture has one node named 0")
        renamed = xml.replace("<node>\n        <name>0</name>", "<node>\n        <name>7</name>")
        prt = import_xml(renamed)[0]["prts"][0]
        self.assertEqual([n["name"] for n in prt["nodes"]], ["7"])
        from ctm_checkers.stack.importer import prt_root
        self.assertEqual(prt_root(prt["nodes"]), "7")
        # Two nodes, the second reached from the first: the first is the root even when it is named 3 and the second 1.
        node = prt["nodes"][0]
        second = {**node, "name": "1", "true": {**node["true"], "next": -1}, "false": {**node["false"], "next": -1}}
        first = {**node, "name": "3", "true": {**node["true"], "next": 1}, "false": {**node["false"], "next": -1}}
        self.assertEqual(prt_root([second, first]), "3")
        # Two nodes that nothing leads to, or none, is no tree.
        self.assertIsNone(prt_root([second, {**second, "name": "2"}]))
        cycle_a = {**node, "name": "0", "true": {**node["true"], "next": 1}, "false": {**node["false"], "next": -1}}
        cycle_b = {**node, "name": "1", "true": {**node["true"], "next": 0}, "false": {**node["false"], "next": -1}}
        self.assertIsNone(prt_root([cycle_a, cycle_b]))

    def test_allowed_words_are_read_as_stack_reads_them(self):
        # stack_cas_security::set_allowedwords: a comma separated list; the model keeps the items and nothing else changes.
        xml = (ROOT / "examples/stack/corpus/AlgMap-3-1.xml").read_text()
        self.assertIn("<allowwords></allowwords>", xml)
        plain = import_xml(xml, native=True)[0]
        self.assertNotIn("allowwords", plain["inputs"][0])
        allowed = import_xml(xml.replace("<allowwords></allowwords>", "<allowwords>deltax, [[basic-trig]] ,x\\,y</allowwords>"), native=True)[0]
        self.assertEqual(allowed["inputs"][0]["allowwords"], ["deltax", "[[basic-trig]]", "xCOMMA_TAGy"])
        self.assertEqual({k: v for k, v in allowed["inputs"][0].items() if k != "allowwords"}, plain["inputs"][0])

    def test_an_unsafe_allowed_word_is_refused(self):
        # A word that names a function or a variable that the native engine never runs cannot be allowed; keyword lists stay.
        xml = (ROOT / "examples/stack/corpus/AlgMap-3-1.xml").read_text()
        for word in ("af", "tellsimpafter", "deltax, lsum", "ctm_x", "apply"):
            with self.assertRaisesRegex(UnsupportedQuestion, "is not supported: it names a function or a variable that the native engine never runs"):
                import_xml(xml.replace("<allowwords></allowwords>", "<allowwords>" + word + "</allowwords>"), native=True)
        import_xml(xml.replace("<allowwords></allowwords>", "<allowwords>[[basic-algebra]], [[basic-matrix]]</allowwords>"), native=True)

    def test_a_long_chain_of_nodes_does_not_reach_the_recursion_limit(self):
        def node(i, nxt):
            return (f"<node><name>{i}</name><description></description><answertest>AlgEquiv</answertest><sans>ans1</sans><tans>1</tans>"
                    f"<testoptions></testoptions><quiet>0</quiet><truescoremode>=</truescoremode><truescore>1</truescore><truepenalty></truepenalty>"
                    f"<truenextnode>{nxt}</truenextnode><trueanswernote>p-{i}-T</trueanswernote><truefeedback format='html'><text></text></truefeedback>"
                    f"<falsescoremode>=</falsescoremode><falsescore>0</falsescore><falsepenalty></falsepenalty><falsenextnode>{nxt}</falsenextnode>"
                    f"<falseanswernote>p-{i}-F</falseanswernote><falsefeedback format='html'><text></text></falsefeedback></node>")
        def question(nodes):
            return ("<quiz><question type='stack'><name><text>Chain</text></name><questiontext format='html'><text>[[input:ans1]] [[validation:ans1]]</text>"
                    "</questiontext><defaultgrade>1</defaultgrade><penalty>0.1</penalty><stackversion><text></text></stackversion><questionvariables><text></text>"
                    "</questionvariables><specificfeedback format='html'><text>[[feedback:prt1]]</text></specificfeedback><questionnote><text>x</text></questionnote>"
                    "<questionsimplify>1</questionsimplify><assumepositive>0</assumepositive><assumereal>0</assumereal><input><name>ans1</name><type>algebraic</type>"
                    "<tans>1</tans><boxsize>15</boxsize><strictsyntax>1</strictsyntax><insertstars>0</insertstars><syntaxhint></syntaxhint><syntaxattribute>0</syntaxattribute>"
                    "<forbidwords></forbidwords><allowwords></allowwords><forbidfloat>0</forbidfloat><requirelowestterms>0</requirelowestterms><checkanswertype>0</checkanswertype>"
                    "<mustverify>1</mustverify><showvalidation>1</showvalidation><options></options></input><prt><name>prt1</name><value>1</value><autosimplify>1</autosimplify>"
                    "<feedbackstyle>1</feedbackstyle><feedbackvariables><text></text></feedbackvariables>" + nodes + "</prt></question></quiz>")
        count = 3000
        chain = "".join(node(i, i + 1 if i < count - 1 else -1) for i in range(count))
        self.assertEqual(len(import_xml(question(chain), native=True)[0]["prts"][0]["nodes"]), count)
        # A cycle at the end of a long chain is still found.
        cycle = "".join(node(i, i + 1 if i < count - 1 else count - 2) for i in range(count))
        with self.assertRaisesRegex(UnsupportedQuestion, "cycle in response tree"):
            import_xml(question(cycle), native=True)

    def test_categories_and_descriptions_are_not_assessments(self):
        xml = '<quiz><question type="category"><category><text>x</text></category></question>' \
              '<question type="description"><name><text>Intro</text></name></question></quiz>'
        self.assertEqual(import_xml(xml), [])

    def test_reject_form_loss_in_equalcomass_and_unsimplified_variables(self):
        path = ROOT / "examples/stack/upstream/algmap-6-1.xml"
        xml = path.read_text().replace("<sans>ans</sans>", "<sans>ans+0</sans>")
        with self.assertRaisesRegex(UnsupportedQuestion, "EqualComAss requires a direct input"):
            import_xml(xml)
        xml = path.read_text().replace("<questionsimplify>1</questionsimplify>",
                                       "<questionsimplify>0</questionsimplify>")
        xml = xml.replace("ta:ev(a*x+b*y-c*x-d*y+5,simp);", "ta:x+x;")
        with self.assertRaisesRegex(UnsupportedQuestion, "loses unsimplified answer form"):
            instantiate(import_xml(xml)[0], 17)

    def test_facform_requires_direct_input_and_variable_option(self):
        path = ROOT / "examples/stack/corpus/AlgMap-10-1.xml"
        xml = path.read_text().replace("<sans>ans</sans>", "<sans>ans+0</sans>", 1)
        with self.assertRaisesRegex(UnsupportedQuestion, r"node\[0\]/sans: FacForm requires a direct input"):
            import_xml(xml)
        question = import_xml(path)[0]
        node = question["prts"][0]["nodes"][0]
        self.assertEqual(node["options"], "v")
        instantiate(question, question["deployedseeds"][0])
        for option, reason in (("", "FacForm requires a polynomial variable option"),
                               ("1", "FacForm requires a single polynomial variable"),
                               ("x+", "invalid FacForm variable option")):
            with self.subTest(option=option), self.assertRaisesRegex(
                    UnsupportedQuestion, rf"node\[0\]/testoptions: {reason}"):
                node["options"] = option
                instantiate(question, question["deployedseeds"][0])

    def test_reject_forward_assignment_and_nonfinite_scoring(self):
        path = ROOT / "examples/stack/upstream/algmap-6-1.xml"
        xml = path.read_text().replace("a:rand(9)+2;", "a:b+1;")
        with self.assertRaisesRegex(UnsupportedQuestion, "forward or cyclic assignment reference"):
            instantiate(import_xml(xml)[0], 17)
        xml = path.read_text().replace("<defaultgrade>1</defaultgrade>",
                                       "<defaultgrade>NaN</defaultgrade>")
        with self.assertRaisesRegex(UnsupportedQuestion, "number must be finite"):
            import_xml(xml)


class QuestionOptionTests(unittest.TestCase):
    """S-07: the question options the engine does not read stop the build
    unless they are STACK's default (or a value that changes only how the
    question writes products and matrices)."""

    BASE = (ROOT / "examples/stack/probes/crash.xml").read_text()

    def question(self, **options):
        tags = "".join(f"<{name}>{value}</{name}>" for name, value in options.items())
        return self.BASE.replace("<input>", tags + "<input>", 1)

    def test_the_defaults_and_absent_options_build(self):
        self.assertTrue(import_xml(self.BASE))
        defaults = dict(complexno="i", decimals=".", scientificnotation="*10", inversetrig="cos-1",
                        logicsymbol="lang", sqrtsign="1", multiplicationsign="dot", matrixparens="[")
        self.assertTrue(import_xml(self.question(**defaults)))
        for option, value in defaults.items():
            with self.subTest(option=option):
                self.assertTrue(import_xml(self.question(**{option: f" {value} "})))

    def test_each_option_with_another_value_stops_the_build(self):
        for option, value in (("complexno", "j"), ("complexno", "symi"), ("complexno", "symj"), ("decimals", ","),
                              ("scientificnotation", "E"), ("inversetrig", "acos"), ("inversetrig", "arccos"),
                              ("inversetrig", "arsinh"), ("logicsymbol", "symbol"), ("sqrtsign", "0"),
                              ("multiplicationsign", "cross"), ("multiplicationsign", "onum"),
                              ("multiplicationsign", "space"), ("matrixparens", ""), ("matrixparens", "{"),
                              ("matrixparens", "|"), ("complexno", ""), ("decimals", "x")):
            with self.subTest(option=option, value=value), self.assertRaisesRegex(
                    UnsupportedQuestion, rf"^crash: question/{option}: unsupported question option: {option} is '{value}', "
                                         r"the engine supports '.+'\. The engine does not read these options"):
                import_xml(self.question(**{option: value}))

    def test_products_and_matrices_may_be_written_as_the_example_questions_do(self):
        self.assertTrue(import_xml(self.question(multiplicationsign="none", matrixparens="(")))

    def test_every_option_that_is_not_supported_is_named(self):
        with self.assertRaisesRegex(
                UnsupportedQuestion, r"question/complexno: unsupported question options: complexno is 'j', the engine supports 'i'; "
                                     r"sqrtsign is '0', the engine supports '1'\."):
            import_xml(self.question(complexno="j", sqrtsign="0", decimals="."))

    def test_the_audit_probe_stops_with_both_of_its_options(self):
        with self.assertRaisesRegex(UnsupportedQuestion, r"complexno-j: question/complexno: .*complexno is 'j'.*decimals is ','"):
            import_xml(ROOT / "examples/stack/probes/options.xml")

    def test_the_options_of_an_input_or_a_node_are_not_question_options(self):
        # An element of another level that has an option's name is not the question's option.
        xml = self.BASE.replace("<input>", "<input><decimals>,</decimals>", 1)
        self.assertTrue(import_xml(xml))


if __name__ == "__main__":
    unittest.main()


class NativeQuestionOptionTests(unittest.TestCase):
    """The native engine (ctm-stack) reads the question options that the SymPy engine refuses."""

    BASE = QuestionOptionTests.BASE

    def test_native_import_keeps_the_options_that_differ_from_the_defaults(self):
        xml = self.BASE.replace("<input>", "<complexno>j</complexno><multiplicationsign>cross</multiplicationsign><matrixparens>(</matrixparens><input>", 1)
        question = import_xml(xml, native=True)[0]
        self.assertEqual(question["options"], {"complexno": "j", "multiplicationsign": "cross", "matrixparens": "("})
        self.assertNotIn("options", import_xml(self.BASE, native=True)[0])

    def test_native_import_rejects_a_value_stack_does_not_have(self):
        xml = self.BASE.replace("<input>", "<complexno>q</complexno><input>", 1)
        with self.assertRaises(UnsupportedQuestion):
            import_xml(xml, native=True)


class NativeTextInputTests(unittest.TestCase):
    """STACK PHP parity, batch 7: the Maxima engine has the text and list inputs of STACK (freetext, singlechar, textarea, notes,
    varmatrix) and the options that they read; the SymPy engine has none of them."""

    BASE = (ROOT / "examples/stack/probes/crash.xml").read_text()

    def question(self, kind, options=""):
        # A free text is graded by hand unless the question says otherwise (stack/input/freetext/freetext.class.php: 'manualgraded' => true).
        if kind == "freetext" and "manualgraded" not in options:
            options = ",".join(filter(None, [options, "manualgraded:false"]))
        extra = f"<options>{options}</options>" if options else ""
        return self.BASE.replace("<type>algebraic</type><tans>ta</tans>", f"<type>{kind}</type><tans>ta</tans>{extra}", 1)

    def test_the_native_importer_reads_the_text_and_list_input_types_and_the_sympy_importer_does_not(self):
        from ctm_checkers.stack.importer import INPUT_TYPES, NATIVE_INPUT_TYPES, TEXT_TYPES
        self.assertEqual(TEXT_TYPES, {"freetext", "singlechar", "textarea", "notes", "varmatrix"})
        self.assertTrue(TEXT_TYPES <= NATIVE_INPUT_TYPES)
        self.assertFalse(TEXT_TYPES & INPUT_TYPES)
        for kind in sorted(TEXT_TYPES):
            with self.subTest(kind=kind):
                self.assertEqual(import_xml(self.question(kind), native=True)[0]["inputs"][0]["type"], kind)
                with self.assertRaises(UnsupportedQuestion):
                    import_xml(self.question(kind))

    def test_each_type_reads_its_own_options_and_names_the_others(self):
        from ctm_checkers.stack.importer import EXTRA_OPTIONS, NATIVE_OPTIONS
        # $extraoptions of the PHP classes
        self.assertEqual(set(EXTRA_OPTIONS["freetext"]), {"hideanswer", "allowempty", "validator", "align", "monospace", "manualgraded"})
        self.assertEqual(set(EXTRA_OPTIONS["notes"]), {"hideanswer", "allowempty", "manualgraded"})
        self.assertEqual(set(EXTRA_OPTIONS["singlechar"]), {"hideanswer", "allowempty", "nounits", "validator", "feedback"})
        for kind, option in (("freetext", "hideanswer"), ("freetext", "allowempty"), ("singlechar", "nounits"), ("textarea", "hideanswer"),
                             ("notes", "allowempty"), ("varmatrix", "hideanswer")):
            with self.subTest(kind=kind, option=option):
                self.assertIn(option, NATIVE_OPTIONS[kind])
        for kind, option in (("freetext", "manualgraded"), ("freetext", "validator"), ("varmatrix", "checkvars"), ("textarea", "simp"),
                             ("notes", "manualgraded"), ("singlechar", "allowempty")):
            with self.subTest(kind=kind, refused=option):
                self.assertNotIn(option, NATIVE_OPTIONS[kind])
                with self.assertRaises(UnsupportedQuestion):
                    import_xml(self.question(kind, f"{option}:true"), native=True)
        for kind, option in (("freetext", "hideanswer"), ("singlechar", "nounits"), ("textarea", "hideanswer")):
            with self.subTest(kind=kind, accepted=option):
                self.assertEqual(import_xml(self.question(kind, f"{option}:true"), native=True)[0]["inputs"][0]["type"], kind)

    def test_a_free_text_is_graded_by_hand_unless_the_question_says_manualgraded_false(self):
        # stack_freetext_input::$extraoptions has 'manualgraded' => true, and question.php:326-353 gives a question with such an input the
        # behaviour `manualgraded`, which the native engine does not run: the question is refused with the same message as an explicit option.
        for options in ("", "hideanswer", "manualgraded", "manualgraded:true", "MANUALGRADED:TRUE", "manualgraded:false,manualgraded"):
            with self.subTest(options=options):
                text = self.BASE.replace("<type>algebraic</type><tans>ta</tans>", "<type>freetext</type><tans>ta</tans>" + (f"<options>{options}</options>" if options else ""), 1)
                with self.assertRaisesRegex(UnsupportedQuestion, "manualgraded"):
                    import_xml(text, native=True)
        for options in ("manualgraded:false", "MANUALGRADED:FALSE", "manualgraded:true,manualgraded:false", "hideanswer,manualgraded:false"):
            with self.subTest(options=options):
                text = self.BASE.replace("<type>algebraic</type><tans>ta</tans>", f"<type>freetext</type><tans>ta</tans><options>{options}</options>", 1)
                inputs = import_xml(text, native=True)[0]["inputs"]
                self.assertEqual(inputs[0]["type"], "freetext")
                self.assertNotIn("manualgraded", inputs[0].get("inputoptions", {}))
        # The other inputs are graded automatically by default; an explicit false says the same, an explicit true is refused as before.
        for kind in ("algebraic", "numerical", "matrix", "textarea", "varmatrix", "notes"):
            with self.subTest(kind=kind):
                text = lambda value: self.BASE.replace("<type>algebraic</type><tans>ta</tans>", f"<type>{kind}</type><tans>ta</tans><options>manualgraded:{value}</options>", 1)
                self.assertEqual(import_xml(text("false"), native=True)[0]["inputs"][0]["type"], kind)
                with self.assertRaisesRegex(UnsupportedQuestion, "manualgraded"):
                    import_xml(text("true"), native=True)


def test_raw_prefix_of_a_question_test_input_is_kept_only_by_the_native_importer(tmp_path=None):
    from pathlib import Path
    import ctm_checkers.stack.importer as importer
    xml = Path(__file__).resolve().parents[2] / "examples/stack/numerical-measurement.xml"
    plain = importer.import_xml(xml)[0]
    native = importer.import_xml(xml, native=True)[0]
    assert {t["inputs"].get("reported") for t in plain["qtests"]} >= {"17.50"}
    assert not any(v.startswith("RAW:") for t in plain["qtests"] for v in t["inputs"].values())
    assert any(v == "RAW:17.50" for t in native["qtests"] for v in t["inputs"].values())


class NativeAnswerTestAndPenaltyTests(unittest.TestCase):
    """STACK PHP parity, batch 3: the Maxima engine reads every answer test of STACK's controller (except the units tests and
    Validator) and the penalty of a branch; the SymPy engine still refuses them."""

    PATH = ROOT / "examples/stack/upstream/bodmas.xml"

    def xml(self, **replace):
        text = self.PATH.read_text()
        for old, new in replace.items():
            text = text.replace(old, new, 1)
        return text

    def test_the_native_importer_reads_the_answer_tests_of_the_controller(self):
        from ctm_checkers.stack.importer import NATIVE_TESTS, TESTS
        for test in ("Diff", "Int", "Antidiff", "AddConst", "CasEqual", "NumSigFigs", "GT", "PartFrac", "String", "SRegExp",
                     "SubstEquiv", "EquivFirst", "Levenshtein", "SysEquiv", "PropLogic", "Expanded", "CompSquare", "EqualComAssRules"):
            with self.subTest(test=test):
                xml = self.xml(**{"<answertest>NumRelative</answertest>": f"<answertest>{test}</answertest>"})
                self.assertEqual(import_xml(xml, native=True)[0]["prts"][0]["nodes"][0]["test"], test)
                with self.assertRaises(UnsupportedQuestion):
                    import_xml(xml)
        self.assertTrue(TESTS < NATIVE_TESTS)
        # the units tests are native tests since batch 8 (tests/stack/test_units_admission.py); Validator applies a function that the teacher names
        for test in ("Units", "UnitsStrict", "UnitsRelative"):
            with self.subTest(test=test):
                xml = self.xml(**{"<answertest>NumRelative</answertest>": f"<answertest>{test}</answertest>"})
                self.assertEqual(import_xml(xml, native=True)[0]["prts"][0]["nodes"][0]["test"], test)
                with self.assertRaises(UnsupportedQuestion):
                    import_xml(xml)
        for test in ("Validator", "NoSuchTest"):
            with self.subTest(refused=test), self.assertRaises(UnsupportedQuestion):
                import_xml(self.xml(**{"<answertest>NumRelative</answertest>": f"<answertest>{test}</answertest>"}), native=True)

    def test_a_branch_penalty_is_kept_by_the_native_importer_only(self):
        for text, expected in (("0.25", 0.25), ("0.34", 0.3333333), (" 0.67 ", 0.6666667), ("1e-1", 0.1), ("ans1/10", "ans1/10")):
            with self.subTest(text=text):
                xml = self.xml(**{"<truepenalty/>": f"<truepenalty>{text}</truepenalty>"})
                node = import_xml(xml, native=True)[0]["prts"][0]["nodes"][0]
                self.assertEqual(node["true"]["penalty"], expected)
                self.assertNotIn("penalty", node["false"])
                with self.assertRaisesRegex(UnsupportedQuestion, "branch-specific penalties are unsupported"):
                    import_xml(xml)
        self.assertNotIn("penalty", import_xml(self.PATH, native=True)[0]["prts"][0]["nodes"][0]["true"])

    def test_a_penalty_is_numeric_as_php_is_numeric_reads_it_ascii_digits_only(self):
        from ctm_checkers.stack.importer import _php_numeric
        for text in ("0.25", " .5 ", "1e-1", "+3", "3.", "1\n"):
            with self.subTest(numeric=text):
                self.assertTrue(_php_numeric(text))
        for text in ("\u0663", "\u0663.5", "1\u0663", "1\u00a0", "\uff11", "ans", "", "1e", "0x1"):
            with self.subTest(expression=text):
                self.assertFalse(_php_numeric(text))
        xml = self.xml(**{"<truepenalty/>": "<truepenalty>\u0663</truepenalty>"})
        # not a number: it stays text, which the native build then reads as a CAS expression and refuses
        self.assertEqual(import_xml(xml, native=True)[0]["prts"][0]["nodes"][0]["true"]["penalty"], "\u0663")

    def test_the_native_importer_passes_any_expression_to_the_answer_form_tests(self):
        path = ROOT / "examples/stack/upstream/algmap-6-1.xml"
        xml = path.read_text().replace("<sans>ans</sans>", "<sans>ans+0</sans>")
        with self.assertRaisesRegex(UnsupportedQuestion, "EqualComAss requires a direct input"):
            import_xml(xml)
        self.assertTrue(import_xml(xml, native=True))


class NativeFeedbackStyleTests(unittest.TestCase):
    """STACK PHP parity, batch 4: the native importer reads feedbackstyle 0 to 3 of a response tree."""

    PATH = ROOT / "examples/stack/upstream/bodmas.xml"

    def xml(self, style):
        text = self.PATH.read_text()
        self.assertIn("<feedbackstyle>1</feedbackstyle>", text)
        return text.replace("<feedbackstyle>1</feedbackstyle>", f"<feedbackstyle>{style}</feedbackstyle>")

    def test_styles_are_kept_for_the_native_importer_only(self):
        self.assertNotIn("feedbackstyle", import_xml(self.xml(1), native=True)[0]["prts"][0])
        for style in (0, 2, 3):
            with self.subTest(style=style):
                self.assertEqual(import_xml(self.xml(style), native=True)[0]["prts"][0]["feedbackstyle"], style)
                with self.assertRaises(UnsupportedQuestion):
                    import_xml(self.xml(style))
        for style in (4, -1, "x"):
            with self.subTest(refused=style), self.assertRaises(UnsupportedQuestion):
                import_xml(self.xml(style), native=True)


class ChoiceAndOptionTests(unittest.TestCase):
    XML = (ROOT / "examples/stack/polynomial-expansion.xml").read_text()

    def native(self, **fields):
        xml = self.XML
        for tag, value in fields.items():
            xml = xml.replace(f"<{tag}>", f"<{tag}>{value}", 1) if tag == "options" else xml
        return xml

    def with_input(self, kind=None, options=None, mode=None):
        xml = self.XML
        if kind:
            xml = xml.replace("<type>algebraic</type>", f"<type>{kind}</type>", 1)
        if options is not None:
            xml = xml.replace("<options></options>", f"<options>{options}</options>", 1) if "<options></options>" in xml \
                else xml.replace("<options/>", f"<options>{options}</options>", 1)
        if mode is not None:
            xml = xml.replace("<insertstars>1</insertstars>", f"<insertstars>{mode}</insertstars>")
        return xml

    def test_choice_inputs_are_native_only(self):
        for kind in ("dropdown", "checkbox", "radio", "boolean"):
            with self.subTest(kind=kind):
                question = import_xml(self.with_input(kind), native=True)[0]
                self.assertEqual(question["inputs"][0]["type"], kind)
                with self.assertRaises(UnsupportedQuestion):
                    import_xml(self.with_input(kind))

    def test_a_choice_word_with_an_argument_is_no_option(self):
        # STACK switches on the whole option text: `latex:foo` is not LaTeX.
        for word in ("latex:foo", "nonotanswered:1", "LaTeX:"):
            with self.subTest(word=word):
                with self.assertRaises(UnsupportedQuestion):
                    import_xml(self.with_input("radio", word), native=True)

    def test_the_display_of_a_choice_input_and_its_not_answered_choice(self):
        question = import_xml(self.with_input("radio", "LaTeXdisplay, nonotanswered"), native=True)[0]
        self.assertEqual(question["inputs"][0]["choice"], {"display": "LaTeXdisplay", "notanswered": False})
        question = import_xml(self.with_input("dropdown"), native=True)[0]
        self.assertEqual(question["inputs"][0]["choice"], {"display": "casstring", "notanswered": True})

    def test_stacks_checks_of_the_options_give_its_messages(self):
        for options, message in (("mindp:3, maxdp:2", "min"), ("mindp:x", "integer"), ("simp:maybe", "boolean"),
                                 ("mindp:2, minsf:3", "")):
            with self.subTest(options=options), self.assertRaises(UnsupportedQuestion) as raised:
                import_xml(self.with_input("numerical", options), native=True)
            self.assertIn(message, str(raised.exception).lower())

    def test_the_modes_of_insertstars_are_native_only(self):
        for mode in range(8):
            with self.subTest(mode=mode):
                self.assertEqual(import_xml(self.with_input(mode=str(mode)), native=True)[0]["inputs"][0]["insertstars"], mode)
        for mode in ("8", "bogus"):
            with self.subTest(mode=mode), self.assertRaises(UnsupportedQuestion):
                import_xml(self.with_input(mode=mode), native=True)


class InformationItemTests(unittest.TestCase):
    """A question with no input and no response tree is an information item of STACK: only the native engine reads one."""
    XML = (ROOT / "examples/stack/polynomial-expansion.xml").read_text()

    def without(self, tag):
        import re
        return re.sub(rf"<{tag}>.*?</{tag}>", "", self.XML, flags=re.S)

    def test_no_input_and_no_tree_is_read_by_the_native_import(self):
        xml = self.without("input")
        xml = self.without_prt(xml)
        question, = import_xml(xml, native=True)
        self.assertEqual((question["inputs"], question["prts"]), ([], []))

    def without_prt(self, xml):
        import re
        return re.sub(r"<prt>.*?</prt>", "", xml, flags=re.S)

    def test_the_other_importers_still_refuse_it(self):
        xml = self.without_prt(self.without("input"))
        with self.assertRaisesRegex(UnsupportedQuestion, "requires unique inputs"):
            import_xml(xml)

    def test_a_tree_without_input_and_an_input_without_tree_are_refused_by_both(self):
        # only the empty case (no input AND no tree) is an information item
        for native in (False, True):
            with self.subTest(native=native):
                with self.assertRaisesRegex(UnsupportedQuestion, "requires unique inputs"):
                    import_xml(self.without("input"), native=native)
                with self.assertRaisesRegex(UnsupportedQuestion, "requires response trees"):
                    import_xml(self.without_prt(self.XML), native=native)

    def test_a_block_checker_needs_an_input_even_for_the_native_import(self):
        with self.assertRaisesRegex(UnsupportedQuestion, "requires unique inputs"):
            import_xml(self.without_prt(self.without("input")), native=True, checker="def check(response, symbols): return True")

    def test_duplicate_inputs_are_refused_by_both(self):
        import re
        block = re.search(r"<input>.*?</input>", self.XML, flags=re.S).group(0)
        for native in (False, True):
            with self.subTest(native=native), self.assertRaisesRegex(UnsupportedQuestion, "requires unique inputs"):
                import_xml(self.XML.replace(block, block + block), native=native)
