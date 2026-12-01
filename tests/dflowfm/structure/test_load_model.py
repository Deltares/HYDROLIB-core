from pathlib import Path
from unittest.mock import patch

import pytest

from hydrolib.core.dflowfm.bc.models import RealTime
from hydrolib.core.dflowfm.structure.models import load_model


class TestLoadModel:
    @pytest.mark.parametrize("value", ["realtime", "REALTIME", "ReAlTiMe"])
    def test_load_model_realtime_is_case_insensitive(self, value):
        assert load_model(value) is RealTime.realtime

    @pytest.mark.parametrize(
        "value, model_name",
        [
            ("forcing.tim", "TimModel"),
            (Path("forcing.tim"), "TimModel"),
            ("forcing.bc", "ForcingModel"),
            (Path("forcing.bc"), "ForcingModel"),
        ],
    )
    def test_load_model_loads_forcing_files(self, value, model_name):
        with (
            patch("hydrolib.core.dflowfm.structure.models.TimModel") as tim_model,
            patch("hydrolib.core.dflowfm.structure.models.ForcingModel") as forcing_model,
        ):
            model = tim_model if model_name == "TimModel" else forcing_model
            other_model = forcing_model if model_name == "TimModel" else tim_model

            assert load_model(value) is model.return_value
            model.assert_called_once_with(filepath=Path(value))
            other_model.assert_not_called()

    @pytest.mark.parametrize(
        "value",
        [
            None,
            1.5,
            "1.5",
            "other.txt",
            Path("other.txt"),
            "forcing.TIM",
            RealTime.realtime,
        ],
    )
    def test_load_model_passes_other_values_through(self, value):
        assert load_model(value) is value
