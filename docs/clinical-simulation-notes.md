# Clinical simulation boundaries

BLOODLOOP is an academic coordination simulation. Its group matching is a planning aid and must never authorize issue, transfusion, or donor selection. It does not perform antibody screening, serology, crossmatching, product modification checks, patient identity verification, or local protocol review.

## Compatibility rules used by the simulation

- **Red cells:** uses a conservative ABO/RhD planning matrix. ABO and RhD are only part of clinical compatibility; pre-transfusion testing remains required.
- **Plasma:** uses conservative ABO donor-to-recipient rules and ignores RhD for plasma planning.
- **Platelets and whole blood:** requires an identical ABO/RhD group in the simulation. Real clinical choices may depend on product processing, titres, patient factors, inventory policy, and specialist review.
- **Emergency donor contacts:** candidates are opt-in and contactable. BLOODLOOP does not determine medical donor eligibility. A qualified professional must assess the donor on the day of donation.

These boundaries follow public component guidance from [Australian Red Cross Lifeblood: Component compatibility](https://www.lifeblood.com.au/health-professionals/products/component-compatibility) and donor-assessment guidance from [JPAC: Whole Blood and Component Donor Selection Guidelines](https://www.transfusionguidelines.org/export/dsg/dsg-wb-pdf/203/68/01/dsg-wb_203_68_01.pdf). These are reference sources for an academic simulation; they do not replace Indian or institution-specific policy.

## Other simulated features

- Cold-chain readings are always labelled simulated; limits are configured by bank and component from local approved procedures. There are no default clinical temperatures.
- Transport speed and per-kilometre cost in redistribution are illustrative software assumptions. Distances are straight-line estimates.
- Forecasts are advisory, require at least eight observed weeks with matched units, report holdout MAE against a training-mean baseline, and exclude demo-trained predictions from other recommendations.
- Redistribution recommendations do not create transfers. The existing exchange flow still requires bank action and approval.
- Hash chaining makes edits detectable in application-level verification. It does not protect against a privileged database administrator rewriting the entire chain; secure backups and access controls remain necessary.
