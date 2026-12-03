import pytest

from pianoize import files


def test_a_directory_destination_is_left_as_it_was(tmp_path):
    directory = tmp_path / "report"
    directory.mkdir()
    with pytest.raises(IsADirectoryError):
        files.write(directory, lambda path: path.write_text("new", encoding="utf-8"))
    assert [p.name for p in tmp_path.iterdir()] == ["report"]
    assert directory.is_dir()


def test_a_failed_save_leaves_the_file_as_it_was(tmp_path):
    out = tmp_path / "out.txt"
    out.write_text("old", encoding="utf-8")

    def save(path):
        path.write_text("half", encoding="utf-8")
        raise OSError("disk full")

    with pytest.raises(OSError, match="disk full"):
        files.write(out, save)
    assert out.read_text(encoding="utf-8") == "old"
    assert [p.name for p in tmp_path.iterdir()] == ["out.txt"]
