####
# FprimeRust.cmake:
#
# `include(FprimeRust)` from a deployment's CMakeLists.txt (after FPrime.cmake, before
# fprime_setup_included_code) registers the fprime_rust autocoder/target for normal and unit-test builds and
# locates cargo. Constants: FPRIME_RUST_CARGO (configure fails naming it when it is absent and an executable has Rust
# components, REQ-FprimeRust-035), FPRIME_RUST_PROFILE (default: dev for CMAKE_BUILD_TYPE Debug, else release, as
# Svc/WasmSequencer selects it), FPRIME_RUST_TARGET (default: the toolchain's RUST_TARGET_TRIPLE, as
# Svc/WasmSequencer uses, else the host triple), FPRIME_RUST_VERIFY_LINK (default ON).
####
include_guard()
if (DEFINED FPRIME_SUB_BUILD_TARGETS)
    return()
endif()
set(FPRIME_RUST_RUNTIME_DIR "${CMAKE_CURRENT_LIST_DIR}/../runtime" CACHE PATH "fprime-rust runtime crate")
get_filename_component(FPRIME_RUST_RUNTIME_DIR "${FPRIME_RUST_RUNTIME_DIR}" ABSOLUTE)
set(FPRIME_RUST_PROFILE "" CACHE STRING "Cargo profile of the Rust archives: dev or release; empty follows CMAKE_BUILD_TYPE")
if ("${FPRIME_RUST_PROFILE}" STREQUAL "")
    # Not cached, so that a build cache whose CMAKE_BUILD_TYPE changes changes profile with it
    set(FPRIME_RUST_PROFILE "release")
    if (CMAKE_BUILD_TYPE STREQUAL "Debug")
        set(FPRIME_RUST_PROFILE "dev")
    endif()
endif()
if (NOT DEFINED FPRIME_RUST_CARGO OR "${FPRIME_RUST_CARGO}" STREQUAL "")
    find_program(FPRIME_RUST_CARGO NAMES cargo PATHS "$ENV{HOME}/.cargo/bin" "$ENV{CARGO_HOME}/bin")
endif()
# Without cargo only an executable with Rust components cannot be built: target/fprime_rust reports it there
set(FPRIME_RUST_CARGO_USABLE FALSE)
if (FPRIME_RUST_CARGO AND EXISTS "${FPRIME_RUST_CARGO}")
    set(FPRIME_RUST_CARGO_USABLE TRUE)
endif()
if ("${FPRIME_RUST_TARGET}" STREQUAL "" AND RUST_TARGET_TRIPLE)
    set(FPRIME_RUST_TARGET "${RUST_TARGET_TRIPLE}" CACHE STRING "Rust target triple for Rust components")
endif()
if ("${FPRIME_RUST_TARGET}" STREQUAL "" AND FPRIME_RUST_CARGO_USABLE)
    execute_process(COMMAND "${FPRIME_RUST_CARGO}" -vV OUTPUT_VARIABLE CARGO_VERSION_OUTPUT COMMAND_ERROR_IS_FATAL ANY)
    string(REGEX MATCH "host: ([^\n]+)" _HOST_MATCH "${CARGO_VERSION_OUTPUT}")
    set(FPRIME_RUST_TARGET "${CMAKE_MATCH_1}" CACHE STRING "Rust target triple for Rust components")
endif()
# System libraries the Rust std needs (cargo's `native-static-libs` is only known at build time, so the list is fixed
# per platform; other platforms override it through the cache variable)
if (CMAKE_SYSTEM_NAME STREQUAL "Linux")
    set(_FPRIME_RUST_NATIVE_LIBS_DEFAULT pthread dl m rt util gcc_s c)  # rustc --print native-static-libs on glibc
else()
    set(_FPRIME_RUST_NATIVE_LIBS_DEFAULT pthread dl m)
endif()
set(FPRIME_RUST_NATIVE_LIBS "${_FPRIME_RUST_NATIVE_LIBS_DEFAULT}" CACHE STRING
    "System libraries the Rust std needs, linked with the executable (cargo native-static-libs equivalent)")
option(FPRIME_RUST_VERIFY_LINK "Fail the build when an executable links more than one Rust archive or std" ON)
# Configuration header of Svc/WasmSequencer read by the build script of its Rust crate
set(FPRIME_RUST_SPACEWASM_CONFIG_HEADER "WasmSequencerSpacewasmConfig.h")
set(FPRIME_RUST_SYSTEM_LIBRARIES ${FPRIME_RUST_NATIVE_LIBS})
message(STATUS "[fprime_rust] cargo: ${FPRIME_RUST_CARGO}; target: ${FPRIME_RUST_TARGET}; profile: ${FPRIME_RUST_PROFILE}")
register_fprime_target(target/fprime_rust)
register_fprime_ut_target(target/fprime_rust)
# F Prime installs a deployment in a post-build step, and post-build steps run in the order the targets add them: come
# before target/install, so that an executable `fprime-rust-ac verify` rejects is never installed
get_property(_FPRIME_RUST_TARGETS GLOBAL PROPERTY FPRIME_TARGET_LIST)
list(FIND _FPRIME_RUST_TARGETS "target/install" _FPRIME_RUST_INSTALL_INDEX)
if (NOT _FPRIME_RUST_INSTALL_INDEX EQUAL -1)
    list(REMOVE_ITEM _FPRIME_RUST_TARGETS "target/fprime_rust")
    list(INSERT _FPRIME_RUST_TARGETS "${_FPRIME_RUST_INSTALL_INDEX}" "target/fprime_rust")
    set_property(GLOBAL PROPERTY FPRIME_TARGET_LIST ${_FPRIME_RUST_TARGETS})
endif()
