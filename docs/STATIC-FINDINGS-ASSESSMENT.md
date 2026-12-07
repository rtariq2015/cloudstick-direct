# Ruff and Bandit findings assessment

Assessment source: a31d20a76ad4926c2aae4325939b0f01b74d8a30.
The public payload is byte-identical to retained scan baseline
f24516fc0766a3b2961322d58eb18f06df1d2a26, so scanner evidence was reused.
Ruff 0.17.6 reported 133 diagnostics with nondefault rule selection; Bandit 1.9.4
reported 100 diagnostics and zero scan errors. No new scans, tests or fixes ran.
The fixed assessment used gpt-6.1-sol medium/read-only/approval never with integrations
and nested agents disabled. Both independent checks have completed. Review1 confirmed the ledger and targeted source classifications. Review2 verified the unchanged hashes/counts/limits but withheld publication acceptance because completion wording was pending during its check. The coordinator has now recorded that completed verdict without claiming acceptance. The owner explicitly approved reporting-only publication after these completed checks. Formal reporting-only BLOCKED verdicts remain preserved; this is not independent publication acceptance. No third review, finding or source change occurred.

| Disposition | Findings |
| --- | ---: |
| Confirmed diagnostic-backed defect | 0 |
| Contextual warning | 74 |
| Style or maintainability | 75 |
| Explicit self-test/lab/test code | 74 |
| Needs more evidence | 10 |
| Total | 233 |

Every finding appears exactly once in the [self-contained ledger](STATIC-FINDINGS-ASSESSMENT.json),
with tool, rule, source path/line, group, classification and rationale. The 48 groups
avoid treating duplicate/contextually identical diagnostics as distinct defects.

The ten unresolved medium-priority diagnostics concern executable lookup through
PATH: two Wi-Fi observer calls, five disposable lab calls and three coordinator
calls. Fixed arguments and checked return codes do not establish executable trust.
No hostile PATH, selected malicious executable or exploit was demonstrated.
Installer planning should specify trusted executable resolution before privileged
qualification, such as explicit executable paths or a verified restricted PATH.
This planning requirement grants no permission to change the Pi or current source.

Inspected assertions belong to explicit tests/labs rather than production admission
checks. Flagged exec sites use pinned dependency bytes or trusted local test fixtures.
Temporary paths use secure temporary creation. Broad catches and return-code handling
were assessed in their actual failure/rollback context. Cosmetic import, unused-name
and simplification suggestions may be deferred; blind autofix can change import timing
or safety behavior.

No confirmed finding from these reports blocks installer planning. This is not a
bug-free/security-clean claim. Coverage is 27 sanitized public payload files; differing
private deployed source, new helpers, non-Python files and unscanned code are outside
these reports. The separate 44-counterpart historical source view does not expand
scanner coverage. No source fixes, installer implementation or device action were
authorized by this assessment.
