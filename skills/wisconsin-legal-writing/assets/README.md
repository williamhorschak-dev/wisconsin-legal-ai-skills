# Templates

Each `NN-name.json` is a spec for `scripts/build_filing.py`; each `NN-name.docx` is
the rendered starting document. `09-letter-to-court`, `10-appellate-brief`, and `13-memorandum` have
no JSON spec: a letter takes no caption and an appellate brief needs a cover page,
and the memo has its own layout. These three are maintained directly in Word/OOXML.
For JSON-backed templates, edit the spec and build into a new directory with
`python scripts/make_templates.py --out-dir <scratch-directory>`, then render and review
before replacing bundled assets. Existing outputs need an explicit `--overwrite`. Every
document is built aside first: if one spec is refused, the message names its file and nothing
is written to the directory. Writing is then per file, not all or nothing. Each replacement is
written to a new file of its own beside the target, under a name no other file has, and moved
over the target, so a failed write leaves that target and every other file in the directory as
they were; the message names the files already written, and the directory may then hold a mix
of new and earlier files. If the file being written cannot be removed after a failure, the
message names it. With `--overwrite` that is the run's own file, whose name ends in `.part`;
without it, it is the new document itself. Either is incomplete: delete it before running
again.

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
An `answer` block sets the words before a first colon in bold when a space or the end of the
text follows that colon, and otherwise prints the text as given, so the colon in a time such
as 8:30 is not read as a label. A sentence such as "Two names were given: June and Joan." is
still set in bold up to its colon. Words before the colon that hold an asterisk, as emphasis
marks do, are not set in bold for you. These checks look for text in a block, not for text a
reader can see: a block holding only an invisible character counts as text.

`document_type` may be any name that tells the builder what the document is, such as
`"notice"`. The names that `--doctypes` lists do not select a layout by themselves, and the
builder refuses a spec whose declared type and layout disagree:

- `"proposed_order"` or `"order"` is refused unless `"proposed_order": true` is also set.
- `"proposed_order": true` is refused with any other declared type, such as `"brief"`.
- `"letter"` and `"appellate_brief"` are refused, because the builder prints a circuit court
  caption on everything it builds.
- A listed name in another spelling is refused with the spelling to use. Only the letters and
  digits are compared, so `"Motion"`, `"proposed order"`, `"appellate-brief"` with any dash,
  `"proposed.order"` and `"ProposedOrder"` are all refused. A name written with letters of
  another alphabet that only look the same is not caught.

A signature supplied with a proposed order is not printed. If it is given it must still be an
object with a known style and known keys; its contact fields are not required. Use
`"signature": null` for an order.
The builder does not catch every way of misnaming a type; read the built document.

## What the title checks recognise

The complaint, summons, motion and declaration checks read the opening of the title: the
document word itself, or a name in the possessive followed by it, in lower case or capitals.
These checks run on the title. A `motion` or `declaration` object, or `document_type` set to
`"motion"`, `"declaration"`, `"complaint"` or `"summons"`, brings the same checks whatever the
title says.

The words before the possessive are read as a name. A status word in front of the name does
not end the reading: `CONFIDENTIAL: Plaintiff's Complaint` is recognised. A possessive inside
the name is read through when the name opens the title or follows a colon, as in
`Baker's Dozen LLC's Complaint`, `CONFIDENTIAL: Baker's Dozen LLC's Complaint` and
`Plaintiff's Counsel's Motion to Withdraw`. After other words it is not: `Excerpts From Baker's
Dozen LLC's Complaint` is not read as a complaint. A document word such as `Answer`, `Brief`,
`Notice`, `of`, `to` or `and` ends the reading.

Three things are decided by comparing the title with the caption, that is with the `name` and
`designation` of `first_party` and `second_party`, ignoring letter case and commas and full
stops at the edges of words:

1. A party in the caption is followed to the end of its name, whatever words the name holds,
   when the title spells the name out in full and the name begins at the start of the title or
   straight after a colon: `State of Anystate's Complaint` and
   `CONFIDENTIAL: State of Anystate's Complaint`. After any other opening word the name is not
   followed: `Joint State of Anystate's Complaint` is not recognised even with that party in
   the caption. Where one party's name opens with another's, as with `Jordan Reed's Printing
   LLC` and `Jordan Reed`, the name the title spells out in full is the one that counts.
2. A party in the caption followed by something that is not this kind of document owns some
   other document: `Defendant's Appendix Accompanying Plaintiff's Motion to Strike` is not a
   motion.
3. One of the words `regarding`, `concerning`, `opposing`, `supporting`, `addressing`,
   `against`, `about`, `re`, `exhibit` or `sur-reply` in front of a party in the caption marks a
   reference: `Sur-Reply Opposing Plaintiff's Motion to Compel` and
   `Exhibit A: Defendant's Complaint` are not treated as that motion or that complaint.

| Title | First party in the caption | Result |
|---|---|---|
| `State of Anystate's Complaint` | State of Anystate | Refused as a complaint |
| `State of Anystate's Complaint` | Jane Q. Example | **Not recognised** |
| `Smith and Jones Partners' Motion to Compel` | Jane Q. Example | **Not recognised** |
| `Withdrawal of Plaintiff's Motion to Compel` | any | Not a motion, and built |
| `Citizens Against Noise's Complaint` | Jane Q. Example | Refused as a complaint |
| `Exhibit A: Plaintiff's Complaint` | any, with a Plaintiff | A reference, and built |
| `Exhibit A: Acme Corp.'s Complaint` | Jane Q. Example | **Refused as a complaint** |
| `Sur-Reply Opposing Acme Corp.'s Motion to Compel` | Jane Q. Example | **Treated as a motion** |
| `Excerpts From Plaintiff's Complaint` | any | **Refused as a complaint** |
| `Brief Regarding Acme Corp.'s Complaint` | any | Built |
| `Brief Regarding Acme Corp.'s Complaint` | Brief River LLC | Built |
| `Brief River LLC's Complaint` | Brief River LLC | Refused as a complaint |

"With a Plaintiff" means a caption whose party designations include Plaintiff. Under other
designations, such as Petitioner and Respondent, `Plaintiff` names nobody in the caption: row 6
is then a reference to an outsider and is refused as row 7 is.

Two limits follow, and both are deliberate.

- **A name with "of" or "and" that is not in the caption is not recognised** (rows 2 and 3).
  Without the caption the builder cannot tell those rows from row 4. The same holds for a name
  that opens with one of the document words listed below and is not in the caption: beside an
  unrelated caption, `Brief River LLC's Complaint` is not recognised. For a motion or a
  declaration by such a party, set `document_type` so the check runs. Do not use the builder
  for a complaint or a summons under any title.
- **A reference is recognised reliably only in front of a party in the caption.** The listed
  words mark a reference there (row 6). In front of anyone else's name they do not (rows 7
  and 8), because the builder cannot tell `Exhibit A: Acme Corp.` from a name such as
  `Exhibit Works LLC`, and row 5 has to stay refused. The one exception is a name with a
  possessive inside it, as in `Exhibit A: Baker's Dozen LLC's Complaint`, which is read as a
  reference. A reference made in other words is treated as the document itself even for a
  party in the caption (row 9).

**What works for a reference title.** Open the title with one of the document words the
builder knows: `Answer`, `Brief`, `Response`, `Reply`, `Opposition`, `Notice`, `Memorandum`,
`Objection` or `Stipulation` (row 10). That holds when a party's own name opens with the same
word (row 11), unless the title goes on to spell that party's whole name in the possessive
before the document word, which makes it that party's document (row 12). `Exhibit` and the
other listed words help only in front of a party in the caption.

**What a draft build still refuses.** `--draft` turns one of these stops into a warning: a
motion title with no `motion` object and no declared type that contradicts it. A draft still
stops for a declaration title with no `declaration` object, for a title that contradicts the
declared `document_type` (a motion title under `"brief"`), and for a complaint or summons
title.

The word list is a judgment, not a rule of law.

Options are read in full only: `--overwrite`, `--draft` and `--protected-info-reviewed` are not
accepted in a shortened form.
