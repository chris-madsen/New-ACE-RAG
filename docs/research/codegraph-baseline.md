# CodeGraph-first research baseline — 2026-12-13

## Evidence and decision

We selected CodeGraph as the first engine for the new ACE experiment after reproducing the seven public architecture questions on Hermes. This is diagnostic research, not a quality-qualified release. The original source is [CodeGraph at 6b9839f](https://github.com/colbymchenry/codegraph/tree/6b9839fe13e62d8ea2836f49dbd043b0ef05b398). The author benchmark reports 62% fewer tokens on Claude Code / Opus 4.8 (four repetitions per arm, medians). Our comparison uses GPT-6 Luna medium, Hermes `7d251d3189d89f1cde193e0409bdc091fdbf876d`, original single-question prompts and ordinary native tools. Different source revisions, model, runtime and repetition counts prevent treating it as an exact reproduction of the published numbers. CodeGraph 1.5.0 explore was exposed via the native tool loop through a thin MCP adapter; original code graph/backend retained. Warm index preparation is distinct from inference.

[Sanitized aggregate evidence and exact task sources](evidence/codegraph-comparison-2026-12-13.json). Original raw trajectories and usage receipts remain in the protected benchmark environment; this export is not a substitute for them.

| Repository | Native | CodeGraph | Old ACE | Galaxy | Context Mode stack | CG vs Native |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| gin | 25,629 | 18,616 | 71,037 | 21,698 | 72,603 | +27.4% |
| excalidraw | 91,493 | 40,375 | 50,564 | 69,017 | 63,900 | +55.9% |
| tokio | 7,336 | 20,569 | 28,333 | 66,880 | 68,011 | -180.4% |
| okhttp | 14,479 | 37,928 | 23,678 | 76,762 | 96,739 | -162.0% |
| alamofire | 64,780 | 31,549 | 68,450 | 129,994 | 91,943 | +51.3% |
| django | 61,279 | 35,622 | 20,185 | 89,126 | 54,744 | +41.9% |
| vscode | 76,682 | 40,331 | 61,530 | 126,766 | 60,233 | +47.4% |
| Total completed runs | 341,678 | 224,990 | 323,777 | 580,243 | 508,173 | +34.2% |

These totals exclude unknown spend of original timed-out attempts; do not describe them as total cost per accepted task. All completed arms are ungraded. CodeGraph used one or two original explore calls per completed run. Tokio Native used no source tools, so its lower cost is not proof of source-grounded quality. OkHttp and Tokio showed overspend. Old ACE had no actual CBM calls in the completed Django and VS Code retry traces; Context Mode arm is a stack, not a standalone ablation. Galaxy and old ACE activation differs across cases. No causal claim from configured-only treatment.

## Selection and next verification

CodeGraph provides an attractive smaller discovery surface; retain native tool access and qualify correctness and total tokens before adoption. Serena/LSP checks address semantic coverage gaps, especially high-risk operations even when the graph does not signal a missing edge. RTK and Headroom are separate incremental experiments; further optimizers must earn inclusion independently. Roles and modes remain independent. Native Hermes profile/skill/Kanban mechanisms are preferred over an additional orchestrator; actual safe interactive capability switching requires qualification. Keep future document RAG, temporal memory and external factories separate. See [candidate research](foundation-reuse-notes.md), [requirements](../product/PRD-functional.md) and [legacy reconciliation](legacy-spec-reconciliation.md).

The approved Minimal scope is Gin, Excalidraw, OkHttp and one short real code-change fixture. Full retains all seven and the additional agreed regression/quality workloads. The 180-second Minimal budget is a requirement, not a measured result. The exact code-change fixture and frozen independent rubrics are still design/planning work.
