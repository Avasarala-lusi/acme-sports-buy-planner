# Project documentation

Reviewed **November 30, 2026** against application code at `4ca217d`. This documentation update does not change the engine.

## Start here

| Document | Use it to answer |
|---|---|
| [Technical documentation](technical_documentation.md) | What does the system do, how is it built, and where are its limits? |
| [Planner user guide](planner_user_guide.md) | How do I use the pages and handle an outstanding request? |
| [Rules and decisions](rules_and_decisions.md) | What did the client specify, what does the team assume, and what still needs review? |
| [Validation report](validation_report.md) | What evidence exists, what passed, and what remains unverified? |

Installation, input verification, notebook execution and reproduction commands live in the
[root README](../README.md). Do not maintain a second set of setup commands here.

## Reading the status correctly

- **Implemented** means the behavior exists in the current code; it does not establish client acceptance.
- **Verified** means a named check has recorded evidence. Its scope and version matter.
- **Team default** is an implementation choice, not a quotation from the client.
- **Pending** means the evidence or decision has not been recorded.
- **Archived** material is history, not an alternative definition of current behavior.

See the [archive](archive/README.md) for earlier releases, worked examples and original checklists.
When changing a feature, update its current guide and the validation record together. Record the code version,
configuration, data and evidence date when updating numerical results. Keep raw inputs, credentials and saved decisions out of Git.
