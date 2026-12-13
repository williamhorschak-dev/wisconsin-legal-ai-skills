#!/usr/bin/env python3
"""Generate JSON-backed templates into an explicit directory.

Every document is built into a temporary folder first. Nothing is written to the output directory
unless all of them build, so one bad specification cannot leave a partly replaced set.
"""
import argparse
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
    for target in targets:
        if target.is_symlink() or (target.exists() and not args.overwrite):
            parser.error(f"refusing to overwrite {target}; choose a fresh directory or --overwrite")
    with tempfile.TemporaryDirectory() as staging:
        staged = []
        for source, target in zip(specs, targets):
            try:
                built = Path(staging) / target.name
                build(load_spec(source), built, draft=True)
                staged.append((built, target))
            except (OSError, ValueError, TypeError, KeyError) as exc:
                parser.exit(2, f"make_templates: {source.name}: {exc}\nmake_templates: nothing was written to {args.out_dir}\n")
        args.out_dir.mkdir(parents=True, exist_ok=True)
        for built, target in staged:
            with target.open("wb" if args.overwrite else "xb") as output:
                output.write(built.read_bytes())
            print(target)


if __name__ == "__main__":
    main()
