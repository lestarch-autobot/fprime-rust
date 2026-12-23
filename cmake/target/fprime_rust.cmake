####
# target/fprime_rust.cmake:
#
# Runs the fprime_rust autocoder on every module and strips `.rs` files from the compiled sources.
####
include_guard()
include(autocoder/autocoder)

function(fprime_rust_add_global_target TARGET)
endfunction(fprime_rust_add_global_target)

function(fprime_rust_add_module_target MODULE TARGET SOURCE_FILES DEPENDENCIES)
    run_ac_set("${MODULE}" "autocoder/fprime_rust")
    # `.rs` files are inputs to cargo, never to the C++ compiler
    get_target_property(MODULE_SOURCES "${MODULE}" SOURCES)
    if (MODULE_SOURCES)
        list(FILTER MODULE_SOURCES EXCLUDE REGEX "\\.rs$")
        set_target_properties("${MODULE}" PROPERTIES SOURCES "${MODULE_SOURCES}")
    endif()
endfunction(fprime_rust_add_module_target)

function(fprime_rust_add_deployment_target MODULE TARGET SOURCES DEPENDENCIES FULL_DEPENDENCIES)
    fprime_rust_add_module_target("${MODULE}" "${TARGET}" "${SOURCES}" "${DEPENDENCIES}")
endfunction(fprime_rust_add_deployment_target)
