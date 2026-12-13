# Templates

Each `NN-name.json` is a spec for `scripts/build_filing.py`; each `NN-name.docx` is
the rendered starting document. `09-letter-to-court`, `10-appellate-brief`, and `13-memorandum` have
no JSON spec: a letter takes no caption and an appellate brief needs a cover page,
and the memo has its own layout. These three are maintained directly in Word/OOXML.
For JSON-backed templates, edit the spec and build into a new directory with
`python scripts/make_templates.py --out-dir <scratch-directory>`, then render and review
before replacing bundled assets. Existing outputs need an explicit `--overwrite`. Every
document is built aside first: if one spec is refused, the message names its file and nothing
is written to the directory.

| File | Use |
|---|---|
| `01-motion` | Circuit court motion. Short, the argument goes in the brief. |
| `02-brief` | Brief in support. INTRODUCTION → BACKGROUND → ARGUMENT → CONCLUSION. |
| `03-brief-in-opposition` | Brief opposing another party's motion. |
| `04-discovery-response` | Interrogatories, RFPs, RFAs, with the default objection formula. |
| `05-declaration` | **Default.** Wis. Stat. § 887.015 unsworn declaration. No notary. The builder prints the closing sentence and execution line from the `declaration` object. |
| `05b-affidavit` | Ordinary notarized affidavit when required or chosen; not a substitute for specialized excluded instruments. |
| `06-proposed-order` | .docx, 3″ top margin, no judicial signature block. |
| `07-motion-to-enlarge-time` | § 801.15(2)(a): pick the right tier in the first sentence. |
| `08-motion-for-reconsideration` | Branches on final vs non-final. NOT § 805.17(3) unless it follows a court trial. |
| `09-letter-to-court` | No caption. Business letter with a `Re:` line. |
| `10-appellate-brief` | Rule 809.19 cover and section skeleton, 13 pt / 1.25″ margins. |
| `13-memorandum` | Objective memo to a supervising attorney. Hand-built; edit in Word. No caption. |
| `12-motion-to-compel` | Per-request structure, conferral paragraph, § 804.12(1)(b) framing. |
| `11-motion-attorney-signed` | Firm-signed motion with the right-side attorney block. Use only when an attorney is signing. |

All templates set `"font": "Century Schoolbook"`. The only permitted alternate is
`"Times New Roman"`; the builder rejects anything else.

Most examples show a pro se signer; `11` demonstrates an attorney block, `06` has no
party signature, and `05b` places the affiant signature before its jurat. These are
examples, not assumptions about the user. Use the actual signer and role; see
`references/signature-blocks.md`. The builder supports that affidavit layout through
`document_type: "affidavit"`, `signature_in_body: true`, and `signature: null`.

All 14 files are starting templates with visible placeholders. Resolve every applicable
placeholder, verify current requirements, and inspect the rendered final document.

## Keys the builder accepts

The builder stops, in a draft build as well as a final one, when a spec has a key it does not
know, and it names the key. It used to ignore such a key, so a mistyped `text` dropped a
paragraph and a mistyped `unsigned` printed the electronic signature line. It also stops when
one object repeats a key, because JSON keeps only the last of the two values.

| Where | Keys |
|---|---|
| The spec | `county`, `court`, `case_no`, `title`, `first_party`, `second_party`, `body`, `signature`, `document_type`, `motion`, `declaration`, `proposed_order`, `signature_in_body`, `appellate`, `font`, `bold_court_line`, `line_spacing`, `stamp_clearance`, `branch` (accepted and ignored), `metadata` |
| `first_party`, `second_party` | `name`, `designation` |
| A body block | `type`, `text` |
| `signature`, `pro_se` style | `style`, `unsigned`, `date`, `name`, `role`, `address`, `phone`, `email` |
| `signature`, `attorney` style | `style`, `unsigned`, `date`, `year`, `indent`, `firm`, `dba`, `name`, `bar_no`, `for_party`, `address`, `city_state_zip`, `phone`, `email` |
| `motion` | `movers`, `qualifier`, `relief`, `with_notice` |
| An item of `motion.movers` given as an object | `name`, `designation` |
| `declaration` | `use`, `purpose`, `signed_on`, `location`, `state_or_country`, `body_reviewed`, `not_closings` |

`metadata` is the one place for notes of your own. The builder never prints it, and the
placeholder and protected-number screens still read it.

A body block other than `blank` needs `text`; a `blank` block prints an empty line and takes
none. A final build needs at least one block with text; a draft may hold only blank blocks.
An `answer` block sets a leading label in bold when the text opens with `LABEL:` followed by
a space, and otherwise prints the text as given, so the colon in a time such as 8:30 is not
read as a label.

`document_type` may be any name that tells the builder what the document is, such as
`"notice"`. The names that `--doctypes` lists do not select a layout by themselves, and the
builder refuses a spec whose declared type and layout disagree:

- `"proposed_order"` or `"order"` is refused unless `"proposed_order": true` is also set.
- `"proposed_order": true` is refused with any other declared type, such as `"brief"`.
- `"letter"` and `"appellate_brief"` are refused, because the builder prints a circuit court
  caption on everything it builds.
- A listed name in another spelling, such as `"Motion"`, `"proposed order"` or
  `"appellate-brief"`, is refused with the spelling to use.

A signature supplied with a proposed order is not printed, but its keys are still checked.
The builder does not catch every way of misnaming a type; read the built document.

## What the title checks recognise

The complaint, summons, motion and declaration checks read the opening of the title: the
document word itself, or a party's possessive followed by it, in lower case or capitals. Every
possessive among the first six words is tried, so `Baker's Dozen LLC's Complaint` is recognised.

One limit is deliberate. A name that contains "of" or "and" is followed only when it is the
`name` of `first_party` or `second_party`, alone or after the designation:

| Title | Party in the caption | Recognised |
|---|---|---|
| `State of Anystate's Complaint` | State of Anystate | Yes, refused as a complaint |
| `State of Anystate's Complaint` | Jane Q. Example | No |
| `Smith and Jones Partners' Motion to Compel` | Jane Q. Example | No |
| `Withdrawal of Plaintiff's Motion to Compel` | any | No, and it should not be: it is not a motion |

The builder cannot tell the second and third rows from the fourth without the caption, because
the words before the possessive could name a party or another document. For a motion or a
declaration by such a party, set `document_type` so the check runs. Do not use the builder
for a complaint or a summons under any title.

A title that opens with a reference to another party's document is not treated as that
document: a document word, one of `regarding`, `concerning`, `opposing`, `supporting`,
`addressing`, `against`, `about`, `re`, `exhibit` or `sur-reply`, or a colon before the
possessive ends the search. The word list is a judgment, not a rule of law, and it does not
cover every way of referring to a document; read the message when a title is refused.

Options are read in full only: `--overwrite`, `--draft` and `--protected-info-reviewed` are not
accepted in a shortened form.
