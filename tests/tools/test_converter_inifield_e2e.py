import shutil
from pathlib import Path

import pytest

from hydrolib.core.dflowfm.bc.models import ForcingModel
from hydrolib.core.dflowfm.ext.models import ExtModel
from hydrolib.tools.extforce_convert.main_converter import ExternalForcingConverter


@pytest.mark.e2e
class TestInifieldThacker1dE2E:
    """Convert the inifield file of the test bench case
    `e02_dflowfm/f003_advection/c040_thacker1d_standard`.

    The MDU (planar1d.mdu) has `IniFieldFile = inifields.ini` with one `[Initial]` block (`initialwaterlevel`,
    a sample file) and `ExtForceFileNew = iniwaterlevel-new.ext`, a new external forcings file without blocks.
    Only the text files of the case are kept (the net file is not read by the converter).
    """

    @pytest.fixture
    def model_copy(self, tmp_path: Path, input_files_dir: Path) -> Path:
        """Copy the model to a temp dir so the conversion does not mutate the originals."""
        dst = tmp_path / "inifield_thacker1d"
        shutil.copytree(input_files_dir / "inifield_thacker1d", dst)
        return dst

    @pytest.fixture
    def converted(self, model_copy: Path) -> ExternalForcingConverter:
        converter = ExternalForcingConverter.from_mdu(model_copy / "planar1d.mdu")
        converter.update()
        converter.save(backup=False)
        return converter

    def test_the_inifield_block_becomes_a_spatial_block(self, converted, model_copy):
        ext = ExtModel(filepath=model_copy / "iniwaterlevel-new.ext", recurse=False)

        assert [b.quantity for b in ext.spatial] == ["initialwaterlevel"]
        block = ext.spatial[0]
        assert block.datafile.filepath == Path("iniwatk.xyz")
        assert block.datafiletype == "sample"
        assert block.interpolationmethod == "triangulation"
        assert block.operand == "override"
        assert block.averagingtype == "mean"
        assert block.extrapolationallowed is False

    def test_the_mdu_drops_the_inifield_and_keeps_the_new_ext_file(
        self, converted, model_copy
    ):
        text = (model_copy / "planar1d.mdu").read_text().lower()

        assert "inifieldfile" not in text
        assert "extforcefilenew" in text
        assert "iniwaterlevel-new.ext" in text

    def test_clean_removes_only_the_inifield_file(self, converted, model_copy):
        converted.clean()

        assert not (model_copy / "inifields.ini").exists()
        assert (model_copy / "iniwatk.xyz").is_file()
        assert (model_copy / "iniwaterlevel-new.ext").is_file()


# The inifield file of the combined test: six blocks, `[Parameter]` and `[Initial]` in turns.
#   1. [Parameter] a gridded block                                    -> keywords are copied
#   2. [Initial]   a gridded block with extrapolationMethod = 0       -> extrapolationAllowed = False
#   3. [Initial]   a polygon with a `value` and operand `+`           -> targetMaskFile + dataValue + constant
#   4. [Initial]   a vertical profile polygon with a `value`          -> keeps dataFile, no dataValue
#   5. [Parameter] a gridded block with operand `*` and extrapolation -> operand multiply, allowed = True
#   6. [Parameter] a uniform time series (`.tim`)                    -> converted to a `.bc` file
COMBINED_INIFIELD = """[General]
fileVersion = 2.00
fileType = iniField

[Parameter]
quantity = frictionCoefficient
dataFile = friction_a.xyz
dataFileType = sample
interpolationMethod = triangulation

[Initial]
quantity = initialwaterlevel
dataFile = iniwatk.xyz
dataFileType = sample
interpolationMethod = triangulation
extrapolationMethod = 0

[Initial]
quantity = initialwaterlevel
dataFile = region.pol
dataFileType = polygon
interpolationMethod = constant
operand = +
value = 1.5

[Initial]
quantity = initialverticalsalinityprofile
dataFile = profile.pol
dataFileType = polygon
value = 1.0

[Parameter]
quantity = frictionCoefficient
dataFile = friction_c.xyz
dataFileType = sample
interpolationMethod = triangulation
operand = *
extrapolationMethod = 1

[Parameter]
quantity = bedrockSurfaceElevation
dataFile = subsupl.tim
dataFileType = uniform
interpolationMethod = linearSpaceTime
"""

# The new ext file already has a block: it must stay in front of the inifield blocks.
COMBINED_NEW_EXT = """[General]
fileVersion = 2.01
fileType = extForce

[Spatial]
quantity = windspeedfactor
dataFile = wind.xyz
dataFileType = sample
"""

# The old ext file: its block must come behind the inifield blocks.
COMBINED_OLD_EXT = """QUANTITY     =initialtracerdTR1
FILENAME     =tracer.pol
FILETYPE     =10
METHOD       =4
OPERAND      =O
VALUE        =0
"""

TRACER_POLYGON = """L1
     4     2
    -244.151184    1790.310059
    -228.566650    -617.508057
   10065.006836    -251.270264
    9994.876953    1868.232910
"""


@pytest.mark.e2e
def test_thacker1d_with_all_three_sources_and_the_edge_cases(
    tmp_path: Path, input_files_dir: Path
):
    """One model that has every case of the inifield conversion.

    The test bench model `c040_thacker1d_standard` is copied and extended with the files above, so the
    MDU has an inifield file (6 blocks), a new ext file (1 block) and an old ext file (1 block). The
    `[Initial]` blocks of the inifield file are converted first, then the `[Parameter]` blocks.

    Expected `[Spatial]` blocks in the new ext file, in this order (D-Flow FM reads new ext, inifield, old ext):

        0  windspeedfactor                  from the new ext file, stays first
        1  initialwaterlevel                inifield block 2: extrapolationAllowed = False
        2  initialwaterlevel                inifield block 3: polygon + value -> targetMaskFile, dataValue 1.5,
                                            interpolationMethod constant, operand add
        3  initialverticalsalinityprofile   inifield block 4: keeps dataFile and dataFileType polygon, no
                                            dataValue
        4  frictionCoefficient              inifield block 1: keywords copied, operand override
        5  frictionCoefficient              inifield block 5: operand multiply, extrapolationAllowed = True
        6  bedrockSurfaceElevation          inifield block 6: the `.tim` becomes a `.bc` file, dataFileType bcAscii
        7  initialtracerdTR1                from the old ext file, comes last

    Afterwards: the MDU has no `IniFieldFile`, and `clean()` removes the inifield file.
    """
    model = tmp_path / "inifield_thacker1d_combined"
    shutil.copytree(input_files_dir / "inifield_thacker1d", model)
    (model / "inifields.ini").write_text(COMBINED_INIFIELD)
    (model / "iniwaterlevel-new.ext").write_text(COMBINED_NEW_EXT)
    (model / "old.ext").write_text(COMBINED_OLD_EXT)
    (model / "tracer.pol").write_text(TRACER_POLYGON)
    (model / "subsupl.tim").write_text("0.0 1.0\n60.0 2.0\n")
    mdu = model / "planar1d.mdu"
    mdu.write_text(
        mdu.read_text().replace(
            "[External Forcing]\n", "[External Forcing]\nextForceFile = old.ext\n", 1
        )
    )

    converter = ExternalForcingConverter.from_mdu(mdu)
    converter.update()
    converter.save(backup=False)
    converter.clean()

    spatial = ExtModel(filepath=model / "iniwaterlevel-new.ext", recurse=False).spatial
    assert [b.quantity for b in spatial] == [
        "windspeedfactor",
        "initialwaterlevel",
        "initialwaterlevel",
        "initialverticalsalinityprofile",
        "frictionCoefficient",
        "frictionCoefficient",
        "bedrockSurfaceElevation",
        "initialtracerdTR1",
    ]

    gridded_extrapolation_off, polygon_value, vertical, gridded_a, gridded_c = spatial[1:6]
    assert gridded_a.datafile.filepath.name == "friction_a.xyz"
    assert gridded_a.operand == "override"
    assert gridded_extrapolation_off.datafile.filepath.name == "iniwatk.xyz"
    assert gridded_extrapolation_off.extrapolationallowed is False
    assert polygon_value.datafile is None
    assert polygon_value.targetmaskfile.filepath.name == "region.pol"
    assert polygon_value.datavalue == 1.5
    assert polygon_value.interpolationmethod == "constant"
    assert polygon_value.operand == "add"
    assert vertical.datafile.filepath.name == "profile.pol"
    assert vertical.datafiletype == "polygon"
    assert vertical.datavalue is None
    assert gridded_c.datafile.filepath.name == "friction_c.xyz"
    assert gridded_c.operand == "multiply"
    assert gridded_c.extrapolationallowed is True

    time_series = spatial[6]
    assert time_series.datafiletype == "bcAscii"
    bc = ForcingModel(filepath=model / "subsupl.bc")
    assert [forcing.name for forcing in bc.forcing] == ["global"]
    assert bc.forcing[0].datablock == [[0.0, 1.0], [60.0, 2.0]]
    assert not (model / "subsupl.tim").exists()

    mdu_text = mdu.read_text().lower()
    assert "inifieldfile" not in mdu_text
    assert "iniwaterlevel-new.ext" in mdu_text
    assert not (model / "inifields.ini").exists()
