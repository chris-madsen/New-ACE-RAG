# Architecture description

Status: architecture not yet designed or accepted. A consumes the [behavioral specifications](../../openspec/README.md) and PRDs. The [repository layout](repository-layout.md) is a proposal, not a module or deployment decision.

Reuse the organizing concepts of ISO/IEC/IEEE 42010:2022 from [Hybrid-RAG's architecture description](https://github.com/chris-madsen/Hybrid-RAG/blob/4e0c679771435643697cbdcf24d8e20f60dc4df1/docs/architecture/README.md), without claiming formal conformance. During A establish entity of interest, stakeholders and concerns, viewpoint catalog, model kinds and correspondences. Keep one coherent model: strategic DDD, Event Storming, tactical DDD/ADTs, explicit lifecycle/DbC; FSM only if justified. Create the required context, functional, information, runtime, security, deployment, quality and governance views when there is actual content. Record essential decisions in [ADR register](../adr/README.md), trace ACs to decisions/interfaces/oracles in OpenSpec design.md, and document architecture fitness contracts and evidence limits. Executable rules/tests belong outside the documentation tree. Avoid duplicate diagrams or a second canonical design.

[Documentation index](../README.md)
