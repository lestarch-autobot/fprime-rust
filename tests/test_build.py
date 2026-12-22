"""UT-BUILD-1..5 over a configured F Prime build of tests/project (set FPRIME_RUST_FIXTURE_BUILD to the build cache)

The fixture build itself takes minutes: `cd tests/project && fprime-util generate --ut && fprime-util check`, then
`FPRIME_RUST_FIXTURE_BUILD=tests/project/build-fprime-automatic-native-ut pytest tests/test_build.py`.
"""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[1] / "tests" / "project"
BUILD = os.environ.get("FPRIME_RUST_FIXTURE_BUILD")
needs_build = pytest.mark.skipif(BUILD is None, reason="FPRIME_RUST_FIXTURE_BUILD not set")
EXECUTABLES = ["Fixtures_PassiveFix_ut_exe", "Fixtures_QueuedFix_ut_exe", "Fixtures_ActiveFix_ut_exe",
               "Fixtures_UnifiedFix_ut_exe"]


@needs_build
@pytest.mark.parametrize("executable", EXECUTABLES)
def test_ut_build_1_one_archive_and_one_marker_per_executable(executable):
    build = Path(BUILD)
    ninja = (build / "build.ninja").read_text()
    link = next(line for line in ninja.splitlines() if f"LINK_LIBRARIES" in line and f"fprime_rust_{executable}.a" in line)
    assert link.count("libfprime_rust_") == 1, link
    symbols = subprocess.run(["nm", str(build / "bin" / "Linux" / executable)], check=True, capture_output=True, text=True).stdout
    assert len(re.findall(r" T fprime_rust_runtime_marker$", symbols, re.M)) == 1


@needs_build
def test_ut_build_2_module_without_annotation_runs_no_cargo():
    build = Path(BUILD)
    assert not (build / "Fixtures" / "Ports" / "fprime_rust").exists()
    for executable in EXECUTABLES:
        assert (build / "Fixtures" / executable.replace("Fixtures_", "").replace("_ut_exe", "") / "fprime_rust" / executable).is_dir()


FRAMEWORK = PROJECT.parents[1] / "lib" / "fprime"


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake not on PATH")
@pytest.mark.skipif(not (FRAMEWORK / "cmake" / "FPrime.cmake").exists(),
                    reason="lib/fprime submodule not initialized (git submodule update --init)")
def test_ut_build_2_missing_cargo_fails_configure_naming_it(tmp_path):
    result = subprocess.run(["cmake", str(PROJECT), "-DFPRIME_RUST_CARGO=/nonexistent/cargo", "-G", "Ninja",
                             f"-DFPRIME_FRAMEWORK_PATH={FRAMEWORK}"],
                            cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode != 0
    assert "/nonexistent/cargo" in result.stderr + result.stdout


def generate(project: Path, *options: str) -> None:
    result = subprocess.run(["fprime-util", "generate", *options], cwd=project, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def framework_project(directory: Path) -> Path:
    """A project of one Rust component whose `.rs` does not exist yet"""
    component = directory / "Comp"
    component.mkdir(parents=True)
    (directory / "CMakeLists.txt").write_text((PROJECT / "CMakeLists.txt").read_text().replace("Fixtures\")", "Comp\")"))
    (directory / "settings.ini").write_text(
        f"[fprime]\nproject_root: .\nframework_path: {FRAMEWORK}\nlibrary_locations: {PROJECT.parents[1]}\n"
        "default_cmake_options: FPRIME_ENABLE_FRAMEWORK_UTS=OFF\n                       FPRIME_ENABLE_AUTOCODER_UTS=OFF\n")
    (component / "CMakeLists.txt").write_text(
        'register_fprime_module(AUTOCODER_INPUTS "${CMAKE_CURRENT_LIST_DIR}/Fresh.fpp")\n')
    (component / "Fresh.fpp").write_text(
        "module Fix {\n  @ fprime-rust\n  passive component Fresh {\n    sync input port run: Svc.Sched\n    time get port timeCaller\n    import Fw.Event\n    event Ran severity activity low format \"ran\"\n  }\n}\n")
    return directory


@pytest.mark.skipif(shutil.which("fprime-util") is None or not (FRAMEWORK / "cmake" / "FPrime.cmake").exists(),
                    reason="needs fprime-util and the lib/fprime submodule")
def test_ut_build_3_configure_seeds_a_missing_implementation_once(tmp_path):
    project = framework_project(tmp_path / "project")
    seed = project / "Comp" / "Fresh.rs"
    generate(project)
    assert "impl Component for Fresh" in seed.read_text()
    seed.write_text(seed.read_text() + "// edited\n")
    generate(project, "-f")
    assert seed.read_text().endswith("// edited\n")


@needs_build
def test_ut_build_4_sequencer_and_components_share_the_archive():
    """The executable linking Svc.WasmSequencer takes spacewasm from its own archive and F Prime's is not on its link line"""
    ninja = (Path(BUILD) / "build.ninja").read_text()
    link = next(line for line in ninja.splitlines()
                if "LINK_LIBRARIES" in line and "fprime_rust_Fixtures_UnifiedFix_ut_exe.a" in line)
    assert "libSvc_WasmSequencer.a" in link and "libfprime_spacewasm.a" not in link


@needs_build
def test_ut_build_5_every_rust_source_of_a_module_rebuilds_the_archive():
    """`unconnected.rs` is included by `PassiveFix.rs` with `mod`; cargo is rerun when it changes"""
    ninja = (Path(BUILD) / "build.ninja").read_text()
    builds = [line for line in ninja.splitlines()
              if line.startswith("build ") and "libfprime_rust_Fixtures_PassiveFix_ut_exe.a" in line.split(":")[0]]
    assert len(builds) == 1 and "PassiveFix/unconnected.rs" in builds[0] and "PassiveFix/PassiveFix.rs" in builds[0]
