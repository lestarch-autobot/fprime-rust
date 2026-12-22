# fprime-rust — Software Design Description

## Introduction

`fprime-rust` lets an F Prime component be implemented in Rust. The component stays an FPP model; the
annotation `@ fprime-rust` marks it as Rust-implemented; the `fprime-rust-ac` autocoder emits the C++
shim that plugs into the standard autocoded component base, a generated Rust base module (the typed
handler trait and the `Context` helpers), and a user template. One deployment-level Cargo workspace
compiles every Rust component of a deployment and the runtime into one static archive linked once into
the executable. The user writes the `.fpp` and the `.rs`; no `.cpp`/`.hpp` is written by hand.

## Requirements

| ID | Requirement | Verification |
|---|---|---|
| REQ-FprimeRust-001 | The autocoder shall generate Rust and C++ sources for a component if and only if it carries `@ fprime-rust`. | Unit Test |
| REQ-FprimeRust-002 | The autocoder shall obtain the model by `fprime-fpp-python` analysis of the module's closure, with no JSON model. | Unit Test |
| REQ-FprimeRust-003 | The autocoder shall read the FPP closure from the module build cache `fpp-cache/stdout.txt`. | Unit Test |
| REQ-FprimeRust-004 | The autocoder shall fail with the FPP diagnostics when the model does not analyze cleanly. | Unit Test |
| REQ-FprimeRust-005 | The autocoder shall generate, per component, a C++ shim deriving from the autocoded component base. | Unit Test |
| REQ-FprimeRust-006 | The autocoder shall generate, per component, a Rust base module declaring the handler trait and `Context`. | Unit Test |
| REQ-FprimeRust-007 | The autocoder shall generate a user template `<Name>.template.rs` and seed `<Name>.rs` when absent. | Unit Test |
| REQ-FprimeRust-008 | A `@ fprime-rust` component of kind active, queued or passive shall dispatch its handlers to Rust. | Unit Test; Integration Test: IT-1, IT-2, IT-5 |
| REQ-FprimeRust-009 | Each typed input port (sync, guarded, async) shall dispatch to a Rust handler with its FPP arguments. | Unit Test; Integration Test: IT-1, IT-4 |
| REQ-FprimeRust-010 | A Rust handler shall be able to invoke each typed output port of its component with its FPP arguments. | Unit Test; Integration Test: IT-4 |
| REQ-FprimeRust-011 | Ports between Rust and C++ components shall deliver their arguments unchanged in both directions. | Integration Test: IT-1, IT-4 |
| REQ-FprimeRust-012 | Each command (async, sync, guarded) shall dispatch to a Rust handler whose return value is the command response. | Unit Test; Integration Test: IT-2, IT-5, IT-6 |
| REQ-FprimeRust-013 | Each event of the component shall be emittable from Rust with its FPP arguments at its declared severity. | Unit Test; Integration Test: IT-2, IT-3, IT-5, IT-6 |
| REQ-FprimeRust-014 | Each telemetry channel of the component shall be writable from Rust. | Unit Test; Integration Test: IT-1, IT-2 |
| REQ-FprimeRust-015 | A Rust handler shall read each parameter of its component with its validity. | Unit Test; Integration Test: IT-3 |
| REQ-FprimeRust-016 | FPP types shall map to Rust types per the type-mapping table. | Unit Test |
| REQ-FprimeRust-017 | An FPP element in the rejected-element table shall fail generation with a diagnostic naming the element. | Unit Test |
| REQ-FprimeRust-018 | An executable shall contain exactly one Rust static archive, holding one Rust standard library and one copy of the `fprime-rust` runtime, whatever modules or libraries its Rust components come from. | Unit Test |
| REQ-FprimeRust-020 | A deployment including `FprimeRust` between `FPrime.cmake` and `fprime_setup_included_code()` shall build its Rust components. | Unit Test |
| REQ-FprimeRust-021 | A Rust component shall build from a module registering its `.fpp`; naming the `.rs` in `SOURCES` shall be optional. | Unit Test |
| REQ-FprimeRust-022 | The autocoder shall rerun when any translation unit, closure file or autocoder source changes. | Unit Test |
| REQ-FprimeRust-023 | Handlers of one component instance shall never run concurrently on its Rust state. | Unit Test |
| REQ-FprimeRust-024 | A Rust panic shall reach the F Prime assertion hook with its file and line, its message logged via Fw::Logger, then abort. | Unit Test |
| REQ-FprimeRust-025 | The Rust implementation shall be constructed once at instantiation and dropped at destruction. | Unit Test |
| REQ-FprimeRust-026 | Generated C++ and Rust names shall match the generated-name table. | Unit Test |
| REQ-FprimeRust-027 | A cookiecutter shall create a Rust component with `.fpp`, `.rs`, CMakeLists and `docs/sdd.md`. | Unit Test |
| REQ-FprimeRust-028 | Two generations from an unchanged model shall produce byte-identical files. | Unit Test |
| REQ-FprimeRust-030 | A parameter update shall invoke the component's Rust parameter-updated handler with the parameter id. | Unit Test |
| REQ-FprimeRust-031 | Each internal port shall dispatch to a Rust handler and be invocable from Rust. | Unit Test |
| REQ-FprimeRust-032 | Each `hook` queue-full member shall dispatch its overflow hook to Rust. | Unit Test |
| REQ-FprimeRust-033 | A typed input port with a return type shall return the Rust handler's value to the caller. | Unit Test |
| REQ-FprimeRust-034 | A missing or empty `fpp-cache/stdout.txt`, or one listing a nonexistent file, shall fail generation naming the cache path. | Unit Test |
| REQ-FprimeRust-035 | The build shall fail at configure naming `FPRIME_RUST_CARGO` when an executable has Rust components and cargo is not found. | Unit Test |
| REQ-FprimeRust-036 | A Rust compile error shall fail the deployment build with the cargo diagnostics. | Unit Test |
| REQ-FprimeRust-037 | A Rust string shall be stored truncated to its carrier capacity and at any interior NUL. | Unit Test |
| REQ-FprimeRust-038 | Incoming string bytes that are not valid UTF-8 shall be replaced by U+FFFD. | Unit Test |
| REQ-FprimeRust-039 | A deployment with no `@ fprime-rust` component shall configure and build without cargo. | Unit Test |
| REQ-FprimeRust-040 | The autocoder shall run on hosts with `fprime-fpp-python` wheels: linux-x86_64, macOS-arm64, win-x64. | Inspection |
| REQ-FprimeRust-041 | An executable with Rust components that links `Svc.WasmSequencer` shall take F Prime's `fprime_spacewasm` crate, at the dependency versions F Prime locks, from its single Rust archive. | Unit Test; Integration Test: IT-7, IT-8 |
| REQ-FprimeRust-042 | The build shall fail when a linked executable holds objects of more than one Rust archive, more than one copy of the Rust standard library, or a `spacewasm` version other than the one F Prime locks. | Unit Test |
| REQ-FprimeRust-043 | A Rust handler shall be able to test whether an output port of its component is connected. | Unit Test |

Type-mapping table (REQ-FprimeRust-016):

| FPP | Rust |
|---|---|
| U8..U64, I8..I64 | u8..u64, i8..i64 |
| F32, F64 | f32, f64 |
| bool | bool |
| enum E | generated `#[repr(<FPP repr>)] enum E` |
| string (any size) as a port argument, event or telemetry value; `string size N` as a parameter or port return | `&str` in; `&str` out (copied by the shim, REQ-037); a parameter get or port return needs the declared `N` for its Rust buffer (unsized is rejected, DEVELOPMENT ruling 9) |
| alias type `type T = U` | as its underlying type `U` |

Rejected-element table (REQ-FprimeRust-017; each fails generation naming the element):

| Element | Reason |
|---|---|
| serial port | handler takes a serialization buffer |
| state machine instance | actions and guards take a state-machine id and signal |
| `ref` port parameter | a value copied over the C ABI has no write-back to the caller (DEVELOPMENT ruling 9) |
| data-product container or product port | handler takes `Fw::DpContainer` |
| struct, array or abstract type (e.g. `Fw.Buffer`, `Fw.ComBuffer`) used as an argument, return, channel or parameter type | not carried over the C ABI in this release |

Carrier capacity (REQ-FprimeRust-037): the declared `string size`, else the carrier's bound:
`FW_CMD_STRING_MAX_SIZE` (command arguments), `FW_PARAM_STRING_MAX_SIZE` (parameters),
`FW_LOG_STRING_MAX_SIZE` (events), `FW_TLM_STRING_MAX_SIZE` (telemetry),
`FW_INTERNAL_INTERFACE_STRING_MAX_SIZE` (internal ports), `FW_FIXED_LENGTH_STRING_SIZE` (typed-port
`Fw::String`).

## Design

```mermaid
flowchart LR
  FPP[Comp.fpp '@ fprime-rust'] --> AC[fprime-rust-ac bindings]
  CACHE[fpp-cache/stdout.txt] --> AC
  AC --> SHIM[Comp.hpp / Comp.cpp shim]
  AC --> BASE[comp_base.rs]
  AC --> TPL[Comp.template.rs]
  USER[Comp.rs user impl] --> WS
  BASE --> WS[deployment Cargo workspace: member rlibs + staticlib root]
  RT[runtime crate fprime_rust] --> WS
  WS --> AR[libfprime_rust_Deployment.a]
  SHIM --> EXE[deployment executable]
  AR --> EXE
```

Generated-name table (component `Ns.Comp`, element `X`; FFI symbols are `fprime_rust_Ns_Comp_<suffix>`):

| Element | C++ shim | FFI suffix | Rust |
|---|---|---|---|
| input port X (sync, guarded, async) | `X_handler(portNum, args)` | `X_handler` | `fn X_handler(&mut self, ctx: &mut Context<'_>, port_num, args) [-> R]` |
| output port X | `X_out(portNum, args)` | `X_out` | `ctx.X_out(port_num, args) [-> R]` |
| output port X, connection | `isConnected_X_OutputPort(portNum)` | `isConnected_X` | `ctx.isConnected_X_OutputPort(port_num) -> bool` |
| internal port X | `X_internalInterfaceHandler(args)` / `X_internalInterfaceInvoke(args)` | `X_internal_handler` / `X_internal_invoke` | `fn X_internal_handler(&mut self, ctx, args)` / `ctx.X_internal_invoke(args)` |
| `hook` member X | `X_overflowHook(portNum, args)` / `X_cmdOverflowHook(opCode, cmdSeq)` | `X_overflow_hook` | `fn X_overflow_hook(ctx: &mut HookContext, …)` — no `&mut self`, no lock; `HookContext` exposes `log_*` and `tlmWrite_*` only (template stub; command stub responds `BUSY`) |
| command X (async, sync, guarded) | `X_cmdHandler(opCode, cmdSeq, args)` | `X_cmd_handler` | `fn X_cmd_handler(&mut self, ctx, args) -> CmdResponse` |
| event X severity S | `log_S_X(args)` | `log_S_X` | `ctx.log_S_X(args)` |
| telemetry X | `tlmWrite_X(v)` | `tlmWrite_X` | `ctx.tlmWrite_X(v)` |
| parameter X | `paramGet_X(valid)` | `paramGet_X` | `ctx.paramGet_X() -> (T, ParamValid)` |
| parameterUpdated | `parameterUpdated(id)` | `parameter_updated` | `fn parameter_updated(&mut self, ctx, id: FwPrmIdType)` (default no-op) |
| queued dispatch (queued components only) | `this->dispatchAvailableMessages()` in every generated sync/guarded entry, before the FFI call | — | none: the queue is drained by the shim before `&mut Implementation` exists; `ctx.last_dispatch() -> MsgDispatchStatus` reports the base status (stops on the first non-OK; at most the messages present at entry) |
| dropped-message count (queued/active) | `getNumMsgsDropped()` | `num_msgs_dropped` | `ctx.num_msgs_dropped() -> FwSizeType` |
| lifecycle | ctor / `init` / dtor | `new`, `init`, `drop` | `Implementation::new()`, `fn init(&mut self, ctx: &InitContext)`, `Drop` |

FFI carriers: integers and floats at their width; `bool` as `u8` (shim writes 0/1, Rust reads `!= 0`); enums as
their repr integer; strings as `(*const u8, len)` borrowed for the call (in: `from_utf8_lossy`, REQ-038; out:
copied into the C++ `Fw::StringBase` carrier within the call, truncated to capacity, REQ-037); port return
values through an out-pointer. `MsgDispatchStatus` mirrors `Fw::QueuedComponentBase::MsgDispatchStatus`.

Artifacts per component: `Comp.hpp`, `Comp.cpp` (shim, `final`, derives `CompComponentBase`), `comp_base.rs`
(trait `Component`, `Context<'call>`, `InitContext`, `#[no_mangle] extern "C"` entry points boxing
`Implementation`), `Comp.template.rs`. Per executable: `fprime_rust/Cargo.toml` (workspace),
`fprime_rust/<ns>_<comp>/` (rlib: `comp_base.rs` + `#[path]` include of the user's `Comp.rs`),
`fprime_rust/fprime_rust_<Target>/` (staticlib; `lib.rs` is `pub use` of every member and of the runtime),
`libfprime_rust_<Target>.a`.

Linkage (one runtime per executable): `autocoder/fprime_rust.cmake` runs per module, returns `Comp.cpp` as
build sources and `Comp.hpp`/`*.rs` as other outputs, removes `.rs` files from the compiled source list, and
records the component and its `.rs` on the module target (`FPRIME_RUST_COMPONENTS`, `FPRIME_RUST_SOURCES`).
`target/fprime_rust.cmake` runs per deployment and per unit-test executable: it walks the executable's full
dependency list, collects every recorded component, runs `fprime-rust-ac crate` once to emit the workspace,
builds it with `cargo build --locked --offline --profile <FPRIME_RUST_PROFILE> --target <FPRIME_RUST_TARGET> --target-dir
<bin>/fprime_rust/target` (every profile: `panic = "abort"`, `lto = true`, `codegen-units = 1`;
`overflow-checks` in `dev` only; lints
`unsafe_op_in_unsafe_fn`, `clippy::unwrap_used`, `clippy::expect_used`, `clippy::indexing_slicing`,
`clippy::arithmetic_side_effects` = deny), and links the single archive plus a fixed per-platform system-library list (`FPRIME_RUST_NATIVE_LIBS`, Linux default
`pthread dl m rt util gcc_s c` (what `rustc --print native-static-libs` reports on glibc); cargo's `native-static-libs` is only known at build time, so a configure-time probe is future work — DEVELOPMENT ruling 5) `PRIVATE` into the executable. The archive is one LTO object that references the shims of all its components while
the shims reference it, so it is loaded first (`-u fprime_rust_runtime_marker`) in one linker group with the shims'
module libraries: a component that is linked but never instantiated resolves too, whatever the module order. Rust
std and the runtime exist once per executable; a component unit-test executable gets its own
`libfprime_rust_<Comp>_ut.a` the same way (`FprimeRust.cmake` registers `target/fprime_rust` with both
`register_fprime_target` and `register_fprime_ut_target`, so `register_fprime_ut` executables receive their own archive). There is no topology annotation (fprime-python marks the
deployment topology): the executable is the deployment, and an executable with no recorded component invokes
no cargo and links no archive (REQ-039). Rejected: one staticlib per component (the MVP: every archive
carries its own std, giving duplicate symbols and N-fold footprint); a shared dynamic library or
`-C prefer-dynamic` (loader at run time, not flight-like, platform-specific); linking rlibs from C++ (an
rlib is not a C-ABI artifact); merging per-component archives with `ar`/`objcopy --localize`
(toolchain-specific and fragile).

### One Rust standard library, shared with F Prime's WasmSequencer

F Prime's `Svc.WasmSequencer` runs WebAssembly sequences on [`spacewasm`](https://github.com/nasa/spacewasm), a Rust
interpreter. F Prime builds it as a Rust static archive of its own, `libfprime_spacewasm.a`. A Rust static archive carries
every Rust library it uses, so this one brings its own `core`, `compiler_builtins` and panic runtime, and
`libfprime_rust_<Target>.a` brings another copy of those together with `std` and `alloc`. An executable cannot link both:

```
ld: libfprime_spacewasm.a(...): multiple definition of `rust_eh_personality'; libfprime_rust_<Target>.a(...): first defined here
```

Two archives that do link are no better: each keeps a private copy of the standard library, with its own panic hook and
other process-wide state.

An executable that links both therefore gets one archive (REQ-041):

```mermaid
flowchart LR
  subgraph archive [libfprime_rust_Target.a, one cargo build, one std]
    A[component rlibs of the project]
    B[component rlibs of other libraries]
    RT[fprime-rust runtime]
    FS[fprime_spacewasm rlib] --> CA[spacewasm_c_api rlib] --> SW[spacewasm]
  end
  archive --> EXE[executable]
  SEQ[libSvc_WasmSequencer.a] --> EXE
  SHIMS[component shims] --> EXE
```

| Concern | F Prime alone | Unified archive |
|---|---|---|
| Standard library | `no_std`: a private `core` in F Prime's archive | The one `std` of the archive. `no_std` crates link into it unchanged: they use its `core` |
| Panic strategy | `panic = "abort"` | `panic = "abort"` for the whole workspace; no unwinding crosses the C ABI |
| Panic handler | `#[panic_handler]` in `spacewasm_c_api` calls C++ `spacewasm_panic`, which logs and calls `FW_ASSERT(false)` | `std` owns the only `#[panic_handler]`. Its hook, installed before `main`, logs through `Fw::Logger` and raises `FW_ASSERT` with the Rust file and line, for components and interpreter alike |
| Allocator | None: interpreter pages come from the `Fw::MemAllocator` given to `WasmSequencer::configure` | Unchanged. `std`'s system allocator serves component code only |
| `spacewasm` version | `=` pins and `Cargo.lock` of `fprime_spacewasm` | The same lock entries, copied into the workspace's `Cargo.lock`; cargo runs with `--locked` |

`fprime-rust-ac crate --spacewasm <F Prime crate>` adds two members to the workspace. Both compile F Prime's and the
registry's own source files in place; only their manifests are generated. `fprime_spacewasm` becomes an `rlib` without the
panic-handler feature. `spacewasm_c_api` needs a manifest too, because as published it always builds a `staticlib` besides
its `rlib`, and rustc refuses that for a `no_std` crate without a panic handler.

The registry crates (`spacewasm_c_api`, `spacewasm`, `libm`) are unpacked into the workspace's `vendor/` directory by
`cargo vendor --locked` on F Prime's crate, which verifies them against the checksums F Prime locks. This happens once
per workspace, at configure time, from cargo's cache when it holds the crates and from crates.io otherwise. It is
repeated only when F Prime's `Cargo.lock` changes. `spacewasm_c_api` is built as a workspace member, which cargo does
not verify, so every configure compares its checksum with the one F Prime locks and its files with the hashes cargo
recorded. After that the workspace is self-contained: cargo runs with `--offline`, and neither a reconfigure nor a build
reads the network or `~/.cargo/registry`. On a machine without network access, run `cargo fetch --locked --manifest-path
lib/fprime/Svc/WasmSequencer/fprime_spacewasm/Cargo.toml` with cargo's home on a connected one, and copy the home over;
the configure error names this command.

F Prime itself is not modified. `target/fprime_rust.cmake` replaces the `fprime_spacewasm` link item of `Svc_WasmSequencer`
with an expression that drops F Prime's archive only for executables that have a Rust archive of their own. Every other
linked target keeps it: executables without Rust components, shared libraries and modules. If a future F Prime no longer
links that target or renames its crate, configuration fails with a message naming what was expected.

Limit: such a shared library or module brings a Rust standard library of its own. An executable with a Rust archive that
links or loads one holds two in one process, each with its own panic handling. The check after the link examines the
executable only and does not report this. Link the sequencer into the executable instead.

An executable's Rust archive holds spacewasm when `Svc_WasmSequencer` is among the executable's F Prime dependencies. An
executable with Rust components that reaches the sequencer only by a plain `target_link_libraries` has no interpreter in
its archive, so CMake generation fails, naming
`FprimeRust::add_Svc_WasmSequencer_to_DEPENDS_of_this_executable`.

Rust version: F Prime's crate requires 1.87 or newer, and so does an executable that links both. CI builds the fixture
project, unified archive included, on 1.87.0 and on the version the reference deployment uses.

Cargo profile: as F Prime does for its own archive, `CMAKE_BUILD_TYPE` `Debug` (unit-test builds) selects `dev`, with
overflow checks and debug assertions, and any other build type selects `release`. An overflow in a unit test therefore
panics into `FW_ASSERT`. The choice follows `CMAKE_BUILD_TYPE` at every configure unless `FPRIME_RUST_PROFILE` is set.

The route of an interpreter panic differs from F Prime's own build, and both end in an F Prime assertion:

| | F Prime alone | Unified archive |
|---|---|---|
| Entry | `#[panic_handler]` of `spacewasm_c_api`, enabled by `provide-panic-handler` | `std`'s panic handler, then the `fprime-rust` hook |
| C++ function | `spacewasm_panic` (`WasmSequencerHelpers.cpp`) | `fprime_rust_assert` (`FprimeRust.cpp`) |
| Message | `Os::Console::write` | `Fw::Logger::log` |
| Assertion | `FW_ASSERT(false)`: the file and line of `spacewasm_panic` | `Fw::SwAssert` with the file and line of the Rust panic |
| If the assertion returns | undefined behavior | `std::abort()` |

`spacewasm_panic` stays in `libSvc_WasmSequencer.a` and is never called in a unified executable.

The hook is installed during static initialization by the C++ runtime (`FprimeRust.cpp`), so a panic in the interpreter
reaches `FW_ASSERT` also when no Rust component has been constructed. A panic in a static initializer that runs before
that one would take `std`'s default hook: message on standard error, then abort.

After each link, `fprime-rust-ac verify` checks the result and fails the build if it does not hold (REQ-042):

| Evidence | Check |
|---|---|
| Linker map | Of the archives that contributed to the link, only the executable's own holds Rust code. Rust code is recognized by content (standard-library symbols, or rustc's name in the comment section), not by member name |
| Symbols (`nm`) | One runtime marker; exactly one `core::panicking::panic_fmt`, in v0 or legacy mangling; no Rust runtime symbol defined twice; where the toolchain mangles v0, one instance each of `core`, `alloc`, `std`, `spacewasm` and `spacewasm_c_api` |
| Executable image | Panic locations name one rustc commit, and only the `spacewasm` versions F Prime locks |
| `Cargo.lock` | `spacewasm` and `spacewasm_c_api` at F Prime's versions |

A rejected executable is deleted, so that the next build links and fails again under any generator. The check runs before
F Prime's install step, so a rejected deployment does not reach `build-artifacts`.

`FPRIME_RUST_VERIFY_LINK=OFF` skips the check, for a linker without `-Map`/`-map` or a build that strips symbols at link
time.

Rejected: linking both archives with `--allow-multiple-definition` (keeps two runtimes and hides the error); localizing
the symbols of one archive with `objcopy` (two runtimes, toolchain-specific); a `no_std` runtime for components (takes
`std` away from component authors for the sequencer's sake); a change to F Prime's `Svc/WasmSequencer/CMakeLists.txt`
(not needed, and it would tie this library to one F Prime version).

### Model loading

`fprime-rust-ac bindings <bindir> [--dry-run] --output-directory <bindir> --prefixes
<FPRIME_BUILD_LOCATIONS> --translation-units <fpp...>` reads `<bindir>/fpp-cache/stdout.txt` (one closure
path per line, written by F Prime's `fpp_depend` sub-build; missing, empty or unreadable entries fail naming
the path, REQ-034), deduplicates sources against imports, and calls `fpp.analyze(sources, imports=...)` from
`fprime-fpp-python==4.0.1`; diagnostics fail generation. Types and names come from
`fprime-cpp-codegen==0.2.0`. No JSON model is generated or read; `FPRIME_ENABLE_JSON_MODEL_GENERATION` must
not be set. Platform constraint: `fprime-fpp-python` wheels exist only for linux-x86_64 (cp310-abi3
manylinux2014), macOS-arm64 and win-x64 (REQ-040); the Rust archive is built for `FPRIME_RUST_TARGET`
(default: host triple) and only the host triple is exercised by this campaign. Allocation profile: generated
code allocates once per instance at construction (`Box<Implementation>`) and, after initialization, only when
an incoming string is not valid UTF-8 (`from_utf8_lossy`); string parameter gets and string port returns build a bounded `String`; all other generated paths are allocation-free (DEVELOPMENT ruling 8); Rust
std is linked, so an allocation-free deployment must audit the user `.rs` files. Deliberate deviations from
fprime-python are listed in §Deviations from fprime-python.

### Configure

```cmake
# deployment CMakeLists.txt — no FPRIME_ENABLE_JSON_MODEL_GENERATION: the model is read in-process
include("${CMAKE_CURRENT_LIST_DIR}/lib/fprime/cmake/FPrime.cmake")
include(FprimeRust)                 # register_fprime_target + register_fprime_ut_target(target/fprime_rust)
fprime_setup_included_code()
```
```ini
[fprime]
library_locations: ./lib/fprime-rust
```
```cmake
# Rust component CMakeLists.txt
register_fprime_module(AUTOCODER_INPUTS "${CMAKE_CURRENT_LIST_DIR}/Comp.fpp")  # Comp.rs is found next to it
```
A Rust implementation that does not exist yet is seeded from the template during configuration. Leave it out of `SOURCES`:
F Prime rejects a listed file that does not exist before any autocoder runs. The `.rs` next to the `.fpp` is always found.
Further `.rs` files the implementation includes with `mod` go in `SOURCES`, so that editing them rebuilds the archive.

Constants: `FPRIME_RUST_CARGO` (cargo path, default from PATH; configure fails naming it when it is absent and an executable has Rust components,
REQ-035), `FPRIME_RUST_PROFILE` (`dev` or `release`; default `dev` for `CMAKE_BUILD_TYPE` `Debug`, else `release`), `FPRIME_RUST_TARGET` (default: the
toolchain's `RUST_TARGET_TRIPLE`, which F Prime uses for the sequencer, else the host triple), `FPRIME_RUST_VERIFY_LINK`
(default `ON`). Python
package `fprime-rust`: dependencies `fprime-fpp-python==4.0.1`, `fprime-cpp-codegen==0.2.0`; script
`fprime-rust-ac`; `cookiecutters/component` (`component_name`, `component_namespace`, `component_kind`).

### Behavior

The shim is the F Prime component: the autocoded base owns the queue, thread, mutexes and dispatch, so the
component kind is honored unchanged. Each handler the base calls is forwarded over the FFI with the opaque
`Implementation` pointer and a `Context<'call>` that borrows the shim's stack frame (neither `Send` nor
`Sync`; storing it in `Implementation` is a compile-time error). Memory crosses the FFI only as borrowed
pointers valid for the call; no allocation changes owner. Instance mutex rule, every component kind: the
shim takes the instance's non-recursive `Os::Mutex` in every FFI entry that receives `&mut Implementation`
— port handlers of all kinds, internal-port and command handlers, `parameter_updated`,
`init` — with one exception generated per kind: on a `queued` component the async port, async command and
internal-port entries take no lock, because they are reachable only through the drain below. Overflow hooks
(`hook` ports, `hook` commands, internal-port hooks) are the one entry that never receives `&mut Implementation`:
`fn X_overflow_hook(ctx: &mut HookContext, …)` runs on the caller's thread with no lock; `HookContext` offers only
events and telemetry (no output or internal ports, no parameters), and a command hook returns its response (`BUSY`). The invoking handler may be holding
`&mut Implementation` at that moment, so a second reference would be undefined behaviour (DEVELOPMENT ruling 6).
Queued dispatch
(no Rust-visible primitive): every generated sync/guarded entry of a queued component takes the lock once,
calls `this->dispatchAvailableMessages()` (base semantics: at most the messages present at entry, stops on
the first non-OK status), and only then constructs `&mut Implementation` for the user handler, so the
dispatched async handlers and the sync handler never hold two live `&mut Implementation`; the base status is
readable as `ctx.last_dispatch()`. Departure from F Prime: on a Rust queued component every sync/guarded input
drains the queue, not only the scheduler port; queued handlers therefore run on whichever thread calls any
sync/guarded port, in call order. Give a queued Rust component exactly one sync/guarded input (its `run`) unless
that is intended; declare other inputs `async` (the cookiecutter `queued` template carries this comment —
DEVELOPMENT). A synchronous call path that re-enters the same instance, or forms a cycle
of synchronous ports through several Rust instances, is a design error documented in the template:
Rust-to-Rust synchronous edges are lock edges and must form a DAG (break cycles with an `async` port, as the
reference does with `relay.countOut -> rustMonitor.countIn`). On a Rust component `sync` and `guarded` inputs
are therefore equivalent and a Rust component is not suitable for lock-free cyclic work shared by several
callers. Overflow hooks run on the caller's thread without the mutex and return immediately; `hook` is therefore the
non-blocking queue-full policy for inputs driven by rate groups, drivers or the command dispatcher — provided the
user's hook reports the loss (an event or a telemetry counter): the generated port-hook stub is a silent drop, and
the command-hook stub answers `BUSY`. `parameter_updated` runs on the
command caller's thread (parameter set/save commands are handled synchronously by the base for every kind) and at
start-up on the loading thread, under the instance mutex; it must not block and must not assume the component
thread.
`init` receives an `InitContext` with no port, event, telemetry or parameter access; parameters are
available from the first handler call (after `loadParameters`). Command handlers return `CmdResponse`,
which the shim forwards to `cmdResponse_out`. The runtime installs a panic hook once per process that
logs the message through `Fw::Logger` and reports file and line to the F Prime assertion hook before `abort` (REQ-024);
allocation failure aborts via std with no F Prime hook (stable Rust has no `alloc_error_handler` — DEVELOPMENT ruling 4). The Rust implementation is constructed by the shim constructor and dropped by
its destructor.

```mermaid
sequenceDiagram
  participant B as CompComponentBase (C++)
  participant S as Comp shim (C++)
  participant R as Implementation (Rust)
  B->>S: BUMP_cmdHandler(opCode, seq, amount)
  S->>S: lock instance mutex
  S->>R: fprime_rust_Ns_Comp_BUMP_cmd_handler(impl, ctx, amount)
  R->>S: fprime_rust_Ns_Comp_paramGet_THRESHOLD(ctx)
  R->>S: fprime_rust_Ns_Comp_tlmWrite_Counter(ctx, v)
  R->>S: fprime_rust_Ns_Comp_log_ACTIVITY_LO_Bumped(ctx, v)
  R-->>S: CmdResponse::Ok
  S->>S: unlock
  S->>B: cmdResponse_out(opCode, seq, OK)
```

## Deviations from fprime-python

Recorded under the Captain's approval waiver (anchor ruling 12, Captain ruling R1): the waiver stands and the
deviations stay documented here rather than being reversed.

- Struct, array and abstract types (`Fw.Buffer`, `Fw.Com`, serial ports, state machines, data products) are rejected
  in this release; fprime-python forwards them as Python objects (follow-on: serializers from `fprime-cpp-codegen`).
- Unsized `string` parameters and port returns, and `ref` port parameters, are rejected (Rust needs a compile-time
  buffer; no write-back across the C ABI).
- Mutex and queued model: every FFI entry that reaches `&mut Implementation` takes the instance mutex; a Rust queued
  component drains its queue in every sync/guarded entry (fprime-python relies on the GIL and the F Prime scheduler
  port only). Overflow hooks receive `&mut Context` only.
- Strings are borrowed over the FFI as `&str` and copied back by the shim; fprime-python shares Python objects.

## Integration tests

Run through the GDS from the reference deployment, [`fprime-rust-reference/test/int`](https://github.com/lestarch-autobot/fprime-rust-reference/tree/devel/test/int):

| Test | Function | Purpose |
|---|---|---|
| IT-1 | `test_is_streaming` | Rate groups drive the active and the queued Rust component |
| IT-2 | `test_counter_commands` | Commands, events and telemetry of the active Rust component |
| IT-3 | `test_counter_parameter` | A Rust handler reads a parameter set from the ground |
| IT-4 | `test_counts_cross_languages_and_libraries` | A count goes Rust to C++ to Rust to Rust, across two libraries |
| IT-5 | `test_monitor_limit` | The queued Rust component reports a count above the commanded limit |
| IT-6 | `test_refused_commands` | A refusal by a Rust handler reaches the ground as a failed command |
| IT-7 | `test_sequence_drives_rust_components` | A WebAssembly sequence on `Svc.WasmSequencer` commands every Rust component |
| IT-8 | `test_failed_sequence_leaves_the_components_running` | A panicking sequence leaves components and interpreter running |

## Unit-test list

| Test | Description | Requirements |
|---|---|---|
| UT-AC-1 | `bindings` on an annotated component emits `Comp.hpp`, `Comp.cpp`, `comp_base.rs`, `Comp.template.rs`; an unannotated component and an annotated port/module emit nothing | REQ-FprimeRust-001, REQ-FprimeRust-005, REQ-FprimeRust-006, REQ-FprimeRust-007 |
| UT-AC-2 | model loads from a fixture `fpp-cache/stdout.txt` with no JSON file read or written; missing file, empty file and unreadable entry each raise `ModelError` naming the path | REQ-FprimeRust-002, REQ-FprimeRust-003, REQ-FprimeRust-034 |
| UT-AC-3 | model with an undefined symbol fails with the `fpp` diagnostic text (`symbol X is not defined`) | REQ-FprimeRust-004 |
| UT-AC-4 | generated names for every row of the name table equal the table (fixture component with each element kind) | REQ-FprimeRust-026 |
| UT-AC-5 | each type-table row maps as stated, including an alias `type Count = U32` mapping to `u32`; serial port, state machine, data-product container, struct argument, array return, `Fw.Buffer` argument and `Fw.ComBuffer` argument each fail with `unsupported element <qualified name>` | REQ-FprimeRust-016, REQ-FprimeRust-017 |
| UT-AC-6 | `crate` emits one workspace with one rlib member per component and one staticlib root whose `lib.rs` re-exports every member | REQ-FprimeRust-018 |
| UT-AC-7 | two runs on an unchanged model produce byte-identical output (sha256 equal) | REQ-FprimeRust-028 |
| UT-AC-8 | `--dry-run` lists exactly the files later written, and the custom command's DEPENDS equals the closure list | REQ-FprimeRust-022 |
| UT-AC-9 | cookiecutter renders `.fpp`, `.rs`, `CMakeLists.txt`, `docs/sdd.md` for each `component_kind` | REQ-FprimeRust-027 |
| UT-AC-10 | `crate --spacewasm` adds `fprime_spacewasm` and `spacewasm_c_api` as `rlib`s without the panic handler; the lock keeps F Prime's versions and checksums; a foreign crate is rejected | REQ-FprimeRust-041 |
| UT-AC-11 | each output port gets `isConnected_<port>_OutputPort` in `Context` and in the shim | REQ-FprimeRust-043 |
| UT-AC-12 | the registry crates F Prime locks are unpacked into the workspace once per lock file, from cargo's cache when possible; a failure names the `cargo fetch` command; an unpacked `spacewasm_c_api` with another checksum or edited files is refused; the workspace's registry source is that directory | REQ-FprimeRust-041 |
| UT-RT-1 | `CmdResponse`/`ParamValid`/`MsgDispatchStatus` round-trip their F Prime integer codes | REQ-FprimeRust-012, REQ-FprimeRust-015 |
| UT-RT-2 | `Context` is neither `Send` nor `Sync` (`static_assertions::assert_not_impl_any!`) | REQ-FprimeRust-023 |
| UT-RT-3 | a panic in a handler reaches the registered F Prime assert hook with the Rust `file:line` after its message is logged, then the process aborts (death test) | REQ-FprimeRust-024 |
| UT-RT-4 | `cargo miri test` over the runtime crate's safe wrappers (conversions, string decode, panic hook): no Stacked Borrows violation reported (DEVELOPMENT ruling 3: the C++ shim cannot run under Miri); generated overflow-hook entries are checked by `tests/test_autocode.py::test_overflow_hooks_never_borrow_the_implementation` | REQ-FprimeRust-023 |
| UT-SHIM-1 | GTest tester base over the shim: one async, one sync and one guarded command each reach Rust and return `OK`/`VALIDATION_ERROR` as the fixture dictates | REQ-FprimeRust-012 |
| UT-SHIM-2 | one sync, one guarded and one async typed input port reach Rust with arguments; a port with a return type returns the Rust value; a Rust output-port call invokes the C++ port with the same arguments | REQ-FprimeRust-009, REQ-FprimeRust-010, REQ-FprimeRust-033 |
| UT-SHIM-3 | active fixture: a guarded port called from a second thread while an async handler sleeps is serialized (observed order, no overlap); passive fixture: two sync callers serialized | REQ-FprimeRust-023 |
| UT-SHIM-4 | constructor calls `new` once; `init` once with no port access; destructor drops once; `parameterUpdated(id)` reaches Rust once per `PRM_SET` | REQ-FprimeRust-025, REQ-FprimeRust-030 |
| UT-SHIM-5 | one fixture per kind (active, queued, passive) dispatches a port and a command to Rust | REQ-FprimeRust-008 |
| UT-SHIM-6 | queued fixture: two messages queued before `run`; the generated `run` entry drains both handlers exactly once on the caller's thread before `run_handler` is entered, `ctx.last_dispatch()` is `MSG_DISPATCH_OK` (the base returns the last dispatch status, OK after a drain — DEVELOPMENT ruling 1), no lock is re-taken (a non-recursive mutex would deadlock) | REQ-FprimeRust-008, REQ-FprimeRust-023 |
| UT-SHIM-7 | one event per severity (ACTIVITY_LO/HI, WARNING_LO/HI, COMMAND, DIAGNOSTIC) is logged with arguments; FATAL under the death-test fixture | REQ-FprimeRust-013 |
| UT-SHIM-8 | telemetry of each type-table row is written with the value; `paramGet` returns `(value, VALID)`, `(default, DEFAULT)` and `(value, INVALID)` per fixture | REQ-FprimeRust-014, REQ-FprimeRust-015 |
| UT-SHIM-9 | internal port invoked from Rust reaches the Rust internal handler through the queue; an async port and an async command with `hook` call the Rust overflow hook when the queue is full (command hook responds `BUSY`); an internal port with `hook` invoked from a handler on a full queue calls the Rust hook while the handler holds `&mut Implementation`; hooks receive only `&mut Context` (no implementation reference, no lock) | REQ-FprimeRust-031, REQ-FprimeRust-032 |
| UT-SHIM-10 | a 48-byte Rust string into an unsized command-string argument is stored as its first `FW_CMD_STRING_MAX_SIZE` (40) bytes and into a `string size 40` event as its first 40 bytes; `"ab\0cd"` is stored as `"ab"`; incoming bytes `0xFF 0x41` arrive as `"\u{FFFD}A"` | REQ-FprimeRust-037, REQ-FprimeRust-038 |
| UT-SHIM-11 | `F32`/`F64` port arguments, returns and parameters; an unconnected output port is detected and not invoked | REQ-FprimeRust-010, REQ-FprimeRust-016, REQ-FprimeRust-043 |
| UT-BUILD-1 | CMake build of a two-component fixture deployment registered per §Configure: exactly one `libfprime_rust_<Deployment>.a` on the link line; `nm` shows exactly one `T` definition of the exported runtime marker `fprime_rust_runtime_marker`; no duplicate-symbol diagnostics | REQ-FprimeRust-018, REQ-FprimeRust-020, REQ-FprimeRust-021 |
| UT-BUILD-2 | fixture deployment with no annotated component builds; cargo is not invoked (no `fprime_rust/` directory); with `FPRIME_RUST_CARGO` pointing at a missing file a project with Rust components fails at configure naming it, and one without configures; a user `.rs` with a type error fails the build with the rustc diagnostic | REQ-FprimeRust-039, REQ-FprimeRust-035, REQ-FprimeRust-036 |
| UT-BUILD-3 | a project whose component has no `.rs`: `fprime-util generate` seeds it from the template; an edited `.rs` survives the next generate | REQ-FprimeRust-007, REQ-FprimeRust-021 |
| UT-BUILD-4 | the link line of an executable with Rust components and `Svc.WasmSequencer` holds its own Rust archive and not `libfprime_spacewasm.a` | REQ-FprimeRust-041 |
| UT-BUILD-5 | a second `.rs` of a module, listed in `SOURCES`, is an input of the cargo build of the archive | REQ-FprimeRust-022 |
| UT-BUILD-6 | a shared library linking `Svc_WasmSequencer`, in a project with unified executables, holds F Prime's spacewasm | REQ-FprimeRust-041 |
| UT-BUILD-7 | an executable with Rust components that reaches `Svc_WasmSequencer` outside `DEPENDS` fails at generation naming the remedy | REQ-FprimeRust-041 |
| UT-BUILD-8 | changing `CMAKE_BUILD_TYPE` in an existing build cache changes the cargo profile; `FPRIME_RUST_PROFILE` overrides it | REQ-FprimeRust-020 |
| UT-UNIFIED-1 | one executable constructs a Rust component and calls F Prime's `fprime_spacewasm`; a second Rust component is linked but never instantiated | REQ-FprimeRust-018, REQ-FprimeRust-041 |
| UT-UNIFIED-2 | with no Rust component constructed, a panic inside `fprime_spacewasm` reaches the F Prime assertion hook with its Rust file and line (death test) | REQ-FprimeRust-024, REQ-FprimeRust-041 |
| UT-LINK-1 | `verify` passes a real link of one Rust static archive | REQ-FprimeRust-042 |
| UT-LINK-2 | `verify` fails a real link of two Rust static archives, naming the second archive and the runtime symbols defined twice | REQ-FprimeRust-042 |
| UT-LINK-3 | contributing archives are read from the map formats of GNU ld, lld and Apple ld; Rust archives are told from C++ ones by content; an unreadable archive is reported | REQ-FprimeRust-042 |
| UT-LINK-4 | a `spacewasm` version differing from F Prime's lock, in the workspace lock or in the executable, is reported | REQ-FprimeRust-042 |
| UT-LINK-5 | standard libraries of two Rust toolchains in one executable are reported | REQ-FprimeRust-042 |
| UT-LINK-6 | one, two and no copies of `core` are told apart in v0 and in legacy mangling | REQ-FprimeRust-042 |
| UT-LINK-7 | `verify` finds a second Rust archive whose members are renamed and which contributes no runtime symbol | REQ-FprimeRust-042 |
| UT-LINK-8 | with Ninja and with Makefiles, a rejected executable fails every build, is deleted, and later post-build steps do not run | REQ-FprimeRust-042 |
| UT-INSP-1 | inspection: `pip download fprime-fpp-python==4.0.1 --only-binary :all:` succeeds for at least the three stated platform tags (DEVELOPMENT ruling 2) | REQ-FprimeRust-040 |
