# A shared library over F Prime's Svc.WasmSequencer, in a project that also has executables with a Rust archive of their own:
# it is an image of its own and links F Prime's spacewasm archive
if (TARGET Svc_WasmSequencer)
    add_library(Fixtures_SharedFix SHARED "${CMAKE_CURRENT_LIST_DIR}/SharedFix.cpp")
    target_link_libraries(Fixtures_SharedFix PRIVATE Svc_WasmSequencer)
endif()
