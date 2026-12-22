####
# FprimeRustVerifyLink.cmake:
#
# The post-link check of target/fprime_rust. Needs FPRIME_RUST_AC and FPRIME_RUST_VERIFY_LINK, and nothing of F Prime.
####
include_guard()

####
# fprime_rust_verify_link: fail the build when EXECUTABLE holds more than one Rust static archive or Rust std
#
# The linker map names every archive that reached the executable; `fprime-rust-ac verify` reads it together with the
# executable's symbols after each link. A rejected executable is removed: were it left behind, the next build of a
# Makefile generator would take it as up to date. ARGN: further `verify` arguments.
####
function(fprime_rust_verify_link EXECUTABLE ARCHIVE)
    if (NOT FPRIME_RUST_VERIFY_LINK)
        return()
    endif()
    set(LINK_MAP "${CMAKE_CURRENT_BINARY_DIR}/fprime_rust/${EXECUTABLE}.map")
    if (APPLE)
        target_link_options("${EXECUTABLE}" PRIVATE "LINKER:-map,${LINK_MAP}")
    else()
        target_link_options("${EXECUTABLE}" PRIVATE "LINKER:-Map=${LINK_MAP}")
    endif()
    # Where the generator runs the linker: the map names archives relative to it
    set(LINK_DIR "${CMAKE_CURRENT_BINARY_DIR}")
    if (CMAKE_GENERATOR MATCHES "Ninja")
        set(LINK_DIR "${CMAKE_BINARY_DIR}")
    endif()
    add_custom_command(TARGET "${EXECUTABLE}" POST_BUILD
        COMMAND "${FPRIME_RUST_AC}" verify --executable "$<TARGET_FILE:${EXECUTABLE}>" --map "${LINK_MAP}"
            --archive "${ARCHIVE}" --lock "${CMAKE_CURRENT_BINARY_DIR}/fprime_rust/${EXECUTABLE}/Cargo.lock"
            --nm "${CMAKE_NM}" --remove-rejected ${ARGN}
        WORKING_DIRECTORY "${LINK_DIR}"
        COMMENT "[fprime_rust] Verifying the single Rust std of ${EXECUTABLE}"
        VERBATIM
    )
endfunction(fprime_rust_verify_link)
