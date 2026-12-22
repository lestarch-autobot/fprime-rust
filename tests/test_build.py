"""UT-BUILD-1..8 over a configured F Prime build of tests/project (set FPRIME_RUST_FIXTURE_BUILD to the build cache)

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
                             f"-DFPRIME_FRAMEWORK_PATH={FRAMEWORK}", "-DBUILD_TESTING=ON"],
                            cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode != 0
    message = " ".join(result.stderr.split())  # CMake wraps it
    assert "Fixtures_PassiveFix_ut_exe has Rust components: set FPRIME_RUST_CARGO" in message and "/nonexistent/cargo" in message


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


@needs_fprime
def test_ut_build_2_project_without_rust_components_configures_without_cargo(tmp_path):
    executable = 'register_fprime_executable(Plain SOURCES "${CMAKE_CURRENT_LIST_DIR}/main.cpp" DEPENDS Comp)\n'
    generate(framework_project(tmp_path / "project", annotation="@ C++", cmake=executable), "-DFPRIME_RUST_CARGO=/nonexistent/cargo")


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


@needs_build
def test_ut_build_6_shared_library_keeps_the_spacewasm_archive_of_fprime():
    library, = (Path(BUILD) / "lib" / "Linux").glob("libFixtures_SharedFix.*")
    symbols = subprocess.run(["nm", "--defined-only", str(library)], check=True, capture_output=True, text=True).stdout
    assert len(re.findall(r" T spacewasm_fprime_acquire_global_allocator$", symbols, re.M)) == 1
    assert "fprime_rust_runtime_marker" not in symbols


@needs_fprime
def test_ut_build_7_sequencer_reached_outside_depends_fails_generation_naming_the_remedy(tmp_path):
    executable = ('register_fprime_ut(SOURCES "${CMAKE_CURRENT_LIST_DIR}/main.cpp" DEPENDS Comp)\n'
                  "target_link_libraries(Comp_ut_exe PRIVATE Svc_WasmSequencer)\n")
    output = generate(framework_project(tmp_path / "project", cmake=executable), "--ut", fails=True)
    assert "FprimeRust::add_Svc_WasmSequencer_to_DEPENDS_of_this_executable" in output and "Comp_ut_exe" in output


@needs_fprime
def test_ut_build_8_cargo_profile_follows_the_build_type_of_an_existing_cache(tmp_path):
    project = framework_project(tmp_path / "project", annotation="@ C++")
    build = tmp_path / "build"
    for options, profile in ((["-DCMAKE_BUILD_TYPE=Release"], "release"), (["-DCMAKE_BUILD_TYPE=Debug"], "dev"),
                             (["-DFPRIME_RUST_PROFILE=release"], "release")):
        result = subprocess.run(["cmake", "-S", str(project), "-B", str(build), "-G", "Ninja",
                                 f"-DFPRIME_FRAMEWORK_PATH={FRAMEWORK}", *options],
                                capture_output=True, text=True, check=False)
        assert result.returncode == 0, result.stderr
        assert f"profile: {profile}\n" in result.stdout
