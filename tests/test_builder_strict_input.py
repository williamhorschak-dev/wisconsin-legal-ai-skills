"""The builder refuses input it does not recognise instead of ignoring it.

Invented parties and temporary outputs only. These checks read DOCX text, not rendered layout,
and say nothing about what any court requires.
"""

import copy
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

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
        for title in ("PLAINTIFF'S COMPLAINT", "PLAINTIFF\u2019S COMPLAINT", "PLAINTIFFS' SUMMONS",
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

    # ---- after the second review of this change: titles

    def named_party(self, name, title, **changes):
        spec = response(title=title)
        spec["first_party"]["name"] = name
        spec.update(changes)
        return spec

    def test_a_possessive_inside_a_party_name_does_not_end_the_title_check(self):
        for name in ("BAKER'S DOZEN LLC", "Baker's Dozen LLC", "BAKER\u2019S DOZEN LLC"):
            for options in ((), ("--draft",)):
                for kind in ("Complaint", "Summons"):
                    with self.subTest(name=name, kind=kind, options=options):
                        self.refused(self.named_party(name, f"{name}'s {kind}"),
                                     "does not produce a complaint or a summons", options=options)
            with self.subTest(name=name, kind="motion"):
                self.refused(self.named_party(name, f"{name}'s Motion to Reopen"), "802.01(2)(d)")
            with self.subTest(name=name, kind="declaration"):
                self.refused(self.named_party(name, f"{name}'s Declaration"), "a declaration needs a declaration object")
        for title in ("MILLER'S FARM INC.'s Complaint", "MILLER'S FARM INC.'S COMPLAINT", "Miller's Farm Inc.'s Summons"):
            with self.subTest(not_in_caption=title):
                self.refused(response(title=title), "does not produce a complaint or a summons")
        labelled = self.named_party("BAKER'S DOZEN LLC", "BAKER'S DOZEN LLC's Complaint", document_type="notice")
        self.refused(labelled, "does not produce a complaint or a summons")
        # Only the exact comparison with the caption can follow these names: each holds a word that
        # otherwise ends the search ("of" before a possessive, "exhibit", "re").
        for name in ("Friends of Baker's Park", "Exhibit Design LLC", "RE Holdings and Sons"):
            for kind, phrase in (("Complaint", "does not produce a complaint"), ("Motion to Reopen", "802.01(2)(d)")):
                with self.subTest(caption_only=name, kind=kind):
                    self.refused(self.named_party(name, f"{name}'s {kind}"), phrase)
            with self.subTest(not_in_caption=name):
                self.assertIn("Smith requests fourteen days.", self.built(response(title=f"{name}'s Motion to Reopen"), "--draft"))
        for name in ("State of Anystate", "SMITH AND JONES PARTNERS"):
            for kind, phrase in (("Complaint", "does not produce a complaint"), ("Motion to Reopen", "802.01(2)(d)"),
                                 ("Declaration", "a declaration needs a declaration object")):
                with self.subTest(caption_name=name, kind=kind):
                    self.refused(self.named_party(name, f"{name}'s {kind}"), phrase)

    def test_a_structured_motion_for_a_party_with_a_possessive_in_its_name_builds(self):
        spec = example()
        spec["first_party"]["name"] = "BAKER'S DOZEN LLC"
        text = self.built(spec)
        self.assertIn("BAKER'S DOZEN LLC,", text)
        self.assertIn("2. The interrogatories ask for records", text)

    def test_a_title_that_refers_to_another_party_s_document_builds(self):
        titles = ("SUR-REPLY OPPOSING PLAINTIFF\u2019S MOTION TO COMPEL", "Sur-Reply Opposing Plaintiff's Motion to Compel",
                  "EXHIBIT LIST REGARDING PLAINTIFF'S MOTION TO COMPEL", "Exhibit List Regarding Plaintiff's Motion to Compel",
                  "EXHIBIT A: DEFENDANT'S COMPLAINT", "Exhibit A: Defendant's Complaint",
                  "AUTHORITIES SUPPORTING DEFENDANT'S MOTION FOR SUMMARY JUDGMENT", "RE: PLAINTIFF'S DECLARATION")
        for title in titles:
            for kind in (None, "brief"):
                for options in ((), ("--draft",)):
                    with self.subTest(title=title, kind=kind, options=options):
                        spec = response(title=title)
                        if kind:
                            spec["document_type"] = kind
                        self.assertIn("Smith requests fourteen days.", self.built(spec, *options))

    # ---- after the second review: no message repeats a number carried in a key

    def test_no_message_repeats_a_number_that_a_key_carries_behind_an_escape(self):
        for lead in ("\t", "\n", ""):
            key = lead + "123-45-6789"
            cases = {}
            spec = example(); spec[key] = 1; cases["top"] = spec
            spec = example(); spec["body"][0][key] = 1; cases["block"] = spec
            spec = example(); spec["signature"][key] = 1; cases["signature"] = spec
            spec = example(); spec["first_party"][key] = 1; cases["party"] = spec
            spec = example(); spec["motion"][key] = 1; cases["motion"] = spec
            spec = example(); spec["metadata"] = {key: "[TBD value]"}; cases["metadata path"] = spec
            spec = example(); spec["motion"]["movers"] = [{"name": key, "designation": "Plaintiff"}, key]; cases["mover"] = spec
            for where, spec in cases.items():
                for options in ((), ("--draft",)):
                    with self.subTest(lead=repr(lead), where=where, options=options):
                        if self.output.exists():
                            self.output.unlink()
                        result = self.cli(spec, *options)
                        self.assertNotIn("6789", result.stdout + result.stderr)
                        self.assertNotIn("Traceback", result.stderr)
            raw = EXAMPLE.read_text(encoding="utf-8").replace(
                '"court":', json.dumps(key) + ": 1, " + json.dumps(key) + ': 2, "court":', 1)
            with self.subTest(lead=repr(lead), where="repeated"):
                self.assertNotIn("6789", self.refused(None, "the spec repeats the key", raw=raw))
        named = example()
        named["signature"]["unsiged"] = True
        self.refused(named, "'unsiged'", 'Did you mean "unsigned"')

    # ---- after the second review: declared type and layout agree in both directions

    def test_the_order_flag_with_another_declared_type_is_refused(self):
        for kind in ("brief", "discovery", "notice", "affidavit"):
            for options in ((), ("--draft",)):
                with self.subTest(kind=kind, options=options):
                    spec = response(title="Brief in Support of the Synthetic Extension")
                    spec.update(document_type=kind, proposed_order=True, signature=None)
                    self.refused(spec, options=options)
        spec = response(title="Brief in Support of the Synthetic Extension")
        spec.update(document_type="brief", proposed_order=True, signature=None)
        self.refused(spec, '"proposed_order" is true', "document_type is 'brief'")

    def test_a_layout_name_in_another_spelling_is_refused_and_named(self):
        for kind, phrase in (("order", '"proposed_order" is not true'), ("proposed order", 'written exactly as "proposed_order"'),
                             ("Proposed-Order", 'written exactly as "proposed_order"'),
                             ("appellate brief", 'written exactly as "appellate_brief"')):
            for options in ((), ("--draft",)):
                with self.subTest(kind=kind, options=options):
                    spec = response(title="Order Approving the Synthetic Filing")
                    spec["document_type"] = kind
                    self.refused(spec, phrase, options=options)

    def test_orders_selected_by_the_flag_still_build_without_a_party_signature(self):
        for kind in (None, "proposed_order", "order"):
            with self.subTest(kind=kind):
                spec = response(title="Order Approving the Synthetic Filing")
                spec.update(proposed_order=True, signature=None)
                if kind:
                    spec["document_type"] = kind
                self.assertNotIn(E_LINE, self.built(spec))
        bundled = json.loads((ASSETS / "06-proposed-order.json").read_text(encoding="utf-8"))
        self.assertNotIn(E_LINE, self.built(bundled, "--draft"))

    def test_a_signature_that_an_order_would_ignore_is_still_checked_for_unknown_keys(self):
        spec = response(title="Order Approving the Synthetic Filing")
        spec["proposed_order"] = True
        result = self.cli(spec)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("proposed orders take no signature block", result.stderr)
        self.assertNotIn(E_LINE, self.text())
        spec["signature"]["unsiged"] = True
        self.refused(spec, "signature (pro_se style) has unknown key(s): 'unsiged'")

    # ---- after the second review: body

    def test_a_final_build_needs_text_and_a_draft_may_hold_only_spacers(self):
        spec = response()
        spec["body"] = [{"type": "blank"}, {"type": "blank"}]
        self.refused(spec, "only blank blocks")
        self.assertIn(E_LINE, self.built(spec, "--draft"))

    def test_an_answer_block_sets_only_a_leading_label_in_bold(self):
        def first_paragraph(supplied):
            spec = response()
            spec["body"] = [{"type": "answer", "text": supplied}]
            self.built(spec)
            return next(p for p in Document(self.output).paragraphs if p.text.strip() and supplied.replace("*", "")[:12] in p.text)

        timed = first_paragraph("The appointment was at 8:30 a.m.")
        self.assertEqual(timed.text, "The appointment was at 8:30 a.m.")
        self.assertFalse(any(run.bold for run in timed.runs))
        emphasised = first_paragraph("The time was **8:30** a.m.")
        self.assertEqual(emphasised.text, "The time was 8:30 a.m.")
        self.assertEqual([run.text for run in emphasised.runs if run.bold], ["8:30"])
        labelled = first_paragraph("ANSWER: No.")
        self.assertEqual(labelled.text, "ANSWER: No.")
        self.assertTrue(labelled.runs[0].bold)
        self.assertEqual(labelled.runs[0].text, "ANSWER:")

    # ---- after the second review: the batch builder writes nothing when one input is bad

    def test_a_bad_input_stops_the_batch_before_anything_is_written(self):
        skill = self.root / "skill"
        shutil.copytree(SCRIPTS, skill / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        (skill / "assets").mkdir()
        for source in ASSETS.glob("*.json"):
            shutil.copyfile(source, skill / "assets" / source.name)
        batch = skill / "scripts" / "make_templates.py"
        fresh = self.root / "fresh"
        self.assertEqual(self.run_script(batch, "--out-dir", str(fresh)).returncode, 0)
        self.assertEqual(len(list(fresh.glob("*.docx"))), 11)

        second = skill / "assets" / "02-brief.json"
        text = second.read_text(encoding="utf-8")
        self.assertEqual(text.count('"county":'), 1)
        second.write_text(text.replace('"county":', '"county": "Dane", "county":', 1), encoding="utf-8")
        untouched = self.root / "untouched"
        result = self.run_script(batch, "--out-dir", str(untouched))
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("02-brief.json", result.stderr)
        self.assertIn("repeats the key 'county'", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(list(untouched.glob("*.docx")) if untouched.exists() else [], [])

        marker = fresh / "01-motion.docx"
        marker.write_bytes(b"Synthetic original")
        result = self.run_script(batch, "--out-dir", str(fresh), "--overwrite")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(marker.read_bytes(), b"Synthetic original")

        second.write_text(text.replace('"type": "p"', '"type": "p", "txt": "x"', 1), encoding="utf-8")
        result = self.run_script(batch, "--out-dir", str(fresh), "--overwrite")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("02-brief.json", result.stderr)
        self.assertEqual(marker.read_bytes(), b"Synthetic original")

    # ---- after the verification of the corrections: titles

    KINDS = (("Complaint", "does not produce a complaint or a summons"), ("Summons", "does not produce a complaint or a summons"),
             ("Motion to Compel", "802.01(2)(d)"), ("Declaration", "a declaration needs a declaration object"))

    def test_a_status_prefix_with_a_colon_does_not_switch_off_the_title_checks(self):
        for prefix in ("CONFIDENTIAL:", "DRAFT:", "Sealed:"):
            for kind, phrase in self.KINDS:
                with self.subTest(prefix=prefix, kind=kind):
                    self.refused(response(title=f"{prefix} Plaintiff's {kind}"), phrase)
            for kind in ("Complaint", "Summons"):
                with self.subTest(prefix=prefix, kind=kind, draft=True):
                    self.refused(response(title=f"{prefix} Plaintiff's {kind}"), "does not produce a complaint", options=("--draft",))
        labelled = response(title="DRAFT: Plaintiff's Complaint")
        labelled["document_type"] = "notice"
        self.refused(labelled, "does not produce a complaint or a summons")
        for title in ("Exhibit C: Plaintiff's Complaint", "Re: Defendant's Motion to Compel", "RE: PLAINTIFF'S DECLARATION"):
            for options in ((), ("--draft",)):
                with self.subTest(reference=title, options=options):
                    self.assertIn("Smith requests fourteen days.", self.built(response(title=title), *options))

    def test_a_reference_word_inside_a_party_name_does_not_switch_off_the_title_checks(self):
        for kind, phrase in self.KINDS:
            with self.subTest(caption="Exhibit Works, LLC", kind=kind):
                self.refused(self.named_party("Exhibit Works, LLC", f"Exhibit Works LLC\u2019s {kind}"), phrase)
        for name in ("Citizens Against Noise", "Regarding Creative LLC", "Exhibit Works LLC", "Opposing Forces Inc.", "RE Holdings LLC"):
            for options in ((), ("--draft",)):
                with self.subTest(not_in_caption=name, options=options):
                    self.refused(response(title=f"{name}'s Complaint"), "does not produce a complaint", options=options)
        second = response(title="State of Anystate's Complaint")
        second["second_party"]["name"] = "State of Anystate"
        self.refused(second, "does not produce a complaint or a summons")
        comma = self.named_party("State of Anystate,", "STATE OF ANYSTATE's Motion to Compel")
        self.refused(comma, "802.01(2)(d)")
        prefixed = self.named_party("State of Anystate", "CONFIDENTIAL: State of Anystate's Complaint")
        self.refused(prefixed, "does not produce a complaint or a summons")
        for title in ("Sur-Reply Opposing Miller's Farm Inc.'s Motion to Compel", "RE: MILLER'S FARM, INC.'S COMPLAINT"):
            with self.subTest(reference_to_caption_party=title):
                self.assertIn("Smith requests fourteen days.", self.built(self.named_party("Miller's Farm, Inc.", title)))
        self.assertIn("Smith requests fourteen days.", self.built(response(title="Withdrawal of Plaintiff's Motion to Compel")))
        # A name the caption does not vouch for, with a possessive inside it: after a reference word
        # the title is a reference and builds, as it did before this series of changes.
        for title in ("EXHIBIT A: Baker's Dozen LLC's Complaint", "Sur-Reply Opposing Baker's Dozen LLC's Motion to Compel",
                      "Exhibit List Regarding Miller\u2019s Farm Inc.\u2019s Declaration"):
            for options in ((), ("--draft",)):
                with self.subTest(unvouched_name=title, options=options):
                    self.assertIn("Smith requests fourteen days.", self.built(response(title=title), *options))
        # The same holds after other words, where a name cannot be told from a description.
        for title in ("Excerpts From Baker's Dozen LLC's Complaint", "Timeline Rebutting Miller's Farm Inc.'s Motion to Compel",
                      "Old Miller's Farm Inc.'s Declaration"):
            with self.subTest(after_other_words=title):
                self.assertIn("Smith requests fourteen days.", self.built(response(title=title)))
        # After a status word it is still that party's own document.
        for title in ("CONFIDENTIAL: Baker's Dozen LLC's Summons", "CONFIDENTIAL: BAKER'S DOZEN LLC's Complaint",
                      "DRAFT: Miller\u2019s Farm Inc.\u2019s Complaint"):
            with self.subTest(status_prefix=title):
                self.refused(response(title=title), "does not produce a complaint or a summons")

    def test_the_documented_ways_around_a_refused_reference_title(self):
        # Stated in assets/README.md: a reference word helps only in front of a party in the caption;
        # a document word at the start of the title always ends the search.
        self.refused(response(title="Exhibit A: Acme Corp.'s Complaint"), "does not produce a complaint or a summons")
        self.refused(response(title="Excerpts From Plaintiff's Complaint"), "does not produce a complaint or a summons")
        for title in ("Exhibit A: Plaintiff's Complaint", "Brief Regarding Acme Corp.'s Complaint", "Notice of Exhibit A: Acme Corp.'s Complaint",
                      "Response Quoting Excerpts From Plaintiff's Complaint", "Memorandum on Acme Corp.'s Motion to Compel"):
            for options in ((), ("--draft",)):
                with self.subTest(way_around=title, options=options):
                    self.assertIn("Smith requests fourteen days.", self.built(response(title=title), *options))
        self.assertIn("Smith requests fourteen days.",
                      self.built(self.named_party("State of Anystate", "Certificate of Service of State of Anystate's Complaint")))
        # A caption name holding "of" or "and" is followed from the start of the title or after a colon,
        # not after other words: these built before this series of changes and still build.
        for title in ("Excerpts From State of Anystate's Complaint", "Timeline Rebutting STATE OF ANYSTATE'S MOTION TO COMPEL",
                      "Joint State of Anystate's Declaration"):
            with self.subTest(after_other_words=title):
                self.assertIn("Smith requests fourteen days.", self.built(self.named_party("State of Anystate", title)))

    def test_another_party_s_document_after_a_leading_description_builds(self):
        titles = ("Defendant\u2019s Appendix Accompanying Plaintiff\u2019s Motion to Strike",
                  "DEFENDANT'S APPENDIX ACCOMPANYING PLAINTIFF'S MOTION TO STRIKE",
                  "Defendant's Evidence Refuting Plaintiff's Complaint", "Defendant's Supplement Contesting Plaintiff's Declaration")
        for title in titles:
            for kind in (None, "brief"):
                for options in ((), ("--draft",)):
                    with self.subTest(title=title, kind=kind, options=options):
                        spec = response(title=title)
                        if kind:
                            spec["document_type"] = kind
                        self.assertIn("Smith requests fourteen days.", self.built(spec, *options))
        self.refused(response(title="Plaintiff's Counsel's Motion to Withdraw"), "802.01(2)(d)")
        self.refused(response(title="Plaintiff's and Defendant's Declaration"), "a declaration needs a declaration object")
        self.refused(response(title="Plaintiff's and Defendant's Joint Motion to Adjourn"), "802.01(2)(d)")
        # Joined possessives are read by the second recognizer, which sees the title's own letter case.
        self.refused(response(title="PLAINTIFF'S AND DEFENDANT'S JOINT MOTION TO ADJOURN"), "802.01(2)(d)")
        self.refused(response(title="PLAINTIFF\u2019S AND DEFENDANT\u2019S DECLARATION"), "a declaration needs a declaration object")
        self.refused(response(title="PLAINTIFF\u2019S COUNSEL\u2019S MOTION TO WITHDRAW"), "802.01(2)(d)")

    # ---- after the verification: no value is printed before it is masked

    def test_no_message_repeats_a_number_given_where_a_setting_belongs(self):
        for lead in ("\t", ""):
            number = lead + "123-45-6789"
            cases = {}
            spec = example(); spec["body"][0]["type"] = number; cases["block type"] = (spec, ())
            spec = example(); spec["signature"]["style"] = number; cases["signature style"] = (spec, ())
            spec = example(); spec["font"] = number; cases["font"] = (spec, ())
            spec = example(); spec["document_type"] = number; cases["document type"] = (spec, ())
            spec = example(); spec.update(document_type=number, proposed_order=True, signature=None)
            del spec["motion"]; spec["title"] = "Order Approving the Synthetic Filing"; cases["order conflict"] = (spec, ())
            spec = example(); spec.update(proposed_order=True); del spec["motion"], spec["document_type"]
            spec["title"] = "Order Approving the Synthetic Filing"; spec["signature"]["style"] = number; cases["order style"] = (spec, ())
            spec = example(); spec["body"][1]["text"] = "The number [" + number + "] is bracketed."
            cases["placeholder token"] = (spec, ("--protected-info-reviewed",))
            for where, (spec, extra) in cases.items():
                for options in ((), ("--draft",)):
                    with self.subTest(lead=repr(lead), where=where, options=options):
                        if self.output.exists():
                            self.output.unlink()
                        result = self.cli(spec, *extra, *options)
                        self.assertNotIn("6789", result.stdout + result.stderr)
                        self.assertNotIn("Traceback", result.stderr)
            with self.subTest(lead=repr(lead), where="district"):
                result = self.run_script(SCRIPT, "--district", number)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("6789", result.stdout + result.stderr)
        ordinary = self.run_script(SCRIPT, "--district", "Atlantis")
        self.assertIn("'Atlantis' is not one of the 72 counties", ordinary.stderr)
        named = example()
        named["body"][0]["type"] = "paragraph"
        self.refused(named, "unknown block type: 'paragraph'")

    # ---- after the verification: layout names, ignored signatures, numbers

    def test_a_layout_name_written_with_another_kind_of_hyphen_is_refused(self):
        for kind, name in (("proposed\u2010order", "proposed_order"), ("appellate\u2011brief", "appellate_brief"),
                           ("Proposed\u2013Order", "proposed_order")):
            for options in ((), ("--draft",)):
                with self.subTest(kind=kind, options=options):
                    spec = response(title="Order Approving the Synthetic Filing")
                    spec["document_type"] = kind
                    self.refused(spec, f'written exactly as "{name}"', options=options)

    def test_a_signature_an_order_would_ignore_is_checked_for_shape_style_and_keys(self):
        def order(signature):
            spec = response(title="Order Approving the Synthetic Filing")
            spec.update(proposed_order=True, signature=signature)
            return spec

        good = example()["signature"]
        attorney = json.loads((ASSETS / "11-motion-attorney-signed.json").read_text(encoding="utf-8"))["signature"]
        self.refused(order(dict(good, style="pro-se", unsgned=True)), "unknown signature style")
        self.refused(order(dict(good, style=None)), "unknown signature style")
        self.refused(order("Jane Q. Example"), "signature must be an object")
        self.refused(order(dict(attorney, unsgnd=True)), "signature (attorney style) has unknown key(s): 'unsgnd'", options=("--draft",))
        for signature in (None, {}, good, {"name": "Jane Q. Example"}):
            with self.subTest(signature=signature):
                self.assertNotIn(E_LINE, self.built(order(signature)))

    def test_a_number_too_large_to_convert_is_refused_by_name(self):
        spec = example()
        raw = json.dumps(spec).replace('"county":', '"line_spacing": 1' + "0" * 400 + ', "county":', 1)
        self.refused(None, "line_spacing must be a finite number between 1 and 3", raw=raw)
        for value in (1, 1.5, 3):
            with self.subTest(value=value):
                spec = example()
                spec["line_spacing"] = value
                self.assertIn(E_LINE, self.built(spec))

    def test_one_spacer_is_not_a_body_and_a_label_alone_is_still_a_label(self):
        spec = response()
        spec["body"] = [{"type": "blank"}]
        self.refused(spec, "only blank blocks")
        spec["body"] = [{"type": "answer", "text": "RESPONSE:"}]
        self.built(spec)
        label = next(p for p in Document(self.output).paragraphs if p.text == "RESPONSE:")
        self.assertTrue(all(run.bold for run in label.runs if run.text))
        spec["body"] = [{"type": "answer", "text": "**Objection**: No."}]
        self.built(spec)
        marked = next(p for p in Document(self.output).paragraphs if "Objection" in p.text)
        self.assertEqual(marked.text, "Objection: No.")
        self.assertEqual([run.text for run in marked.runs if run.bold], ["Objection"])

    # ---- after the verification: the batch builder and its destination

    def kept(self, path, content):
        self.assertTrue(path.is_file(), f"{path.name} is gone")
        self.assertEqual(path.read_bytes(), content, path.name)

    def skill_copy(self):
        skill = self.root / "skill"
        if skill.exists():
            return skill
        shutil.copytree(SCRIPTS, skill / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        (skill / "assets").mkdir()
        for source in ASSETS.glob("*.json"):
            shutil.copyfile(source, skill / "assets" / source.name)
        return skill

    def test_the_batch_refuses_a_bad_number_and_a_bad_ignored_signature_by_file_name(self):
        skill = self.skill_copy()
        batch = skill / "scripts" / "make_templates.py"
        target = self.root / "out"
        last = skill / "assets" / "12-motion-to-compel.json"
        text = last.read_text(encoding="utf-8")
        last.write_text(text.replace('"county":', '"line_spacing": 1' + "0" * 400 + ', "county":', 1), encoding="utf-8")
        result = self.run_script(batch, "--out-dir", str(target))
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("12-motion-to-compel.json", result.stderr)
        self.assertIn("line_spacing", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertFalse(target.exists() and list(target.glob("*.docx")))
        last.write_text(text.replace('"type": "p"', '"type": "\\t123-45-6789"', 1), encoding="utf-8")
        result = self.run_script(batch, "--out-dir", str(target))
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertNotIn("6789", result.stdout + result.stderr)
        last.write_text(text, encoding="utf-8")
        order = skill / "assets" / "06-proposed-order.json"
        spec = json.loads(order.read_text(encoding="utf-8"))
        spec["signature"] = {"style": "pro-se", "unsgned": True}
        order.write_text(json.dumps(spec), encoding="utf-8")
        result = self.run_script(batch, "--out-dir", str(target))
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("06-proposed-order.json", result.stderr)
        self.assertFalse(target.exists() and list(target.glob("*.docx")))

    def test_the_batch_refuses_a_target_that_is_not_a_file_before_replacing_anything(self):
        skill = self.skill_copy()
        batch = skill / "scripts" / "make_templates.py"
        names = sorted(source.stem + ".docx" for source in ASSETS.glob("*.json"))
        for position, blocked in ((1, names[1]), (len(names) - 1, names[-1])):
            # Each case gets its own directory, so one failing cannot leave anything in the way of the other.
            target = self.root / f"out-{position}"
            target.mkdir()
            for name in names:
                if name != blocked:
                    (target / name).write_bytes(b"Synthetic original " + name.encode())
            (target / blocked).mkdir()
            with self.subTest(blocked=blocked):
                result = self.run_script(batch, "--out-dir", str(target), "--overwrite")
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn(blocked, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertTrue((target / blocked).is_dir())
                for name in names:
                    if name != blocked:
                        self.assertEqual((target / name).read_bytes(), b"Synthetic original " + name.encode())
                self.assertEqual(sorted(path.name for path in target.iterdir()), names)

    def test_a_failed_replacement_keeps_the_old_file_and_names_what_was_written(self):
        skill = self.skill_copy()
        target = self.root / "out"
        batch = skill / "scripts" / "make_templates.py"
        self.assertEqual(self.run_script(batch, "--out-dir", str(target)).returncode, 0)
        names = sorted(path.name for path in target.glob("*.docx"))
        for path in target.glob("*.docx"):
            path.write_bytes(b"Synthetic original " + path.name.encode())
        # Fail the last replacement inside the batch builder itself, in a child process.
        driver = self.root / "fail_last.py"
        driver.write_text(
            "import os, runpy, sys\n"
            "real, blocked = os.replace, sys.argv[1]\n"
            "def failing(source, destination, *a, **k):\n"
            "    if str(destination).endswith(blocked):\n"
            "        raise OSError(28, 'No space left on device (injected)')\n"
            "    return real(source, destination, *a, **k)\n"
            "os.replace = failing\n"
            "script = sys.argv[2]\n"
            "sys.path.insert(0, os.path.dirname(script))\n"
            "sys.argv = [script] + sys.argv[3:]\n"
            "runpy.run_path(script, run_name='__main__')\n", encoding="utf-8")
        result = self.run_script(driver, names[-1], str(batch), "--out-dir", str(target), "--overwrite")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn(names[-1], result.stderr)
        self.assertIn(names[0], result.stderr)
        self.assertIn("mix", result.stderr)
        self.assertEqual((target / names[-1]).read_bytes(), b"Synthetic original " + names[-1].encode())
        self.assertEqual((target / names[0]).read_bytes()[:2], b"PK")
        self.assertEqual(sorted(path.name for path in target.iterdir()), names)

    # ---- after the final verification: caption names that overlap, or that open like a document word

    def two_parties(self, first, second, title, **changes):
        spec = response(title=title)
        spec["first_party"]["name"] = first
        spec["second_party"]["name"] = second
        spec.update(changes)
        return spec

    def test_a_shorter_caption_name_does_not_hide_a_longer_one(self):
        longer, shorter = "Jordan Reed\u2019s Printing LLC", "Jordan Reed"
        for first, second in ((longer, shorter), (shorter, longer)):
            for kind, phrase in self.KINDS:
                with self.subTest(first=first, kind=kind):
                    self.refused(self.two_parties(first, second, f"{longer}\u2019s {kind}"), phrase)
            with self.subTest(first=first, draft=True):
                self.refused(self.two_parties(first, second, f"{longer}\u2019s Complaint"),
                             "does not produce a complaint or a summons", options=("--draft",))
            with self.subTest(first=first, labelled="notice"):
                self.refused(self.two_parties(first, second, f"{longer}\u2019s Complaint", document_type="notice"),
                             "does not produce a complaint or a summons")
            with self.subTest(first=first, shorter_party_direct=True):
                self.refused(self.two_parties(first, second, "Jordan Reed's Complaint"), "does not produce a complaint or a summons")
            for title in ("Jordan Reed's Appendix Accompanying Jordan Reed's Printing LLC's Motion to Strike",
                          "Sur-Reply Opposing Jordan Reed's Printing LLC's Motion to Compel",
                          "Jordan Reed's Printing Records"):
                with self.subTest(first=first, builds=title):
                    self.assertIn("Smith requests fourteen days.", self.built(self.two_parties(first, second, title)))

    def test_a_caption_name_that_opens_like_a_document_word_does_not_capture_a_reference(self):
        for word in ("Answer", "Brief", "Response", "Reply", "Opposition", "Notice", "Memorandum", "Objection", "Stipulation"):
            party = f"{word} River LLC"
            for kind, phrase in self.KINDS:
                with self.subTest(word=word, kind=kind, reference=True):
                    spec = self.named_party(party, f"{word} Regarding Willow Corp.'s {kind}")
                    self.assertIn("Smith requests fourteen days.", self.built(spec))
                with self.subTest(word=word, kind=kind, direct=True):
                    self.refused(self.named_party(party, f"{party}'s {kind}"), phrase)
        # The name counts only in the possessive: here it is not, and the document word that opens the title still decides.
        for party, title in (("Brief River LLC", "Brief River LLC Regarding Willow's Complaint"),
                             ("Notice Works LLC", "Notice Works LLC Regarding Willow's Motion to Compel")):
            with self.subTest(name_not_in_the_possessive=title):
                self.assertIn("Smith requests fourteen days.", self.built(self.named_party(party, title)))
        # A stated limit: the same name outside the caption is not recognised as the filer.
        self.assertIn("Smith requests fourteen days.", self.built(response(title="Brief River LLC's Complaint")))
        typed = self.named_party("Brief River LLC", "Brief Regarding Willow Corp.'s Complaint", document_type="brief")
        self.assertIn("Smith requests fourteen days.", self.built(typed))
        self.assertIn("Smith requests fourteen days.", self.built(typed, "--draft"))

    def test_an_abbreviated_caption_party_is_recognised_in_a_reference(self):
        for caption in ("Northlight Corp.", "Northlight Corp", "NORTHLIGHT CORP."):
            for title in ("Exhibit C: Northlight Corp.'s Complaint", "Sur-Reply Opposing Northlight Corp.\u2019s Motion to Compel",
                          "Index Regarding NORTHLIGHT CORP.'S DECLARATION"):
                with self.subTest(caption=caption, title=title):
                    self.assertIn("Smith requests fourteen days.", self.built(self.named_party(caption, title)))
            with self.subTest(caption=caption, direct=True):
                self.refused(self.named_party(caption, "Northlight Corp.'s Complaint"), "does not produce a complaint or a summons")
        self.refused(response(title="Exhibit C: Northlight Corp.'s Complaint"), "does not produce a complaint or a summons")

    def test_a_long_caption_name_is_followed_to_its_end(self):
        name = "Alpha Beta Gamma Delta Epsilon Zeta Eta Theta Iota Kappa Lambda"
        for kind, phrase in self.KINDS:
            with self.subTest(kind=kind):
                self.refused(self.named_party(name, f"{name}'s {kind}"), phrase)
        self.assertIn("Smith requests fourteen days.", self.built(response(title=f"{name}'s Response")))

    def test_each_reference_word_marks_a_reference_to_a_caption_party(self):
        for word in ("Regarding", "Concerning", "Opposing", "Supporting", "Addressing", "Against", "About", "Re",
                     "Exhibit", "Exhibits", "Sur-Reply", "Surreply"):
            with self.subTest(word=word):
                self.assertIn("Smith requests fourteen days.", self.built(response(title=f"Index {word} Plaintiff's Complaint")))
        self.refused(response(title="Index Quoting Plaintiff's Complaint"), "does not produce a complaint or a summons")

    # ---- after the final verification: layout names, ignored signatures, messages, drafts

    def test_a_layout_name_written_with_any_dash_or_space_is_refused(self):
        dashes = ("-", " ", "\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2015", "\u2212", "\ufe58", "\ufe63", "\uff0d",
                  "\u00ad", "\u200b", "\u2043", ".", "/", "", " - ")
        for dash in dashes:
            for left, right in (("proposed", "order"), ("appellate", "brief")):
                for options in ((), ("--draft",)):
                    with self.subTest(dash=dash.encode("unicode_escape").decode(), name=left, options=options):
                        spec = response(title="Report on the Synthetic Filing")
                        spec["document_type"] = left + dash + right
                        self.refused(spec, f'written exactly as "{left}_{right}"', options=options)
        for spelling, message in (("\uff4f\uff52\uff44\uff45\uff52", '"proposed_order" is not true'),
                                  ("ORDER.", '"proposed_order" is not true'), ("-letter-", 'written exactly as "letter"'),
                                  ("Appellate_Brief", 'written exactly as "appellate_brief"')):
            with self.subTest(spelling=spelling.encode("unicode_escape").decode()):
                spec = response(title="Report on the Synthetic Filing")
                spec["document_type"] = spelling
                self.refused(spec, message)
        for custom_type in ("status-report", "status\u2212report", "reorder", "border_notice"):
            with self.subTest(custom_type=custom_type.encode("unicode_escape").decode()):
                custom = response(title="Status Report on the Synthetic Filing")
                custom["document_type"] = custom_type
                self.assertIn(E_LINE, self.built(custom))

    def test_an_ignored_order_signature_with_no_style_is_still_checked_for_keys(self):
        spec = response(title="Order Approving the Synthetic Filing")
        spec.update(proposed_order=True, signature={"name": "Jane Q. Example", "unsgned": True})
        self.refused(spec, "signature (pro_se style) has unknown key(s): 'unsgned'")

    def test_argument_and_path_errors_do_not_repeat_a_number(self):
        source = self.root / "spec.json"
        source.write_text(json.dumps(example()), encoding="utf-8")
        typo = self.run_script(SCRIPT, str(source), "-o", str(self.output), "--distrikt", "123-45-6789")
        self.assertEqual(typo.returncode, 2)
        self.assertNotIn("6789", typo.stdout + typo.stderr)
        self.assertIn("--distrikt", typo.stderr)
        self.assertFalse(self.output.exists())
        batch = self.run_script(SCRIPT.with_name("make_templates.py"), "--out-dir", str(self.root / "batch"),
                                "--owerwrite", "123-45-6789")
        self.assertEqual(batch.returncode, 2)
        self.assertNotIn("6789", batch.stdout + batch.stderr)
        self.assertIn("--owerwrite", batch.stderr)
        self.assertFalse((self.root / "batch").exists())
        numbered = self.root / "123-45-6789"
        numbered.mkdir()
        (numbered / "01-motion.docx").write_bytes(b"Synthetic original")
        held = self.run_script(SCRIPT.with_name("make_templates.py"), "--out-dir", str(numbered))
        self.assertEqual(held.returncode, 2)
        self.assertNotIn("6789", held.stdout + held.stderr)
        self.assertIn("refusing to overwrite", held.stderr)
        self.assertEqual([path.name for path in numbered.iterdir()], ["01-motion.docx"])
        self.assertEqual((numbered / "01-motion.docx").read_bytes(), b"Synthetic original")
        missing = self.run_script(SCRIPT, str(self.root / "123-45-6789.json"), "-o", str(self.output))
        self.assertEqual(missing.returncode, 2)
        self.assertNotIn("6789", missing.stdout + missing.stderr)
        self.assertNotIn("Traceback", missing.stderr)
        occupied = self.root / "123-45-6789.docx"
        occupied.write_bytes(b"Synthetic original")
        kept = self.run_script(SCRIPT, str(source), "-o", str(occupied))
        self.assertEqual(kept.returncode, 2)
        self.assertNotIn("6789", kept.stdout + kept.stderr)
        self.assertIn("refusing to overwrite", kept.stderr)
        self.assertEqual(occupied.read_bytes(), b"Synthetic original")

    def test_what_a_draft_warns_about_and_what_it_still_refuses(self):
        untyped = self.cli(response(title="Plaintiff's Motion to Compel"), "--draft")
        self.assertEqual(untyped.returncode, 0, untyped.stderr)
        self.assertIn("warning: draft motion", untyped.stderr)
        self.refused(response(title="Plaintiff's Declaration"), "a declaration needs a declaration object", options=("--draft",))
        contradictory = response(title="Plaintiff's Motion to Compel")
        contradictory["document_type"] = "brief"
        self.refused(contradictory, "document_type is 'brief'", options=("--draft",))

    # ---- after the final verification: the batch builder and the files beside its targets

    def word_parts(self, path):
        self.assertTrue(path.is_file() and zipfile.is_zipfile(path), f"{path.name} is not a complete Word file")
        with zipfile.ZipFile(path) as archive:
            self.assertIsNone(archive.testzip())
            return {name: hashlib.sha256(archive.read(name)).hexdigest() for name in archive.namelist() if name.startswith("word/")}

    def test_an_overwrite_leaves_eleven_whole_documents_and_every_other_file_alone(self):
        skill = self.skill_copy()
        batch = skill / "scripts" / "make_templates.py"
        fresh, target = self.root / "fresh", self.root / "out"
        self.assertEqual(self.run_script(batch, "--out-dir", str(fresh)).returncode, 0)
        names = sorted(path.name for path in fresh.glob("*.docx"))
        self.assertEqual(len(names), 11)
        target.mkdir()
        others = {}
        for name in names:
            (target / name).write_bytes(b"Synthetic original " + name.encode())
            for other in (name + ".part", "." + name + ".part", name + ".tmp"):
                others[other] = b"Unrelated file beside " + other.encode()
        others["notes.txt"] = b"Unrelated notes"
        for other, content in others.items():
            (target / other).write_bytes(content)
        result = self.run_script(batch, "--out-dir", str(target), "--overwrite")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for name in names:
            with self.subTest(document=name):
                self.assertEqual(self.word_parts(target / name), self.word_parts(fresh / name))
                # A replaced document has the permissions of a newly written one, not an owner-only file's.
                self.assertEqual(stat.S_IMODE((target / name).stat().st_mode), stat.S_IMODE((fresh / name).stat().st_mode))
        for other, content in others.items():
            with self.subTest(beside=other):
                self.kept(target / other, content)
        self.assertEqual(sorted(path.name for path in target.iterdir()), sorted(names + list(others)))

    def failing_batch(self, blocked_index, *, deny_cleanup=False):
        """Overwrite eleven marked files, failing the replacement of one of them inside the batch builder."""
        skill = self.skill_copy()
        batch = skill / "scripts" / "make_templates.py"
        fresh, target = self.root / "fresh", self.root / f"123-45-6789 out {blocked_index} {deny_cleanup}"
        if not fresh.exists():
            self.assertEqual(self.run_script(batch, "--out-dir", str(fresh)).returncode, 0)
        names = sorted(path.name for path in fresh.glob("*.docx"))
        target.mkdir()
        beside = {}
        for name in names:
            (target / name).write_bytes(b"Synthetic original " + name.encode())
            beside[name + ".part"] = b"Unrelated file beside " + name.encode()
            (target / (name + ".part")).write_bytes(beside[name + ".part"])
        driver = self.root / "fail_one.py"
        driver.write_text(
            "import os, pathlib, runpy, sys\n"
            "real_replace, real_unlink, blocked, deny = os.replace, pathlib.Path.unlink, sys.argv[1], sys.argv[2] == 'deny'\n"
            "def failing(source, destination, *a, **k):\n"
            "    if str(destination).endswith(blocked):\n"
            "        raise OSError(28, 'No space left on device (injected)', str(destination))\n"
            "    return real_replace(source, destination, *a, **k)\n"
            "def unlink(self, *a, **k):\n"
            "    if deny:\n"
            "        raise OSError(13, 'Permission denied (injected)')\n"
            "    return real_unlink(self, *a, **k)\n"
            "os.replace, pathlib.Path.unlink = failing, unlink\n"
            "script = sys.argv[3]\n"
            "sys.path.insert(0, os.path.dirname(script))\n"
            "sys.argv = [script] + sys.argv[4:]\n"
            "runpy.run_path(script, run_name='__main__')\n", encoding="utf-8")
        result = self.run_script(driver, names[blocked_index], "deny" if deny_cleanup else "allow", str(batch),
                                 "--out-dir", str(target), "--overwrite")
        return result, names, fresh, target, beside

    def test_a_failed_replacement_at_the_first_a_middle_and_the_last_target(self):
        for blocked_index in (0, 5, 10):
            with self.subTest(blocked=blocked_index):
                result, names, fresh, target, beside = self.failing_batch(blocked_index)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertIn(names[blocked_index], result.stderr)
                self.assertIn("(injected)", result.stderr)
                self.assertNotIn("6789", result.stderr)  # the failed path holds the folder's name
                for position, name in enumerate(names):
                    if position < blocked_index:
                        self.assertEqual(self.word_parts(target / name), self.word_parts(fresh / name))
                        self.assertIn(name, result.stderr)
                    else:
                        self.kept(target / name, b"Synthetic original " + name.encode())
                for other, content in beside.items():
                    self.kept(target / other, content)
                self.assertEqual(sorted(path.name for path in target.iterdir()), sorted(names + list(beside)))

    def test_a_cleanup_that_fails_is_reported_with_the_file_left_behind(self):
        result, names, fresh, target, beside = self.failing_batch(5, deny_cleanup=True)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        left = sorted(set(path.name for path in target.iterdir()) - set(names) - set(beside))
        self.assertEqual(len(left), 1, left)
        self.assertIn(left[0], result.stderr)
        self.assertIn("could not be removed", result.stderr)
        for other, content in beside.items():
            self.kept(target / other, content)
        self.kept(target / names[5], b"Synthetic original " + names[5].encode())

    def failing_new_batch(self, blocked_index, how, *, deny_cleanup=False):
        """Write eleven new files, failing one of them when it is opened or part way through its write."""
        skill = self.skill_copy()
        batch = skill / "scripts" / "make_templates.py"
        fresh, target = self.root / "fresh", self.root / f"new-{blocked_index}-{how}-{deny_cleanup}"
        if not fresh.exists():
            self.assertEqual(self.run_script(batch, "--out-dir", str(fresh)).returncode, 0)
        names = sorted(path.name for path in fresh.glob("*.docx"))
        target.mkdir()
        beside = {name + ".part": b"Unrelated file beside " + name.encode() for name in names}
        for other, content in beside.items():
            (target / other).write_bytes(content)
        driver = self.root / "fail_new.py"
        driver.write_text(
            "import os, pathlib, runpy, sys\n"
            "real_open, real_unlink = pathlib.Path.open, pathlib.Path.unlink\n"
            "blocked, how, deny = sys.argv[1], sys.argv[2], sys.argv[3] == 'deny'\n"
            "folder = os.path.normcase(os.path.abspath(sys.argv[4]))\n"
            "class Partial:\n"
            "    def __init__(self, handle):\n"
            "        self.handle = handle\n"
            "    def __enter__(self):\n"
            "        return self\n"
            "    def __exit__(self, *details):\n"
            "        self.handle.close()\n"
            "        return False\n"
            "    def write(self, data):\n"
            "        self.handle.write(data[:23])\n"
            "        self.handle.flush()\n"
            "        raise OSError(28, 'No space left on device (injected)')\n"
            "def opening(self, mode='r', *a, **k):\n"
            "    if self.name == blocked and 'x' in mode and os.path.normcase(os.path.abspath(str(self.parent))) == folder:\n"
            "        if how == 'open':\n"
            "            raise OSError(13, 'Permission denied (injected)')\n"
            "        return Partial(real_open(self, mode, *a, **k))\n"
            "    return real_open(self, mode, *a, **k)\n"
            "def unlink(self, *a, **k):\n"
            "    if deny:\n"
            "        raise OSError(13, 'Permission denied (injected)')\n"
            "    return real_unlink(self, *a, **k)\n"
            "pathlib.Path.open, pathlib.Path.unlink = opening, unlink\n"
            "script = sys.argv[5]\n"
            "sys.path.insert(0, os.path.dirname(script))\n"
            "sys.argv = [script] + sys.argv[6:]\n"
            "runpy.run_path(script, run_name='__main__')\n", encoding="utf-8")
        result = self.run_script(driver, names[blocked_index], how, "deny" if deny_cleanup else "allow", str(target), str(batch),
                                 "--out-dir", str(target))
        return result, names, fresh, target, beside

    def test_a_failed_new_file_leaves_no_partial_document_and_every_other_file_alone(self):
        for blocked_index in (0, 5, 10):
            for how in ("open", "write"):
                with self.subTest(blocked=blocked_index, how=how):
                    result, names, fresh, target, beside = self.failing_new_batch(blocked_index, how)
                    self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertIn(f"could not write {names[blocked_index]}", result.stderr)
                    self.assertNotIn("could not be removed", result.stderr)
                    for position, name in enumerate(names):
                        if position < blocked_index:
                            self.assertEqual(self.word_parts(target / name), self.word_parts(fresh / name))
                            self.assertIn(name, result.stderr)
                        else:
                            self.assertFalse((target / name).exists(), name)
                    for other, content in beside.items():
                        self.kept(target / other, content)
                    self.assertEqual(sorted(path.name for path in target.iterdir()), sorted(names[:blocked_index] + list(beside)))

    def test_a_partial_new_file_that_cannot_be_removed_is_reported(self):
        result, names, fresh, target, beside = self.failing_new_batch(5, "write", deny_cleanup=True)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual((target / names[5]).stat().st_size, 23)
        self.assertIn(f"{names[5]} could not be removed", result.stderr)
        self.assertIn("incomplete file", result.stderr)
        for other, content in beside.items():
            self.kept(target / other, content)
        self.assertEqual(sorted(path.name for path in target.iterdir()), sorted(names[:6] + list(beside)))


    def test_the_document_word_inside_a_whole_caption_name_does_not_name_the_document(self):
        for party, shorter in (("Motion Graphics LLC", "Motion"), ("Complaint Desk", "Desk"),
                               ("Declaration Press", "Press"), ("Summons Works", "Works"),
                               ("Ari's Motion Graphics", "Ari"), ("Pat's Complaint Desk", "Pat"),
                               ("Ellis's Declaration Press", "Ellis"), ("Motion", "Elsewhere")):
            with self.subTest(party=party):
                title = f"{party}'s Notice"
                self.assertIn("Smith requests fourteen days.", self.built(self.two_parties(party, shorter, title)))
                self.refused(self.two_parties(party, shorter, f"{party}'s Complaint"), self.KINDS[0][1])
        self.refused(self.two_parties("Motion Graphics LLC", "Eli", "Motion to Strike"), "802.01(2)(d)")
        self.refused(self.two_parties("Ari's Motion Graphics", "Ari", "Ari's Motion to Compel"), "802.01(2)(d)")
        self.refused(self.two_parties("Complaint Desk", "Desk", "Complaint"), self.KINDS[0][1])
        self.refused(self.two_parties("Pat's Complaint Desk", "Pat", "COPY: Pat's Complaint Desk's Declaration"),
                     "a declaration needs a declaration object")

    def test_a_reference_can_name_a_party_with_an_internal_possessive_and_document_word(self):
        for name in ("Ari's Motion Graphics LLC", "Jai's Complaint Desk", "Ellis's Declaration Services"):
            for lead in ("Index Regarding", "Sur-Reply Opposing", "Exhibit B"):
                with self.subTest(name=name, lead=lead):
                    spec = self.named_party(name, f"{lead} {name}'s Notice")
                    self.assertIn("Smith requests fourteen days.", self.built(spec))
            self.refused(self.named_party(name, f"{name}'s Complaint"), self.KINDS[0][1])
        # Neither a partial match nor an unrelated name makes an outsider a caption party.
        for title in ("Index Regarding Ari's Motion to Compel", "Index Regarding Morgan's Motion to Strike"):
            with self.subTest(outsider=title):
                self.refused(self.named_party("Ari's Motion Graphics LLC", title), "802.01(2)(d)")

    def test_caption_names_and_status_colons_are_checked_together(self):
        for label in ("COPY : ", "FILED:", "FOR REVIEW: ", "DRAFT: COPY: "):
            with self.subTest(label=label):
                self.refused(self.named_party("Harbor of Mist", label + "Harbor of Mist's Complaint"), self.KINDS[0][1])
        for name, title in (("Stra\u00dfe and Lake", "COPY: STRASSE and Lake's Complaint"),
                            ("Harbor of Mist", "COPY: Plaintiff Harbor of Mist's Complaint"),
                            ("Bay and Sons", "COPY: Bay and Sons' Complaint"),
                            ("Ivy's Bee's Press", "Ivy's Bee's Press's Complaint")):
            with self.subTest(title=title):
                self.refused(self.two_parties(name, "Ivy", title), self.KINDS[0][1])
        for title in ("Brief Regarding Harbor of Mist's Complaint", "Exhibit A:Harbor of Mist's Complaint",
                      "Reply: Harbor of Mist's Complaint", "Joint Harbor of Mist's Complaint"):
            with self.subTest(reference=title):
                self.assertIn("Smith requests fourteen days.", self.built(self.named_party("Harbor of Mist", title)))

    def test_file_errors_mask_the_number_before_quoting_the_path(self):
        for name in ("\t000-12-9876.json", "\n000-12-9876.json"):
            with self.subTest(name=name):
                result = self.run_script(SCRIPT, str(self.root / name), "-o", str(self.output))
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("9876", result.stderr + result.stdout)
                self.assertIn(".json", result.stderr)
                self.assertFalse(self.output.exists())

    def run_batch_here(self, target, *flags):
        # Keep simulated write failures local to this call. Stage real documents as usual.
        stderr = io.StringIO()
        with mock.patch.object(sys, "path", [str(SCRIPTS), *sys.path]), mock.patch.dict(sys.modules), \
                mock.patch.object(sys, "argv", [str(BATCH), "--out-dir", str(target), *flags]), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(stderr):
            sys.modules.pop("build_filing", None)
            try:
                runpy.run_path(str(BATCH), run_name="__main__")
            except SystemExit as exc:
                return exc.code, stderr.getvalue()
        return 0, stderr.getvalue()

    def test_batch_retries_an_exclusive_name_collision_without_touching_that_file(self):
        target = self.root / "out"
        target.mkdir()
        first = min(ASSETS.glob("*.json")).with_suffix(".docx").name
        occupied = target / (first + ".0123456789abcdef.part")
        occupied.write_bytes(b"Unrelated")
        with mock.patch("secrets.token_hex", side_effect=["0123456789abcdef"] + ["abcdef0123456789"] * 11):
            status, message = self.run_batch_here(target, "--overwrite")
        self.assertEqual(status, 0, message)
        self.kept(occupied, b"Unrelated")
        self.assertEqual(len(list(target.glob("*.docx"))), 11)

    def test_batch_checks_the_write_count_before_reporting_success(self):
        real_open = Path.open
        number = "000-12-9876"
        first = min(ASSETS.glob("*.json")).with_suffix(".docx").name

        def opening(path, mode="r", *args, **kwargs):
            stream = real_open(path, mode, *args, **kwargs)
            if path.parent == target and mode == "xb":
                write = stream.write
                stream.write = lambda data: write(data[:17])
            return stream

        for overwrite in (True, False):
            with self.subTest(overwrite=overwrite):
                target = self.root / f"{number} {overwrite}"
                target.mkdir()
                if overwrite:
                    (target / first).write_bytes(b"Original")
                with mock.patch.object(Path, "open", opening):
                    status, message = self.run_batch_here(target, *(["--overwrite"] if overwrite else []))
                self.assertEqual(status, 2, message)
                self.assertIn(first, message)
                self.assertIn("incomplete write", message)
                self.assertNotIn("9876", message)
                self.assertEqual(list(target.iterdir()), [target / first] if overwrite else [])
                if overwrite:
                    self.kept(target / first, b"Original")


if __name__ == "__main__":
    unittest.main()
