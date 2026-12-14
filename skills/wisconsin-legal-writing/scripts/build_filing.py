#!/usr/bin/env python3
"""
build_filing.py: build a Wisconsin circuit court DOCX for review.
Structural checks do not establish legal correctness or filing readiness.

    python build_filing.py spec.json -o "Motion.docx"
    python build_filing.py spec.json --draft -o "Template.docx"
    python build_filing.py --example > spec.json

Requires python-docx; see the skill's requirements.txt.

Without --draft, the placeholder screen reports matching string values and their
spec paths: nonempty single-line square, angle or curly brackets; two or more
underscores; whole-word TBD, TBA or TK; and whole-word runs of two or more Xs.
Words and X runs are case-insensitive. X masks ending in four visible digits are
allowed, with whitespace, periods or common dash separators between groups.
This exception affects only X detection, not other markers around a mask.
The screen deliberately does not infer missing facts, recognize other placeholder
words, match single Xs or tokens embedded in words, or validate redaction, law or
filing readiness. Empty angle/curly pairs and pairs spanning lines are not matched.
Intentional matches, including bracketed quotations and literal X runs, still need
--draft. Draft content is unchanged.

Protected-information screen. Wis. Stat. s. 801.19(1)(a) names five kinds of protected
information in a circuit court record (social security, employer or taxpayer
identification, financial account, driver license and passport numbers). For an original
document filed in circuit court, s. 801.19(2)(c)1. requires the party to omit it and, when
it is required by law or necessary to the action, to submit it separately on the protected
information form. Without --draft the builder refuses a spec whose text matches one of the
number patterns below, naming the spec path and the category; with --draft it warns.
--protected-info-reviewed builds after the user has confirmed a match is not protected
information. The screen runs before the placeholder screen, and every diagnostic this
script prints replaces the digits of a matched number with #, so a refusal never repeats
the number. The screen is a pattern match on the spec only: it does not see exhibits, does
not recognise every number format, can match numbers that are not protected information,
and is not a redaction or compliance check.

County check. The caption names the venue, s. 802.04(1). Without --draft the county must be
one of the 72 counties listed in Wis. Stat. s. 752.11(1), which also assigns each county's
judicial circuit to a court of appeals district; with --draft a placeholder county is
accepted and any other unknown county is a warning. --district COUNTY prints the district
s. 752.11(1) assigns. The check knows county names only; it does not decide proper venue
or where an appeal is heard.

Complaints and summonses are outside this builder and are refused in every mode. Wis. Stat.
s. 802.04(1) requires a complaint's caption to carry the case classification type and code
number and its title the names and addresses of all the parties, and s. 801.09(1) requires
the summons to identify the court, the trial county, the classification and the parties'
names and addresses. The builder prints the first party on each side and no classification,
which s. 802.04(1) allows only in pleadings other than the complaint. This is a limit of the
tool, recognised from the title's opening words or document_type; it is not a rule about
who may prepare a complaint.

Declarations. A spec is an unsworn declaration when document_type is "declaration", a
declaration object is present, or the title opens with Declaration. The builder then prints
the closing of the form in Wis. Stat. s. 887.015(6) itself, after the body: the sentence "I
declare under penalty of false swearing under the law of Wisconsin that the foregoing is true
and correct." and the line "Signed on the ... day of ..., ..., at ..., ....", from

    "declaration": {"use": "sworn_declaration_substitute",
                    "purpose": "in support of Plaintiff's motion to compel in this action",
                    "signed_on": "2026-11-09", "location": "Anytown",
                    "state_or_country": "Wisconsin", "body_reviewed": true}

A final build needs the full date, the city or other location, and the state or country.
use is the reviewer's statement that a law of this state requires or permits a sworn
declaration here and that the use is not one s. 887.015(4)(b) excludes; naming an excluded
use (deposition, oath_of_office, oath_before_specified_official, recorded_under_706_or_140,
oath_under_853_04) is refused in every mode. purpose names the intended current use in the
reviewer's words, so the statement is tied to one use and not copied to another.

The builder appends one supported closing. It cannot promise the body holds no other one.
body_reviewed: true is the reviewer's statement that the body contains no separate
declaration or execution closing; a final build needs it. A pattern screen backs that
statement up: a block that mentions a penalty of false swearing or perjury, opens a sentence
with "Signed on", "Executed on" or "Dated this", or has the declarant declare, certify,
swear, affirm or verify that something is true is reported as a possible closing and refused
in every mode, until the block is removed or its index is listed in not_closings, the
reviewer's statement that it is a fact and not a closing. The screen can miss other closings
and can match ordinary facts; it does not decide either.

One restriction cannot be overridden. A body block whose raw text contains the complete
generated sentence, including its final period, is refused after case folding and whitespace
normalization even if its index is listed in not_closings. This comparison does not remove
inline formatting or combine blocks. It does not guarantee that the generated document has
no duplicate closing.

Also refused in every mode: a declaration marked as a proposed order, and a declaration
title or object with another document_type. The statute asks for "substantially" its form;
supporting that one form is a limit of this tool, not a ruling that other wording fails.
Every successful declaration build says so: the form was generated from the reviewer's
stated use, date and place, and applicability, exclusion status, the body review and actual
execution were not independently verified.

Motions. Wis. Stat. s. 802.01(2)(d) ends: "The name of the party seeking the order or relief
and a brief description of the type of order or relief sought shall be included in the
caption of every written motion." A spec is a motion when document_type is "motion", a
motion object is present, or the title opens with recognised English motion words
("Plaintiff's Motion ...", "Motion of ...", "Joint Motion ...", "Notice of Motion and
Motion ..."). The builder does not read a motion's title to decide who moves or what is
sought. The reviewer states both, and the builder generates the supported titles:

    "motion": {"movers": ["first_party"], "qualifier": null, "relief": "to Compel Discovery"}

movers lists each party seeking the order or relief by reference: "first_party" or
"second_party", or {"name": ..., "designation": ...} for a person the two-party caption does
not print. qualifier is null or one of a fixed list (amended, renewed, emergency, expedited,
unopposed, stipulated, agreed, joint, ex_parte, supplemental). relief is put after the word
Motion as written. with_notice: true gives "Notice of Motion and Motion". From these the
builder generates "Plaintiff's Motion to Compel Discovery", "Motion of Plaintiff to Compel
Discovery" and the same with the party's name or designation and name. The spec's title
must match a complete candidate generated from the supplied fields. Comparison ignores case,
collapses whitespace and treats a straight apostrophe and U+2019 as equivalent; relief
whitespace is also collapsed. A final build is refused otherwise, listing up to eight
supported candidates, and --draft warns. No mover is listed twice, and joint needs two or
more movers. A designation-only candidate is offered only when every mover is a caption
party and each used designation is unique among the caption's normalized designation
labels. It is never offered for a mover outside the caption, because the two-party caption
does not print that person's name; the name must be in the title. Matching a candidate does
not establish a unique interpretation of the wording or prevent different fields from
generating the same title.

A supplied non-null document_type must be a nonempty string; null or absence leaves
classification unspecified. A final build with an unclassified title recognized as a notice
of motion or of hearing requires the reviewer to identify the document type; s. 802.01(2)(a)
lets a motion be stated in a written notice of its hearing. Refused in every mode: a motion
object or motion title with another document_type, a motion marked as a proposed order,
unknown keys and fields of the wrong type.

This generates one supported title form from the reviewer's statements. It is not a check
of statutory compliance, and other lawful titles are refused as unsupported by the tool.
Unrecognized titles without a motion object or motion document_type do not enter this
check, so reviewers must explicitly classify motions the title recognizer misses. Every build whose title is one of the generated
titles says that party status, completeness, legal adequacy and document classification
remain unverified; a draft let through with a different title gets the warning instead.

Unsigned documents. The builder prints "Electronically signed by <name>" on the signature
line from signature.name; it cannot know whether that person has signed. "unsigned": true in
the signature object requests a blank line in the generated signature block. The builder
keeps the typed name and contact lines and reports the blank line on standard error.
It preserves supplied text elsewhere. The option works for the self-represented and attorney
blocks, with or without --draft. In either block the key, if present, must be true or false.
The builder refuses "unsigned": true together with a full declaration.signed_on date because the
declaration's closing line would then state a day of signing. An unsigned declaration
therefore builds only with --draft. The key records a statement; it does not check who signed
or how a document must be signed.

Geometry reproduced from the reference corpus:
  page 8.5 x 11; L/R margins 1.0"; T/B margins 0.95"
  Century Schoolbook (or Times New Roman) 12 pt body, justified, 1.5 line spacing
  court line with a right tab stop at 9360 twips (6.5")
  full-width underline rule = a single underlined TAB at that same stop
  party designation indented 2160 twips (1.5"); case number 5040 twips (3.5")
  title centered, bold, 14 pt
Appellate briefs and letters are not supported by this caption builder.
"""

import argparse
import difflib
from datetime import date
import io
import itertools
import json
import math
from pathlib import Path
import re
import sys
import unicodedata

try:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
    from docx.shared import Inches, Pt
except ImportError:
    sys.exit("python-docx is required: python -m pip install -r <skill-dir>/requirements.txt")

RIGHT_TAB = Inches(6.5)          # 9360 twips
DESIGNATION_INDENT = Inches(1.5)  # 2160 twips
CASENO_INDENT = Inches(3.5)       # 5040 twips
SIG_INDENT = Inches(3.0)        # pro se block; holds "Electronically signed by <name>" on one line
SIGNATURE_RULE = "_" * 30       # the blank signature line printed when signature.unsigned is true
UNSIGNED_NOTICE = "note: signature.unsigned is true. The generated signature line is blank."
ATTY_INDENT = Inches(2.75)      # attorney block: wider, the firm name and bar line need room
DEFAULT_FONT = "Century Schoolbook"
ALLOWED_FONTS = ("Century Schoolbook", "Times New Roman")
_font = DEFAULT_FONT

DOCTYPES = {
    "motion": "Caption, title, opening relief paragraph, numbered relief, grounds, WHEREFORE, signature.",
    "brief": "Caption, title, INTRODUCTION, BACKGROUND, ARGUMENT with point headings, CONCLUSION, signature.",
    "discovery": "Caption, title, NOW COMES paragraph, section headings, request/ANSWER pairs, signature.",
    "affidavit": "Caption, title, venue block, numbered personal-knowledge paragraphs, jurat.",
    "proposed_order": "Caption, ORDER GRANTING title, recital, IT IS ORDERED that:, ordered items. No signature block.",
    "letter": "No caption. Business letter with a Re: line. Use references/letters.md.",
    "appellate_brief": "White cover, then Rule 809.19(1)(a)-(f) sections in order. Use references/appellate.md.",
}


# ---------------------------------------------------------------- primitives

def _style_run(run, *, size=None, bold=False, underline=False, italic=False):
    run.font.name = _font
    run.font.size = Pt(size) if size else None
    run.bold = bold
    run.underline = underline
    run.italic = italic
    return run


def _para(doc, *, align=None, space_after=0, line_spacing=None,
          first_line_indent=None, left_indent=None, right_indent=None,
          right_tab=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    if align is not None:
        pf.alignment = align
    pf.space_after = Pt(space_after)
    pf.space_before = Pt(0)
    if line_spacing:
        pf.line_spacing = line_spacing
    if first_line_indent is not None:
        pf.first_line_indent = first_line_indent
    if left_indent is not None:
        pf.left_indent = left_indent
    if right_indent is not None:
        pf.right_indent = right_indent
    if right_tab:
        pf.tab_stops.add_tab_stop(RIGHT_TAB, WD_TAB_ALIGNMENT.RIGHT)
    return p


# Emphasis markers use the standard markdown adjacency rule: an opening marker
# must be followed by a non-space, a closing marker preceded by a non-space, and
# neither may sit against a word character. That is what keeps "5 * 3 = 15" and
# the "* * *" statutory omission marker intact while still catching *State v.
# Salinas*. Use \* for a literal asterisk that would otherwise pair up.
_ESCAPE = re.compile(r"\\\*")
_BOLD = re.compile(r"(?<![\w*])\*\*(?=[^\s])(.+?)(?<=[^\s])\*\*(?![\w*])")
_ITAL = re.compile(r"(?<![\w*])\*(?=[^\s*])([^*\n]+?)(?<=[^\s*])\*(?![\w*])")
_SENTINEL = "\x00"


def _emit(p, text, *, size, bold=False, underline=False, italic=False):
    r"""Add TEXT to paragraph P, honouring inline markup.

        *case name*      italic   (Bluebook: case names, signals, id., supra)
        **text**         bold
        ***text***       bold italic (bold and italic nest in either order)
        \*               a literal asterisk

    Bluebook italics are mandatory in this default style, and this markup is the
    only way to get them into the .docx, so write body text with the case names
    already marked: "*State v. Salinas*, 2016 WI 44, ¶ 30, ...".

    There is deliberately NO underline markup. Legal text is full of underscore
    blanks (____ day of ______, (Doc. __:__)) and any underscore syntax would eat
    them. Underlining is applied by block type.

    Unpaired asterisks pass through untouched, so "* * *" for omitted statutory
    text survives, as does "5 * 3". \* forces a literal asterisk anywhere.
    """
    # Park escaped asterisks so no pattern can see them, restore at write time.
    text = _ESCAPE.sub(_SENTINEL, text)

    def write(chunk, *, b, i):
        if not chunk:
            return
        _style_run(p.add_run(chunk.replace(_SENTINEL, "*")), size=size,
                   bold=b, underline=underline, italic=i)

    def walk(chunk, b, i):
        """Split on bold, then italic, recursing so the two nest either way."""
        pos = 0
        for m in _BOLD.finditer(chunk):
            walk_italic(chunk[pos:m.start()], b, i)
            walk(m.group(1), True, i)
            pos = m.end()
        walk_italic(chunk[pos:], b, i)

    def walk_italic(chunk, b, i):
        pos = 0
        for m in _ITAL.finditer(chunk):
            write(chunk[pos:m.start()], b=b, i=i)
            write(m.group(1), b=b, i=True)
            pos = m.end()
        write(chunk[pos:], b=b, i=i)

    walk(text, bold, italic)
    return p


def _rule(doc, size):
    """Full-width underline rule: one underlined TAB to a right stop at 6.5"."""
    p = _para(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, right_tab=True)
    _style_run(p.add_run("\t"), size=size, underline=True)
    return p


def _blank(doc, size):
    p = _para(doc)
    _style_run(p.add_run(""), size=size)
    return p


# ------------------------------------------------------------------ caption

def build_caption(doc, spec, size):
    court = spec.get("court", "CIRCUIT COURT")
    county = spec["county"].upper()
    if not county.endswith("COUNTY"):
        county += " COUNTY"

    p = _para(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, right_tab=True)
    bold = bool(spec.get("bold_court_line"))
    _style_run(p.add_run(f"STATE OF WISCONSIN{' ' * 20}{court}"), size=size, bold=bold)
    _style_run(p.add_run("\t"), size=size, bold=bold)
    _style_run(p.add_run(county), size=size, bold=bold)

    # No branch line. A branch number is docket metadata, not caption text, and
    # it is wrong often enough (reassignment, visiting judges, calendar moves)
    # that printing it adds risk without adding anything the clerk needs.
    # A "branch" key in an older spec is accepted and ignored rather than
    # erroring, so specs written before this change still build.

    _rule(doc, size)
    _blank(doc, size)

    first, second = spec["first_party"], spec["second_party"]

    p = _para(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
    _style_run(p.add_run(first["name"].upper().rstrip(",") + ","), size=size)
    _blank(doc, size)

    p = _para(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
              first_line_indent=DESIGNATION_INDENT)
    _style_run(p.add_run(first["designation"]), size=size)

    p = _para(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
              first_line_indent=CASENO_INDENT)
    _style_run(p.add_run("Case No. " + spec["case_no"]), size=size)

    p = _para(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
    _style_run(p.add_run("v."), size=size)
    _blank(doc, size)

    p = _para(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
    _style_run(p.add_run(second["name"].upper().rstrip(",") + ","), size=size)
    _blank(doc, size)

    p = _para(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
              first_line_indent=DESIGNATION_INDENT)
    _style_run(p.add_run(second["designation"]), size=size)

    _rule(doc, size)

    p = _para(doc, align=WD_ALIGN_PARAGRAPH.CENTER)
    _style_run(p.add_run(""), size=size)

    p = _para(doc, align=WD_ALIGN_PARAGRAPH.CENTER)
    _emit(p, spec["title"].upper(), size=size + 2, bold=True)

    _rule(doc, size)
    _blank(doc, size)


# --------------------------------------------------------------------- body

def build_body(doc, blocks, size, spacing):
    for b in blocks:
        kind = b.get("type", "p")
        text = b.get("text", "")

        if kind == "p":
            p = _para(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, line_spacing=spacing)
            _emit(p, text, size=size)

        elif kind == "h1":                       # centered bold underlined caps
            p = _para(doc, align=WD_ALIGN_PARAGRAPH.CENTER, line_spacing=spacing,
                      space_after=6)
            _emit(p, text.upper(), size=size, bold=True, underline=True)

        elif kind == "h2":                       # flush left bold proposition
            # Deliberately LEFT, not JUSTIFY: these headings are full sentences and
            # often wrap, and justification stretches the inter-word spacing on the
            # lines the reader looks at hardest.
            p = _para(doc, align=WD_ALIGN_PARAGRAPH.LEFT, line_spacing=spacing,
                      space_after=6)
            _emit(p, text, size=size, bold=True)

        elif kind == "h3":
            p = _para(doc, align=WD_ALIGN_PARAGRAPH.LEFT, line_spacing=spacing,
                      space_after=6, left_indent=Inches(0.5))
            _emit(p, text, size=size, bold=True)

        elif kind == "num":                      # numbered relief / fact paragraph
            p = _para(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, line_spacing=spacing,
                      left_indent=Inches(0.5), first_line_indent=Inches(-0.5))
            _emit(p, text, size=size)

        elif kind == "quote":                    # block quote
            # 1.15 is the floor Rule 809.19(8)(b) sets for a proportional serif
            # brief; using it in circuit court too keeps one habit.
            p = _para(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, line_spacing=1.15,
                      left_indent=Inches(0.5), right_indent=Inches(0.5),
                      space_after=10)
            _emit(p, text, size=size - 1)

        elif kind == "answer":                   # discovery answer, tab-indented
            p = _para(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, line_spacing=spacing,
                      first_line_indent=DESIGNATION_INDENT)
            label, colon, rest = text.partition(":")
            if colon and (not rest or rest[0].isspace()) and "*" not in label:
                _style_run(p.add_run(label + ":"), size=size, bold=True)
                _emit(p, rest, size=size)
            else:
                # No leading label: no colon, a colon inside a time such as 8:30, or emphasis marks before
                # it. Print the supplied words as they are; adding a colon or bolding to the colon changed them.
                _emit(p, text, size=size)

        elif kind == "ordered":                  # proposed order item
            p = _para(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, line_spacing=spacing,
                      left_indent=Inches(0.5), space_after=10)
            _emit(p, text, size=size)

        elif kind == "blank":
            _blank(doc, size)

        else:
            raise ValueError(f"unknown block type: {_shown(kind)}")

        if kind in ("h1", "h2", "h3"):
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.keep_together = True
        if kind in ("p", "h2", "h3", "num", "answer"):
            blank = _blank(doc, size)
            if kind in ("h2", "h3"):
                blank.paragraph_format.keep_with_next = True


# ---------------------------------------------------------------- signature

def _spacer(header, *, inches):
    """Put exactly INCHES of blank vertical space in a header, to clear an area on page 1.

    One empty paragraph whose line height is fixed with an exact line rule. An
    earlier version stacked line breaks in a 12 pt run, assuming 1/6 inch per line;
    the real height depends on the renderer's line metrics for the font, so Word
    drew the proposed order's 2.5 inch spacer about half an inch too tall (body text
    at 3.5 inches instead of 3) and other viewers drew it taller still. A fixed line
    height is honoured as written.
    """
    para = header.paragraphs[0] if header.paragraphs else header.add_paragraph()
    fmt = para.paragraph_format
    fmt.space_after = Pt(0)
    fmt.space_before = Pt(0)
    fmt.line_spacing = Inches(inches)
    fmt.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    run = para.add_run()
    run.font.size = Pt(12)
    return para


def _keep_together(paragraphs):
    """Stop a signature block from splitting across a page break."""
    for p in paragraphs[:-1]:
        p.paragraph_format.keep_with_next = True
    for p in paragraphs:
        p.paragraph_format.keep_together = True


def build_signature(doc, sig, size):
    if not sig:
        return
    style = sig.get("style", "pro_se")
    start = len(doc.paragraphs)

    if style == "pro_se":
        # (text, italic). The "Electronically signed by <name>" line is ITALIC:
        # it stands in for the handwritten signature. The typed name under it is
        # roman. Both the pro se and the firm documents in the corpus do this.
        lines = []
        if sig.get("name"):
            if sig.get("unsigned") is True:
                lines.append((SIGNATURE_RULE, False))
            else:
                lines.append(("Electronically signed by " + sig["name"], True))
            lines.append((sig["name"], False))
        for key in ("role", "address", "phone", "email"):
            if sig.get(key):
                lines.append((sig[key], False))

        _blank(doc, size)
        first = True
        for line, italic in lines:
            p = _para(doc, left_indent=SIG_INDENT)
            if first and sig.get("date"):
                pf = p.paragraph_format
                pf.left_indent = Inches(0)
                pf.tab_stops.add_tab_stop(SIG_INDENT, WD_TAB_ALIGNMENT.LEFT)
                _style_run(p.add_run("Dated: " + sig["date"] + "\t"), size=size)
            _style_run(p.add_run(line), size=size, italic=italic)
            first = False

    elif style == "attorney":
        # Right half of the page, same as the pro se block. The date line sits
        # flush left on the first line and tabs across to "Respectfully submitted,".
        indent = Inches(sig["indent"]) if sig.get("indent") else ATTY_INDENT

        def right(text, bold=False, first=False, italic=False):
            if first:
                date = sig.get("date") or ("Dated this ____ day of __________, "
                                           + str(sig.get("year", "20__")) + ".")
                date_paragraph = _para(doc)
                _style_run(date_paragraph.add_run(date), size=size)
            p = _para(doc)
            pf = p.paragraph_format
            pf.left_indent = indent
            _style_run(p.add_run(text), size=size, bold=bold, italic=italic)
            return p

        def gap():
            p = _para(doc)
            p.paragraph_format.left_indent = indent
            _style_run(p.add_run(""), size=size)

        _blank(doc, size)
        right("Respectfully submitted,", first=True)
        gap()
        right(sig["firm"].upper(), bold=True)
        if sig.get("dba"):
            right(sig["dba"])
        gap()
        if sig.get("unsigned") is True:
            right(SIGNATURE_RULE)
        else:
            # Italic: this line stands in for the handwritten signature.
            right("Electronically signed by " + sig["name"], italic=True)
        right(sig["name"], bold=True)
        right("State Bar No. " + sig["bar_no"])
        right(sig["for_party"])
        gap()
        for key in ("address", "city_state_zip", "phone", "email"):
            if sig.get(key):
                right(sig[key])

    else:
        raise ValueError(f"unknown signature style: {_shown(style)}")

    _keep_together(doc.paragraphs[start:])


# --------------------------------------------------------------------- main

# Wis. Stat. s. 752.11(1)(a)-(d): the court of appeals districts and the counties whose
# judicial circuits each consists of. Read 2026-11-09; 72 counties.
COURT_OF_APPEALS_DISTRICTS = {
    "I": ("Milwaukee",),
    "II": ("Kenosha", "Racine", "Walworth", "Waukesha", "Washington", "Ozaukee", "Sheboygan", "Manitowoc",
           "Fond du Lac", "Green Lake", "Winnebago", "Calumet"),
    "III": ("Door", "Kewaunee", "Brown", "Oconto", "Marinette", "Forest", "Florence", "Outagamie", "Menominee",
            "Shawano", "Langlade", "Marathon", "Lincoln", "Oneida", "Vilas", "Taylor", "Price", "Iron", "Ashland",
            "Bayfield", "Sawyer", "Rusk", "Chippewa", "Eau Claire", "Trempealeau", "Buffalo", "Pepin", "Dunn",
            "Pierce", "St. Croix", "Barron", "Polk", "Burnett", "Washburn", "Douglas"),
    "IV": ("Rock", "Green", "Jefferson", "Dodge", "Dane", "Lafayette", "Iowa", "Grant", "Richland", "Crawford",
           "Sauk", "Columbia", "Marquette", "Waushara", "Waupaca", "Portage", "Wood", "Adams", "Juneau", "Jackson",
           "Clark", "Monroe", "Vernon", "La Crosse"),
}


def _county_key(name):
    key = re.sub(r"\s+county\s*$", "", name.strip(), flags=re.IGNORECASE)
    key = re.sub(r"^(?:saint|st\.?)\s+", "st ", key, flags=re.IGNORECASE)
    return re.sub(r"[\s.]+", " ", key).strip().lower()


_COUNTY_DISTRICT = {_county_key(county): (county, district)
                    for district, counties in COURT_OF_APPEALS_DISTRICTS.items() for county in counties}


def district_for(county):
    """Return (county name, district) under s. 752.11(1), or None for a name not listed there."""
    return _COUNTY_DISTRICT.get(_county_key(county)) if isinstance(county, str) else None


REQUIRED_TOP = ("county", "case_no", "title", "first_party", "second_party")

# Every key the builder reads. A key outside these lists used to be ignored without a word, so a
# mistyped "text" dropped a paragraph and a mistyped "unsigned" printed the electronic signature
# line. "branch" is accepted and ignored, as build_caption explains. "metadata" is the one free-form
# holder: the builder never prints it, and the placeholder and protected-number screens still read it.
_TOP_KEYS = ("county", "court", "case_no", "title", "first_party", "second_party", "body", "signature",
             "document_type", "motion", "declaration", "proposed_order", "signature_in_body", "appellate",
             "font", "bold_court_line", "line_spacing", "stamp_clearance", "branch", "metadata")
_PARTY_KEYS = ("name", "designation")
_BLOCK_KEYS = ("type", "text")
_SIGNATURE_KEYS = {
    "pro_se": ("style", "unsigned", "date", "name", "role", "address", "phone", "email"),
    "attorney": ("style", "unsigned", "date", "year", "indent", "firm", "dba", "name", "bar_no", "for_party",
                 "address", "city_state_zip", "phone", "email"),
}
_KEY_HINTS = {
    ("the spec", "unsigned"): "\"unsigned\" belongs inside the signature object.",
    ("signature (pro_se style)", "city_state_zip"): "A pro_se block prints one \"address\" line; put the city, state "
                                                    "and ZIP in it.",
}


def _unknown_keys(found, known, where):
    """Refuse a key the builder would otherwise ignore. The key is named; its value is never printed."""
    unknown = [key for key in found if key not in known]
    if not unknown:
        return
    notes = []
    for key in unknown:
        hint = _KEY_HINTS.get((where, key))
        close = difflib.get_close_matches(key.strip().casefold(), known, n=1)
        if hint:
            notes.append(hint)
        elif close:
            notes.append(f"Did you mean \"{close[0]}\" in place of {_shown(key)}?")
    raise ValueError(f"{where} has unknown key(s): " + ", ".join(_shown(key) for key in unknown)
                     + ". Known keys: " + ", ".join(known) + ". " + " ".join(notes + [
                         "An unknown key is refused because ignoring it can drop text or change the signature line."]))


def _no_repeated_keys(pairs):
    found = {}
    for key, value in pairs:
        if key in found:
            raise ValueError(f"the spec repeats the key {_shown(key)} inside one object. JSON keeps only the last "
                             "of two values, so one of them would be lost without notice. Keep one.")
        found[key] = value
    return found


def load_spec(path):
    """Read a spec file. A key repeated inside one object is refused at any depth."""
    with open(path, encoding="utf-8-sig") as handle:
        return json.load(handle, object_pairs_hook=_no_repeated_keys)


_PLACEHOLDER = re.compile(
    r"\[[^\]\n]+\]|_{2,}|<[^<>\r\n]+>|\{[^{}\r\n]+\}|"
    r"\b(?:TBD|TBA|TK)\b|(?P<x_run>\bX{2,}\b)",
    re.IGNORECASE,
)
_NUMBER_MASK = re.compile(
    r"(?<!\w)[Xx]+(?:[\s.\-\u2010-\u2015\u2212]+[Xx]+)*"
    r"[\s.\-\u2010-\u2015\u2212]*[0-9]{4}(?!\w)"
)


def _strings(value, path=""):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str) and key.isidentifier():
                child = f"{path}.{key}" if path else key
            else:
                child = f"{path}[{json.dumps(_masked(key))}]"
            yield from _strings(item, child)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _strings(item, f"{path}[{index}]")


def _placeholders(spec):
    for path, value in _strings(spec):
        masks = [match.span() for match in _NUMBER_MASK.finditer(value)]
        for match in _PLACEHOLDER.finditer(value):
            if match.lastgroup == "x_run" and any(
                start <= match.start() and match.end() <= end for start, end in masks
            ):
                continue
            yield f"{_redact(path)}: {json.dumps(_redact(match.group()), ensure_ascii=False)}"


# Wis. Stat. s. 801.19(1)(a): the five kinds of protected information. Each pattern's last
# group (or whole match) is the number; keyword patterns look at most 40 characters ahead
# on the same line. Dates and telephone numbers are not account or license numbers.
_PI_GAP = r"[^\n]{0,40}?"
_PI_NOT_DATE_OR_PHONE = r"(?!\d{4}-\d{2}-\d{2}(?!\d))(?!\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d))"
_PROTECTED = (
    ("social security number", re.compile(r"(?<![\w-])\d{3}-\d{2}-\d{4}(?![\w-])")),
    ("social security number", re.compile(
        r"(?:social\s+security|\bSSN\b|\bSS\s*#)" + _PI_GAP + r"(?<!\d)(\d{3}[ .-]?\d{2}[ .-]?\d{4})(?!\d)", re.IGNORECASE)),
    ("social security number", re.compile(r"(?<![\w.-])\d{3} \d{2} \d{4}(?![\w.-])")),
    ("employer or taxpayer identification number", re.compile(r"(?<![\w-])\d{2}-\d{7}(?![\w-])")),
    ("employer or taxpayer identification number", re.compile(
        r"(?:\bF?EIN\b|\bI?TIN\b|taxpayer\s+identification|employer\s+identification|\btax\s+id\b)"
        + _PI_GAP + r"(?<!\d)(\d{9})(?!\d)", re.IGNORECASE)),
    ("financial account number", re.compile(
        r"(?:account|\bacct\b|routing|\bIBAN\b|credit\s+card|debit\s+card|card\s+(?:no|number)|loan\s+(?:no|number))"
        + _PI_GAP + r"(?<!\w)" + _PI_NOT_DATE_OR_PHONE + r"((?:\d[ -]?){7,18}\d)(?!\w)", re.IGNORECASE)),
    ("financial account number", re.compile(
        r"(?i:account|\bacct\b|\bIBAN\b)" + _PI_GAP + r"(?<!\w)((?=[A-Z0-9]*\d{4})[A-Z]{2}\d{2}[A-Z0-9]{10,30})(?!\w)")),
    ("driver license number", re.compile(
        r"(?:driver'?s?\s+licen[sc]e|operator'?s?\s+licen[sc]e|\bDL\s*(?:no|number|#))"
        + _PI_GAP + r"(?<!\w)" + _PI_NOT_DATE_OR_PHONE
        + r"((?=[A-Za-z0-9-]*\d{4})[A-Za-z]?\d[A-Za-z0-9-]{5,19})(?![\w-])", re.IGNORECASE)),
    ("passport number", re.compile(
        r"passport" + _PI_GAP + r"(?<!\w)" + _PI_NOT_DATE_OR_PHONE
        + r"((?=[A-Za-z0-9]*\d{4})[A-Za-z0-9]{6,9})(?!\w)", re.IGNORECASE)),
)
_CARD = re.compile(r"(?<![\w-])(?:\d[ -]?){12,18}\d(?![\w-])")
_PROTECTED_MESSAGE = (
    "possible protected information. For an original document filed in circuit court, Wis. Stat. "
    "s. 801.19(2)(c)1. requires the party to omit protected information (a social security "
    "number, an employer or taxpayer identification number, a financial account number, a "
    "driver license number, a passport number) and, when it is required by law or necessary to "
    "the action, to submit it separately on the protected information form. Remove or mask each "
    "item below, or build with --protected-info-reviewed after confirming a match is not "
    "protected information. This is a pattern screen of the spec only; it does not review "
    "exhibits and is not a redaction check:\n")


def _masked(value):
    """The same value with every protected-number match masked, inside nested lists and objects too."""
    if isinstance(value, str):
        return _redact(value)
    if isinstance(value, dict):
        return {_masked(key): _masked(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_masked(item) for item in value]
    return value


def _shown(value):
    """A key or value quoted for a message. It is masked before it is quoted: quoting first turns a
    leading tab into the letters backslash-t, which then touch the first digit and hide it from the screen."""
    return _redact(repr(_masked(value)))


def _redact(text):
    """Replace the digits of every protected-number match with # so no diagnostic repeats one."""
    spans = [match.span(match.lastindex or 0) for _, pattern in _PROTECTED for match in pattern.finditer(text)]
    spans += [match.span() for match in _CARD.finditer(text) if _luhn(re.sub(r"\D", "", match.group()))]
    chars = list(text)
    for start, end in spans:
        for index in range(start, end):
            if chars[index].isalnum():
                chars[index] = "#"
    return "".join(chars)


def _error_text(exc):
    """Mask raw paths before their quoted form can hide a number behind a backslash escape."""
    message = str(exc)
    if isinstance(exc, OSError):
        for path in (exc.filename, exc.filename2):
            if isinstance(path, str):
                message = message.replace(repr(path), repr(_redact(path)))
    return _redact(message)


def _luhn(digits):
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char)
        if index % 2:
            value = value * 2 - 9 if value > 4 else value * 2
        total += value
    return total % 10 == 0


def _protected(spec):
    """Yield 'path: category' for number patterns of s. 801.19(1)(a); never the number."""
    for path, value in _strings(spec):
        seen = set()
        hits = []
        for category, pattern in _PROTECTED:
            for match in pattern.finditer(value):
                hits.append((match.span(match.lastindex or 0), category))
        for match in _CARD.finditer(value):
            if _luhn(re.sub(r"\D", "", match.group())):
                hits.append((match.span(), "financial account number"))
        for (start, end), category in sorted(hits):
            if any(start < other_end and other_start < end for other_start, other_end in seen):
                continue
            seen.add((start, end))
            yield f"{_redact(path)}: {category} pattern ({end - start} characters, not shown)"


# Titles that open as a complaint or summons, after an optional party possessive and any
# number of qualifiers: "Complaint", "Plaintiff's Fourth Amended Complaint", "Summons and Complaint".
_TITLE_QUALIFIER = (r"(?:verified|amended|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|\d+(?:st|nd|rd|th)|"
                    r"supplemental|class\s+action|third[- ]party|corrected|restated|proposed|consolidated)")
_COMPLAINT_TITLE = re.compile(r"^\W*(?:" + _TITLE_QUALIFIER + r"\s+)*(?:summons|complaint)\b", re.IGNORECASE)
_POSSESSIVE = re.compile(r"(?:'s|s'|\u2019s|s\u2019)$", re.IGNORECASE)
_DOCUMENT_WORD = re.compile(r"^(?:answer|motion|brief|response|reply|opposition|notice|order|memorandum|declaration|"
                            r"affidavit|objection|stipulation|to|in|of|for|and)$", re.IGNORECASE)


# Words that introduce a reference to a party's document: "Sur-Reply Opposing Plaintiff's Motion to
# Compel", "Exhibit A: Defendant's Complaint". They count only in front of a party named in the
# caption. Inside any other name they mean nothing, so "Citizens Against Noise's Complaint" and
# "Exhibit Works LLC's Complaint" are still read as complaints.
_REFERENCE_WORD = re.compile(r"^(?:regarding|concerning|opposing|supporting|addressing|against|about|re|exhibits?|"
                             r"sur-?reply)$", re.IGNORECASE)


def _bare(word):
    """A title word folded for comparison: lower case, straight apostrophe, no punctuation at its edges."""
    return word.replace("\u2019", "'").casefold().strip(".,:;")


def _without_possessive(bare):
    """ "inc.'s" gives "inc": the full stop of an abbreviation goes with the possessive."""
    if bare.endswith("'s"):
        return bare[:-2].strip(".,:;")
    return bare[:-1].strip(".,:;") if bare.endswith("s'") else bare


def _inside_caption_names(bares, references, openings):
    """Positions of the words inside a party's name from the caption, and of the possessive that ends it.

    Match a name only at the supplied positions, in full and ending in the possessive. A title that
    merely shares its first word with a party ("Brief Regarding ..." beside Brief River LLC) spells
    out no name, and a longer name is not cut short by a shorter party that opens the same way.
    """
    inside, ends = set(), set()
    for start in openings:
        for name in references:
            end = start + len(name) - 1
            if (end < len(bares) and _POSSESSIVE.search(bares[end]) and tuple(bares[start:end]) == name[:-1]
                    and _without_possessive(bares[end]) == name[-1]):
                inside.update(range(start, end))
                ends.add(end)
    return inside, ends


def _colon_spacing(text):
    """Compare 'COPY : Smith' and 'COPY:Smith' as 'COPY: Smith' without editing the printed title."""
    return ": ".join(part.strip() for part in text.split(":")) if ":" in text else text


def _caption_references(parties):
    """Each way a party in the caption can be named, as word tuples: name, designation, designation and name."""
    found = set()
    for name, designation in parties:
        named = tuple(word for word in map(_bare, _colon_spacing(name).split()) if word)
        role = tuple(word for word in map(_bare, _colon_spacing(designation).split()) if word)
        found.update(words for words in (named, role, role + named) if words)
    return found


def _introduces_a_reference(phrase, references):
    """True when the words before a possessive end in a party from the caption and the words in front
    of that party hold a reference word: "sur-reply opposing" + "plaintiff"."""
    for size in range(len(phrase) - 1, 0, -1):
        if phrase[-size:] in references:
            return any(_REFERENCE_WORD.match(word) for word in phrase[:-size])
    return False


def _title_opens_as(title, pattern, parties=()):
    """True when the title opens with the pattern, directly or after a party possessive.

    The words before a possessive are read as a name. Three things are exact, because they are
    compared with the caption, punctuation aside:
      * a party in the caption is followed to the end of its name, whatever words it holds;
      * a party in the caption followed by words that are not this kind of document owns some other
        document, so "Defendant's Appendix Accompanying Plaintiff's Motion" is not a motion;
      * a reference word counts only in front of a party in the caption.
    Any other name is read to its possessive, so a status word in front of it ("CONFIDENTIAL:
    Plaintiff's Complaint") does not end the search. A possessive that is not followed by the
    document word is read through when it opens a name where one can begin, at the start of the
    title or straight after a colon, with no reference word before it: "Riley's Market LLC's
    Complaint", "CONFIDENTIAL: Riley's Market LLC's Complaint". Anywhere else it decides, as it
    always has: "Exhibit A: Baker's Dozen LLC's Complaint" and "Excerpts From Baker's Dozen LLC's
    Complaint" are not read as complaints.
    A document word ends the search, unless the title spells out in full a party's name from the
    caption that holds it, beginning at the start of the title or straight after a colon.
    """
    title = _colon_spacing(title)
    # The 'for' in a leading review label is not the 'for' in a reference title.
    title = re.sub(r"^for\s+review:\s*", "", title, flags=re.IGNORECASE)
    references = _caption_references(parties)
    words = title.split()
    tokens = [(position, _bare(word)) for position, word in enumerate(words)]
    tokens = [(position, bare) for position, bare in tokens if bare]
    bares = [bare for _, bare in tokens]
    # A name can begin at the start of the title or straight after a colon: "CONFIDENTIAL:", "Exhibit A:".
    openings = {0} | {count + 1 for count, (position, bare) in enumerate(tokens)
                      if words[position].rstrip(".,;").endswith(":") and not _POSSESSIVE.search(bare)}
    inside, ends = _inside_caption_names(bares, references, openings)
    # A reference can mention a whole caption name without a colon. In "Index Regarding
    # Ari's Motion Graphics LLC's Notice", the first possessive does not introduce a motion.
    # Skip only internal possessives here. Do not add positions where a direct title can start.
    for i, word in enumerate(bares):
        if _REFERENCE_WORD.match(word):
            mentioned, _ = _inside_caption_names(bares, references, range(i + 1, len(bares)))
            inside.update(j for j in mentioned if _POSSESSIVE.search(bares[j]))
            break
    # A document word can itself be part of the name, including at the very start
    # ("Motion Graphics LLC's Notice") or after a possessive ("Ari's Motion Graphics").
    if 0 not in inside and 0 not in ends and pattern.search(title):
        return True
    if _opens_after_parties(title, pattern, parties, references, {tokens[i][0] for i in inside}):
        return True
    seen = []
    for count, (position, bare) in enumerate(tokens):
        if position >= 6 and count not in inside and count not in ends:
            break  # a name is not looked for past the sixth word, unless the caption shows the name runs on
        if count in inside:
            seen.append(bare)
            continue
        if not _POSSESSIVE.search(bare):
            if _DOCUMENT_WORD.match(bare):
                return False
            seen.append(bare)
            continue
        phrase = tuple(seen + [_without_possessive(bare)])
        if pattern.search(" ".join(words[position + 1:])):
            return phrase in references or not _introduces_a_reference(phrase, references)
        # This possessive is not followed by the document word. Read on only where that is safe.
        following = bares[count + 1] if count + 1 < len(bares) else ""
        if phrase in references or any(phrase[-size:] in references for size in range(1, len(phrase))):
            if not (following and _POSSESSIVE.search(following)):
                return False  # a caption party's other document: "Defendant's Appendix Accompanying ..."
        elif count not in openings or any(_REFERENCE_WORD.match(earlier) for earlier in seen):
            return False  # it decides, unless it opens a name where one can begin and no reference word comes first
        seen.append(bare)
    return False


def _fold(text):
    return " ".join(text.replace("\u2019", "'").split()).casefold()


def _parties(spec):
    """(name, designation) for each side whose fields are usable strings."""
    found = []
    for side in ("first_party", "second_party"):
        party = spec.get(side)
        if isinstance(party, dict) and all(isinstance(party.get(key), str) and party[key].strip() for key in ("name", "designation")):
            found.append((party["name"], party["designation"]))
    return found


_TITLE_STOP = re.compile(r"^(?:answer|motion|brief|response|reply|opposition|notice|order|memorandum|declaration|"
                         r"affidavit|objection|stipulation|to|in|for)$", re.IGNORECASE)



def _opens_after_parties(title, pattern, parties, references, inside):
    """A second recognizer, used in addition to _title_opens_as and never instead of it.

    It follows joined possessives ("Plaintiff's and Defendant's Joint ...") and a possessive phrase
    containing "of" or "and" when that phrase is a party's name in the spec, so "State of Anystate's
    Motion" opens as a motion for that party and "Withdrawal of Plaintiff's Motion" does not.
    """
    names = {_fold(text) for name, designation in parties for text in (name, designation, f"{designation} {name}")}
    words = title.split()
    start = index = 0
    while index < len(words) and index - start < 10:
        word = words[index].strip(".,:;")
        if _TITLE_STOP.match(word):
            return False
        index += 1
        if index - 1 in inside or not _POSSESSIVE.search(word):
            continue
        phrase = _POSSESSIVE.sub("", " ".join(words[start:index]).rstrip(".,:;"))
        if re.search(r"(?:^|\s)(?:of|and|&)(?:\s|$)", phrase, re.IGNORECASE) and _fold(phrase) not in names:
            return False
        if pattern.search(" ".join(words[index:])):
            spoken = [_bare(entry) for entry in words[start:index]]
            return not _introduces_a_reference(tuple(spoken[:-1] + [_without_possessive(spoken[-1])]), references)
        if index < len(words) and words[index].strip(",").lower() in ("and", "&"):
            index += 1
            start = index
            continue
        return False
    return False


# Names with a meaning to the builder or printed by --doctypes. Any other document_type string stays
# allowed: a notice, a response or a stipulation is told apart from a motion that way.
_NAMED_TYPES = ("motion", "brief", "discovery", "affidavit", "declaration", "proposed_order", "letter",
                "appellate_brief")


_ORDER_TYPES = ("proposed_order", "order")


def _folded_type(spec):
    typed = spec.get("document_type")
    return typed.strip().casefold() if isinstance(typed, str) else None


def _named_type(spec):
    """The listed name a declared type spells, whatever stands between or around its letters.

    Only letters and digits are compared, after compatibility forms such as fullwidth letters are
    folded: "Proposed-Order", "proposed order", "proposed.order" and "ProposedOrder" all name
    "proposed_order". No list of dashes is kept, so a dash this code has not heard of is covered
    too. Any other type comes back as it was given, trimmed and in lower case.
    """
    folded = _folded_type(spec)
    if not folded:
        return folded
    compatible = unicodedata.normalize("NFKC", folded).casefold()
    letters = "".join(character for character in compatible if character.isalnum())
    for name in _NAMED_TYPES + _ORDER_TYPES:
        if letters == name.replace("_", ""):
            return name
    return folded


def _is_complaint_or_summons(spec):
    """A declared type or either title check can trigger the refusal."""
    title = spec.get("title") if isinstance(spec.get("title"), str) else ""
    return _folded_type(spec) in ("complaint", "summons") or _title_opens_as(title, _COMPLAINT_TITLE, _parties(spec))


# Written motions, Wis. Stat. s. 802.01(2)(d); see the module docstring. Nothing below reads a motion's
# title to decide who moves or what is sought: the titles are generated from the fields and compared whole.
_MOTION_TITLE = re.compile(
    r"^\W*(?:(?:" + _TITLE_QUALIFIER + r"|joint|stipulated|agreed|unopposed|renewed|emergency|expedited|ex\s+parte|omnibus|"
    r"combined)\s+)*(?:notice\s+of\s+motion\s+and\s+)?motions?\b", re.IGNORECASE)
_NOTICE_TITLE = re.compile(r"^\W*notice\s+of\s+(?:motion|hearing)\b", re.IGNORECASE)
MOTION_QUALIFIERS = {"amended": "Amended", "renewed": "Renewed", "emergency": "Emergency", "expedited": "Expedited",
                     "unopposed": "Unopposed", "stipulated": "Stipulated", "agreed": "Agreed", "joint": "Joint",
                     "ex_parte": "Ex Parte", "supplemental": "Supplemental"}
_MOTION_KEYS = ("movers", "qualifier", "relief", "with_notice")
_MOTION_RULE = ("Wis. Stat. s. 802.01(2)(d) requires the caption of every written motion to include the name of the party "
                "seeking the order or relief and a brief description of the type of order or relief sought. ")
_MOTION_EXAMPLE = "{\"movers\": [\"first_party\"], \"qualifier\": null, \"relief\": \"to Compel Discovery\"}"
MOTION_NOTICE = ("The title is one supported motion title generated from the reviewer's party references, qualifier and "
                 "relief description. This is not a check of statutory compliance; party status, completeness, legal "
                 "adequacy and document classification remain unverified.")


def _opens(spec, pattern):
    return _title_opens_as(spec["title"], pattern, _parties(spec))


def _series(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _possessives(phrase):
    return [phrase + "'s"] + ([phrase + "'"] if phrase[-1:] in "sS" else [])


def _motion_titles(spec, given):
    """(supported titles, problems) for a type-checked motion object. Titles are generated, never parsed."""
    problems, movers, seen = [], [], set()
    caption = {side: (spec[side]["name"].strip(), spec[side]["designation"].strip()) for side in ("first_party", "second_party")}
    caption_names = {_fold(name) for name, _ in caption.values()}
    for entry in given.get("movers", []):
        if isinstance(entry, str):
            if entry not in caption:
                problems.append(f"motion.movers: {_shown(entry)} is not \"first_party\" or \"second_party\"; give a person "
                                "the caption does not print as {\"name\": ..., \"designation\": ...}")
                continue
            key, (name, designation) = entry, caption[entry]
        else:
            name, designation = entry["name"].strip(), (entry.get("designation") or "").strip() or None
            key = ("outside", _fold(name))
            if not name:
                problems.append("motion.movers: a mover outside the caption needs a name")
                continue
            if _fold(name) in caption_names:
                problems.append(f"motion.movers: {_shown(name)} is a party in the caption; refer to that party as "
                                "\"first_party\" or \"second_party\"")
                continue
        if key in seen:
            problems.append(f"motion.movers lists {_shown(name)} twice; list each party seeking the order or relief once")
            continue
        seen.add(key)
        movers.append((name, designation))
    if not given.get("movers"):
        problems.append("motion.movers must list each party seeking the order or relief, for example [\"first_party\"]")
    relief = " ".join(given.get("relief", "").split())
    if not re.search(r"\w", relief):
        problems.append("motion.relief must briefly describe the type of order or relief sought, for example \"to Compel "
                        "Discovery\"")
    qualifier = given.get("qualifier")
    if qualifier == "joint" and len(movers) < 2:
        problems.append("motion.qualifier is \"joint\" but motion.movers lists fewer than two distinct movers; consent or "
                        "stipulation does not by itself make someone a mover")
    if problems:
        return [], problems
    # A designation alone is offered only when every mover is a caption party, whose name the caption prints, and
    # each used designation is unique among the caption's normalized designation labels.
    outside = any(isinstance(key, tuple) for key in seen)
    designations = [_fold(designation) for _, designation in caption.values()]
    styles = []
    if all(designation for _, designation in movers):
        if not outside and all(designations.count(_fold(designation)) == 1 for _, designation in movers):
            styles.append([designation for _, designation in movers])
        styles.append([f"{designation} {name}" for name, designation in movers])
    styles.append([name for name, _ in movers])
    word = ((MOTION_QUALIFIERS[qualifier] + " ") if qualifier else "") + (
        "Notice of Motion and Motion" if given.get("with_notice") else "Motion")
    titles = []
    for phrases in styles:
        for combination in itertools.product(*[_possessives(phrase) for phrase in phrases]):
            titles.append(f"{_series(list(combination))} {word} {relief}")
        titles.append(f"{word} of {_series(phrases)} {relief}")
    return titles, problems


def _check_motion(spec, *, draft=False, quiet=False):
    """Hold a motion's title to the titles generated from the reviewer's motion object.

    Returns None for a document that is not treated as a motion, True for a motion whose title is one of
    the generated titles, and False for a draft that was allowed through with problems.
    """
    title, typed, given = spec["title"], spec.get("document_type"), spec.get("motion")
    opens = _opens(spec, _MOTION_TITLE)
    problems = []
    if typed is None and given is None and not opens:
        if not _opens(spec, _NOTICE_TITLE):
            return None
        problems.append(
            "the title opens as a notice of motion or of hearing, and document_type does not say whether this document "
            "is the written motion. Under s. 802.01(2)(a) a motion may be stated in a written notice of its hearing. Set "
            "document_type to \"motion\" and add the motion object if it is; set document_type to another type, for "
            "example \"notice\", if it is a separate notice")
    elif typed != "motion" and given is None and not opens:
        return None
    elif typed is not None and typed != "motion":
        raise ValueError(
            "contradictory spec: " + ("a motion object is given" if given is not None else "the title opens as a motion")
            + f" but document_type is {_shown(typed)}. Set document_type to \"motion\", or change the title and remove "
              "the motion object if this is another document.")
    elif spec.get("proposed_order"):
        raise ValueError("contradictory spec: a motion cannot be a proposed order. Build the motion and the proposed order "
                         "as separate documents.")
    elif given is None:
        problems.append("a written motion needs a motion object, for example " + _MOTION_EXAMPLE)
    else:
        if not isinstance(given, dict):
            raise ValueError("motion must be an object")
        unknown = sorted(set(given) - set(_MOTION_KEYS))
        if unknown:
            raise ValueError("motion has unknown key(s): " + ", ".join(_shown(key) for key in unknown)
                             + ". Known keys: " + ", ".join(_MOTION_KEYS))
        if "movers" in given:
            listed = given["movers"]
            if not isinstance(listed, list) or not all(
                    isinstance(entry, str) or (isinstance(entry, dict) and set(entry) <= {"name", "designation"}
                                               and isinstance(entry.get("name"), str)
                                               and ("designation" not in entry or isinstance(entry["designation"], str)))
                    for entry in listed):
                raise ValueError("motion.movers must be a list whose items are \"first_party\", \"second_party\" or "
                                 "{\"name\": text, \"designation\": text}")
        if "relief" in given and not isinstance(given["relief"], str):
            raise ValueError("motion.relief must be a string")
        if "with_notice" in given and not isinstance(given["with_notice"], bool):
            raise ValueError("motion.with_notice must be true or false")
        if given.get("qualifier") is not None and (not isinstance(given["qualifier"], str)
                                                   or given["qualifier"] not in MOTION_QUALIFIERS):
            raise ValueError("motion.qualifier must be null or one of: " + ", ".join(MOTION_QUALIFIERS))
        titles, problems = _motion_titles(spec, given)
        if titles and _fold(title) not in {_fold(candidate) for candidate in titles}:
            problems.append("the title is not one the builder generates from the motion object. Use one of:\n"
                            + "\n".join("      " + _redact(candidate) for candidate in titles[:8])
                            + "\n  or change the motion object. Other titles may be lawful; this tool supports these")
    if not problems:
        return True
    message = _MOTION_RULE + "The builder generates the supported titles from the reviewer's statements:\n" + "\n".join(problems)
    if not draft:
        raise ValueError(message + "\nResolve these or use --draft.")
    if not quiet:
        print("warning: draft motion: " + message, file=sys.stderr)
    return False


# Unsworn declarations, Wis. Stat. s. 887.015. The builder prints the closing of the form in
# sub. (6) itself; see the module docstring for what it records and what it cannot know.
DECLARATION_SENTENCE = ("I declare under penalty of false swearing under the law of Wisconsin that the foregoing is "
                        "true and correct.")
DECLARATION_USE = "sworn_declaration_substitute"
DECLARATION_EXCLUDED_USES = {
    "deposition": "a deposition, s. 887.015(4)(b)1.",
    "oath_of_office": "an oath of office, s. 887.015(4)(b)2.",
    "oath_before_specified_official": "an oath required to be given before a specified official other than a notary "
                                      "public, s. 887.015(4)(b)3.",
    "recorded_under_706_or_140": "a declaration to be recorded pursuant to s. 706.06 or 706.25 or ch. 140, "
                                 "s. 887.015(4)(b)4.",
    "oath_under_853_04": "an oath required under s. 853.04, s. 887.015(4)(b)5.",
}
_DECLARATION_KEYS = ("use", "purpose", "signed_on", "location", "state_or_country", "body_reviewed", "not_closings")
_DECLARATION_STRINGS = ("use", "purpose", "signed_on", "location", "state_or_country")
_DECLARATION_TITLE = re.compile(r"^\W*(?:(?:" + _TITLE_QUALIFIER + r"|unsworn)\s+)*declaration\b", re.IGNORECASE)
# Wording that may be the declarant's own closing. A match is a question for the reviewer, not a finding.
_POSSIBLE_CLOSING = (
    ("mentions a penalty of false swearing or perjury",
     re.compile(r"\bpenalt(?:y|ies)\s+of\s+(?:false\s+swearing|perjury)\b", re.IGNORECASE)),
    ("opens a sentence with signing, execution or dating words",
     re.compile(r"(?:^|[.;:!?]\s+)\W*(?:signed|executed|dated)\s+(?:on|this|at)\b", re.IGNORECASE)),
    ("has the declarant declare, certify, swear, affirm or verify that something is true",
     re.compile(r"\bI\b[^.]{0,40}\b(?:declare|certify|swear|affirm|verify)\b[^.]{0,120}\b(?:true|correct|foregoing)\b",
                re.IGNORECASE)),
)
DECLARATION_NOTICE = (
    "Declaration form generated from the reviewer's stated current use ({purpose}), signing date, and place. "
    "Applicability, exclusion status, body closing review, and actual execution have not been independently verified. "
    "Recheck these statements before reuse for another purpose.")
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December")


def _ordinal(day):
    return f"{day}{'th' if 10 <= day % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(day % 10, 'th')}"


def _signing_date(raw):
    """The day a declaration says it was signed on, or None unless signed_on is a full ISO date."""
    if isinstance(raw, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        try:
            return date.fromisoformat(raw)
        except ValueError:
            return None
    return None


def _declaration_blocks(spec, *, draft=False, quiet=False):
    """Closing blocks for an unsworn declaration, or None when the spec is another document."""
    title, typed, given = spec["title"], spec.get("document_type"), spec.get("declaration")
    opens = _opens(spec, _DECLARATION_TITLE)
    if typed != "declaration" and given is None and not opens:
        return None
    if typed is not None and typed != "declaration":
        raise ValueError(
            "contradictory spec: " + ("the title opens as a declaration" if opens else "a declaration object is given")
            + f" but document_type is {_shown(typed)}. Set document_type to \"declaration\", or change the title and "
              "remove the declaration object if this is another document.")
    if not re.search(r"\bdeclaration\b", title, re.IGNORECASE):
        raise ValueError("contradictory spec: document_type is \"declaration\" or a declaration object is given, but the "
                         "title does not say Declaration.")
    if spec.get("proposed_order") or spec.get("signature_in_body"):
        raise ValueError(
            "contradictory spec: a declaration cannot be a proposed order or carry signature_in_body. An unsworn "
            "declaration is a declaration in a signed record, Wis. Stat. s. 887.015(2)(g), and the form in s. 887.015(6) "
            "ends with the signature and printed name, which the builder prints from the signature block.")
    if not isinstance(given, dict):
        raise ValueError(
            "a declaration needs a declaration object, for example {\"use\": \"" + DECLARATION_USE + "\", \"purpose\": "
            "\"in support of Plaintiff's motion to compel in this action\", \"signed_on\": \"2026-11-09\", \"location\": "
            "\"Anytown\", \"state_or_country\": \"Wisconsin\", \"body_reviewed\": true}. The builder prints the "
            "declaration sentence and the execution line of the form in Wis. Stat. s. 887.015(6) from it; see "
            "references/circuit-court.md, section 3.")
    unknown = sorted(set(given) - set(_DECLARATION_KEYS))
    if unknown:
        raise ValueError("declaration has unknown key(s): " + ", ".join(_shown(key) for key in unknown))
    for key in _DECLARATION_STRINGS:
        if given.get(key) is not None and not isinstance(given[key], str):
            raise ValueError(f"declaration.{key} must be a string or null")
    if "body_reviewed" in given and not isinstance(given["body_reviewed"], bool):
        raise ValueError("declaration.body_reviewed must be true or false")
    listed = given.get("not_closings", [])
    if not isinstance(listed, list) or not all(isinstance(item, int) and not isinstance(item, bool) for item in listed):
        raise ValueError("declaration.not_closings must be a list of body block numbers")
    matched = {}
    generated = " ".join(DECLARATION_SENTENCE.casefold().split())
    for index, block in enumerate(spec["body"]):
        if generated in " ".join(block.get("text", "").casefold().split()):
            raise ValueError(f"body[{index}]: this block's raw text contains the complete sentence reserved for the "
                             "builder-generated closing. Remove it from the input; not_closings cannot override this "
                             "raw-text restriction.")
        reasons = [reason for reason, pattern in _POSSIBLE_CLOSING if pattern.search(block.get("text", ""))]
        if reasons:
            matched[index] = reasons
    stale = sorted(set(listed) - set(matched))
    if stale:
        raise ValueError("declaration.not_closings lists " + ", ".join(f"body[{index}]" for index in stale)
                         + ", which the closing screen does not match; remove the entry so the list stays a record of "
                           "blocks a reviewer actually looked at.")
    open_matches = sorted(set(matched) - set(listed))
    if open_matches:
        raise ValueError(
            "possible closing wording in the body:\n"
            + "\n".join(f"body[{index}] {'; '.join(matched[index])}" for index in open_matches)
            + "\nThe builder appends the declaration sentence and the execution line of the form in Wis. Stat. "
              "s. 887.015(6) itself. If a block above is the declarant's own closing, remove it. If it states a fact, add "
              "its number to declaration.not_closings. A match is a question for the reviewer, not a finding. The statute "
              "asks for substantially its form; this builder supports that one form and does not judge whether other "
              "wording conforms.")
    use = given.get("use")
    if use in DECLARATION_EXCLUDED_USES:
        raise ValueError(
            f"declaration.use is {_shown(use)}: Wis. Stat. s. 887.015 does not apply to {DECLARATION_EXCLUDED_USES[use]}. "
            "The builder does not produce an unsworn declaration for that use; see the affidavit template if a sworn "
            "statement fits, and check what the governing law requires.")
    problems = []
    if use != DECLARATION_USE:
        problems.append(
            "declaration.use must be \"" + DECLARATION_USE + "\": the reviewer's statement that a law of this state requires "
            "or permits a sworn declaration here, s. 887.015(4)(a), and that the use is not one s. 887.015(4)(b) excludes ("
            + ", ".join(DECLARATION_EXCLUDED_USES) + "). The builder records that statement; it does not decide it")
    if not (given.get("purpose") or "").strip():
        problems.append("declaration.purpose must name the intended current use in the reviewer's words, for example "
                        "\"in support of Plaintiff's motion to compel in this action\"; the use statement is made for that "
                        "use and has to be made again for another")
    if given.get("body_reviewed") is not True:
        problems.append("declaration.body_reviewed must be true: the reviewer's statement that the body contains no "
                        "separate declaration or execution closing. The pattern screen can miss one")
    signed = _signing_date(given.get("signed_on"))
    if signed is None:
        problems.append("declaration.signed_on must be the full date of signing as YYYY-MM-DD; the form in s. 887.015(6) "
                        "states the day, the month and the year")
    place = {key: given[key].strip() if isinstance(given.get(key), str) else "" for key in ("location", "state_or_country")}
    if not place["location"]:
        problems.append("declaration.location must be the city or other location where the declarant signs")
    if not place["state_or_country"]:
        problems.append("declaration.state_or_country must be the state or country where the declarant signs; the form "
                        "in s. 887.015(6) states both the location and the state or country")
    if problems and not draft:
        raise ValueError("declaration is incomplete; resolve these or use --draft:\n" + "\n".join(problems))
    if problems and not quiet:
        print("warning: draft declaration is incomplete:\n" + "\n".join(problems), file=sys.stderr)
    when = (f"{_ordinal(signed.day)} day of {_MONTHS[signed.month - 1]}, {signed.year}" if signed
            else "____ day of __________, [YEAR]")
    return [{"type": "p", "text": DECLARATION_SENTENCE},
            {"type": "p", "text": f"Signed on the {when}, at {place['location'] or '[CITY OR OTHER LOCATION]'}, "
                                  f"{place['state_or_country'] or '[STATE OR COUNTRY]'}."}]


def _validate(spec, *, draft=False, protected_info_reviewed=False):
    """Validate supported structure; this is not a legal or filing certification."""
    if not isinstance(spec, dict):
        raise ValueError("spec must be a JSON object")
    _unknown_keys(spec, _TOP_KEYS, "the spec")
    for key in ("appellate", "proposed_order", "stamp_clearance", "bold_court_line", "signature_in_body"):
        if key in spec and not isinstance(spec[key], bool):
            raise ValueError(f"{key} must be true or false")
    if spec.get("stamp_clearance") is False:
        # A filed declaration built with this switch off had the clerk's FILED stamp
        # printed over the county name of its caption. Every eFiled document, a
        # declaration or affidavit filed on its own included, is stamped on page 1.
        raise ValueError("stamp_clearance: false is not supported: the clerk's FILED stamp is applied at the top "
                         "right of page 1 of every eFiled document and overprints a caption that starts at the "
                         "top margin; remove the key")
    court = spec.get("court", "CIRCUIT COURT")
    if not isinstance(court, str) or court.strip().upper() != "CIRCUIT COURT":
        raise ValueError("This builder supports CIRCUIT COURT captions only")
    spacing = spec.get("line_spacing", 1.5)
    if (isinstance(spacing, bool) or not isinstance(spacing, (int, float))
            or (isinstance(spacing, float) and not math.isfinite(spacing)) or not 1 <= spacing <= 3):
        raise ValueError("line_spacing must be a finite number between 1 and 3")
    body = spec.get("body")
    if not isinstance(body, list) or not body:
        raise ValueError("body must be a non-empty list of blocks")
    for index, block in enumerate(body):
        if not isinstance(block, dict) or not isinstance(block.get("text", ""), str):
            raise ValueError("each body block must be an object with string text")
        _unknown_keys(block, _BLOCK_KEYS, f"body[{index}]")
        kind = block.get("type", "p")
        if kind not in {"p", "h1", "h2", "h3", "num", "quote", "answer", "ordered", "blank"}:
            raise ValueError(f"unknown block type: {_shown(block.get('type'))}")
    if not protected_info_reviewed:
        protected = list(_protected(spec))
        if protected and draft:
            print("warning: " + _PROTECTED_MESSAGE + "\n".join(protected), file=sys.stderr)
        elif protected:
            raise ValueError(_PROTECTED_MESSAGE + "\n".join(protected))
    if not draft:
        placeholders = list(_placeholders(spec))
        if placeholders:
            raise ValueError(
                "placeholder markers need review; resolve them or use --draft "
                "(also for intentional legal brackets):\n" + "\n".join(placeholders)
            )
    missing = [k for k in REQUIRED_TOP if not spec.get(k)]
    if missing:
        raise ValueError("spec is missing required key(s): " + ", ".join(missing))
    for key in ("county", "case_no", "title"):
        if not isinstance(spec[key], str) or not spec[key].strip():
            raise ValueError(f"{key} must be a non-empty string")
    if spec.get("document_type") is not None and (not isinstance(spec["document_type"], str) or not spec["document_type"].strip()):
        raise ValueError("document_type must be a non-empty string, or be left out")
    for side in ("first_party", "second_party"):
        if isinstance(spec.get(side), dict):
            _unknown_keys(spec[side], _PARTY_KEYS, side)

    if _is_complaint_or_summons(spec):
        raise ValueError(
            "this builder does not produce a complaint or a summons. Wis. Stat. s. 802.04(1) requires the complaint's "
            "caption to include the standardized case classification type and code number approved by the director of "
            "state courts, and its title to include the names and addresses of all the parties, any representative "
            "capacity, and a corporation's existence and domestic or foreign status. Section 801.09(1) requires the "
            "summons to identify the court, the trial county, the approved case classification type and code number, "
            "and the names and addresses of the parties. The builder prints the first party on each side and no "
            "classification, which s. 802.04(1) allows only in pleadings other than the complaint. Prepare the complaint "
            "and summons from the court's forms or by hand.")

    typed, folded = spec.get("document_type"), _named_type(spec)
    if folded in _NAMED_TYPES and typed != folded:
        raise ValueError(f"document_type must be written exactly as \"{folded}\", in lower case, with an underscore "
                         "between its words and no spaces around it")
    if folded in _ORDER_TYPES and spec.get("proposed_order") is not True:
        raise ValueError(
            f"document_type is \"{folded}\" but \"proposed_order\" is not true, so this would be built as a party's "
            "document with a party signature block. The order layout (the larger clearance at the top of page 1 and "
            "no party signature) is selected by \"proposed_order\": true with \"signature\": null. Set them, or change "
            "document_type.")
    if folded == "letter":
        raise ValueError(
            "document_type is \"letter\", but this builder prints a circuit court caption on everything it builds and a "
            "letter takes none. Start from assets/09-letter-to-court.docx and see references/letters.md.")
    if folded == "appellate_brief":
        raise ValueError(
            "document_type is \"appellate_brief\", but this builder produces CIRCUIT COURT filings only. Start from "
            "assets/10-appellate-brief.docx and see references/appellate.md.")

    if district_for(spec["county"]) is None:
        # A placeholder county is tolerated only in a draft; a final build always needs a listed county.
        message = (f"county {_shown(spec['county'])} is not one of the 72 Wisconsin counties listed in Wis. Stat. "
                   "s. 752.11(1); the caption must name the venue, s. 802.04(1). Give the county's name, for "
                   "example \"La Crosse\" or \"St. Croix\"")
        if not draft:
            raise ValueError(message + ".")
        if not re.search(r"\[[^\]\n]+\]|_{2,}", spec["county"]):
            print("warning: " + message + ".", file=sys.stderr)

    for side in ("first_party", "second_party"):
        p = spec.get(side) or {}
        if not isinstance(p, dict):
            raise ValueError(f"{side} must be an object")
        for k in ("name", "designation"):
            if not isinstance(p.get(k), str) or not p[k].strip():
                raise ValueError(f"{side}.{k} must be a non-empty string")

    _declaration_blocks(spec, draft=draft)
    _check_motion(spec, draft=draft)

    # After the motion and declaration checks, which refuse their own contradictions in their own words.
    if spec.get("proposed_order") is True and spec.get("document_type") is not None and _named_type(spec) not in _ORDER_TYPES:
        raise ValueError(
            "contradictory spec: \"proposed_order\" is true, which selects the order layout with no party signature, but "
            f"document_type is {_shown(spec['document_type'])}. Remove \"proposed_order\" to build that document, or set "
            "document_type to \"proposed_order\" (or leave it out) to build the order.")

    # After the declaration check, so that reserved closing wording in a block that would not print
    # is still refused in the declaration's own words.
    for index, block in enumerate(body):
        kind = block.get("type", "p")
        if kind == "blank" and block.get("text", "").strip():
            raise ValueError(f"body[{index}] is a blank block, which prints an empty line, but it carries text that "
                             "would not be printed. Change its type to \"p\" or remove the text.")
        if kind != "blank" and not block.get("text", "").strip():
            raise ValueError(f"body[{index}] is a {kind} block with no text. Give it a \"text\" value, or use "
                             "{\"type\": \"blank\"} for an empty line.")
    if not draft and all(block.get("type", "p") == "blank" for block in body):
        raise ValueError("the body has only blank blocks, so a final build would print the caption and the closing with "
                         "nothing between them. Add the document's text, or build with --draft.")

    if spec.get("appellate"):
        raise ValueError(
            "This builder produces CIRCUIT COURT filings only.\n"
            "An appellate brief needs a white cover page, a Rule 809.81(9) dual-\n"
            "designation caption, 1.25in side margins with matching tab stops,\n"
            "pagination starting at 1 on the cover, 13pt body with 11pt block\n"
            "quotes, and the Rule 809.19(8g) certifications. This script does none\n"
            "of that, and a brief built with appellate:true would violate\n"
            "Rule 809.19(8)(b). Start from assets/10-appellate-brief.docx and see\n"
            "references/appellate.md.")

    sig = spec.get("signature")
    if spec.get("signature_in_body"):
        if spec.get("document_type") != "affidavit" or sig is not None:
            raise ValueError("signature_in_body is only supported for an affidavit with signature:null")
        return  # The affidavit spec places its affiant signature before the jurat.
    if spec.get("proposed_order"):
        if sig is not None:
            # It will not be printed, but a slip in it is still a slip in the spec.
            if not isinstance(sig, dict):
                raise ValueError("signature must be an object, or null for a proposed order")
            style = sig.get("style", "pro_se")
            if not isinstance(style, str) or style not in _SIGNATURE_KEYS:
                raise ValueError(f"unknown signature style: {_shown(style)}")
            _unknown_keys(sig, _SIGNATURE_KEYS[style], f"signature ({style} style)")
        if sig:
            print("note: proposed orders take no signature block; ignoring it.",
                  file=sys.stderr)
        return
    if not sig:
        raise ValueError(
            "no signature block. Pass signature:null only for a proposed order; "
            "see Wis. Stat. s. 802.05(1), including its correction provision.")
    if not isinstance(sig, dict):
        raise ValueError("signature must be an object")
    if isinstance(sig.get("style", "pro_se"), str) and sig.get("style", "pro_se") in _SIGNATURE_KEYS:
        _unknown_keys(sig, _SIGNATURE_KEYS[sig.get("style", "pro_se")], f"signature ({sig.get('style', 'pro_se')} style)")
    for key in ("style", "name", "role", "firm", "dba", "bar_no", "for_party", "address", "city_state_zip", "phone", "email", "date"):
        if sig.get(key) is not None and not isinstance(sig[key], str):
            raise ValueError(f"signature.{key} must be a string")
    if "unsigned" in sig and not isinstance(sig["unsigned"], bool):
        raise ValueError("signature.unsigned must be true or false")
    given = spec.get("declaration")
    if sig.get("unsigned") is True and isinstance(given, dict) and _signing_date(given.get("signed_on")):
        raise ValueError(
            "contradictory spec: signature.unsigned is true, but declaration.signed_on gives a day of signing and the "
            "closing line would print it after the words \"Signed on\". Remove declaration.signed_on and build the "
            "unsigned declaration with --draft. Print the electronic signature line only at the signer's direction.")

    style = sig.get("style", "pro_se")
    if style == "pro_se":
        need = ("name", "role", "address", "phone", "email")
    elif style == "attorney":
        need = ("firm", "name", "bar_no", "for_party", "address", "phone", "email")
        if not draft and not sig.get("date"):
            raise ValueError("attorney signature.date is required, or use --draft for the date placeholder")
    else:
        raise ValueError(f"unknown signature style: {_shown(style)}")
    lack = [k for k in need if not sig.get(k)]
    if lack:
        if draft and all(key in {"address", "phone", "email"} for key in lack):
            print("warning: incomplete draft signature: " + ", ".join(lack), file=sys.stderr)
            return
        raise ValueError(
            f"{style} signature block is missing: " + ", ".join(lack)
            + ". Wis. Stat. s. 802.05(1) requires the signer's name, address, "
              "telephone number, email, and bar number if any.")


def build(spec, out_path, *, draft=False, overwrite=False, protected_info_reviewed=False):
    global _font
    _validate(spec, draft=draft, protected_info_reviewed=protected_info_reviewed)
    out_path = Path(out_path)
    if out_path.suffix.lower() != ".docx":
        raise ValueError("output must have a .docx extension")
    if out_path.is_symlink():
        raise ValueError("output must not be a symbolic link")
    if out_path.exists() and not overwrite:
        raise FileExistsError(f"refusing to overwrite {out_path}; choose a new path or --overwrite")
    _font = spec.get("font", DEFAULT_FONT)
    if _font not in ALLOWED_FONTS:
        raise ValueError(
            f"font must be one of {ALLOWED_FONTS}, not {_shown(_font)}. "
            "The default style permits Century Schoolbook or Times New Roman only.")
    proposed = bool(spec.get("proposed_order"))
    size = 12
    spacing = spec.get("line_spacing", 1.5)

    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = _font
    normal.font.size = Pt(size)

    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.left_margin = sec.right_margin = Inches(1.0)
    sec.top_margin = sec.bottom_margin = Inches(0.95)
    # Every eFiled document needs a blank 1/2" top margin on every page for the
    # court-applied header (case number, document number, filed date, pagination)
    # and a blank 2" x 2" square at the TOP RIGHT of page 1 for the file stamp.
    # Director of State Courts technical requirements; Wis. Stat. s. 801.18(8).
    # Measured on two circuit court filings stamped in October 2026: the header
    # text runs 0.13" to 0.32" from the top edge; the FILED block runs 0.27" to
    # 1.19" from the top and 6.7" to 8.0" from the left, inside the square and
    # over the end of a court line that starts at the 0.95" margin.
    #
    # The caption's court line carries a right tab at 6.5", which puts the county
    # text inside that square. Rather than break the caption geometry, page 1 gets
    # a full-width 2" clear band, which necessarily clears the top-right square and
    # is what the filed documents in the corpus actually look like once the court
    # applies its stamp. There is no switch to suppress it: a paper filing is
    # stamped in the same place, and an unstamped copy only gains white space.
    #
    # The band is a first-page header that starts 0.5" from the top edge and is
    # taller than the top margin, so Word starts page 1 body text below it. The
    # top margin stays 0.95" so that pages 2 and later, which have no header,
    # also keep body text clear of the court's 1/2" header band. An earlier
    # version set a 0.5" top margin, which put page 2 text at 0.5". The spacer
    # has an exact height, so the body starts at 2.0" (3.0" for a proposed
    # order) in any renderer that honours exact line spacing.
    sec.header_distance = Inches(0.5)
    sec.different_first_page_header_footer = True
    if proposed:
        # A 3" blank top margin belongs on page 1 ONLY; later pages keep the
        # 0.95" margin above. Setting sec.top_margin would apply 3" to every
        # page, so the space is created with a distinct first-page header
        # instead.
        _spacer(sec.first_page_header, inches=2.5)   # 0.5" + 2.5" = 3" clear
    else:
        _spacer(sec.first_page_header, inches=1.5)   # 0.5" + 1.5" = 2" clear

    build_caption(doc, spec, size)
    closing = _declaration_blocks(spec, draft=draft, quiet=True)
    build_body(doc, spec.get("body", []) + (closing or []), size, spacing)

    if not proposed:
        # Keep the conclusion and signature connected across a page break.
        if spec.get("signature"):
            for paragraph in reversed(doc.paragraphs):
                paragraph.paragraph_format.keep_with_next = True
                if paragraph.text.strip():
                    break
        build_signature(doc, spec.get("signature"), size)

    payload = io.BytesIO()
    doc.save(payload)
    with out_path.open("wb" if overwrite else "xb") as output:
        output.write(payload.getvalue())
    if not proposed and (spec.get("signature") or {}).get("unsigned") is True:
        print(UNSIGNED_NOTICE, file=sys.stderr)
    if _check_motion(spec, draft=draft, quiet=True) is True:
        print(MOTION_NOTICE, file=sys.stderr)
    if closing is not None:
        purpose = (spec["declaration"].get("purpose") or "").strip() or "none stated"
        print(DECLARATION_NOTICE.format(purpose=_redact(" ".join(purpose.split()))), file=sys.stderr)
    return out_path


EXAMPLE = {
    "county": "LA CROSSE",
    "court": "CIRCUIT COURT",
    "case_no": "2025-CV-000123",
    "font": "Century Schoolbook",
    "bold_court_line": False,
    "appellate": False,
    "proposed_order": False,
    "first_party": {"name": "JANE Q. EXAMPLE", "designation": "Plaintiff"},
    "second_party": {"name": "ACME DEBT BUYER, LLC", "designation": "Defendant"},
    "document_type": "motion",
    "motion": {"movers": ["first_party"], "qualifier": None, "relief": "to Compel"},
    "title": "Plaintiff's Motion to Compel",
    "body": [
        {"type": "p", "text": "Plaintiff Jane Q. Example, pro se, moves the Court for an Order compelling Defendant Acme Debt Buyer, LLC (“Acme”) to provide complete discovery responses and production, and for Plaintiff's reasonable expenses incurred in making this motion, pursuant to Wis. Stat. §§ 804.09 and 804.12(1)(a)–(c), with sanctions available for noncompliance under Wis. Stat. § 804.12(2)."},
        {"type": "p", "text": "Plaintiff files contemporaneously a Brief in Support and supporting exhibits identifying the specific deficiencies, the controlling legal standards, and the relief requested."},
        {"type": "h1", "text": "Argument"},
        {"type": "h2", "text": "A. Acme's “possession of third parties” objection does not answer the request, because Wis. Stat. § 804.09 reaches documents within a party's control."},
        {"type": "p", "text": "[Argument text.]"},
        {"type": "p", "text": "WHEREFORE, Plaintiff respectfully requests that the Court enter an order compelling production of the categories identified in the Brief in Support, requiring a privilege log for any withheld materials, and granting such other and further relief as the Court deems just and proper."}
    ],
    "signature": {
        "style": "pro_se",
        "date": "March 2, 2026",
        "name": "Jane Q. Example",
        "role": "Plaintiff, pro se",
        "address": "[STREET ADDRESS], [CITY], WI [ZIP]",
        "phone": "[PHONE]",
        "email": "[email@example.com]"
    }
}


class _MaskedParser(argparse.ArgumentParser):
    """An argument parser whose own error messages pass through the number mask, like every other message."""

    def error(self, message):
        super().error(_redact(message))


def main():
    # A path or name outside the console code page must not turn finished work into a failure.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    ap = _MaskedParser(description=__doc__, allow_abbrev=False,
                       formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", nargs="?", help="path to the JSON spec")
    ap.add_argument("-o", "--out", help="explicit output .docx path")
    ap.add_argument("--draft", action="store_true", help="allow placeholders and incomplete contact details")
    ap.add_argument("--overwrite", action="store_true", help="explicitly replace the output document")
    ap.add_argument("--protected-info-reviewed", action="store_true",
                    help="build although the s. 801.19 number screen matched; use only after checking each match")
    ap.add_argument("--example", action="store_true",
                    help="print a worked example spec and exit")
    ap.add_argument("--doctypes", action="store_true",
                    help="list the built-in document skeletons and exit")
    ap.add_argument("--district", metavar="COUNTY",
                    help="print the court of appeals district Wis. Stat. s. 752.11(1) assigns to a county and exit")
    args = ap.parse_args()

    if args.district:
        found = district_for(args.district)
        if not found:
            ap.exit(2, f"build_filing: {_shown(args.district)} is not one of the 72 counties listed in Wis. Stat. s. 752.11(1)\n")
        letter = {"I": "a", "II": "b", "III": "c", "IV": "d"}[found[1]]
        print(f"{found[0]} County: Court of Appeals District {found[1]}, Wis. Stat. s. 752.11(1)({letter}). "
              "This is the statutory district list, not a determination of where a particular appeal is heard.")
        return
    if args.doctypes:
        for k, v in DOCTYPES.items():
            print(f"{k:18s} {v}")
        return
    if args.example:
        print(json.dumps(EXAMPLE, indent=2, ensure_ascii=False))
        return
    if not args.spec:
        ap.error("give a spec file, or --example / --doctypes")
    if not args.out:
        ap.error("--out is required; choose a new output .docx path")

    try:
        spec = load_spec(args.spec)
        print(build(spec, args.out, draft=args.draft, overwrite=args.overwrite,
                    protected_info_reviewed=args.protected_info_reviewed))
        print("Created for review; source verification and rendered layout QA remain required.", file=sys.stderr)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        ap.exit(2, f"build_filing: {_error_text(exc)}\n")


if __name__ == "__main__":
    main()
