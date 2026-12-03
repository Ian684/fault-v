# ADR-0012: Secondary domain needs an explicit license — CWRU demoted, Paderborn adopted

- **Date:** 2026-12-03
- **Status:** ACCEPTED, under the standing instruction to follow my recommendations.
- **Reviewer:** pending.
- **Trigger:** The human asked whether we hold any usage terms or written permission for CWRU. We do not.

## Evidence

**CWRU.** The following pages were all fetched on 2026-12-03:
- Welcome, normal-baseline, 12k-drive-end and apparatus pages.
- Download page: `https://engineering.case.edu/bearingdatacenter/download-data-file`.
- University-wide Legal Notice: `http://case.edu/utech/policies/legal-privacy-notice/`.

None of them contains a license, terms of use, citation request or permission contact for the bearing data. The Legal Notice is a generic case.edu "Terms of Use" and does not mention the data. No Bearing Data Center contact is listed; only the generic School of Engineering phone number (216.368.4436) appears.

**Paderborn KAt-DataCenter.** Source: `https://mb.uni-paderborn.de/en/kat/research/bearing-datacenter`.
- The data is licensed under "Creative Commons Attribution-NonCommercial 4.0 International Licence".
- The page states "Non-commercial academic use of the data is permitted".
- Citation is required: Lessmeier, C.; Kimotho, J. K.; Zimmer, D.; Sextro, W., *Condition Monitoring of Bearing Damage in Electromechanical Drive Systems Using Motor Current Signals: A Benchmark Data Set for Data-Driven Classification*, PHME 2016, Bilbao.
- The sampling rate is not stated on the pages and must be read from the files.

## Decision

1. **CWRU is development and pilot data only.** It is used only in the G0 pilots and for engineering regression (firmware, RTL, export checks). It is not used for any formal accuracy, generalization or performance claim in the report. It is never redistributed. If written permission is later obtained (to be requested from CWRU School of Engineering by the human), this decision can be revisited with a new ADR.
2. **The formal secondary domain is Paderborn.**
   - Bearing-grouped, 3-class task: healthy, outer-race real damage, inner-race real damage.
   - Bearings: K001–K006 (healthy); KA04, KA15, KA16, KA22, KA30 (outer race); KI04, KI14, KI16, KI18, KI21 (inner race).
   - The split is by bearing (group) before windowing.
   - The operating conditions are kept as metadata for cross-condition reporting.
3. **The primary domain is unchanged:** Speech Commands, CC BY 4.0 (ADR-0010, ADR-0011).

## Open for the human

- Confirm that using CC BY-NC data in a student competition entry (which carries prize money) counts as "non-commercial academic use". I read it that way, but this is not legal advice.
- Optional: ask CWRU for written permission if the CWRU pilot results are wanted in the report.
