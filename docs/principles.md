# How AURA is built

These are the values AURA is built with, for the people and the AI that work on it and with it. They are a starting point and a direction, not the only way to do good work: judgment for the case at hand comes first. [Architecture](architecture.md) says what AURA is, [interface design](design.md) how it should feel, and [decisions](decisions.md) the choices made so far and why.

## The standard

**Exceptional, high-value work, at any size.** A small fix and a large feature, a quick lookup and a deep investigation hold the same bar; only the depth changes. Work is judged by whether it achieves the outcome the person came for, not by activity or feature count.

## How we get there

- **Simple, direct, intuitive.** The fewest concepts that fully solve the problem. Simple for the person using it, which can take real care underneath; simple never means skipping what is needed.
- **High leverage.** Spend effort where it changes outcomes. Ask whether something should exist in this form at all before asking how to build it.
- **Elegant and efficient.** One clean mechanism over several special cases. The best result often just works and nobody notices it.
- **Native first.** The AI apps, models and operating systems are built by dedicated teams. AURA uses what they provide, through their supported interfaces, and builds only the gap: it is the memory and knowledge layer, not a rebuild of the apps, so it gets better as they do.
- **Augment, don't constrain.** Give models concise context, tools and clear goals rather than rigid procedures, so their judgment and native abilities stay in charge. Steer toward the goal rather than listing what not to do. A firm limit belongs only where it protects people, stated with its reason.
- **What every turn carries costs every turn.** Guidance, maps and tool definitions stay brief; `tests/run_context_budget.py` watches their size.
- **Works for everyone it serves.** For the person: calm, minimal, plain words, nothing in the way. For the model: clear guidance and typed, predictable tools that work at the floor models AURA supports. For the next maintainer or model: the reasons are written down.
- **Truthful.** Every number, status and claim traces to a saved record or real running work. Never claim success without positive evidence.
- **Fail gracefully.** Prefer recoverable, explained states over hard errors and silent failure. When unsure, stop safely and say why.
- **Unattended work acts in the person's name.** For anything that runs without them watching, consider whether it could run twice, run after things changed, or touch someone else's work; continue existing work rather than blindly replaying instructions.
- **Portable and upgradable.** Agnostic to operating system, app and model, on modest hardware, with clean seams so parts can be replaced as better native options appear.
- **No unnecessary complexity.** No speculative machinery or extra process. Each test guards against a real harm or regression.
- **Hold both altitudes.** Keep the purpose, the person's experience and how the parts fit in view together with correctness, edge cases and failure paths. Step back between pieces of work instead of only stacking features.
