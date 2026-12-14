# Shared Apple starter

TrafficVienna uses shared Apple engineering methods from [ios-starter](https://github.com/Vaniawl/ios-starter)
at Git commit `53fbfa3a46292c87bc8f86f0330c357b603666b7`. Start with the
[framework context](../../agent-framework/CONTEXT.md) and refer to the product's
own rules for requirements, targets, build and test commands.

Codex uses the managed Apple-team entrypoint and the project's model routing
settings when the checkout is trusted. OpenCode continues to use its existing
workflow and approval policy. The local integration architect role routes research
for version-sensitive integration facts through the deep-researcher. Review and
reapply that role policy when upgrading the shared framework.

Run the structural framework checks from the repository root.

```sh
python3 -B scripts/agent-framework/render.py --check
python3 -B scripts/agent-framework/validate.py
python3 -B scripts/agent-framework/check-drift.py
```
