#include "Svc/WasmSequencer/WasmSequencer.hpp"

//! Uses the sequencer, and through it F Prime's fprime_spacewasm
extern "C" bool fix_shared_sequencer() {
    static Svc::WasmSequencer sequencer("sequencer");
    return sequencer.get_checkTimers_InputPort(0) != nullptr;
}
