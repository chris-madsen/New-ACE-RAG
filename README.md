# New ACE — Adaptive Context Engine

**Give AI coding agents the right context, not more context.**

New ACE is a CodeGraph-first context engineering layer for AI coding agents, designed to reduce repeated code exploration and tool overhead while preserving the reasoning, editing and testing capabilities of the native agent. Hermes is the first target runtime.

## Why New ACE?

- **Understand relationships, not just text.** Explore symbols, callers and dependencies with CodeGraph; use real language-server verification when deeper semantic evidence matters.
- **Spend tokens on the task.** Reuse relevant evidence and qualify RTK, Headroom and additional optimizers against real agent workloads.
- **Choose how the agent works.** Architect and Programmer roles, Turbo and Max Intelligence modes, and adaptive development workflows are independent controls.
- **Scale from one agent to a team.** Native Hermes profiles and Kanban are the initial direction for parallel engineering pipelines; external software factories are future integration targets.

[How it works](#how-it-works) · [Three layers of context](#three-layers-of-context) · [Token efficiency](#token-efficiency) · [Documentation](#documentation)

## How it works

The proposed integration keeps the native agent loop and uses maintained tools rather than replacing the coding agent. The illustration describes the product direction, not a deployed topology.

```mermaid
flowchart LR
    U["Developer / orchestrator"] --> H["Hermes"]
    H <-->|"Code discovery"| C["CodeGraph"]
    H <-->|"Semantic checks"| S["Serena / LSP"]
    H <-->|"Context optimization"| O["RTK / Headroom"]
    H --> L["Authorized model route"]
    D["Project documentation"] -.-> H
    M["Temporal memory"] -.-> H
```

## Three layers of context

**Code intelligence:** navigate unfamiliar code, understand impact and verify exact source. **Project documentation:** ground changes in authorized specifications and decisions. **Temporal memory:** carry attributable project knowledge across sessions. Documentation and memory are planned extensions after the code-first MVP.

## Token efficiency

The [CodeGraph upstream benchmark](https://github.com/colbymchenry/codegraph/blob/6b9839fe13e62d8ea2836f49dbd043b0ef05b398/README.md#benchmark-results) reports 62% fewer tokens across seven architecture-question workloads using Claude Code and Opus 4.8. New ACE's [research comparison](docs/research/codegraph-baseline.md) explores the same questions on Hermes with GPT-6 Luna medium. Component research is not a claim about the complete New ACE system. Evaluation uses matched native agents, actual total usage and independent correctness.

## Project status

Active development. Requirements and behavioral specifications define the foundation; implementation and release qualification follow. The reference environment uses Nix and Kubernetes/k3s, with standalone agent execution as a design constraint. New ACE is separate from [Hybrid-RAG](https://github.com/chris-madsen/Hybrid-RAG).

## Documentation

[Documentation index](docs/README.md) · [Product requirements](docs/product/PRD-functional.md) · [Architecture](docs/architecture/README.md) · [OpenSpec](openspec/README.md) · [Research](docs/research/codegraph-baseline.md) · [Engineering workflow](docs/sdlc/README.md)

[License](LICENSE)
