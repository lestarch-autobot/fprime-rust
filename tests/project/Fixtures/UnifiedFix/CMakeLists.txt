# One executable over two Rust components of different modules (QueuedFix is linked but never instantiated) and
# F Prime's Svc.WasmSequencer: every Rust artifact must come from the executable's single archive
register_fprime_ut(
    SOURCES
        "${CMAKE_CURRENT_LIST_DIR}/test/ut/UnifiedFixTestMain.cpp"
    DEPENDS
        Fixtures_PassiveFix
        Fixtures_QueuedFix
        Svc_WasmSequencer
        Fw_Test
)
