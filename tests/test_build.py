"""UT-BUILD-1..4 over a configured F Prime build of tests/project (set FPRIME_RUST_FIXTURE_BUILD to the build cache)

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


def crates_of(executable: str) -> set:
    """Packages without a source in the lock file of an executable's Rust archive: those built from this machine's files"""
    lock = (Path(BUILD) / "rust" / executable / "Cargo.lock").read_text()
    packages = [package for package in lock.split("[[package]]")[1:] if "\nsource = " not in package]
    return {re.search(r'name = "(.*)"', package).group(1) for package in packages}


@needs_build
def test_ut_build_1_components_share_the_archive_of_their_executable():
    own = {"fprime-rust", "fprime_panic"}
    assert crates_of("Fixtures_PassiveFix_ut_exe") == own | {"fix_passivefix", "fprime_rust_Fixtures_PassiveFix_ut_exe"}
    assert crates_of("Fixtures_UnifiedFix_ut_exe") >= own | {"fix_passivefix", "fix_queuedfix", "fprime_spacewasm"}


@needs_build
def test_ut_build_2_module_without_annotation_has_no_crate():
    assert not list((Path(BUILD) / "Fixtures" / "Ports").rglob("Cargo.toml"))
    assert sorted(path.name for path in (Path(BUILD) / "rust").iterdir() if path.is_dir()) == sorted(EXECUTABLES)


FRAMEWORK = PROJECT.parents[1] / "lib" / "fprime"


def generate(project: Path, *options: str, fails: bool = False) -> str:
    result = subprocess.run(["fprime-util", "generate", *options], cwd=project, capture_output=True, text=True)
    assert (result.returncode != 0) == fails, result.stdout + result.stderr
    return result.stdout + result.stderr


FRESH = """module Fix {
  %s
  passive component Fresh {
    sync input port run: Svc.Sched
    time get port timeCaller
    import Fw.Event
    event Ran severity activity low format "ran"
  }
}
"""


def framework_project(directory: Path, annotation: str = "@ fprime-rust", cmake: str = "") -> Path:
    """A project of one component, by default a Rust one whose `.rs` does not exist yet"""
    component = directory / "Comp"
    component.mkdir(parents=True)
    (directory / "CMakeLists.txt").write_text((PROJECT / "CMakeLists.txt").read_text().replace("Fixtures\")", "Comp\")"))
    (directory / "settings.ini").write_text(
        f"[fprime]\nproject_root: .\nframework_path: {FRAMEWORK}\nlibrary_locations: {PROJECT.parents[1]}\n"
        "default_cmake_options: FPRIME_ENABLE_FRAMEWORK_UTS=OFF\n                       FPRIME_ENABLE_AUTOCODER_UTS=OFF\n")
    (component / "CMakeLists.txt").write_text(
        'register_fprime_module(AUTOCODER_INPUTS "${CMAKE_CURRENT_LIST_DIR}/Fresh.fpp")\n' + cmake)
    (component / "Fresh.fpp").write_text(FRESH % annotation)
    (component / "main.cpp").write_text("int main() { return 0; }\n")
    return directory


needs_fprime = pytest.mark.skipif(shutil.which("fprime-util") is None or not (FRAMEWORK / "cmake" / "FPrime.cmake").exists(),
                                  reason="needs fprime-util and the lib/fprime submodule")


PLAIN_EXECUTABLE = 'register_fprime_executable(Plain SOURCES "${CMAKE_CURRENT_LIST_DIR}/main.cpp" DEPENDS Comp)\n'


@needs_fprime
def test_ut_build_2_missing_cargo_fails_configure_naming_it(tmp_path):
    output = generate(framework_project(tmp_path / "project", cmake=PLAIN_EXECUTABLE), "-DCARGO=/nonexistent/cargo", fails=True)
    assert "Plain depends on the Rust crate fix_fresh: '/nonexistent/cargo -vV' failed" in " ".join(output.split())


@needs_fprime
def test_ut_build_2_project_without_rust_components_configures_without_cargo(tmp_path):
    project = framework_project(tmp_path / "project", annotation="@ C++", cmake=PLAIN_EXECUTABLE)
    generate(project, "-DCARGO=/nonexistent/cargo")


@needs_fprime
def test_ut_build_3_configure_seeds_a_missing_implementation_once(tmp_path):
    project = framework_project(tmp_path / "project")
    seed = project / "Comp" / "Fresh.rs"
    generate(project)
    assert "impl Component for Fresh" in seed.read_text()
    seed.write_text(seed.read_text() + "// edited\n")
    generate(project, "-f")
    assert seed.read_text().endswith("// edited\n")


@needs_build
@pytest.mark.parametrize("source", ["PassiveFix.rs", "unconnected.rs"])
def test_ut_build_4_every_rust_source_of_a_module_rebuilds_the_archive(source):
    """`unconnected.rs` is included by `PassiveFix.rs` with `mod`"""
    path = PROJECT / "Fixtures" / "PassiveFix" / source
    dependencies = (Path(BUILD) / "rust" / "Fixtures_PassiveFix_ut_exe" / "archive.d").read_text().split()
    assert str(path) in dependencies
