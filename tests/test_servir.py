import pytest

from backend import servir


def test_red_sin_pin_aborta(monkeypatch):
    monkeypatch.setattr(servir, "load_dotenv", lambda: None)
    monkeypatch.delenv("APP_PIN", raising=False)
    monkeypatch.setattr(servir.uvicorn, "run", lambda *a, **k: pytest.fail("no debe arrancar"))
    with pytest.raises(SystemExit, match="APP_PIN"):
        servir.main(["--red"])


MODOS = [([], None, "127.0.0.1"), (["--red"], "1234", "0.0.0.0")]


@pytest.mark.parametrize(("args", "pin", "host"), MODOS)
def test_host_segun_modo(monkeypatch, args, pin, host):
    monkeypatch.setattr(servir, "load_dotenv", lambda: None)
    if pin:
        monkeypatch.setenv("APP_PIN", pin)
    else:
        monkeypatch.delenv("APP_PIN", raising=False)
    llamadas = []
    monkeypatch.setattr(servir.uvicorn, "run", lambda *a, **k: llamadas.append(k))
    servir.main(args)
    assert llamadas[0]["host"] == host
