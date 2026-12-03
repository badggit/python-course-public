import importlib.util
import itertools
import os
import sys
from pathlib import Path
from types import ModuleType

WORK_DIR_VARIABLE = "PYCOURSE_WORK_DIR"

_load_counter = itertools.count(1)


def work_dir() -> Path:
    value = os.environ.get(WORK_DIR_VARIABLE, "")
    if value == "":
        raise RuntimeError(
            f"{WORK_DIR_VARIABLE} is not set: "
            "run exercise tests with `pycourse check EXERCISE_ID`"
        )
    return Path(value)


# Each call loads a fresh copy under a new module name, so tests never share module
# state; the work folder goes first on sys.path so multi-file projects import siblings.
def load_work_module(
    relative: str = "solution.py", name: str | None = None
) -> ModuleType:
    folder = work_dir().resolve()
    target = (folder / relative).resolve()
    if not target.is_relative_to(folder):
        raise ValueError(f"{relative} is outside the work folder")
    if not target.is_file():
        raise FileNotFoundError(
            f"{relative} not found in the work folder {folder}: "
            "run `pycourse start EXERCISE_ID` to copy the starter files"
        )
    if sys.path[:1] != [str(folder)]:
        sys.path.insert(0, str(folder))
    module_name = name or f"pycourse_work_{target.stem}_{next(_load_counter)}"
    spec = importlib.util.spec_from_file_location(module_name, target)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {relative} from the work folder")
    module = importlib.util.module_from_spec(spec)
    # Registered before execution so dataclasses and pickling can resolve the module.
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(module_name, None)
        raise
    return module
