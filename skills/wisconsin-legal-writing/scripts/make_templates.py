#!/usr/bin/env python3
"""Generate JSON-backed templates into an explicit directory.

Every document is built into a temporary folder first. Nothing is written to the output directory
unless all of them build, so one bad specification cannot leave a partly replaced set.

Writing is per file, not all or nothing. Each replacement is finished beside its target and then
moved over it, so a failed write leaves that target as it was. If a write fails part way through
the set, the message names the files already written: the directory then holds a mix of new and
earlier files.
"""
import argparse
import os
from pathlib import Path
import sys
import tempfile

from build_filing import build, load_spec


def main():
    # A path or name outside the console code page must not turn finished work into a failure.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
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
                parser.exit(2, f"make_templates: {source.name}: {exc}\nmake_templates: nothing was written to {args.out_dir}\n")
    written = []
    for target, document in built:
        beside = target.with_name(target.name + ".part")
        try:
            args.out_dir.mkdir(parents=True, exist_ok=True)
            if args.overwrite:
                with beside.open("wb") as output:
                    output.write(document)
                os.replace(beside, target)
            else:
                with target.open("xb") as output:
                    beside = target  # ours: it did not exist a moment ago
                    output.write(document)
        except OSError as exc:
            try:
                beside.unlink()
            except OSError:
                pass
            done = ", ".join(written) or "none"
            parser.exit(2, f"make_templates: could not write {target.name}: {exc}\n"
                           f"make_templates: written before this: {done}. The directory may now hold a mix of new and "
                           "earlier files; run again when the cause is fixed.\n")
        written.append(target.name)
        print(target)


if __name__ == "__main__":
    main()
