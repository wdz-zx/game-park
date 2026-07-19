from __future__ import annotations

import os
import sys
from pathlib import Path

import uvicorn


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))


if __name__ == "__main__":
    uvicorn.run(
        "agent_arcade.server.app:app",
        host=os.environ.get("AGENT_ARCADE_HOST", "0.0.0.0"),
        port=int(os.environ.get("AGENT_ARCADE_PORT", "8877")),
        reload=False,
    )
