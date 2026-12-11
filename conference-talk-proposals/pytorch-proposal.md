# Abstract

Static tensor shape checking in the Pyrefly type checker: see tensor shapes as inline hints, catch mismatches immediately.

# Why this matters

Shape errors are the #1 bug in ML: They account for 45% of
DL program failures [1], and most crashing faults only manifest at execution time [2]

torch.compile makes shapes critical: Shape mismatches commonly cause slow recompilations

Community is reaching for solutions: jaxtyping (5M+ monthly downloads) provides runtime checks. But this is slow and can interfere with torch.compile. Static analysis is near-instant.

# Outline

- The problem: Why shapes are hard to track
- Demo: Immediate feedback for humans and agents.
- The design: Symbolic integers, `Tensor` and `Dim`
  types, a shape-transform DSL
- Evaluation: 28 real models (LLMs, vision, recommenders, RL)
- AI-assisted porting: A Claude skill to annotate, validate

# Speakers

Avik Chaudhuri: Pyrefly, Triton, Pytorch compiler

Steven Troxler: Pyrefly, PEP 698, typing summit host

# References

- Docs: https://pyrefly.org/en/docs/tensor-shapes/
- [1] Chen et al., "Tensor Shape Faults in DL Systems," 2021.
- [2] Xiao et al., "Tensfa: Repairing Tensor Shape Faults," 2021.
