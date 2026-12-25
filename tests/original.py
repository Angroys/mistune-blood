"""Runs mistune's own test suite against mistune_blood.

usage: original.py FOLDER [pytest arguments]    (the unpacked official source distribution; needs pytest)
"""

import importlib
import importlib.abc
import importlib.util
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Alias(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """`import mistune` gives mistune_blood."""

    def find_spec(self, name, path=None, target=None):
        if name == "mistune" or name.startswith("mistune."):
            return importlib.util.spec_from_loader(name, self, is_package=True)

    def create_module(self, spec):
        return importlib.import_module("mistune_blood" + spec.name[7:])

    def exec_module(self, module):
        pass


if __name__ == "__main__":
    import pytest

    folder = os.path.abspath(sys.argv[1])
    sys.meta_path.insert(0, Alias())
    os.chdir(folder)
    code = pytest.main(["-q", "-p", "no:cacheprovider", "-o", "pythonpath=.", *sys.argv[2:]])
    loaded = [m.__file__ for n, m in sys.modules.items() if n.split(".")[0] == "mistune" and m.__file__]
    print("modules under test:", len(loaded), "all of mistune_blood:", all("mistune_blood" in f for f in loaded))
    sys.exit(code)
