"""Keep source-tree CLI commands compatible with the shared runtime."""
from pathlib import Path

__path__.insert(0, str(Path(__file__).resolve().parents[1] / "shared" / "scripts"))
