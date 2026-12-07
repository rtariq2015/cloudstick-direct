"""Exercise the shipped bounded search against synthetic files, never import server."""
import ast
import os
from pathlib import Path
import stat
import tempfile
import time
from urllib.parse import quote, unquote

from hypothesis import given, settings, strategies as st

SOURCE = Path(__file__).resolve().parents[2] / 'installer/payload/home/pi/cloudstick-direct-v2/server.py'
tree = ast.parse(SOURCE.read_text())
handler = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Handler')
method = next(n for n in handler.body if isinstance(n, ast.FunctionDef) and n.name == '_search')
scope = dict(os=os, stat=stat, time=time, quote=quote)
exec(compile(ast.Module(body=[method], type_ignores=[]), str(SOURCE), 'exec'), scope)


class Search:
    _search = scope['_search']

    def _check(self):
        pass


@settings(max_examples=40, database=None, derandomize=True)
@given(st.lists(st.text(alphabet='abc XYZé#%&+', min_size=1, max_size=12), min_size=1, max_size=12, unique=True))
def test_search_roundtrip_and_hidden_symlink_exclusion(names):
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        for name in names:
            (root / name).write_text('SYNTHETIC')
        (root / '.hidden').write_text('SYNTHETIC')
        (root / 'link').symlink_to('.hidden')
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            result = Search()._search(fd, 'search', '')
            assert {row['name'] for row in result['files']} == set(names)
            assert all(unquote(row['url']) == '/' + row['name'] for row in result['files'])
            assert not result['limited']
        finally:
            os.close(fd)


def test_search_caps_output():
    with tempfile.TemporaryDirectory() as temporary:
        for index in range(55):
            (Path(temporary) / f'SYNTHETIC-{index}').touch()
        fd = os.open(temporary, os.O_RDONLY | os.O_DIRECTORY)
        try:
            result = Search()._search(fd, 'search', 'synthetic')
            assert len(result['files']) == 50
            assert result['limited']
        finally:
            os.close(fd)
