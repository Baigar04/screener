import os, shutil, subprocess
import pytest

AQUI = os.path.dirname(__file__)


@pytest.mark.skipif(shutil.which("node") is None, reason="sin node")
def test_calculo_multiplos():
    r = subprocess.run(["node", os.path.join(AQUI, "multiplos_test.js")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr + r.stdout
    assert "OK multiplos" in r.stdout
