"""Generated adversarial paths against both production admission boundaries."""
from hypothesis import given, settings, strategies as st
from test_manual_filen_integration import maintenance, WEB
import runpy
import pytest

GUARDS = (maintenance()['manual_paths'], runpy.run_path(str(WEB))['backup_paths'])
PART = st.text(alphabet='abcdefghijklmnopqrstuvwxyz0123456789_-',min_size=1,max_size=15)


@settings(max_examples=60,deadline=None)
@given(st.lists(PART,min_size=1,max_size=6),st.sampled_from(['..','.hidden','','\n','\u202e']))
def test_injected_unsafe_component_rejected(parts,unsafe):
    path='/'.join(parts+[unsafe]+parts)
    for guard in GUARDS:
        with pytest.raises(ValueError):
            guard([path])


@settings(max_examples=60,deadline=None)
@given(PART,PART)
def test_duplicate_casefold_never_admitted(parent,leaf):
    path=parent+'/'+leaf
    for guard in GUARDS:
        with pytest.raises(ValueError):
            guard([path,path.upper()])
