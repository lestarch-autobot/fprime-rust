####
# target/fprime_rust.cmake:
#
# Runs the fprime_rust autocoder on every module, strips `.rs` files from the compiled sources and records them
# (`FPRIME_RUST_SOURCES`). For each executable (deployment or unit test) it collects the Rust components of the
# full dependency list, emits ONE Cargo workspace (`fprime-rust-ac crate`), builds it with cargo and links the
# single resulting static archive `libfprime_rust_<Executable>.a` (REQ-FprimeRust-018/-019/-020/-039). F Prime's
# own Rust crate, `fprime_spacewasm` of `Svc/WasmSequencer`, becomes a member of that workspace when the executable
# links the sequencer (REQ-FprimeRust-041), and every link is verified to hold one Rust std (REQ-FprimeRust-042).
####
include_guard()
include(autocoder/autocoder)
include(utilities)

function(fprime_rust_add_global_target TARGET)
endfunction(fprime_rust_add_global_target)

function(fprime_rust_add_module_target MODULE TARGET SOURCE_FILES DEPENDENCIES)
    run_ac_set("${MODULE}" "autocoder/fprime_rust")
    # `.rs` files are inputs to cargo, never to the C++ compiler
    get_target_property(MODULE_SOURCES "${MODULE}" SOURCES)
    if (MODULE_SOURCES)
        set(RUST_SOURCES "${MODULE_SOURCES}")
        list(FILTER RUST_SOURCES INCLUDE REGEX "^.*\\.rs$")
        list(FILTER MODULE_SOURCES EXCLUDE REGEX "^.*\\.rs$")
        set_target_properties("${MODULE}" PROPERTIES SOURCES "${MODULE_SOURCES}")
        if (RUST_SOURCES)
            append_list_property("${RUST_SOURCES}" TARGET "${MODULE}" PROPERTY FPRIME_RUST_SOURCES)
        endif()
    endif()
    # A unit-test executable links its own archive, built from its full dependency list (REQ-FprimeRust-019)
    get_target_property(MODULE_TYPE "${MODULE}" FPRIME_TYPE)
    if (MODULE_TYPE STREQUAL "Unit Test")
        recurse_target_properties("${MODULE}" "FPRIME_DEPENDENCIES" FULL_DEPENDENCIES EXTERNAL_DEPENDENCIES UNKNOWN)
        fprime_rust_link_archive("${MODULE}" "${FULL_DEPENDENCIES}")
    endif()
endfunction(fprime_rust_add_module_target)

function(fprime_rust_add_deployment_target MODULE TARGET SOURCES DEPENDENCIES FULL_DEPENDENCIES)
    fprime_rust_add_module_target("${MODULE}" "${TARGET}" "${SOURCES}" "${DEPENDENCIES}")
    fprime_rust_link_archive("${MODULE}" "${FULL_DEPENDENCIES}")
endfunction(fprime_rust_add_deployment_target)

####
# fprime_rust_link_archive: build and link the one Rust archive of executable EXECUTABLE
####
function(fprime_rust_link_archive EXECUTABLE FULL_DEPENDENCIES)
    if (TARGET "${EXECUTABLE}_fprime_rust")
        return()  # deployments see both the normal and the unit-test target list
    endif()
    set(COMPONENT_SPECS)
    set(COMPONENT_MODULES)
    set(EXTRA_RUST_SOURCES)
    foreach(DEPENDENCY IN LISTS FULL_DEPENDENCIES EXECUTABLE)
        if (NOT TARGET "${DEPENDENCY}")
            continue()
        endif()
        get_target_property(SPECS "${DEPENDENCY}" FPRIME_RUST_COMPONENTS)
        if (SPECS)
            list(APPEND COMPONENT_SPECS ${SPECS})
            list(APPEND COMPONENT_MODULES "${DEPENDENCY}")
            # Further `.rs` files of the module (`mod helper;`), listed in its SOURCES
            get_target_property(MODULE_RUST_SOURCES "${DEPENDENCY}" FPRIME_RUST_SOURCES)
            if (MODULE_RUST_SOURCES)
                list(APPEND EXTRA_RUST_SOURCES ${MODULE_RUST_SOURCES})
            endif()
        endif()
    endforeach()
    if (NOT COMPONENT_SPECS)
        return()  # no Rust component: no workspace, no cargo, no archive (REQ-FprimeRust-039)
    endif()
    list(REMOVE_DUPLICATES COMPONENT_SPECS)
    list(SORT COMPONENT_SPECS)
    find_program(FPRIME_RUST_AC NAMES fprime-rust-ac REQUIRED)
    set(SPACEWASM_ARGUMENTS)
    set(SPACEWASM_CARGO)
    set(SPACEWASM_ENVIRONMENT)
    set(SPACEWASM_INPUTS)
    if (TARGET fprime_spacewasm AND "Svc_WasmSequencer" IN_LIST FULL_DEPENDENCIES)
        fprime_rust_absorb_spacewasm(SPACEWASM_CRATE SPACEWASM_CONFIG_DIR)
        set(SPACEWASM_ARGUMENTS "--spacewasm" "${SPACEWASM_CRATE}")
        set(SPACEWASM_CARGO "--cargo" "${FPRIME_RUST_CARGO}")
        set(SPACEWASM_ENVIRONMENT "WASM_SEQ_CONFIG_DIR=${SPACEWASM_CONFIG_DIR}")
        set(SPACEWASM_INPUTS "${SPACEWASM_CRATE}/src/lib.rs" "${SPACEWASM_CRATE}/build.rs"
            "${SPACEWASM_CONFIG_DIR}/${FPRIME_RUST_SPACEWASM_CONFIG_HEADER}")
        # The workspace manifests derive from these two at configure time
        set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
            "${SPACEWASM_CRATE}/Cargo.toml" "${SPACEWASM_CRATE}/Cargo.lock")
    endif()
    set(WORKSPACE_DIR "${CMAKE_CURRENT_BINARY_DIR}/fprime_rust/${EXECUTABLE}")
    set(COMPONENT_ARGUMENTS)
    set(RUST_INPUTS ${EXTRA_RUST_SOURCES})
    foreach(SPEC IN LISTS COMPONENT_SPECS)
        list(APPEND COMPONENT_ARGUMENTS "--component" "${SPEC}")
        string(REPLACE "=" ";" SPEC_PARTS "${SPEC}")
        list(GET SPEC_PARTS 1 BASE_FILE)
        list(GET SPEC_PARTS 2 USER_FILE)
        list(APPEND RUST_INPUTS "${BASE_FILE}" "${USER_FILE}")
    endforeach()
    list(REMOVE_DUPLICATES RUST_INPUTS)
    execute_process(
        COMMAND "${FPRIME_RUST_AC}" "crate" "--output-directory" "${WORKSPACE_DIR}" "--target" "${EXECUTABLE}"
            "--runtime" "${FPRIME_RUST_RUNTIME_DIR}" ${COMPONENT_ARGUMENTS} ${SPACEWASM_ARGUMENTS} ${SPACEWASM_CARGO}
        COMMAND_ERROR_IS_FATAL ANY
    )
    if (FPRIME_RUST_PROFILE STREQUAL "dev")
        set(PROFILE_DIR "debug")
    else()
        set(PROFILE_DIR "${FPRIME_RUST_PROFILE}")
    endif()
    set(ARCHIVE "${WORKSPACE_DIR}/target/${FPRIME_RUST_TARGET}/${PROFILE_DIR}/${CMAKE_STATIC_LIBRARY_PREFIX}fprime_rust_${EXECUTABLE}${CMAKE_STATIC_LIBRARY_SUFFIX}")
    file(GLOB_RECURSE RUNTIME_SOURCES "${FPRIME_RUST_RUNTIME_DIR}/src/*.rs")
    add_custom_command(
        OUTPUT "${ARCHIVE}"
        COMMAND "${CMAKE_COMMAND}" -E env CARGO_TERM_COLOR=never ${SPACEWASM_ENVIRONMENT} "${FPRIME_RUST_CARGO}" build
            --locked --profile "${FPRIME_RUST_PROFILE}" --target "${FPRIME_RUST_TARGET}"
            --target-dir "${WORKSPACE_DIR}/target" --manifest-path "${WORKSPACE_DIR}/Cargo.toml"
        DEPENDS ${RUST_INPUTS} ${RUNTIME_SOURCES} "${FPRIME_RUST_RUNTIME_DIR}/Cargo.toml" "${WORKSPACE_DIR}/Cargo.toml"
            "${WORKSPACE_DIR}/Cargo.lock" ${SPACEWASM_INPUTS}
        WORKING_DIRECTORY "${WORKSPACE_DIR}"
        COMMENT "[fprime_rust] cargo build of ${EXECUTABLE} Rust components"
        VERBATIM
    )
    add_custom_target("${EXECUTABLE}_fprime_rust" DEPENDS "${ARCHIVE}")
    add_dependencies("${EXECUTABLE}_fprime_rust" ${COMPONENT_MODULES})
    add_dependencies("${EXECUTABLE}" "${EXECUTABLE}_fprime_rust")
    set_property(TARGET "${EXECUTABLE}" PROPERTY FPRIME_RUST_ARCHIVE "${ARCHIVE}")
    # The archive is one LTO object that references the shims of every component it holds, instantiated or not, and
    # the shims reference it back. Loading it first, as a group with its shims, makes the link independent of the
    # order in which CMake places the component modules; everything the shims need follows on the link line.
    set(ARCHIVE_GROUP "${ARCHIVE}")
    foreach(COMPONENT_MODULE IN LISTS COMPONENT_MODULES)
        list(APPEND ARCHIVE_GROUP "$<TARGET_FILE:${COMPONENT_MODULE}>")
    endforeach()
    list(APPEND ARCHIVE_GROUP "$<TARGET_FILE:FprimeRust>")
    if (APPLE)
        target_link_options("${EXECUTABLE}" PRIVATE "LINKER:-u,_fprime_rust_runtime_marker")
    else()
        target_link_options("${EXECUTABLE}" PRIVATE "LINKER:-u,fprime_rust_runtime_marker")
        set(ARCHIVE_GROUP "-Wl,--start-group" ${ARCHIVE_GROUP} "-Wl,--end-group")
    endif()
    set_property(TARGET "${EXECUTABLE}" APPEND PROPERTY LINK_DEPENDS "${ARCHIVE}")
    target_link_libraries("${EXECUTABLE}" PRIVATE ${ARCHIVE_GROUP} FprimeRust ${FPRIME_RUST_SYSTEM_LIBRARIES})
    fprime_rust_verify_link("${EXECUTABLE}" "${ARCHIVE}" ${SPACEWASM_ARGUMENTS})
    message(STATUS "[fprime_rust] ${EXECUTABLE} links ${ARCHIVE}")
endfunction(fprime_rust_link_archive)

####
# fprime_rust_absorb_spacewasm: make executables with Rust components take the spacewasm C API from their own archive
#
# F Prime builds `Svc/WasmSequencer/fprime_spacewasm` as a second Rust staticlib and links it through
# `Svc_WasmSequencer`. That link item is replaced by an expression that keeps it only for an executable without a
# unified archive of its own (e.g. the unit tests of Svc/WasmSequencer).
#
# - CRATE_VAR: set in the caller to the fprime_spacewasm crate directory
# - CONFIG_DIR_VAR: set in the caller to the directory of the WasmSequencer configuration header the build uses
####
function(fprime_rust_absorb_spacewasm CRATE_VAR CONFIG_DIR_VAR)
    get_target_property(SEQUENCER_DIR Svc_WasmSequencer SOURCE_DIR)
    get_property(CONFIG_FILES GLOBAL PROPERTY FPRIME_CONFIG_DESTINATIONS)
    list(FILTER CONFIG_FILES INCLUDE REGEX "/${FPRIME_RUST_SPACEWASM_CONFIG_HEADER}$")
    if (NOT EXISTS "${SEQUENCER_DIR}/fprime_spacewasm/Cargo.toml" OR NOT CONFIG_FILES)
        message(FATAL_ERROR "[fprime_rust] cannot find the fprime_spacewasm crate or ${FPRIME_RUST_SPACEWASM_CONFIG_HEADER} of Svc/WasmSequencer")
    endif()
    list(GET CONFIG_FILES 0 CONFIG_FILE)
    get_filename_component(CONFIG_DIR "${CONFIG_FILE}" DIRECTORY)
    get_property(REDIRECTED TARGET Svc_WasmSequencer PROPERTY FPRIME_RUST_SPACEWASM_REDIRECTED)
    if (NOT REDIRECTED)
        get_target_property(LINKED Svc_WasmSequencer INTERFACE_LINK_LIBRARIES)
        list(FIND LINKED fprime_spacewasm SPACEWASM_INDEX)
        if (SPACEWASM_INDEX EQUAL -1)
            message(FATAL_ERROR "[fprime_rust] Svc_WasmSequencer no longer links fprime_spacewasm: this fprime-rust does not support this F Prime version")
        endif()
        set(IS_EXECUTABLE "$<STREQUAL:$<TARGET_PROPERTY:TYPE>,EXECUTABLE>")
        set(IS_UNIFIED "$<BOOL:$<TARGET_PROPERTY:FPRIME_RUST_ARCHIVE>>")
        list(TRANSFORM LINKED REPLACE "^fprime_spacewasm$"
            "$<$<AND:${IS_EXECUTABLE},$<NOT:${IS_UNIFIED}>>:fprime_spacewasm>")
        set_target_properties(Svc_WasmSequencer PROPERTIES
            INTERFACE_LINK_LIBRARIES "${LINKED}" FPRIME_RUST_SPACEWASM_REDIRECTED TRUE)
        # The sequencer's own static library does not link: without this, F Prime's archive is built for nothing
        get_target_property(LINKED Svc_WasmSequencer LINK_LIBRARIES)
        list(REMOVE_ITEM LINKED fprime_spacewasm)
        set_target_properties(Svc_WasmSequencer PROPERTIES LINK_LIBRARIES "${LINKED}")
    endif()
    set("${CRATE_VAR}" "${SEQUENCER_DIR}/fprime_spacewasm" PARENT_SCOPE)
    set("${CONFIG_DIR_VAR}" "${CONFIG_DIR}" PARENT_SCOPE)
endfunction(fprime_rust_absorb_spacewasm)

####
# fprime_rust_verify_link: fail the build when EXECUTABLE holds more than one Rust static archive or Rust std
#
# The linker map names every archive member that reached the executable; `fprime-rust-ac verify` reads it together
# with the executable's symbols after each link. ARGN: further `verify` arguments.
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
            --nm "${CMAKE_NM}" ${ARGN}
        WORKING_DIRECTORY "${LINK_DIR}"
        COMMENT "[fprime_rust] Verifying the single Rust std of ${EXECUTABLE}"
        VERBATIM
    )
endfunction(fprime_rust_verify_link)
