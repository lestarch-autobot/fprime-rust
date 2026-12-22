####
# F Prime CMakeLists.txt:
#
# AUTOCODER_INPUTS: list of files to be passed to the autocoders; the fprime-rust autocoder picks up the Rust
#                   implementation (`<Component>.rs`) next to the `.fpp`, and seeds it from the template when absent
# DEPENDS: list of libraries that this module depends on
####
register_fprime_module(
    AUTOCODER_INPUTS
        "${CMAKE_CURRENT_LIST_DIR}/{{cookiecutter.component_name}}.fpp"
)
