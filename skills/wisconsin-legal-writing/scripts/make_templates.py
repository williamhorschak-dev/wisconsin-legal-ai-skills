#!/usr/bin/env python3
"""Generate JSON-backed templates into an explicit directory.

Every document is built into a temporary folder first. Nothing is written to the output directory
unless all of them build, so one bad specification cannot leave a partly replaced set.

Writing is per file, not all or nothing. Each replacement is written to a new file of its own
beside the target and then moved over it, so a failed write leaves that target, and every other
file in the directory, as it was. If a write fails part way through the set, the message names
the files already written: the directory then holds a mix of new and earlier files. If the new
file cannot be removed after a failure, the message names it.
"""
import os
from pathlib import Path
import secrets
import sys
import tempfile

from build_filing import _MaskedParser, _error_text, _redact, build, load_spec


def _new_file_beside(target):
    """Create a new file beside the target and return its path and its open handle.

    The open is exclusive: it fails rather than open a file that is already there, so no file in
    the directory is ever opened that this run did not create. The name carries random characters
    so that it does not collide in practice. The file gets the permissions any newly written
    document gets, which a file from tempfile.mkstemp would not.
    """
    for _ in range(100):
        candidate = target.with_name(f"{target.name}.{secrets.token_hex(8)}.part")
        try:
            return candidate, candidate.open("xb")
        except FileExistsError:
            continue
    raise FileExistsError(f"no unused temporary name beside {target.name}")


def _write_document(output, document):
    if output.write(document) != len(document):
        raise OSError("incomplete write")


def main():
    # A path or name outside the console code page must not turn finished work into a failure.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = _MaskedParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    assets = Path(__file__).resolve().parents[1] / "assets"
    specs = sorted(assets.glob("*.json"))
    targets = [args.out_dir / f"{source.stem}.docx" for source in specs]
    if args.out_dir.exists() and not args.out_dir.is_dir():
        parser.error(f"{args.out_dir} is not a directory")
    for target in targets:
        if target.is_symlink() or (target.exists() and not target.is_file()):
            parser.error(f"{target} is not an ordinary file; nothing was written")
        if target.exists() and not args.overwrite:
            parser.error(f"refusing to overwrite {target}; choose a fresh directory or --overwrite")
    with tempfile.TemporaryDirectory() as staging:
        built = []
        for source, target in zip(specs, targets):
            try:
                staged = Path(staging) / target.name
                build(load_spec(source), staged, draft=True)
                built.append((target, staged.read_bytes()))
            except (OSError, ValueError, TypeError, KeyError, ArithmeticError, RecursionError) as exc:
                parser.exit(2, _redact(f"make_templates: {source.name}: {_error_text(exc)}\nmake_templates: nothing was written to {args.out_dir}\n"))
    written = []
    for target, document in built:
        ours = None  # the one file this run created for this target, if any
        try:
            args.out_dir.mkdir(parents=True, exist_ok=True)
            if args.overwrite:
                # A new file of this run's own, so that an existing "NAME.docx.part" or any other
                # file beside the target is never opened.
                ours, output = _new_file_beside(target)
                with output:
                    _write_document(output, document)
                os.replace(ours, target)
                ours = None
            else:
                with target.open("xb") as output:
                    ours = target  # it did not exist a moment ago
                    _write_document(output, document)
                ours = None
        except OSError as exc:
            left = ""
            if ours is not None:
                try:
                    ours.unlink()
                except OSError as failure:
                    left = f"make_templates: {ours.name} could not be removed ({_error_text(failure)}); it is an incomplete file\n"
            done = ", ".join(written) or "none"
            parser.exit(2, _redact(f"make_templates: could not write {target.name}: {_error_text(exc)}\n" + left
                                   + f"make_templates: written before this: {done}. The directory may now hold a mix of "
                                     "new and earlier files; run again when the cause is fixed.\n"))
        written.append(target.name)
        print(target)


if __name__ == "__main__":
    main()
