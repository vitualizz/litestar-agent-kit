"""Guards the single-construction-path invariant: only `domain/engine.py` may
call `AgentEngine(...)` directly. Every other caller must go through
`AgentEngine.for_agent(...)`.
"""

import re
from pathlib import Path

CONSTRUCTOR_CALL = re.compile(r"AgentEngine\(")

SRC_ROOT = Path(__file__).resolve().parents[1] / "src"
EXPECTED_FILE = SRC_ROOT / "domain" / "engine.py"


def test_agent_engine_constructor_called_only_in_domain_engine() -> None:
    matching_files = {
        path
        for path in SRC_ROOT.rglob("*.py")
        if CONSTRUCTOR_CALL.search(path.read_text(encoding="utf-8"))
    }

    assert matching_files - {EXPECTED_FILE} == set()
