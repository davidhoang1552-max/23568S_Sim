# 23568S Simulator

Separate simulator repository for running the unmodified 23568S VEX V5RC Override code against MuJoCo.

- Plan: [PLAN.md](PLAN.md)
- Agent rules: [AGENTS.md](AGENTS.md)
- Current state: [WORKFLOW_STATE.md](WORKFLOW_STATE.md)
- Assumptions: [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md)
- Calibration: [docs/CALIBRATION.md](docs/CALIBRATION.md)
- Vendor patches: [docs/VENDOR_PATCHES.md](docs/VENDOR_PATCHES.md)

No robot source files live in this repository. The pinned robot repository is fetched read-only into the ignored `sim/.cache/robot-src/` directory by the build scripts. Everything authored lives under `sim/`.
