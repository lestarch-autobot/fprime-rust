# Changelog

All notable changes to `fprime-rust` will be documented in this file.

This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - Unreleased

### Added

- Support for executables with Rust components and F Prime's `Svc.WasmSequencer`: `fprime_spacewasm` and
  `spacewasm_c_api` join the executable's single Rust archive, at the versions F Prime locks.
- `fprime-rust-ac verify`, run after every link: fails the build when an executable holds more than one Rust archive or
  standard library, or a `spacewasm` version F Prime does not lock. `FPRIME_RUST_VERIFY_LINK=OFF` skips it.
- `ctx.isConnected_<port>_OutputPort(port_num)` for every output port.
- `Cargo.lock` in the generated workspace; cargo runs with `--locked`. The registry crates are unpacked into the workspace
  at configure time, so builds run `--offline`.
- GitHub Actions workflow running the generator, runtime and fixture tests.
- Autocoder on `fpp.analyze` over the module closure from `fpp-cache/stdout.txt`; generated C++ shim, Rust base
  module and user template per the SDD name table; one Cargo workspace and one static archive per deployment
  executable (`fprime-rust-ac crate`); runtime crate with `CmdResponse`, `ParamValid`, `MsgDispatchStatus` and the
  panic-to-`FW_ASSERT` bridge; `include(FprimeRust)` CMake integration; component cookiecutter; pytest, cargo and
  F Prime C++ fixture unit tests.

### Changed

- F Prime submodule moved to `devel` (921de8e2bc).
- The Rust archive is linked as a group with the component modules, so linking no longer depends on module order or on
  every linked component being instantiated.
- `FPRIME_RUST_TARGET` defaults to the toolchain file's `RUST_TARGET_TRIPLE`, as F Prime's `Svc/WasmSequencer` does.
- `FPRIME_RUST_PROFILE` defaults to `dev` for `CMAKE_BUILD_TYPE` `Debug`, with overflow checks, and to `release` otherwise.
- The unpacked `spacewasm_c_api` is compared with the checksum F Prime locks at every configure.
- A missing cargo fails the configuration only when an executable has Rust components.
- Bindings are regenerated when the autocoder changes.
- `SOURCES` no longer needs to name the component's `.rs`.

### Fixed

- A component without a `.rs` could not be configured, so it was never seeded from the template.
- Port returns and parameters of type `F32` and `F64` generated Rust that did not compile.
- Editing a `.rs` listed in `SOURCES` other than `<Comp>.rs` did not rebuild the Rust archive.
- The panic hook is installed before `main`, not by the first Rust component constructed.

### Changed

- Generated `Context` helper methods now mirror the standard F Prime C++
  `ComponentBase` API names exactly: `tlmWrite_<Channel>`,
  `log_<SEVERITY>_<Event>`, `paramGet_<Param>`, and `cmdResponse_out`.
  Previously the generator emitted `tlm_write_*`, `log_*` (severity
  stripped), `param_*`, and `command_response`, which forced Rust authors
  to learn a parallel vocabulary.  Generated modules now carry a
  `#![allow(non_snake_case)]` so Rust's snake_case lint stays quiet.

### Added

- Initial public scaffolding for a Rust autocoder for F Prime.
- `fprime-rust-ac` CLI with `bindings` and `crate` subcommands.
- C++ shim generator (`<Component>.{hpp,cpp}`).
- Rust base/template generator (`<component>_base.rs`, `<Component>.template.rs`).
- Cargo workspace generator (`Cargo.toml`, `lib.rs`, `rust-toolchain.toml`).
- `fprime-rust` runtime crate exposing `CmdResponse`, `ParamValid`, and
  `Context`.
- CMake autocoder hook (`cmake/autocoder/fprime_rust.cmake`).
- CMake target hook (`cmake/target/fprime_rust.cmake`).
- `RustExample` reference component (in
  [`fprime-rust-reference`](https://github.com/JPL-Devin/fprime-rust-reference))
  demonstrating a command, an event, a telemetry channel, and a parameter.
- Software design description (`docs/design.md`) and architecture overview
  (`docs/architecture.md`).
- `pytest` test suite covering the FPP parser, the generators, and the CLI.
