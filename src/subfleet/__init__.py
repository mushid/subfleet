"""subfleet — submodule federation workspace ops + markdown knowledge base.

stdlib-only; Python >= 3.9. Architecture: kb/arch/system.md.
"""

__version__ = "0.12.0"

# exit code convention (kb/arch/system.md)
EXIT_OK = 0        # normal / no findings
EXIT_FINDINGS = 1  # findings present / failures present
EXIT_ENV = 2       # environment error / usage error / not implemented
