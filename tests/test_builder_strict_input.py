"""The builder refuses input it does not recognise instead of ignoring it.

Invented parties and temporary outputs only. These checks read DOCX text, not rendered layout,
and say nothing about what any court requires.
"""

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from docx import Document


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "wisconsin-legal-writing" / "scripts"
SCRIPT = SCRIPTS / "build_filing.py"
BATCH = SCRIPTS / "make_templates.py"
ASSETS = ROOT / "skills" / "wisconsin-legal-writing" / "assets"
EXAMPLE = ROOT / "docs" / "examples" / "example-motion.json"
E_LINE = "Electronically signed by"


def example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def response(title="Response to the Synthetic Request", text="Smith requests fourteen days."):
    """A document that is neither a motion nor a declaration, with one paragraph."""
    spec = example()
    del spec["motion"], spec["document_type"]
    spec["title"] = title
    spec["body"] = [{"type": "p", "text": text}]
    return spec


class StrictInputTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.output = self.root / "review.docx"

    def run_script(self, script, *arguments):
        return subprocess.run([sys.executable, str(script), *arguments], capture_output=True, text=True,
                              encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})

    def cli(self, spec, *options, raw=None):
        source = self.root / "spec.json"
        source.write_text(raw if raw is not None else json.dumps(spec), encoding="utf-8")
        return self.run_script(SCRIPT, str(source), "-o", str(self.output), *options)

    def text(self):
        return "\n".join(p.text for p in Document(self.output).paragraphs)

    def refused(self, spec, *expected, options=(), raw=None):
        """Exit 2, no document, every expected phrase in the message."""
        if self.output.exists():
            self.output.unlink()
        result = self.cli(spec, *options, raw=raw)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertFalse(self.output.exists())
        self.assertNotIn("Traceback", result.stderr)
        for phrase in expected:
            self.assertIn(phrase, result.stderr)
        return result.stderr

    def built(self, spec, *options, raw=None):
        if self.output.exists():
            self.output.unlink()
        result = self.cli(spec, *options, raw=raw)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return self.text()

    # ---- body blocks

    def test_a_mistyped_text_key_is_refused_instead_of_dropping_the_paragraph(self):
        for options in ((), ("--draft",)):
            with self.subTest(options=options):
                spec = example()
                self.assertEqual(spec["body"][4]["type"], "num")
                spec["body"][4] = {"type": "num", "txt": spec["body"][4]["text"]}
                self.refused(spec, "body[4] has unknown key(s): 'txt'", 'Did you mean "text"', options=options)
        self.assertIn("2. The interrogatories ask for records", self.built(example()))

    def test_text_on_a_blank_block_and_a_text_block_without_text_are_refused(self):
        spec = response()
        spec["body"] = [{"type": "blank", "text": "Smith requests fourteen days."}]
        self.refused(spec, "body[0] is a blank block", "would not be printed")
        for block in ({"type": "p"}, {"type": "p", "text": "   "}, {"type": "num", "text": ""}):
            with self.subTest(block=block):
                spec = response()
                spec["body"].append(block)
                self.refused(spec, f"body[1] is a {block['type']} block with no text")

    def test_a_spacer_between_paragraphs_still_builds(self):
        spec = response()
        spec["body"] = [{"type": "p", "text": "First synthetic paragraph."}, {"type": "blank"},
                        {"type": "p", "text": "Second synthetic paragraph."}, {"text": "A block with no type is a paragraph."}]
        text = self.built(spec)
        for sentence in ("First synthetic paragraph.", "Second synthetic paragraph.", "A block with no type is a paragraph."):
            self.assertIn(sentence, text)

    def test_an_answer_block_prints_the_supplied_words_and_adds_no_colon(self):
        for supplied in ("I object.", "No.", "ANSWER: No.", "Objection: vague."):
            with self.subTest(supplied=supplied):
                spec = response()
                spec["body"] = [{"type": "answer", "text": supplied}]
                lines = self.built(spec).splitlines()
                self.assertIn(supplied, lines)
                self.assertNotIn(supplied + ":", lines)

    # ---- signature

    def test_an_unrecognised_request_for_a_blank_signature_line_is_refused(self):
        for key, value in (("unsigned ", True), ("unsiged", True), ("Unsigned", True), ("signed", False)):
            for options in ((), ("--draft",)):
                with self.subTest(key=key, options=options):
                    spec = example()
                    spec["signature"][key] = value
                    self.refused(spec, "signature (pro_se style) has unknown key(s): " + repr(key), options=options)
        spec = example()
        spec["unsigned"] = True
        self.refused(spec, "the spec has unknown key(s): 'unsigned'", '"unsigned" belongs inside the signature object')

    def test_the_documented_signature_choices_are_unchanged(self):
        self.assertIn(E_LINE + " Jane Q. Example", self.built(example()))
        for value, electronic in ((True, False), (False, True)):
            with self.subTest(unsigned=value):
                spec = example()
                spec["signature"]["unsigned"] = value
                text = self.built(spec)
                self.assertEqual(E_LINE in text, electronic)
                self.assertIn("Jane Q. Example", text)

    def test_a_pro_se_block_refuses_an_address_line_it_would_not_print(self):
        spec = example()
        spec["signature"].update(address="123 Main Street", city_state_zip="Anytown, WI 54000")
        self.refused(spec, "signature (pro_se style) has unknown key(s): 'city_state_zip'", 'one "address" line')
        attorney = json.loads((ASSETS / "11-motion-attorney-signed.json").read_text(encoding="utf-8"))
        self.assertIn("city_state_zip", attorney["signature"])
        self.assertIn(attorney["signature"]["city_state_zip"], self.built(attorney, "--draft"))

    # ---- repeated keys

    def test_a_repeated_key_is_refused_in_either_order_and_at_any_depth(self):
        raw = EXAMPLE.read_text(encoding="utf-8")
        marker = '"style": "pro_se",'
        self.assertEqual(raw.count(marker), 1)
        for pair in ('"unsigned": true, "unsigned": false, ', '"unsigned": false, "unsigned": true, '):
            with self.subTest(pair=pair):
                self.refused(None, "the spec repeats the key 'unsigned'", raw=raw.replace(marker, pair + marker))
        heading = '"text": "Grounds"'
        self.assertEqual(raw.count(heading), 1)
        self.refused(None, "the spec repeats the key 'text'", raw=raw.replace(heading, heading + ', "text": "Smith v. Jones"'))
        self.refused(None, "the spec repeats the key 'county'", raw=raw.replace('"court":', '"county": "Dane", "court":', 1))
        self.assertIn(E_LINE, self.built(None, raw=raw))

    def test_a_repeated_key_never_prints_a_number_it_carries(self):
        raw = EXAMPLE.read_text(encoding="utf-8").replace('"court":', '"123-45-6789": 1, "123-45-6789": 2, "court":', 1)
        message = self.refused(None, "the spec repeats the key", raw=raw)
        self.assertNotIn("6789", message)

    # ---- declared type and titles

    def test_a_declared_type_the_layout_would_not_follow_is_refused(self):
        spec = response(title="Smith v. Jones")
        for kind, phrase in (("proposed_order", '"proposed_order" is not true'), ("letter", "09-letter-to-court.docx"),
                             ("appellate_brief", "10-appellate-brief.docx"), ("Complaint", "does not produce a complaint"),
                             ("SUMMONS", "does not produce a complaint"), ("Motion", 'written exactly as "motion"'),
                             (" declaration", 'written exactly as "declaration"')):
            for options in ((), ("--draft",)):
                with self.subTest(kind=kind, options=options):
                    spec["document_type"] = kind
                    self.refused(spec, phrase, options=options)

    def test_other_declared_types_and_a_real_proposed_order_still_build(self):
        notice = response(title="Notice of Appearance")
        notice["document_type"] = "notice"
        self.assertIn(E_LINE, self.built(notice))
        order = response(title="Order Granting the Synthetic Request")
        order.update(document_type="proposed_order", proposed_order=True, signature=None)
        self.assertNotIn(E_LINE, self.built(order))

    def test_a_party_possessive_in_capitals_is_recognised(self):
        for title in ("PLAINTIFF'S COMPLAINT", "PLAINTIFF’S COMPLAINT", "PLAINTIFFS' SUMMONS",
                      "PLAINTIFF'S VERIFIED COMPLAINT", "JANE Q. EXAMPLE'S COMPLAINT"):
            for options in ((), ("--draft",)):
                with self.subTest(title=title, options=options):
                    self.refused(response(title=title), "does not produce a complaint or a summons", options=options)
        self.refused(response(title="PLAINTIFF'S MOTION TO COMPEL"), "802.01(2)(d)")
        self.refused(response(title="PLAINTIFF'S DECLARATION"), "a declaration needs a declaration object")

    def test_titles_that_only_mention_another_document_still_build(self):
        for title in ("Answer to Plaintiff's Complaint", "ANSWER TO PLAINTIFF'S COMPLAINT", "Response to the Complaint",
                      "DEFENDANT'S RESPONSE TO PLAINTIFF'S MOTION TO COMPEL"):
            with self.subTest(title=title):
                self.assertIn("Smith requests fourteen days.", self.built(response(title=title)))

    # ---- holders, older keys, options

    def test_metadata_and_the_older_branch_key_are_accepted_and_never_printed(self):
        spec = example()
        spec["metadata"] = {"note": "internal synthetic note"}
        spec["branch"] = "Branch 99"
        text = self.built(spec)
        self.assertNotIn("internal synthetic note", text)
        self.assertNotIn("Branch 99", text)
        spec["notes"] = "another holder"
        self.refused(spec, "the spec has unknown key(s): 'notes'")
        spec = example()
        spec["first_party"]["address"] = "123 Main Street"
        self.refused(spec, "first_party has unknown key(s): 'address'")

    def test_an_abbreviated_option_is_refused_and_the_existing_file_is_kept(self):
        original = b"Synthetic original"
        for option in ("--over", "--overw", "--prot", "--p", "--dr"):
            with self.subTest(option=option):
                self.output.write_bytes(original)
                source = self.root / "spec.json"
                source.write_text(json.dumps(example()), encoding="utf-8")
                result = self.run_script(SCRIPT, str(source), "-o", str(self.output), option)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("unrecognized arguments", result.stderr)
                self.assertEqual(self.output.read_bytes(), original)
        self.output.write_bytes(original)
        self.assertEqual(self.cli(example(), "--overwrite").returncode, 0)
        self.assertIn(E_LINE, self.text())

    def test_the_batch_builder_takes_the_full_option_only_and_reads_strictly(self):
        target = self.root / "templates"
        self.assertEqual(self.run_script(BATCH, "--out-dir", str(target)).returncode, 0)
        built = sorted(path.name for path in target.glob("*.docx"))
        self.assertEqual(built, sorted(path.stem + ".docx" for path in ASSETS.glob("*.json")))
        marker = target / "01-motion.docx"
        marker.write_bytes(b"Synthetic original")
        short = self.run_script(BATCH, "--out-dir", str(target), "--over")
        self.assertEqual(short.returncode, 2, short.stderr)
        self.assertEqual(marker.read_bytes(), b"Synthetic original")
        self.assertEqual(self.run_script(BATCH, "--out-dir", str(target), "--overwrite").returncode, 0)
        self.assertEqual(marker.read_bytes()[:2], b"PK")

    def test_every_bundled_spec_keeps_every_body_paragraph(self):
        for source in sorted(ASSETS.glob("*.json")):
            with self.subTest(spec=source.name):
                spec = json.loads(source.read_text(encoding="utf-8-sig"))
                text = " ".join(self.built(copy.deepcopy(spec), "--draft").split())
                for block in spec["body"]:
                    plain = " ".join(block["text"].replace("**", "").replace("*", "").split())
                    if block["type"] in ("h1",):
                        plain = plain.upper()
                    self.assertIn(plain[:60], text if block["type"] != "h1" else text.upper())


if __name__ == "__main__":
    unittest.main()
