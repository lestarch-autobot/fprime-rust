####
# FprimeRust.cmake:
#
# `include(FprimeRust)` from a deployment's CMakeLists.txt (after FPrime.cmake, before fprime_setup_included_code) registers
# the fprime_rust autocoder. F Prime builds and links the Rust code, see F Prime's docs/user-manual/build-system/rust.md.
####
include_guard()
if (DEFINED FPRIME_SUB_BUILD_TARGETS)
    return()
endif()
if (NOT COMMAND register_fprime_rust_crate)
    message(FATAL_ERROR "[fprime_rust] This F Prime has no register_fprime_rust_crate: fprime-rust needs a version that has it")
endif()
set(FPRIME_RUST_RUNTIME_DIR "${CMAKE_CURRENT_LIST_DIR}/../runtime" CACHE PATH "fprime-rust runtime crate")
get_filename_component(FPRIME_RUST_RUNTIME_DIR "${FPRIME_RUST_RUNTIME_DIR}" ABSOLUTE)
register_fprime_target(target/fprime_rust)
