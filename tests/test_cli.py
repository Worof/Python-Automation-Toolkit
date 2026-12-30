
import pytest

from autotoolkit.cli import main


def test_help_names_the_subcommand(capsys):
    with pytest.raises(SystemExit):
        main(["rename", "--help"])
    assert "autotoolkit rename" in capsys.readouterr().out



@pytest.mark.parametrize("command", ["organize", "rename", "duplicates", "disk-usage"])
def test_missing_directory_is_a_clean_error(tmp_path, command):
    with pytest.raises(SystemExit, match="Not a directory"):
        main([command, str(tmp_path / "nope")])
