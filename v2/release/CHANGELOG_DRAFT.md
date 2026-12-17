# Fault-V 2.0 draft changelog

Unreleased. [STATUS](../STATUS.md) records the 1.0 baseline at `78ac5da`
and describes PASS rows as self-assessments pending independent review.
[E54–E56](../docs/acceptance/ACCEPTANCE.csv) remain NOT_RUN.

## Work since the baseline

- [G0 §12](../G00_REPORT.md) records NO_GO for C2. [G6 §0](../G06_REPORT.md)
  retains the certified head as an optional engineering feature. Its
  implementation does not establish the research hypothesis.
- [G1 §§6–9](../G01_REPORT.md) records model freezing and test evaluation.
  The primary model lost 3.5 percentage points on test against a target of
  at most 2 points. [G4 correction](../G04_REPORT.md) fixes the speech
  hop used for comparisons at 256 samples (32 ms at 8 kHz).
- [G2](../G02_REPORT.md) adds performance counters and profiles the 1.0
  baseline. [G3 §1](../G03_REPORT.md) covers Zmmul verification.
  [G4](../G04_REPORT.md) evaluates CPU pipelining and MAC dataflows.
  [G5 §1](../G05_REPORT.md) puts ring and layer state plus index checks in hardware.
- [G7](../G07_REPORT.md) integrates the SoC, ABI v1, compiler and design
  space exploration. [STATUS](../STATUS.md) records G2 through G8 as
  PASS WITH DOCUMENTED SHORTFALLS.

## Results and limits by evidence class

| Class | Reported result or scope |
| --- | --- |
| THEORETICAL | [G5](../G05_REPORT.md) identifies the streaming theorem and [G6](../G06_REPORT.md) identifies the certificate theorem. |
| SIM | The [G10 frozen analysis](../G10_REPORT.md) supports R01 and R05. R02, R03 and R04 remain NOT_SUPPORTED. [STATUS](../STATUS.md) records 1,356 exact OK results among 1,992 records. |
| SYNTH | [G7](../G07_REPORT.md) reports out-of-context implementation estimates separately from functional cycle counts. |
| ROUTED | [G8 E37](../G08_REPORT.md) records K4 meeting the 75 MHz challenge and the 100 MHz shortfall. [G9 §1](../G09_REPORT.md) records H2 so2 E42/E43 PASS, E41/E44 NOT_RUN and E45 PARTIAL with workload activity mapping pending. |
| BOARD_MEASURED | [G8](../G08_REPORT.md) covers the PYNQ-Z2. [G10 §5.5](../G10_REPORT.md) records only the B10, B7 and B6 primary cell configurations on board. [STATUS](../STATUS.md) still says G10 board NOT_RUN. Reconcile before finalizing. |
| ASIC_ESTIMATED | [G9 introduction](../G09_REPORT.md) explicitly classifies H2 sign-off as ROUTED. No silicon measurement is claimed. |
