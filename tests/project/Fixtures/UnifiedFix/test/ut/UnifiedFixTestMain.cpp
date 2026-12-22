// UT-UNIFIED-1/2: Rust components and F Prime's spacewasm share one Rust std in one executable
#include <gtest/gtest.h>

#include "Fixtures/PassiveFix/PassiveFix.hpp"
#include "Svc/WasmSequencer/WasmSequencer.hpp"
#include "Svc/WasmSequencer/fprime_spacewasm/include/fprime_spacewasm.h"

extern "C" U32 fix_passive_count(U32 index);

TEST(Unified, UT_UNIFIED_1_componentAndSpacewasmRunInOneExecutable) {
    const U32 created = fix_passive_count(0);
    Fix::PassiveFix component("component");
    ASSERT_EQ(fix_passive_count(0), created + 1);
    // Answered by the Rust side of F Prime's fprime_spacewasm crate
    ASSERT_EQ(spacewasm_fprime_register_global_allocator(nullptr, nullptr, nullptr), SPACEWASM_ERR_BAD_ARG);
}

TEST(UnifiedDeath, UT_UNIFIED_2_spacewasmPanicReachesFprimeAssert) {
    // Allocating interpreter memory without a registered sequencer panics inside fprime_spacewasm: the panic takes the
    // same path as a component's, naming its Rust source location
    Fix::PassiveFix component("component");
    spacewasm_host_t host = {};
    ASSERT_DEATH(static_cast<void>(spacewasm_host_new(1, &host)), "fprime_spacewasm/src/lib\\.rs:[0-9]+");
}

int main(int argc, char** argv) {
    ::testing::InitGoogleTest(&argc, argv);
    return RUN_ALL_TESTS();
}
