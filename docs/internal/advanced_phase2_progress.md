# Advanced Edition Phase 2 progress

- [x] Reviewed the Phase 1 sign-off, frozen cohort definition, canonical Q19/Q20 denominators, data dictionary and SQL policy governance definitions. Existing analysis and Phase 1 work are the reference.
- [x] Verified the projected 320,563-row development population against Q19, the pinned Parquet and the read-only PostgreSQL governance views.
- [x] Initial synthetic safeguard suite passed all seven tests, including fit reproducibility and artifact tampering. The first local training pass completed without reading 2015 labels. The final run additionally binds the runner and dependency constraints into the freeze and uses LightGBM's current validation arguments.
- [x] Sealed the final 2011–2014-only run as `data/ml/phase2-final`. Independently confirmed its receipt hash `2e46b23539fe88dec3267bef7f5a8b39b93ad947b2fef4804df8e454774936f6` and that no evaluation result existed. Logistic was selected using the predeclared 2014 rule.
- [x] Completed frozen evaluation of 283,026 2015 loans, including 42,132 charge-offs. Confirmed exact count reconciliation with Q20 and PostgreSQL and preserved the preselected logistic model.
- [x] Generated and verified additive TreeSHAP, including a bounded 1,500-loan aggregate and three fictional individual examples. Prepared only the reviewed summary and four charts from the ignored run folder. Verified the documentation and publication boundaries.
- [x] Ran the consolidated suite (84 passed) and isolated data-free workflow commands (48 passed). Recorded the [Phase 2 sign-off](advanced_phase2_signoff.md).
