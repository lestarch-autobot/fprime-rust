"""fprime_rust.autocode.crate:

Emits the deployment-level Cargo workspace (REQ-FprimeRust-018): one rlib member per Rust component wrapping
its generated base module and the user's ``<Comp>.rs``, and one staticlib root whose ``lib.rs`` re-exports
every member and the runtime, so each executable links exactly one Rust archive.

An executable that also links F Prime's ``Svc/WasmSequencer`` gets that component's Rust crate
(``fprime_spacewasm``) and the crate it wraps (``spacewasm_c_api``) as rlib members (REQ-FprimeRust-041): same
sources, build scripts and locked versions as F Prime's own build, but no ``staticlib`` output and no
``#[panic_handler]``, because the single archive carries one Rust std and std owns the panic handler.
``spacewasm_c_api`` needs its own manifest for that: as published it always builds a ``staticlib`` as well, which a
``no_std`` crate cannot do without defining the panic handler.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from .cargo_files import (CrateError, dump_toml, load_toml, lock_file, path_package)

CLIPPY_DENY = ("unwrap_used", "expect_used", "indexing_slicing", "arithmetic_side_effects")
PROFILE_SETTINGS = ["panic = \"abort\"", "lto = true", "codegen-units = 1"]
#: As in F Prime's own spacewasm build: integer overflow panics in the dev profile only
OVERFLOW_CHECKS = {"dev": "true", "release": "false"}
MEMBER_VERSION = "0.1.0"
SPACEWASM_MEMBER = "fprime_spacewasm"
SPACEWASM_C_API = "spacewasm_c_api"
#: Feature of `spacewasm_c_api` that defines `#[panic_handler]`; std defines it in the unified archive
PANIC_HANDLER_FEATURE = "provide-panic-handler"
#: Directory of the workspace holding the unpacked registry crates, and the lock file they were unpacked for. Cargo skips
#: dot files in a directory of vendored crates.
VENDOR = "vendor"
VENDORED_LOCK = ".Cargo.lock"


@dataclass(frozen=True)
class CrateMember:
    """One Rust component in the workspace"""

    qualified_name: str   # Ns.Comp
    base_file: Path       # generated <comp>_base.rs
    user_file: Path       # user <Comp>.rs

    @property
    def name(self) -> str:
        return self.qualified_name.replace(".", "_").lower()

    @property
    def component_name(self) -> str:
        return self.qualified_name.rsplit(".", 1)[-1]

    @property
    def base_module(self) -> str:
        return f"{self.component_name.lower()}_base"

    @property
    def user_module(self) -> str:
        return self.component_name.lower()


def root_crate_name(target: str) -> str:
    return f"fprime_rust_{target}"


def toml_path(path: Path) -> str:
    return path.resolve().as_posix()


@dataclass(frozen=True)
class SpacewasmSource:
    """Where the Rust side of F Prime's ``Svc/WasmSequencer`` lives"""

    #: F Prime's ``Svc/WasmSequencer/fprime_spacewasm``
    crate: Path
    #: ``spacewasm_c_api`` as cargo unpacked it for that crate's ``Cargo.lock``
    c_api: Path

    @classmethod
    def vendor(cls, crate: Path, cargo: str, workspace: Path) -> "SpacewasmSource":
        """Unpack the registry crates ``crate`` locks into ``workspace``, unless they already are: from then on neither
        configuring nor building needs the network or cargo's registry cache"""
        directory, lock = workspace / VENDOR, crate / "Cargo.lock"
        locked = [package for package in load_toml(lock).get("package", []) if package["name"] == SPACEWASM_C_API]
        if len(locked) != 1:
            raise CrateError(f"{lock}: expected one version of {SPACEWASM_C_API}, found {[package['version'] for package in locked]}")
        stamp = directory / VENDORED_LOCK
        if not stamp.is_file() or stamp.read_bytes() != lock.read_bytes():
            unpacked = workspace / f"{VENDOR}.tmp"
            _cargo_vendor(crate, cargo, unpacked)
            shutil.copyfile(lock, unpacked / VENDORED_LOCK)
            shutil.rmtree(directory, ignore_errors=True)
            unpacked.rename(directory)
        c_api = directory / f"{SPACEWASM_C_API}-{locked[0]['version']}"
        _check_vendored(c_api, locked[0].get("checksum"))
        return cls(crate, c_api)


def _check_vendored(crate: Path, checksum: Optional[str]) -> None:
    """Hold an unpacked registry crate to the checksum F Prime locks and its files to the hashes cargo recorded. Cargo does
    this for the crates it takes from the vendor directory, not for a workspace member such as ``spacewasm_c_api``"""
    recorded = json.loads((crate / ".cargo-checksum.json").read_text(encoding="utf-8"))
    changed = [name for name, digest in recorded["files"].items()
               if not (crate / name).is_file() or hashlib.sha256((crate / name).read_bytes()).hexdigest() != digest]
    if recorded.get("package") != checksum or changed:
        raise CrateError(f"{crate} is not the crate F Prime locks (checksum {recorded.get('package')}, locked {checksum}; changed "
                         f"files: {', '.join(changed) or 'none'}). Delete {crate.parent} and generate again")


def _cargo_vendor(crate: Path, cargo: str, directory: Path) -> None:
    """``cargo vendor`` of ``crate`` into a fresh ``directory``: from cargo's cache when complete, else from the registry"""
    command = [cargo, "vendor", "--locked", "--versioned-dirs", "--manifest-path", str(crate / "Cargo.toml"), str(directory.resolve())]
    for options in (["--offline"], []):
        shutil.rmtree(directory, ignore_errors=True)
        directory.parent.mkdir(parents=True, exist_ok=True)
        result = subprocess.run(command + options, cwd=crate, capture_output=True, text=True, check=False)
        if result.returncode == 0:
            return
    raise CrateError(f"cannot fetch the crates locked by {crate / 'Cargo.lock'}. Without network access, fill cargo's cache "
                     f"beforehand: cargo fetch --locked --manifest-path {crate / 'Cargo.toml'}\n{result.stderr.strip()}")


def spacewasm_members(source: SpacewasmSource) -> Dict[str, str]:
    """The two spacewasm members and the source of their registry crates as {path relative to the workspace: content}"""
    header = "# Generated by fprime-rust-ac crate from {}; do not edit\n"
    manifest, c_api = load_toml(source.crate / "Cargo.toml"), load_toml(source.c_api / "Cargo.toml")
    dependencies = dict(manifest.get("dependencies", {}))
    used = dependencies.get(SPACEWASM_C_API)
    if manifest.get("package", {}).get("name") != SPACEWASM_MEMBER or not isinstance(used, dict):
        raise CrateError(f"{source.crate / 'Cargo.toml'}: not F Prime's {SPACEWASM_MEMBER} crate (unexpected name or dependencies)")
    published = c_api.get("features", {})
    enabled = used.get("features", []) + (published.get("default", []) if used.get("default-features", True) else [])
    dependencies[SPACEWASM_C_API] = {"path": f"../{SPACEWASM_C_API}",
                                     "features": sorted(set(enabled) - {PANIC_HANDLER_FEATURE})}
    # No `default`: cargo builds workspace members with it, which would bring the panic handler back. No optional
    # dependencies either: they only serve the published crate's header generation and are not in F Prime's lock.
    features = {name: [item for item in value if not item.startswith("dep:")]
                for name, value in published.items() if name != "default"}
    return {
        f"{SPACEWASM_MEMBER}/Cargo.toml": header.format(source.crate) + _rlib_manifest(
            source.crate, manifest, dependencies, manifest.get("features", {})),
        f"{SPACEWASM_C_API}/Cargo.toml": header.format(source.c_api) + _rlib_manifest(
            source.c_api, c_api, c_api.get("dependencies", {}), features),
        ".cargo/config.toml": header.format(source.crate) + dump_toml({
            "source": {"crates-io": {"replace-with": "vendored"}, "vendored": {"directory": VENDOR}}}),
        # Its build script looks the configuration up next to the manifest
        f"{SPACEWASM_C_API}/include/config.rs": f'include!("{toml_path(source.c_api / "include" / "config.rs")}");\n',
    }


def _rlib_manifest(directory: Path, manifest: Dict[str, Any], dependencies: Dict[str, Any], features: Dict[str, Any]) -> str:
    """Manifest building the crate in ``directory`` as an rlib; profiles belong to the workspace root"""
    package = {key: manifest["package"][key] for key in ("name", "version", "edition", "rust-version")
               if key in manifest["package"]}
    return dump_toml({
        "package": {**package, "publish": False, "build": toml_path(directory / "build.rs")},
        "lib": {"path": toml_path(directory / "src" / "lib.rs"), "crate-type": ["rlib"], "test": False, "doctest": False},
        "features": features,
        "dependencies": dependencies,
        "lints": {},  # third-party code: explicitly not under the workspace lints
    })


def workspace_files(output: Path, target: str, runtime: Path, members: List[CrateMember],
                    spacewasm: Optional[SpacewasmSource] = None) -> Dict[Path, str]:
    """The workspace as {path: content}, deterministic in member order; ``spacewasm`` is set when the
    executable links ``Svc_WasmSequencer``"""
    members = sorted(members, key=lambda member: member.name)
    root = root_crate_name(target)
    files: Dict[Path, str] = {}
    member_dirs = [member.name for member in members] + ([SPACEWASM_MEMBER, SPACEWASM_C_API] if spacewasm else []) + [root]
    workspace = ["# Generated by fprime-rust-ac crate; do not edit", "[workspace]", "resolver = \"2\"",
                 "members = [" + ", ".join(f'"{name}"' for name in member_dirs) + "]", "",
                 "[workspace.lints.rust]", "unsafe_op_in_unsafe_fn = \"deny\"", "unused_must_use = \"deny\"", "",
                 "[workspace.lints.clippy]"] + [f"{lint} = \"deny\"" for lint in CLIPPY_DENY] + [""]
    for profile, checks in OVERFLOW_CHECKS.items():
        workspace += [f"[profile.{profile}]"] + PROFILE_SETTINGS + [f"overflow-checks = {checks}", ""]
    files[output / "Cargo.toml"] = "\n".join(workspace)
    for member in members:
        files[output / member.name / "Cargo.toml"] = "\n".join([
            "# Generated by fprime-rust-ac crate; do not edit", "[package]", f'name = "{member.name}"',
            f'version = "{MEMBER_VERSION}"', 'edition = "2021"', "", "[lib]", 'crate-type = ["rlib"]', "",
            "[dependencies]", f'fprime-rust = {{ path = "{toml_path(runtime)}" }}', "", "[lints]", "workspace = true", ""])
        files[output / member.name / "src" / "lib.rs"] = "\n".join([
            f"//! Generated by fprime-rust-ac crate; do not edit. Rust component `{member.qualified_name}`",
            "#![allow(non_snake_case, non_camel_case_types)]", "",
            f'#[path = "{toml_path(member.base_file)}"]', f"pub mod {member.base_module};",
            f'#[path = "{toml_path(member.user_file)}"]', f"pub mod {member.user_module};", "",
            f"pub use {member.base_module}::*;", ""])
    deps = [f'fprime-rust = {{ path = "{toml_path(runtime)}" }}'] + [
        f'{member.name} = {{ path = "../{member.name}" }}' for member in members]
    if spacewasm:
        files.update({output / path: content for path, content in spacewasm_members(spacewasm).items()})
        deps.append(f'{SPACEWASM_MEMBER} = {{ path = "../{SPACEWASM_MEMBER}" }}')
    files[output / root / "Cargo.toml"] = "\n".join([
        "# Generated by fprime-rust-ac crate; do not edit", "[package]", f'name = "{root}"', f'version = "{MEMBER_VERSION}"',
        'edition = "2021"', "", "[lib]", f'name = "{root}"', 'crate-type = ["staticlib"]', "", "[dependencies]"] + deps
        + ["", "[lints]", "workspace = true", ""])
    files[output / root / "src" / "lib.rs"] = "\n".join(
        [f"//! Generated by fprime-rust-ac crate; do not edit. Rust archive of executable `{target}`",
         "#![allow(non_snake_case)]", "", "pub use fprime_rust;"] + [f"pub use {member.name};" for member in members]
        + ([f"pub use {SPACEWASM_MEMBER};"] if spacewasm else []) + [""])
    files[output / "Cargo.lock"] = workspace_lock(root, runtime, members, spacewasm)
    return files


def workspace_lock(root: str, runtime: Path, members: List[CrateMember], spacewasm: Optional[SpacewasmSource]) -> str:
    """``Cargo.lock`` of the workspace: its path crates plus F Prime's own locked third-party packages, so cargo runs
    ``--locked`` and the spacewasm version is the one F Prime pins"""
    runtime_package = load_toml(runtime / "Cargo.toml")["package"]
    runtime_name = runtime_package["name"]
    packages = [path_package(runtime_name, runtime_package["version"], [])]
    packages += [path_package(member.name, MEMBER_VERSION, [runtime_name]) for member in members]
    dependencies = [runtime_name] + [member.name for member in members]
    if spacewasm:
        # A path member carries no source or checksum in a lock file; everything else keeps F Prime's entry
        packages += [{key: value for key, value in package.items() if key not in ("source", "checksum")}
                     if package["name"] == SPACEWASM_C_API else package
                     for package in load_toml(spacewasm.crate / "Cargo.lock").get("package", [])]
        dependencies.append(SPACEWASM_MEMBER)
    return lock_file(packages + [path_package(root, MEMBER_VERSION, dependencies)])


def write_if_changed(path: Path, content: str) -> bool:
    """Write ``content`` to ``path`` unless identical, keeping mtimes (and cargo's fingerprints) stable"""
    if path.is_file() and path.read_text(encoding="utf-8") == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return True
