import argparse
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from hydrolib.core import __version__
from hydrolib.core.dflowfm.bc.models import ForcingModel, TimeInterpolation
from hydrolib.core.dflowfm.ext.models import ExtModel
from hydrolib.core.dflowfm.inifield import DataFileType
from hydrolib.tools.extforce_convert.cli import ExternalForcingConverter, main


def test_no_arguments(monkeypatch, capsys):
    """
    Purpose:
        Ensures that when no arguments are provided, the CLI fails with an appropriate usage message.
    Expected Behavior:
        The program exits with a `SystemExit` error (code `2`), and the help text is displayed.

    If no arguments are provided, argparse should fail or show help.
    Because we used required=True in the mutually exclusive group,
    it will raise a SystemExit.
    """
    monkeypatch.setattr(sys, "argv", ["prog_name"])
    with pytest.raises(
        SystemExit
    ) as excinfo:  # Expecting a SystemExit due to missing required args
        main()

    assert excinfo.value.code == 2  # typical exit code for argparse usage error

    captured = capsys.readouterr()
    # You can check if usage/help text is printed
    assert "usage:" in captured.err or "usage:" in captured.out


def test_help(monkeypatch, capsys):
    """
    Purpose:
        Verifies that the `--help` argument correctly displays usage information.
    Expected Behavior:
        The program exits normally and prints usage instructions, including a brief description of the tool.
    """
    # Simulate `--help`
    monkeypatch.setattr(sys, "argv", ["prog_name", "--help"])
    with pytest.raises(SystemExit):  # `argparse` raises SystemExit on `--help`
        main()
    captured = capsys.readouterr()
    assert "usage:" in captured.out
    assert "Convert D-Flow FM legacy external forcings" in captured.out


def test_version(monkeypatch, capsys):
    """
    Purpose:
        Confirms that the `--version` argument correctly prints the package version.
    Expected Behavior:
        The program exits normally and displays the `__version__` string.
    """
    # Simulate `--version`
    monkeypatch.setattr(sys, "argv", ["prog_name", "--version"])
    with pytest.raises(SystemExit):
        main()
    captured = capsys.readouterr()
    assert __version__ in captured.out


def test_mdufile_ok(monkeypatch, capsys, input_files_dir: Path):
    """
    Purpose:
        Tests the CLI behavior when a valid `--mdufile` argument is provided.
    Expected Behavior:
      - The CLI processes the given file without errors.
      - It calls the `update`, `save`, and `clean` methods of `ExternalForcingConverter`.
      - The expected success messages appear in the output.
    """
    mdu_file = input_files_dir / "e02/f011_wind/c081_combi_uniform_curvi/windcase.mdu"
    monkeypatch.setattr(sys, "argv", ["prog", "--mdufile", str(mdu_file)])

    # mock all the called methods from the ExternalForcingConverter.
    with (
        patch.object(ExternalForcingConverter, "update") as mock_update,
        patch.object(ExternalForcingConverter, "save") as mock_save,
        patch.object(ExternalForcingConverter, "clean") as mock_clean,
    ):
        mock_update.return_value = None, None, None
        mock_save.return_value = None
        mock_clean.return_value = None
        main()

    # Confirm nothing indicates an error
    captured = capsys.readouterr()
    assert (
        "Converting the old external forcing file to the new format files is done."
        in captured.out
    )
    assert "The new files are saved." in captured.out


@pytest.mark.parametrize("remove_legacy", [False, True])
@pytest.mark.parametrize(
    ("quantity", "wind_extension"),
    [
        ("windxy", ".wnd"),
        ("custom_wind_quantity", ".WND"),
    ],
)
def test_cli_converts_uniform_wnd_to_bc(
    tmp_path: Path, remove_legacy: bool, quantity: str, wind_extension: str
):
    mdu_file = tmp_path / "model.mdu"
    mdu_file.write_text(
        "[external forcing]\n"
        "ExtForceFile = old.ext\n"
        "ExtForceFileNew = new.ext\n"
        "[time]\n"
        "RefDate = 20130101\n"
        "Tunit = M\n"
        "[physics]\n"
        "Salinity = 0\n"
        "Temperature = 0\n"
    )
    (tmp_path / "old.ext").write_text(
        f"QUANTITY={quantity}\nFILENAME=wind{wind_extension}\n"
        "FILETYPE=2\nMETHOD=1\nOPERAND=O\n"
    )
    wind_file = tmp_path / f"wind{wind_extension}"
    wind_file.write_text(
        "* time, magnitude and nautical direction\n"
        "4.2076800e+06 3.000000e+00 3.000000e+02\n"
        "4.2220800e+06 3.000000e+00 1.800000e+02\n"
    )
    args = ["--mdufile", str(mdu_file), "--no-backup"]
    if remove_legacy:
        args.append("--remove-legacy-files")
    main(args)

    ext = ExtModel(filepath=tmp_path / "new.ext", recurse=False)
    assert len(ext.spatial) == 1
    block = ext.spatial[0]
    assert block.quantity == quantity
    assert block.datafiletype == DataFileType.bcascii
    assert block.datafile.filepath.name == "wind.bc"
    bc = ForcingModel(filepath=tmp_path / "wind.bc")
    wind = bc.forcing[0]
    assert wind.name == "global"
    assert wind.timeinterpolation == TimeInterpolation.linear
    assert wind.quantityunitpair[0].unit.lower() == "minutes since 2013-01-01 00:00:00"
    vector = wind.quantityunitpair[1]
    assert vector.vectorname == quantity
    assert vector.elementname == ["magnitude", "direction"]
    assert [q.unit for q in vector.quantityunitpair] == ["m s-1", "degree"]
    assert wind.datablock == [[4207680.0, 3.0, 300.0], [4222080.0, 3.0, 180.0]]
    assert wind_file.exists() is not remove_legacy
    assert (tmp_path / "old.ext").exists() is not remove_legacy


class TestGetParser:
    """
    Unit tests for the _get_parser function, covering all argument scenarios and error handling.
    """

    @pytest.fixture(autouse=True)
    def setup_parser(self, tmp_path):
        from hydrolib.tools.extforce_convert.cli import _get_parser

        self.parser = _get_parser()
        # Create dummy files for file arguments
        self.mdu = tmp_path / "test.mdu"
        self.ext = tmp_path / "test.ext"
        self.mdu.write_text("")
        self.ext.write_text("")
        self.tmp_path = tmp_path

    @pytest.mark.unit
    def test_only_mdufile(self):
        """
        Test that only --mdufile is accepted and parsed correctly, and other mutually exclusive arguments are None.
        """
        args = self.parser.parse_args(["--mdufile", str(self.mdu)])
        assert args.mdufile == self.mdu
        assert args.extoldfile is None
        assert args.dir is None

    @pytest.mark.unit
    def test_only_extoldfile(self):
        """
        Test that only --extoldfile is accepted and parsed correctly, and other mutually exclusive arguments are None.
        """
        args = self.parser.parse_args(["--extoldfile", str(self.ext)])
        assert args.extoldfile == self.ext
        assert args.mdufile is None
        assert args.dir is None

    @pytest.mark.unit
    def test_only_dir(self):
        """
        Test that only --dir is accepted and parsed correctly, and other mutually exclusive arguments are None.
        """
        args = self.parser.parse_args(["--dir", str(self.tmp_path)])
        assert args.dir == self.tmp_path
        assert args.mdufile is None
        assert args.extoldfile is None

    @pytest.mark.unit
    def test_backup_and_no_backup(self):
        """
        Test that --backup and --no-backup flags are mutually exclusive and set the backup attribute correctly.
        """
        args = self.parser.parse_args(["--mdufile", str(self.mdu)])
        assert args.backup is True
        args = self.parser.parse_args(["--mdufile", str(self.mdu), "--no-backup"])
        assert args.backup is False

    @pytest.mark.unit
    def test_remove_legacy_files(self):
        """
        Test that --remove-legacy-files flag sets the remove_legacy attribute to True.
        """
        args = self.parser.parse_args(
            ["--mdufile", str(self.mdu), "--remove-legacy-files"]
        )
        assert args.remove_legacy is True

    @pytest.mark.unit
    def test_verbose(self):
        """
        Test that --verbose flag sets the verbose attribute to True.
        """
        args = self.parser.parse_args(["--mdufile", str(self.mdu), "--verbose"])
        assert args.verbose is True

    @pytest.mark.unit
    def test_mutually_exclusive_group(self):
        """
        Test that mutually exclusive arguments (--mdufile, --extoldfile, --dir) cannot be used together and raise SystemExit.
        """
        with pytest.raises(SystemExit):
            self.parser.parse_args(
                ["--mdufile", str(self.mdu), "--extoldfile", str(self.ext)]
            )
        with pytest.raises(SystemExit):
            self.parser.parse_args(
                ["--mdufile", str(self.mdu), "--dir", str(self.tmp_path)]
            )
        with pytest.raises(SystemExit):
            self.parser.parse_args(
                ["--extoldfile", str(self.ext), "--dir", str(self.tmp_path)]
            )

    @pytest.mark.unit
    def test_missing_required_argument(self):
        """
        Test that missing all mutually exclusive required arguments raises SystemExit.
        """
        with pytest.raises(SystemExit):
            self.parser.parse_args([])

    @pytest.mark.unit
    def test_nonexistent_file_argument(self):
        """
        Test that providing a non-existent file to --mdufile or --extoldfile raises ArgumentTypeError.
        """
        with pytest.raises(SystemExit):
            self.parser.parse_args(
                ["--mdufile", str(self.tmp_path / "doesnotexist.mdu")]
            )
        with pytest.raises(SystemExit):
            self.parser.parse_args(
                ["--extoldfile", str(self.tmp_path / "doesnotexist.ext")]
            )


class TestValidFile:
    """
    Unit tests for the valid_file function, covering all validation scenarios for file extension and existence.
    """

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        from hydrolib.tools.extforce_convert.cli import valid_file

        self.valid_file = valid_file
        self.tmp_path = tmp_path
        self.mdu_file = tmp_path / "file.mdu"
        self.ext_file = tmp_path / "file.ext"
        self.mdu_file.write_text("")
        self.ext_file.write_text("")

    @pytest.mark.unit
    def test_valid_mdu_file(self):
        """
        Test that valid_file returns the Path when the file exists and ends with .mdu.
        """
        result = self.valid_file(str(self.mdu_file))
        assert result == self.mdu_file

    @pytest.mark.unit
    def test_wrong_extension(self):
        """
        Test that valid_file raises ArgumentTypeError when the file exists but does not end with .mdu.
        """
        with pytest.raises(argparse.ArgumentTypeError) as excinfo:
            self.valid_file(str(self.ext_file))

        assert ".mdu extension" in str(excinfo.value)

    @pytest.mark.unit
    def test_nonexistent_mdu_file(self):
        """
        Test that valid_file raises ArgumentTypeError when the file does not exist but ends with .mdu.
        """
        nonexist = self.tmp_path / "doesnotexist.mdu"
        with pytest.raises(argparse.ArgumentTypeError) as excinfo:
            self.valid_file(str(nonexist))
        assert "File not found" in str(excinfo.value)

    @pytest.mark.unit
    def test_nonexistent_wrong_extension(self):
        """
        Test that valid_file raises ArgumentTypeError when the file does not exist and does not end with .mdu.
        """
        nonexist = self.tmp_path / "doesnotexist.txt"
        with pytest.raises(argparse.ArgumentTypeError) as excinfo:
            self.valid_file(str(nonexist))

        assert ".mdu extension" in str(excinfo.value)
