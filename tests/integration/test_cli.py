from __future__ import annotations

import json

from scout.interfaces.cli.main import main


def test_cli_init_demo_and_status(tmp_path, capsys) -> None:
    home = tmp_path / "home"
    assert main(["--home", str(home), "init", "--demo"]) == 0
    output = capsys.readouterr().out
    assert "Demo:" in output
    assert main(["--home", str(home), "status", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["coverage"]["percent"] >= 75
    assert payload["missions"]
    assert main(["--home", str(home), "mission", "list"]) == 0


def test_cli_delete_removes_all_data(tmp_path, capsys) -> None:
    home = tmp_path / "home"
    assert main(["--home", str(home), "init", "--demo"]) == 0
    assert home.exists()
    assert main(["--home", str(home), "delete", "--yes"]) == 0
    assert not home.exists()


def test_cli_export(tmp_path, capsys) -> None:
    home = tmp_path / "home"
    assert main(["--home", str(home), "init", "--demo"]) == 0
    export = tmp_path / "export.json"
    assert main(["--home", str(home), "export", "--dir", str(export)]) == 0
    data = json.loads(export.read_text(encoding="utf-8"))
    assert data["facts"]
    assert data["jobs"]
    assert data["missions"]
    assert "secrets" not in data
