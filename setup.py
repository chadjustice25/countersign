"""The one build step pyproject.toml cannot say: pack the controls into the package.

`harness selftest` in an installed copy runs the controls from `harnesslib/controls.zip`
(harnesslib/controls.py says why a wheel cannot carry `fixtures/` as it is). A build from the
repository packs `fixtures/` afresh. A source distribution carries the archive and not the folder,
so a wheel built from it uses the archive as it came. Everything else is in pyproject.toml.
"""
import os
import sys

from setuptools import setup
from setuptools.command.build_py import build_py
from setuptools.command.sdist import sdist

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from harnesslib import controls  # noqa: E402  (standard library only)


def pack(package_dir: str) -> None:
    source, out = os.path.join(HERE, "fixtures"), os.path.join(package_dir, controls.ARCHIVE_NAME)
    if os.path.isdir(source):
        os.makedirs(package_dir, exist_ok=True)  # an editable install builds into a folder that has no package yet
        controls.build(source, out)
    elif not os.path.isfile(out):
        raise SystemExit("ERROR build: no fixtures/ folder to pack and no harnesslib/controls.zip that came with the "
                         "sources; `harness selftest` would have no controls in the installed copy")


class BuildPy(build_py):
    def run(self) -> None:
        super().run()
        pack(os.path.join(self.build_lib, "harnesslib"))


class SDist(sdist):
    def make_release_tree(self, base_dir: str, files: list) -> None:
        super().make_release_tree(base_dir, files)
        pack(os.path.join(base_dir, "harnesslib"))


setup(cmdclass={"build_py": BuildPy, "sdist": SDist})
