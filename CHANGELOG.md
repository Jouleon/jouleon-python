# Changelog

All notable changes to `jouleon-py` are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the crate follows
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [3.18.1] - 2027-01-02

### Fixed

- jouleon-ai 3.25.1: the frequency response, the input and the output impedance of a circuit without
  any inductor or capacitor no longer end with an internal error.

## [3.18.0] - 2027-01-02

### Added

- `circuit_losses` of jouleon-ai 3.25.0 takes the losses of a resistor as a heat source of the drawn thermal network,
  with an optional temperature coefficient `tc`, and returns these resistors as `resistors` (jouleon/jouleon#474).

### Changed

- Pin jouleon-ai 3.25.0.

## [3.17.0] - 2026-12-31

### Added

- `circuit_losses` of jouleon-ai 3.24.0 gives the temperatures over time of a thermal network without semiconductor,
  alone or next to a circuit; heat capacity and heat source have a second pin.

### Changed

- Pin jouleon-ai 3.24.0.

## [3.16.1] - 2026-12-30

### Changed

- Pin jouleon-ai 3.23.1: faster circuit simulation, same results.

## [3.16.0] - 2026-12-29

### Added

- New inputs of the tools of jouleon-ai 3.23.0: `freewheel` of a MOSFET (freewheeling device of the E_on test, second
  turn-on energy, `recovery_free`), `recovery` of a diode, `e_on_diode` of `import_plecs_model` (jouleon/jouleon#466).
- The results name per switch how the turn-on energy fits the freewheeling device (`turn_on`) and warn about a mismatch.

### Changed

- Pin the building blocks of Jouleon 3.17.2 (project format 23).

## [3.15.0] - 2026-12-29

### Added

- New inputs of the tools of jouleon-ai 3.22.0: `e_on_tc` and `e_off_tc` of a MOSFET, `c_oss` of the flyback, `l_lk` of the
  push-pull, `method` of the CLLC and the bidirectional CLL.

### Changed

- Losses of the CLLC, bidirectional CLL, push-pull and flyback follow jouleon-core 4.0.0.
- Pin the building blocks of Jouleon 3.17.1 (project format 22).

## [3.14.0] - 2026-12-29

### Added

- `jouleon.circuit_frequency_response` (Bode data, input and output impedance, loop gain with margins of an own circuit,
  jouleon/jouleon#427) of jouleon-ai 3.21.0. The circuit tools take thyristors with a firing angle (#426) and controllers
  that set frequency, phase shift, switch states and comparator thresholds (#425).

### Changed

- Project files have format 21 (jouleon-io 12.0.0).

## [3.13.2] - 2026-12-29

### Changed

- Pin jouleon-ai 3.20.2 (jouleon-core 3.14.0).

## [3.13.1] - 2026-12-29

### Changed

- Pin jouleon-ai 3.20.1.

## [3.13.0] - 2026-12-28

### Added

- `jouleon.circuit_losses` and `jouleon.nonlinear_characteristic` (jouleon-ai 3.20.0, jouleon/jouleon#421 to #424).

### Changed

- Project files have format 20 (jouleon-io 11.0.0).

## [3.12.1] - 2026-12-28

### Fixed

- A misspelled argument, an unknown one and one of a wrong type are errors (jouleon-ai 3.19.0).

### Changed

- Pin jouleon-ai 3.19.0.

## [3.12.0] - 2026-12-28

### Added

- `jouleon.radiated_emission` takes currents from the circuit of a project (jouleon-ai 3.18.0).

### Changed

- Project files have format 19 (jouleon-io 10.0.0).

## [3.11.0] - 2026-12-28

### Added

- `jouleon.radiated_emission` (jouleon-ai 3.17.0): estimate of the radiated emission of cables and loops at
  1 m, 3 m and 10 m, allowed current and field strength next to limits.

### Changed

- Project files have format 18 (jouleon-io 9.0.0).

## [3.10.0] - 2026-12-28

### Added

- `jouleon.signal_analysis` and `jouleon.field2d_stray_field` (jouleon-ai 3.16.0): harmonics, THD and power
  factor next to the limits for mains currents, and the stray field of conductors and coils.
- `jouleon.conducted_emission` calculates sine PWM, PFC and mains rectifiers with a receiver.

## [3.9.0] - 2026-12-28

### Added

- `jouleon.emc_filter_response`, `jouleon.emc_filter_design` and `jouleon.emc_trade_off`
  (jouleon-ai 3.15.0): frequency response of a drawn EMC filter, design of a filter for the limits,
  disturbance against switching losses.
- `jouleon.conducted_emission` calculates IGBTs with real edges, junction temperatures and the losses
  of passive parts.

## [3.8.0] - 2026-12-27

### Added

- `jouleon.conducted_emission` (jouleon-ai 3.14.0): disturbance voltage of a drawn converter at an
  artificial network from 150 kHz to 30 MHz, with margins to limits.

## [3.7.1] - 2026-12-27

### Security

- Pin jouleon-ai 3.13.1: checked paths of file tools, limits for the memory of circuit runs.

## [3.7.0] - 2026-12-27

### Added

- `jouleon.schematic_create` (jouleon-ai 3.13.0): a new circuit, as the `circuit` object of
  `transient_simulate` or as SPICE text, becomes a placed schematic (`*.jsch.json`) with voltage
  probes.

## [3.6.0] - 2026-12-26

### Added

- `jouleon.propose_schematic` (jouleon-ai 3.12.0): parts, writing and connections read from a picture
  of a hand-drawn circuit become an unconfirmed schematic with open questions
  (jouleon/jouleon#408).

## [3.5.4] - 2026-12-25

### Changed

- Pin jouleon-ai 3.11.1: `full_bridge_losses` calculates with a large leakage inductance that it refused
  before.

## [3.5.3] - 2026-12-25

### Changed

- Pin jouleon-ai 3.11.0: `evaluate_project` returns the output capacitor (RMS current, ESR loss,
  ripple) and the inductor of more topologies, `magnetics_design` accepts the boost excitation.

## [3.5.2] - 2026-12-25

### Changed

- Pin jouleon-ai 3.10.1: the template schematics show the output capacitor of the project.

## [3.5.1] - 2026-12-24

### Changed

- Pin jouleon-ai 3.10.0: the MOSFETs G3R40MT12K and G3F25MT06K.

## [3.5.0] - 2026-12-24

### Added

- `double_pulse_test` and `switching_edge`: switching with a real MOSFET model, for a half bridge or
  one edge of a schematic run (jouleon-ai 3.9.0).

## [3.4.0] - 2026-12-24

### Added

- `import_plecs_model`: values of a PLECS thermal model of a MOSFET at an operating point
  (jouleon-ai 3.8.0).

## [3.3.0] - 2026-12-24

### Added

- `jouleon.controller_design(...)`: gains and stability margins of a digital PI or PID voltage
  controller for a buck or boost converter (jouleon-ai 3.7.0).
- `schematic_simulate` with a controller returns overshoot, undershoot and settling time after each
  load step (`controller.steps`).

## [3.2.0] - 2026-12-23

### Added

- `schematic_simulate` takes a digital controller: a script that measures signals and sets the
  duty cycles once per sampling period (jouleon-ai 3.6.0).
- Example `examples/c_controller`: a buck converter in closed loop with a controller written in C.

### Changed

- Pin jouleon-ai 3.6.0. Project files are written in format 14.

## [3.1.7] - 2026-12-23

### Changed

- Pin jouleon-ai 3.5.1.

## [3.1.6] - 2026-12-23

### Changed

- Pin jouleon-ai 3.5.0. The functions stay the same.

## [3.1.5] - 2026-12-23

### Changed

- Pin jouleon-ai 3.4.0. The functions stay the same.

## [3.1.4] - 2026-12-22

### Changed

- Pin jouleon-ai 3.3.0. The tools stay the same: its new app actions are only for the assistant in
  the app.

## [3.1.3] - 2026-12-22

### Changed

- Pin jouleon-ai 3.2.1 (on jouleon-vcs 3.0.2), so that every repository above links one
  jouleon-vcs. No code change.

## [3.1.2] - 2026-12-21

### Changed

- Pin jouleon-ai 3.2.0: `jouleon.lc_from_parameters(...)` and
  `jouleon.converter_filter_design(...)` appear with the other generated tool functions
  (inductance or capacitance from physical parameters; filter L and C_out for ripple targets).

## [3.1.1] - 2026-12-20

### Changed

- Pin jouleon-ai 3.1.1 (on jouleon-core 3.1.0), so that every repository above links one
  jouleon-core for release v3.0.0 of Jouleon. No code change.

## [3.1.0] - 2026-12-20

### Added

- `jouleon.workspace_changes_since_tag(...)` from `jouleon-ai` 3.1.0 (Git support G6,
  jouleon/jouleon#357): what changed in a Jouleon Git workspace since a released version.

### Changed

- Pins `jouleon-ai` 3.1.0.

## [3.0.0] - 2026-12-20

### Changed

- Moved out of the Jouleon monorepo into its own repository `jouleon/jouleon-python`, together
  with the Python example scripts (`examples/`) and with the full history (multi-repo split, step
  R4, jouleon/jouleon#323). The code equals `jouleon-py` 2.17.1 of the monorepo (main 3db38d9);
  the major version marks the new way the crate is obtained (Git tag of this repo instead of a
  path in the monorepo). Shared test data of the umbrella repo is copied to `tests/shared/`.
