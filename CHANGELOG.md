# Changelog

All notable changes to `fprime-rust` will be documented in this file.

This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - Unreleased

### Added

- Support for executables with Rust components and F Prime's `Svc.WasmSequencer`.
- `ctx.isConnected_<port>_OutputPort(port_num)` for every output port.
- GitHub Actions workflow running the generator, runtime and fixture tests.
- Autocoder on `fpp.analyze` over the module closure from `fpp-cache/stdout.txt`; generated C++ shim, Rust base
  module and user template per the SDD name table; one Cargo
  package per Rust component (`fprime-rust-ac crate`); runtime crate with `CmdResponse`, `ParamValid` and
  `MsgDispatchStatus`; `include(FprimeRust)` CMake integration; component cookiecutter; pytest, cargo and
  F Prime C++ fixture unit tests.

### Changed

- F Prime builds and links the Rust code: each component is a crate registered with `register_fprime_rust_crate`. This needs
  an F Prime that has this function. `fprime-rust` no longer changes how `Svc.WasmSequencer` is linked.
- A panic is raised as an F Prime assertion by F Prime and no longer aborts the process after the assertion.
- `FPRIME_RUST_CARGO`, `FPRIME_RUST_TARGET` and `FPRIME_RUST_PROFILE` are gone. Use F Prime's `CARGO`, `RUST_TARGET_TRIPLE` and
  `CMAKE_BUILD_TYPE`.
- `FPRIME_RUST_NATIVE_LIBS`, `FPRIME_RUST_VERIFY_LINK` and `fprime-rust-ac verify` are gone. F Prime finds the libraries and
  checks the link.
- An unusable cargo fails the configuration only when an executable has Rust components.
- Bindings are regenerated when the autocoder changes.
- `SOURCES` no longer needs to name the component's `.rs`.

### Fixed

- A component without a `.rs` could not be configured, so it was never seeded from the template.
- Port returns and parameters of type `F32` and `F64` generated Rust that did not compile.
- Editing a `.rs` that `<Comp>.rs` includes with `mod` did not rebuild the Rust archive.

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
