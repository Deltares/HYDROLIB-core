from configparser import ConfigParser
from pathlib import Path

import pytest

from hydrolib.core.dflowfm.structure.models import (
    StructureGeneral,
    StructureModel,
    Weir,
)


class TestFileVersionForLocationFile:
    """`locationFile` belongs to structure file version 3.01, so the version must follow."""

    _legacy_weir = (
        "[Structure]\n"
        "id = weir_id\n"
        "type = weir\n"
        "polylinefile = weir.pli\n"
        "crestLevel = 1.0\n"
        "lat_contr_coeff = 0.8\n"
    )

    _branch_weir = (
        "[Structure]\n"
        "id = weir_id\n"
        "type = weir\n"
        "branchId = branch\n"
        "chainage = 1.0\n"
        "crestLevel = 1.0\n"
    )

    @staticmethod
    def _header(fileversion: str) -> str:
        return f"[General]\nfileVersion = {fileversion}\nfileType = structure\n\n"

    @staticmethod
    def _save_and_read(model: StructureModel, tmp_path: Path) -> str:
        model.filepath = tmp_path / "saved.ini"
        model.save()
        return model.filepath.read_text()

    @pytest.mark.parametrize("fileversion", ["1.00", "2.00", "3.00", "3.01"])
    def test_loaded_legacy_file_is_saved_as_version_3_01(self, tmp_path, fileversion):
        path = tmp_path / "structures.ini"
        path.write_text(self._header(fileversion) + self._legacy_weir)

        text = self._save_and_read(StructureModel(path), tmp_path)

        assert "fileVersion = 3.01" in text
        assert "locationFile" in text
        assert "polylinefile" not in text

    def test_legacy_lat_contr_coeff_is_saved_as_corrcoeff_in_version_3_01(
        self, tmp_path
    ):
        path = tmp_path / "structures.ini"
        path.write_text(self._header("1.00") + self._legacy_weir)

        model = StructureModel(path)
        text = self._save_and_read(model, tmp_path)

        assert model.structure[0].corrcoeff == pytest.approx(0.8)
        assert "fileVersion = 3.01" in text
        assert "corrCoeff" in text
        assert "lat_contr_coeff" not in text

    def test_file_without_general_section_is_saved_as_at_least_version_3_01(
        self, tmp_path
    ):
        path = tmp_path / "structures.ini"
        path.write_text(self._legacy_weir)

        text = self._save_and_read(StructureModel(path), tmp_path)

        parser = ConfigParser()
        parser.read_string(text)
        version = tuple(
            int(part) for part in parser["General"]["fileVersion"].split(".")
        )
        assert version >= (3, 1)

    @pytest.mark.parametrize("exclude_unset", [False, True])
    def test_structure_file_gets_saved_to_new_version(
        self, tmp_path, exclude_unset
    ):
        non_converted = (
            "[structure]\n"
            "id = Schaar\n"
            "type = generalstructure\n"
            "polylinefile = Schaar.pli\n"
            "crestLevel = -5.75\n"
            "gateLowerEdgeLevel = gate.tim\n"
            "pos_freegateflowcoeff = 1.03\n"
            "neg_contrcoeffreegate = 0.6\n"
        )
        input_path = tmp_path / "non_converted.ini"
        input_path.write_text(non_converted, encoding="utf-8")
        model = StructureModel(filepath=input_path, recurse=False)
        output_path = tmp_path / "converted.ini"

        model.save(filepath=output_path, recurse=False, exclude_unset=exclude_unset)

        parser = ConfigParser(inline_comment_prefixes=("#",))
        parser.read_string(output_path.read_text(encoding="utf-8"))
        assert parser.has_section("General") == (not exclude_unset)
        if parser.has_section("General"):
            assert parser["General"]["fileType"] == "structure"
            assert parser["General"]["fileVersion"] == model.general.fileversion
            assert tuple(
                int(part) for part in parser["General"]["fileVersion"].split(".")
            ) >= (3, 1)

        structure = parser["Structure"]
        assert structure["id"] == "Schaar"
        assert structure["type"] == "generalStructure"
        assert structure["locationFile"] == "Schaar.pli"
        assert structure.getfloat("crestLevel") == pytest.approx(-5.75)
        assert structure["gateLowerEdgeLevel"] == "gate.tim"
        assert structure.getfloat("posFreeGateFlowCoeff") == pytest.approx(1.03)
        assert structure.getfloat("negContrCoefFreeGate") == pytest.approx(0.6)
        assert "polylinefile" not in structure
        assert "pos_freegateflowcoeff" not in structure
        assert "neg_contrcoeffreegate" not in structure

    def test_version_is_kept_when_no_structure_uses_a_location_file(self, tmp_path):
        path = tmp_path / "structures.ini"
        path.write_text(self._header("1.00") + self._branch_weir)

        text = self._save_and_read(StructureModel(path), tmp_path)

        assert "fileVersion = 1.00" in text
        assert "locationFile" not in text

    def test_structure_with_location_file_added_after_loading_raises_the_version(
        self, tmp_path
    ):
        path = tmp_path / "structures.ini"
        path.write_text(self._header("1.00") + self._branch_weir)
        model = StructureModel(path)
        model.structure.append(
            Weir(id="added", type="weir", crestlevel=1.0, locationfile="added.pli")
        )

        text = self._save_and_read(model, tmp_path)

        assert "fileVersion = 3.01" in text

    def test_replacing_the_general_section_raises_the_version(self, tmp_path):
        """The extforce converter rebuilds `[General]` from the version it read."""
        path = tmp_path / "structures.ini"
        path.write_text(self._header("3.01") + self._legacy_weir)
        model = StructureModel(path)

        model.general = StructureGeneral(fileVersion="1.00", fileType="structure")

        assert model.general.fileversion == "3.01"

    def test_raising_the_version_is_logged(self, tmp_path, caplog):
        path = tmp_path / "structures.ini"
        path.write_text(self._header("1.00") + self._legacy_weir)

        with caplog.at_level("WARNING"):
            StructureModel(path)

        assert "1.00 is raised to 3.01" in caplog.text
