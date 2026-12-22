"""UT-LINK-1..8: `fprime-rust-ac verify` over real links, and its parsing of each linker's map format"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import List

import pytest

from conftest import FIXTURES
from fprime_rust.autocode import verify
from fprime_rust.autocode.__main__ import main

SPACEWASM = FIXTURES / "spacewasm" / "fprime_spacewasm"
needs_toolchain = pytest.mark.skipif(
    not sys.platform.startswith("linux") or any(shutil.which(tool) is None for tool in ("rustc", "cc", "nm")),
    reason="needs rustc, cc and nm on Linux")

RUST = """
#[no_mangle] pub extern "C" fn {name}(x: u32) -> u32 {{ format!("{{x}}").parse::<u32>().unwrap() }}
"""
MARKER = '#[no_mangle] pub extern "C" fn fprime_rust_runtime_marker() -> u32 { 1 }\n'
C_MAIN = "unsigned one(unsigned); unsigned two(unsigned); int main(void) { return (int)(%s); }\n"


def staticlib(directory: Path, name: str, source: str) -> Path:
    (directory / f"{name}.rs").write_text(source, encoding="utf-8")
    archive = directory / f"lib{name}.a"
    subprocess.run(["rustc", "--edition", "2021", "--crate-type", "staticlib", "-C", "panic=abort", "-C", "lto=fat",
                    "-C", "codegen-units=1", "-O", "-o", str(archive), str(directory / f"{name}.rs")], check=True)
    return archive


def link(directory: Path, call: str, archives: List[Path]) -> List[str]:
    """Link a C program over ``archives``; the `verify` arguments for it, expecting the first archive only"""
    (directory / "main.c").write_text(C_MAIN % call, encoding="utf-8")
    subprocess.run(["cc", "main.c", *map(str, archives), "-lpthread", "-ldl", "-lm", "-Wl,--allow-multiple-definition",
                    "-Wl,-u,fprime_rust_runtime_marker", "-Wl,-Map=main.map", "-o", "main"], check=True, cwd=directory)
    return ["verify", "--executable", str(directory / "main"), "--map", str(directory / "main.map"),
            "--archive", str(archives[0]), "--lock", str(directory / "Cargo.lock")]


@needs_toolchain
def test_ut_link_1_one_archive_passes(tmp_path: Path, capsys):
    both = staticlib(tmp_path, "both", RUST.format(name="one") + RUST.format(name="two") + MARKER)
    assert main(link(tmp_path, "one(1) + two(2)", [both])) == 0, capsys.readouterr().err


@needs_toolchain
def test_ut_link_2_two_staticlibs_fail_naming_both_problems(tmp_path: Path, capsys):
    """The layout this library replaces: it links and runs, with two copies of std in the executable"""
    one = staticlib(tmp_path, "one", RUST.format(name="one") + MARKER)
    two = staticlib(tmp_path, "two", RUST.format(name="two"))
    assert main(link(tmp_path, "one(1) + two(2)", [one, two])) == 1
    errors = capsys.readouterr().err
    assert "the link took them from" in errors and str(two) in errors
    assert "is defined 2 times" in errors
    assert "2 copies of the Rust core library" in errors


@pytest.mark.parametrize("line", [
    "sub/liba.a(x.y-cgu.0.rcgu.o)",
    " .text.f  0x0000000000401000       0x1b sub/liba.a(x.y-cgu.0.rcgu.o)",
    "                0x0000000000401000       0x1b sub/liba.a(x.y-cgu.0.rcgu.o)",
    "          401000           401000       1b    16         sub/liba.a(x.y-cgu.0.rcgu.o):(.text.f)",
    "[  7] sub/liba.a[3](x.y-cgu.0.rcgu.o)",
])
def test_ut_link_3_map_formats(line: str, tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    padding = " *fill*         0x0000000000400ff0       0x10 \n"
    assert verify.linked_archives(f"{padding}{line}\nsub/main.o\n") == {str(tmp_path / "sub" / "liba.a")}


def test_ut_link_3_map_lines_naming_an_archive_only_as_a_reference_are_ignored():
    assert verify.linked_archives("libc.so.6                     sub/liba.a(x.y-cgu.0.rcgu.o) (memcpy@@GLIBC_2.14)\n") == set()


@pytest.mark.parametrize("content, rust", [
    (b"\0_RNvNtCs8uuN1nrGffB_4core9panicking9panic_fmt\0", True),
    (b"\0_ZN4core9panicking9panic_fmt17h0123456789abcdefE\0", True),
    (b"\0GCC: (Ubuntu) 13.2.0\0rustc version 1.87.0 (17067e9ac 2025-05-09)\0", True),
    (b"\0_ZN2Fw9ObjBaseC2EPKc\0_ZN4core6EngineC2Ev\0_RemoteControl\0GCC: (Ubuntu) 13.2.0\0", False),
])
def test_ut_link_3_rust_archives_are_known_by_content(content: bytes, rust: bool, tmp_path: Path):
    (tmp_path / "liba.a").write_bytes(b"!<arch>\n" + content)
    assert verify.holds_rust(tmp_path / "liba.a") == rust


def test_ut_link_3_unreadable_archives_are_reported(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    problem, = verify.check_link("gone/liba.a(x.o)\n", tmp_path / "liba.a")
    assert "cannot be read" in problem and str(tmp_path / "gone" / "liba.a") in problem


def lock(path: Path, version: str) -> Path:
    path.write_text((SPACEWASM / "Cargo.lock").read_text().replace("1.2.3", version), encoding="utf-8")
    return path


def test_ut_link_4_spacewasm_version_must_be_the_pinned_one(tmp_path: Path):
    image = b"\0/registry/spacewasm-1.2.3/src/a.rs\0/registry/spacewasm_c_api-1.2.3/src/b.rs\0"
    same = lock(tmp_path / "same.lock", "1.2.3")
    assert verify.check_spacewasm(image, same, SPACEWASM) == []
    assert len(verify.check_spacewasm(image, lock(tmp_path / "other.lock", "1.2.4"), SPACEWASM)) == 2
    embedded = verify.check_spacewasm(image + b"/registry/spacewasm-0.9.0/src/a.rs", same, SPACEWASM)
    assert embedded == ["spacewasm: executable embeds version 0.9.0, F Prime pins 1.2.3"]
    assert verify.check_spacewasm(b"", same, SPACEWASM) == ["spacewasm: no trace of the crate in the executable"]


def test_ut_link_5_two_toolchains_are_reported():
    commits = [b"/rustc/" + digit * 40 + b"/library/core/src/x.rs" for digit in (b"a", b"b")]
    assert verify.check_image(commits[0] * 2) == []
    assert "std of 2 Rust toolchains" in verify.check_image(b"".join(commits))[0]


NO_STD = """#![no_std]
#[panic_handler] fn panic(_: &core::panic::PanicInfo) -> ! {{ loop {{}} }}
#[no_mangle] pub extern "C" fn {name}(x: u32) -> u32 {{ x }}
"""


def renamed_members(archive: Path) -> Path:
    """``archive`` repacked with member names that say nothing about rustc"""
    unpacked = archive.parent / f"{archive.stem}-members"
    unpacked.mkdir()
    subprocess.run(["ar", "x", str(archive)], check=True, cwd=unpacked)
    archive.unlink()
    for number, member in enumerate(sorted(unpacked.iterdir())):
        member.rename(unpacked / f"part{number}.o")
    subprocess.run(["ar", "crs", str(archive), *sorted(path.name for path in unpacked.iterdir())], check=True, cwd=unpacked)
    return archive


@needs_toolchain
def test_ut_link_7_a_second_rust_archive_is_found_whatever_its_members_are_called(tmp_path: Path, capsys):
    """The second archive contributes one function: no runtime symbol, no `core`, no telling member name"""
    one = staticlib(tmp_path, "one", RUST.format(name="one") + MARKER)
    two = renamed_members(staticlib(tmp_path, "two", NO_STD.format(name="two")))
    assert main(link(tmp_path, "one(1) + two(2)", [one, two])) == 1
    errors = capsys.readouterr().err
    assert "the link took them from" in errors and str(two) in errors


LINK_PROJECT = """
cmake_minimum_required(VERSION 3.24)
project(Link C)
list(APPEND CMAKE_MODULE_PATH "{cmake}")
set(FPRIME_RUST_AC "{tool}")
set(FPRIME_RUST_VERIFY_LINK ON)
include(FprimeRustVerifyLink)
add_executable(accepted accepted.c)
target_link_libraries(accepted PRIVATE "{one}" pthread dl m)
add_executable(rejected main.c)
target_link_libraries(rejected PRIVATE "{one}" "{two}" pthread dl m)
foreach(NAME IN ITEMS accepted rejected)
    file(MAKE_DIRECTORY "${{CMAKE_CURRENT_BINARY_DIR}}/fprime_rust/${{NAME}}")
    file(TOUCH "${{CMAKE_CURRENT_BINARY_DIR}}/fprime_rust/${{NAME}}/Cargo.lock")
    target_link_options(${{NAME}} PRIVATE "LINKER:-u,fprime_rust_runtime_marker" "LINKER:--allow-multiple-definition")
    fprime_rust_verify_link(${{NAME}} "{one}")
    add_custom_command(TARGET ${{NAME}} POST_BUILD COMMAND "${{CMAKE_COMMAND}}" -E touch ${{NAME}}.installed)
endforeach()
"""


@needs_toolchain
@pytest.mark.skipif(shutil.which("cmake") is None or shutil.which("fprime-rust-ac") is None, reason="needs cmake and fprime-rust-ac")
@pytest.mark.parametrize("generator, program", [("Ninja", "ninja"), ("Unix Makefiles", "make")])
def test_ut_link_8_a_rejected_executable_fails_every_build(generator: str, program: str, tmp_path: Path):
    """...and is neither left in the build tree nor passed on to later post-build steps, such as F Prime's install"""
    if shutil.which(program) is None:
        pytest.skip(f"{program} not on PATH")
    one = staticlib(tmp_path, "one", RUST.format(name="one") + MARKER)
    two = staticlib(tmp_path, "two", RUST.format(name="two"))
    (tmp_path / "main.c").write_text(C_MAIN % "one(1) + two(2)", encoding="utf-8")
    (tmp_path / "accepted.c").write_text(C_MAIN % "one(1)", encoding="utf-8")
    (tmp_path / "CMakeLists.txt").write_text(LINK_PROJECT.format(
        cmake=Path(__file__).resolve().parents[1] / "cmake", tool=shutil.which("fprime-rust-ac"), one=one, two=two), encoding="utf-8")
    build = tmp_path / "build"
    subprocess.run(["cmake", "-S", str(tmp_path), "-B", str(build), "-G", generator], check=True, capture_output=True)
    subprocess.run(["cmake", "--build", str(build), "--target", "accepted"], check=True, capture_output=True)
    assert (build / "accepted").is_file() and (build / "accepted.installed").is_file()
    for _ in range(2):
        result = subprocess.run(["cmake", "--build", str(build), "--target", "rejected"], capture_output=True, text=True, check=False)
        assert result.returncode != 0 and "copies of the Rust core library" in result.stdout + result.stderr
        assert not (build / "rejected").exists() and not (build / "rejected.installed").exists()


MARKER_SYMBOL = "0000000000001000 T fprime_rust_runtime_marker\n"


@pytest.mark.parametrize("panic_fmt", [
    "_RNvNtCs8uuN1nrGffB_4core9panicking9panic_fmt",   # v0
    "_ZN4core9panicking9panic_fmt17h0123456789abcdefE",  # legacy, as the std of older toolchains is mangled
])
def test_ut_link_6_core_is_counted_in_either_mangling(panic_fmt: str):
    one = MARKER_SYMBOL + f"0000000000002000 t {panic_fmt}\n"
    assert verify.check_symbols(verify.defined_symbols(one)) == []
    two = one + f"0000000000003000 t {panic_fmt}\n"
    assert verify.check_symbols(verify.defined_symbols(two)) == [
        "2 copies of the Rust core library are linked (core::panicking::panic_fmt definitions)"]
    assert verify.check_symbols(verify.defined_symbols(MARKER_SYMBOL)) == [
        "0 copies of the Rust core library are linked (core::panicking::panic_fmt definitions)"]
