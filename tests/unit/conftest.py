"""Make the integration's pure modules importable without Home Assistant."""

import importlib.util
import sys
import types
from pathlib import Path

PACKAGE = Path(__file__).parents[2] / "custom_components" / "frame_of_mind"

package = types.ModuleType("frame_of_mind")
package.__path__ = [str(PACKAGE)]
sys.modules["frame_of_mind"] = package
for name in ("selection", "forecast", "catalog"):
    spec = importlib.util.spec_from_file_location(f"frame_of_mind.{name}", PACKAGE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
