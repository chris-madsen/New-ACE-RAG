# New ACE product glossary

Terms agreed or clarified during GrillMe / GrillWithDocs, 2026-12-13. This is vocabulary, not architecture or implementation specification.

| Term | Meaning |
| --- | --- |
| ACE | Adaptive Context Engine; agent context engineering and efficiency layer, not a task scheduler or model provider. |
| Role | Responsibility assigned to an agent, independent of how much analysis it performs. |
| Architect | Role responsible for requirements, design alternatives, contracts, architecture decisions and implementation plans. |
| Programmer | Role responsible for implementing approved changes, fixing regressions, and providing verification evidence. |
| Mode | Policy controlling depth of analysis, tool availability and context economics. |
| Turbo | Mode prioritizing token efficiency while retaining task quality. |
| Max Intelligence | Mode prioritizing verified understanding and quality, with bounded overhead only for demonstrated benefit. |
| SDLC route | Risk/intent-selected sequence of development stages, independent of role and mode. |
| Profile | Isolated persistent Hermes runtime configuration/identity; a possible native representation of a role, not the role itself. |
| Handoff | Compact validated task artifact linking intent, decisions, source evidence, constraints, acceptance and unresolved risks. |
| Accepted task | Task independently judged to meet its applicable behavioral and source-quality criteria, not merely a completed execution. |
| Native | Matched unmodified Hermes reference run without the experimental ACE treatment. |
| Minimal | Fixed fast benchmark scope for iteration and regression checks. |
| Full | Expanded benchmark scope for occasional/nightly and milestone verification. |
| Dark Factory | External orchestration layer owning task/workflow scheduling and role assignment, independent of ACE's internals. |
| Semantic verification | Source/language-aware confirmation of definitions, references, types and other relevant relationships; not a guarantee of runtime completeness. |
| G02 | Owner review of a new material architectural decision before dependent implementation. |
