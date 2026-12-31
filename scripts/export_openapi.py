"""Write docs/openapi.json from the application. Run after changing the API."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = ROOT / "docs" / "openapi.json"


def render_spec() -> str:
    from rolefit.main import app

    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "src"))
    SPEC_PATH.write_text(render_spec(), encoding="utf-8", newline="\n")
    print(f"Wrote {SPEC_PATH.relative_to(ROOT)}")
