import importlib.util
import re
from pathlib import Path


def test_local_config_is_private_random_and_never_overwritten(tmp_path, monkeypatch, capsys):
    path = Path(__file__).parents[1] / "scripts" / "init-local-env.py"
    spec = importlib.util.spec_from_file_location("init_local_env", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    output = tmp_path / ".env"
    monkeypatch.setattr("sys.argv", ["init-local-env.py", "--output", str(output)])
    module.main()
    content = output.read_text()
    assert output.stat().st_mode & 0o777 == 0o600
    assert re.search(r"ITAM_DB_PASSWORD=[A-Za-z0-9_-]{43}", content)
    assert "ITAM_ENVIRONMENT=demo" in content
    assert "ITAM_BOT_TOKEN=\n" in content
    assert "ITAM_DB_PASSWORD" not in capsys.readouterr().out
    import pytest

    with pytest.raises(SystemExit) as exc:
        module.main()
    assert exc.value.code == 1
    assert output.read_text() == content
