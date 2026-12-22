"""fprime_rust.autocode.__main__: the ``fprime-rust-ac`` command

``bindings``: generate the C++ shim, Rust base module and template of every ``@ fprime-rust`` component in a
module's translation units (model from ``fpp-cache/stdout.txt``). ``crate``: emit the deployment workspace.
Both accept ``--dry-run`` to list the files that would be written, one per line, without writing. ``verify``:
fail when a linked executable holds more than one Rust archive or std.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List

from . import cpp_shim, rust_base, rust_template
from .cargo_files import CrateError
from .crate import CrateMember, SpacewasmSource, workspace_files, write_if_changed
from .model import ModelError, load_module_model
from .verify import verify
from .view import ModelView, UnsupportedElement


ANNOTATION = re.compile(r"^\s*@\s*fprime-rust\s*$", re.MULTILINE)


def has_rust_component(units: List[Path]) -> bool:
    """Cheap pre-filter: a module without an `@ fprime-rust` annotation never loads the model (a no-op)"""
    return any(ANNOTATION.search(unit.read_text(encoding="utf-8", errors="replace")) for unit in units if unit.is_file())


def bindings_files(build_dir: Path, output: Path, prefixes: List[Path], units: List[Path]) -> Dict[Path, str]:
    """Generated files of a module as {path: content}; the user template seed is included only when absent"""
    if not has_rust_component(units):
        return {}
    model = load_module_model(build_dir, units)
    model_name = ", ".join(unit.name for unit in units)
    files: Dict[Path, str] = {}
    for view in ModelView(model, prefixes).views():
        template = rust_template.generate(view)
        files[output / f"{view.name}.hpp"] = cpp_shim.generate_hpp(view, model_name)
        files[output / f"{view.name}.cpp"] = cpp_shim.generate_cpp(view, model_name)
        files[output / f"{view.base_module}.rs"] = rust_base.generate(view, model_name)
        files[output / f"{view.name}.template.rs"] = template
        seed = user_file_for(view.name, units)
        if seed is not None and not seed.exists():
            files[seed] = template
    return files


def component_specs(build_dir: Path, output: Path, prefixes: List[Path], units: List[Path]) -> List[str]:
    """``Ns.Comp=<base.rs>=<Comp.rs>`` of every Rust component in the module, for the ``crate`` subcommand"""
    if not has_rust_component(units):
        return []
    model = load_module_model(build_dir, units)
    return [f"{view.qualified_name}={output / (view.base_module + '.rs')}={user_file_for(view.name, units)}"
            for view in ModelView(model, prefixes).views()]


def user_file_for(component_name: str, units: List[Path]) -> Path:
    """Where the user's ``<Comp>.rs`` lives: next to the translation unit defining the component"""
    for unit in units:
        if unit.stem == component_name:
            return unit.with_name(f"{component_name}.rs")
    return units[0].with_name(f"{component_name}.rs") if units else None


def parse_member(spec: str) -> CrateMember:
    """``Ns.Comp=<base.rs>=<User.rs>``"""
    try:
        qualified, base, user = spec.split("=", 2)
    except ValueError:
        raise argparse.ArgumentTypeError(f"--component expects Ns.Comp=<base.rs>=<Comp.rs>, got {spec!r}") from None
    return CrateMember(qualified, Path(base), Path(user))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fprime-rust-ac", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    bindings = sub.add_parser("bindings", help="generate the per-module shim, base module and template")
    bindings.add_argument("build_dir", type=Path, help="module build directory containing fpp-cache/stdout.txt")
    bindings.add_argument("--output-directory", type=Path, required=True)
    bindings.add_argument("--prefixes", type=Path, nargs="+", required=True, help="FPRIME_BUILD_LOCATIONS")
    bindings.add_argument("--translation-units", type=Path, nargs="+", required=True)
    bindings.add_argument("--dry-run", action="store_true")
    components = sub.add_parser("components", help="list the module's Rust components as Ns.Comp=<base.rs>=<Comp.rs>")
    components.add_argument("build_dir", type=Path)
    components.add_argument("--output-directory", type=Path, required=True)
    components.add_argument("--prefixes", type=Path, nargs="+", required=True)
    components.add_argument("--translation-units", type=Path, nargs="+", required=True)
    crate = sub.add_parser("crate", help="emit the deployment-level Cargo workspace")
    crate.add_argument("--output-directory", type=Path, required=True)
    crate.add_argument("--target", required=True, help="executable name; the archive is libfprime_rust_<target>.a")
    crate.add_argument("--runtime", type=Path, required=True, help="path of the fprime-rust runtime crate")
    crate.add_argument("--component", type=parse_member, action="append", default=[], help="Ns.Comp=<base.rs>=<Comp.rs>")
    crate.add_argument("--spacewasm", type=Path, help="F Prime's Svc/WasmSequencer/fprime_spacewasm, absorbed as a member")
    crate.add_argument("--cargo", default="cargo", help="cargo executable fetching the locked crates of --spacewasm")
    crate.add_argument("--dry-run", action="store_true")
    link = sub.add_parser("verify", help="check that a linked executable holds one Rust archive and one Rust std")
    link.add_argument("--executable", type=Path, required=True)
    link.add_argument("--map", type=Path, required=True, help="linker map of the executable")
    link.add_argument("--archive", type=Path, required=True, help="the one Rust archive the executable may link")
    link.add_argument("--lock", type=Path, required=True, help="Cargo.lock of the unified workspace")
    link.add_argument("--nm", default="nm")
    link.add_argument("--spacewasm", type=Path, help="F Prime's fprime_spacewasm crate, whose locked versions must be linked")
    link.add_argument("--remove-rejected", action="store_true", help="delete the executable when a check fails")
    return parser


def crate_files(args: argparse.Namespace) -> Dict[Path, str]:
    """Files of the ``crate`` subcommand; with ``--spacewasm`` its registry crates are unpacked into the workspace first"""
    if not args.spacewasm:
        return workspace_files(args.output_directory, args.target, args.runtime, args.component)
    with tempfile.TemporaryDirectory() as scratch:  # --dry-run writes nothing to the output directory
        source = SpacewasmSource.vendor(args.spacewasm, args.cargo, Path(scratch) if args.dry_run else args.output_directory)
        return workspace_files(args.output_directory, args.target, args.runtime, args.component, source)


def emit(files: Dict[Path, str], dry_run: bool) -> None:
    for path in sorted(files):
        if dry_run:
            print(path)
        else:
            write_if_changed(path, files[path])


def main(argv: List[str] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "bindings":
            files = bindings_files(args.build_dir, args.output_directory, args.prefixes, args.translation_units)
        elif args.command == "components":
            for spec in component_specs(args.build_dir, args.output_directory, args.prefixes, args.translation_units):
                print(spec)
            return 0
        elif args.command == "verify":
            problems = verify(args.executable, args.map, args.archive, args.lock, args.nm, args.spacewasm)
            for problem in problems:
                print(f"[ERROR] fprime-rust-ac verify: {args.executable.name}: {problem}", file=sys.stderr)
            if problems and args.remove_rejected:
                args.executable.unlink()
            return 1 if problems else 0
        else:
            files = crate_files(args)
    except (CrateError, ModelError, UnsupportedElement, OSError, subprocess.CalledProcessError) as error:
        print(f"[ERROR] fprime-rust-ac: {error}", file=sys.stderr)
        return 1
    emit(files, args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
