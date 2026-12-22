"""fprime_rust.autocode.verify:

Post-link proof that an executable holds one Rust world (REQ-FprimeRust-042): one Rust static archive, one ``std``,
one allocator and panic runtime, and, when the executable carries the WasmSequencer, the ``spacewasm`` F Prime pins.

Three independent sources are read: the linker map (which archives contributed Rust objects), the executable's
symbols (how many copies of the runtime are defined) and the executable's bytes (panic locations name the rustc
commit of ``std`` and the version of every registry crate they come from).
"""
from __future__ import annotations

import os
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set

from .cargo_files import load_toml

#: `<archive>.a(<member>)` (GNU ld, lld) or `<archive>.a[<index>](<member>)` (Apple ld). The line starts with the archive
#: (no two spaces in a row: those separate map columns) or with one of the linkers' address columns.
ARCHIVE_MEMBER = re.compile(
    r"^(?:[ \t]*(?:\S+[ \t]+)?0x[0-9a-fA-F]+[ \t]+0x[0-9a-fA-F]+[ \t]+"  # GNU ld: [section] address size
    r"|[ \t]*(?:[0-9a-fA-F]+[ \t]+){3}\d+[ \t]+"  # lld: vma lma size align
    r"|\[[ \t]*\d+\][ \t]+)?"  # Apple ld: [ file index]
    r"(?P<archive>\S(?:[^\n(\[\t ]| (?! ))*\.(?:a|lib|rlib))(?:\[\d+\])?\([^()\n]+\)", re.MULTILINE)
#: What rustc leaves in an archive whatever its members are called: the standard library's symbols, v0 or legacy
#: mangled (every Rust staticlib bundles `core`), or the compiler's name in an object's comment section
RUST_CODE = re.compile(
    rb"_R[0-9A-Za-z_.$]*Cs[0-9A-Za-z]+_(?:4core|5alloc|3std|17compiler_builtins)"
    rb"|_ZN(?:4core|5alloc|3std|17compiler_builtins)[0-9A-Za-z_.$]+17h[0-9a-f]{16}E"
    rb"|rustc version \d+\.\d+\.\d+")
#: Symbol lines of `nm`: address, type letter, name
SYMBOL = re.compile(r"^[0-9a-fA-F]+ (?P<type>[A-Za-z]) (?P<name>\S+)$", re.MULTILINE)
#: Crates that exist once per Rust std; v0-mangled names carry `Cs<disambiguator>_<length><crate>`
STD_CRATES = ("core", "alloc", "std")
SPACEWASM_CRATES = ("spacewasm", "spacewasm_c_api")
#: Unmangled or shim symbols each Rust std defines exactly once
RUNTIME_SYMBOLS = ("rust_eh_personality", "rust_panic", "__rust_alloc", "__rust_dealloc", "__rust_realloc",
                   "__rust_alloc_zeroed", "__rdl_alloc", "__rust_start_panic", "rust_begin_unwind")
MARKER = "fprime_rust_runtime_marker"
#: `core::panicking::panic_fmt`, which every copy of `core` defines once, in v0 (rustc >= 1.90 std) or legacy mangling
PANIC_FMT = re.compile(r"_?(?:_RNvNtCs[0-9A-Za-z]+_4core9panicking9panic_fmt|_ZN4core9panicking9panic_fmt17h[0-9a-f]{16}E)")
RUSTC_SOURCE = re.compile(rb"/rustc/([0-9a-f]{40})/library/")


def linked_archives(link_map: str) -> Set[str]:
    """Archives that contributed at least one member to the link"""
    return {os.path.realpath(match["archive"]) for match in ARCHIVE_MEMBER.finditer(link_map)}


def holds_rust(archive: Path) -> bool:
    """Whether rustc compiled any part of ``archive``"""
    return RUST_CODE.search(archive.read_bytes()) is not None


def defined_symbols(nm_output: str) -> Counter:
    """How often each symbol is defined (local copies included, undefined and weak-undefined ones excluded)"""
    return Counter(match["name"] for match in SYMBOL.finditer(nm_output) if match["type"] not in "Uwv")


def runtime_definitions(symbols: Iterable[str], name: str) -> int:
    """Definitions of runtime symbol ``name``: plain, Mach-O underscored, or v0-mangled in the `__rustc` crate"""
    mangled = re.compile(rf"_?_RNv\w*___rustc{len(name)}_?{re.escape(name)}")
    return sum(1 for symbol in symbols if symbol in (name, f"_{name}") or mangled.fullmatch(symbol))


def crate_instances(symbols: Iterable[str], crate: str) -> Set[str]:
    """Distinct disambiguators of ``crate`` among v0-mangled symbols: one per compiled copy of the crate"""
    reference = re.compile(rf"Cs([0-9A-Za-z]+)_{len(crate)}{crate}")
    return {found for symbol in symbols if "_R" in symbol[:3] for found in reference.findall(symbol)}


def embedded_versions(image: bytes, crate: str) -> Set[str]:
    """Registry versions of ``crate`` named by the panic locations in ``image``"""
    pattern = re.compile(rb"/" + crate.encode() + rb"-(\d+\.\d+\.\d+[0-9A-Za-z.+-]*)/src/")
    return {version.decode() for version in pattern.findall(image)}


def check_link(link_map: str, archive: Path) -> List[str]:
    linked, expected = linked_archives(link_map), os.path.realpath(archive)
    unreadable = sorted(path for path in linked if not os.path.isfile(path))
    if unreadable:
        return [f"the linker map names archives that cannot be read: {', '.join(unreadable)}"]
    found = {path for path in linked if holds_rust(Path(path))}
    if found == {expected}:
        return []
    listing = ", ".join(sorted(found)) or "none"
    return [f"expected Rust objects from {expected} only, the link took them from: {listing}"]


def check_symbols(symbols: Counter) -> List[str]:
    problems = []
    definitions = list(symbols.elements())
    markers = runtime_definitions(definitions, MARKER)
    if markers != 1:
        problems.append(f"{MARKER} is defined {markers} times (0: runtime missing or executable stripped)")
    cores = sum(1 for symbol in definitions if PANIC_FMT.fullmatch(symbol))
    if cores != 1:
        problems.append(f"{cores} copies of the Rust core library are linked (core::panicking::panic_fmt definitions)")
    problems += [f"Rust runtime symbol {name} is defined {count} times" for name in RUNTIME_SYMBOLS
                 for count in [runtime_definitions(definitions, name)] if count > 1]
    problems += [f"{len(copies)} copies of crate {crate} are linked" for crate in STD_CRATES + SPACEWASM_CRATES
                 for copies in [crate_instances(symbols, crate)] if len(copies) > 1]
    return problems


def check_image(image: bytes) -> List[str]:
    toolchains = {commit.decode() for commit in RUSTC_SOURCE.findall(image)}
    return [f"std of {len(toolchains)} Rust toolchains is linked: {', '.join(sorted(toolchains))}"] if len(toolchains) > 1 else []


def _locked(lock: Path) -> Dict[str, List[Dict[str, Any]]]:
    packages: Dict[str, List[Dict[str, Any]]] = {}
    for package in load_toml(lock).get("package", []):
        packages.setdefault(package["name"], []).append(package)
    return packages


def check_spacewasm(image: bytes, lock: Path, crate: Path) -> List[str]:
    """The unified build uses exactly the spacewasm packages of F Prime's own ``fprime_spacewasm/Cargo.lock``"""
    problems = []
    unified, pinned = _locked(lock), _locked(crate / "Cargo.lock")
    for name in SPACEWASM_CRATES:
        locked = {package["version"] for package in unified.get(name, [])}
        if not pinned.get(name) or locked != {package["version"] for package in pinned[name]}:
            problems.append(f"{name}: workspace locks {sorted(locked)}, F Prime pins {[package['version'] for package in pinned.get(name, [])]}")
            continue
        foreign = embedded_versions(image, name) - {package["version"] for package in pinned[name]}
        if foreign:
            problems.append(f"{name}: executable embeds version {', '.join(sorted(foreign))}, F Prime pins {pinned[name][0]['version']}")
    if not embedded_versions(image, SPACEWASM_CRATES[0]):
        problems.append("spacewasm: no trace of the crate in the executable")
    return problems


def verify(executable: Path, link_map: Path, archive: Path, lock: Path, nm: str, spacewasm: Optional[Path]) -> List[str]:
    """Problems found in ``executable``; empty when it holds a single Rust world"""
    image = executable.read_bytes()
    nm_output = subprocess.run([nm, str(executable)], check=True, capture_output=True, text=True).stdout
    problems = check_link(link_map.read_text(encoding="utf-8", errors="replace"), archive)
    problems += check_symbols(defined_symbols(nm_output)) + check_image(image)
    if spacewasm:
        problems += check_spacewasm(image, lock, spacewasm)
    return problems
