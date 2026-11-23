"""Load only this product's code in an engine interpreter, not control dependencies."""

BOOTSTRAP = """
import importlib.util
import os
import runpy
import sys
from pathlib import Path
root = Path(os.environ['OPENLOCALASR_WORKER_PACKAGE'])
spec = importlib.util.spec_from_file_location(
    'openlocalasr', root / '__init__.py', submodule_search_locations=[str(root)])
module = importlib.util.module_from_spec(spec)
sys.modules['openlocalasr'] = module
spec.loader.exec_module(module)
runpy.run_module('openlocalasr.runtimes.worker', run_name='__main__')
"""
