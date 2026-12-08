---
name: viraltrac-aura
description: Use AURA when a request touches the person's own work or saved knowledge (an AURA-managed business, project, research library, findings, decisions or files). Retrieve little relevant memory, treat it as a starting point rather than a limit, work with normal native tools and other Skills, and remember durable value. Ignore AURA for unrelated work.
---

# ViralTrac AURA

AURA provides organization-owned memory and reusable operating knowledge. The harness still owns execution, tools, permissions, native memory and delegation.

Use the product root supplied by the user or harness. In the bundled distribution it is two directories above this file. If this Skill was copied elsewhere and no root is configured, ask for that folder once rather than searching the device broadly. Use the helpers to resolve the organization workspace instead of assuming it is inside the product folder.

To see what is saved, `scripts/workspace_context.py search --business-id <id> --search <words>` looks everything up in one step, and `scripts/workspace_summary.py --business-id <id> --text` gives a short picture. Read the product's root `CONTEXT.md` once unless its current contents are already loaded. That is the shared guidance: identify the organization, retrieve little, work normally with other Skills and native tools, remember durable value, and preserve truth. Ignore AURA for unrelated work. User instructions retain priority.

If setup is genuinely unknown, use `scripts/setup.py` and `scripts/doctor.py` from that root. Host-native Skill attachment is separate from file access. See root `AGENTS.md` for the small setup and entry commands; `docs/operator-guide.md` supplies persistence examples only when needed.
