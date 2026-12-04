"""Initialize the existing project package directory, including native Windows paths."""
import site
from pathlib import Path

dependencies = Path(__file__).resolve().parents[1] / ".deps"
if dependencies.is_dir():
    site.addsitedir(str(dependencies))

from .config import load_local_settings
load_local_settings()
