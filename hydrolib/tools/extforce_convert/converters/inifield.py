import warnings
import os
from typing import Any
from pathlib import Path
from hydrolib.core.dflowfm.bc.models import TimeInterpolation
from hydrolib.core.dflowfm.ext.models import Spatial
from hydrolib.core.dflowfm.inifield.models import AbstractSpatialField, IniFieldModel, DataFileType, InterpolationMethod
from hydrolib.tools.extforce_convert.mdu_parser import INIFIELD_FILE_LINE
from hydrolib.tools.extforce_convert.mdu_parser import MDUParser
from hydrolib.tools.extforce_convert.converters.converters import BaseConverter, SpatialConverter
from hydrolib.core.base.file_manager import PathOrStr, resolve_relative_to_root
from hydrolib.core.base.models import DiskOnlyFileModel

__all__ = [
    "InifieldToSpatialConverter",
]

class InifieldToSpatialConverter(BaseConverter):
    """Convert an inifield `[Initial]` / `[Parameter]` block to a `[Spatial]` block.

    The inifield file is deprecated: its blocks move to the `[Spatial]` blocks of the new external forcings
    file (UNST-9273). `Spatial` is a superset of the inifield blocks, so every keyword of
    `AbstractSpatialField` has a counterpart; only the keywords that were explicitly set in the source block
    are copied, so the converted block does not gain defaults the source did not write.

    Keyword changes:

    - `extrapolationMethod` becomes `extrapolationAllowed`.
    - A polygon block with a `value` becomes `dataValue` + `targetMaskFile=<*.pol>` +
      `interpolationMethod=constant` (the polygon `dataFileType` is discouraged for "inside polygon" data).
    - A polygon block without a `value` (e.g. `initialverticalsalinityprofile`) keeps `dataFile` and
      `dataFileType=polygon`.
    - The legacy single-character `operand` values were already parsed into their word form on read.

    See Also:
        SpatialConverter: Converts the quantities of the old external forcings file to `[Spatial]` blocks.
    """

    # inifield attribute -> Spatial attribute, for the keywords copied when they were set in the source block
    KEYWORD_MAP = {
        "datafiletype": "datafiletype",
        "interpolationmethod": "interpolationmethod",
        "operand": "operand",
        "averagingtype": "averagingtype",
        "averagingrelsize": "averagingrelsize",
        "averagingnummin": "averagingnummin",
        "averagingpercentile": "averagingpercentile",
        "extrapolationmethod": "extrapolationallowed",
        "locationtype": "locationtype",
        "tracerfallvelocity": "tracerfallvelocity",
        "tracerdecaytime": "tracerdecaytime",
    }

    def __init__(self, *, mdu_parser: MDUParser, root_dir: PathOrStr | None = None):
        """Initialize the converter.

        Args:
            mdu_parser (MDUParser):
                Parser of the MDU file that references the inifield file.
            root_dir (PathOrStr, optional):
                Root directory of the model. Defaults to None.

        Attributes:
            legacy_files (list[Path]): The inifield file, once it is converted and may be removed with the
                legacy files; empty otherwise.
        """
        super().__init__(mdu_parser=mdu_parser, root_dir=root_dir)

    def convert_model(self, model: IniFieldModel, ext_path: Path) -> list[Spatial]:
        """Convert all blocks of an inifield model to `[Spatial]` blocks.

        After the call `legacy_files` holds the `.tim` files converted to `.bc` and the inifield file, unless it is outside the MDU directory, a
        symbolic link; a warning says so then.

        Args:
            model (IniFieldModel): The inifield model, as read by `read_model`.
            ext_path (Path): The new external forcings file the blocks are written to; data file paths are
                made relative to it when the MDU has `pathsRelativeToParent`.

        Returns:
            list[Spatial]: The converted blocks: the `[Initial]` blocks first, then the `[Parameter]` blocks.
        """
        blocks = [
            self.convert(
                block,
                self._data_path(block, model, ext_path),
                self._source_path(block, model),
            )
            for block in [*model.initial, *model.parameter]
        ]
        problem = self._legacy_file_problem(Path(model.filepath))
        if problem is not None:
            warnings.warn(
                f"The inifield file '{model.filepath}' is {problem}, so it is not removed when the legacy "
                "files are cleaned.",
                UserWarning,
                stacklevel=3,
            )
        else:
            self.legacy_files = [Path(model.filepath)]
        return blocks

    @staticmethod
    def read_model(mdu_parser: MDUParser) -> IniFieldModel | None:
        """Read the inifield file referenced by the MDU, if it exists on disk.

        Args:
            mdu_parser (MDUParser): Parser of the MDU file.

        Returns:
            IniFieldModel | None: The model, or None when the MDU references no inifield file on disk.
        """
        model = None
        if mdu_parser.has_inifield_file():
            inifield_path = mdu_parser.get_inifield_file(None)
            if inifield_path is not None and Path(inifield_path).is_file():
                model = IniFieldModel(filepath=inifield_path, recurse=False)
        return model

    def _source_path(self, block: AbstractSpatialField, model: IniFieldModel) -> Path:
        """Locate the data file of an inifield block on disk."""
        base = (
            model.filepath.parent
            if self._mdu_parser.is_relative_to_parent
            else self.root_dir
        )
        return resolve_relative_to_root(block.datafile.filepath, base)

    def _data_path(
            self, block: AbstractSpatialField, model: IniFieldModel, ext_path: Path
    ) -> Path:
        """Resolve the data file path of an inifield block for the new external forcings file.

        With the MDU setting `pathsRelativeToParent` a relative path is relative to the file it is written
        in, so it is re-expressed relative to the new external forcings file. Otherwise paths are relative to
        the MDU and stay as they are.
        """
        path = block.datafile.filepath
        if path is not None and not path.is_absolute() and self._mdu_parser.is_relative_to_parent:
            absolute = (model.filepath.parent / path).resolve()
            try:
                path = Path(os.path.relpath(absolute, ext_path.parent.resolve()))
            except ValueError:
                # no relative path exists between two drives (Windows)
                path = absolute
        return path

    def _legacy_file_problem(self, inifield_path: Path) -> str | None:
        """Say why the converted inifield file must not be removed with the legacy files, if so.

        The path comes from the MDU file, so a file outside the MDU directory (a file shared with other
        models) or a symbolic link is never removed. The link check looks at the path as written in the MDU,
        and at every folder between the MDU directory and the file, because the resolved path has no links
        left.

        Returns:
            str | None: The reason, or None when the file may be removed.
        """
        mdu_dir = Path(os.path.abspath(self._mdu_parser.mdu_path.parent))
        as_written = mdu_dir / self._mdu_parser.get_keyword(INIFIELD_FILE_LINE)
        written = Path(os.path.abspath(as_written))
        inside = written.is_relative_to(mdu_dir) and inifield_path.resolve().is_relative_to(
            mdu_dir.resolve()
        )
        # the links are looked up on the path before `..` is collapsed, as the file system follows them
        linked = any(
            element.is_symlink()
            for element in (as_written, *as_written.parents)
            if element != mdu_dir and element.is_relative_to(mdu_dir)
        )
        problem = None
        if not inside:
            problem = "outside the MDU directory"
        elif linked:
            problem = "a symbolic link or behind one"
        return problem

    @staticmethod
    def _is_inside_polygon_value(block: AbstractSpatialField) -> bool:
        """Whether the block sets a constant `value` inside a polygon (not a vertical profile polygon)."""
        return (
                block.datafiletype == DataFileType.polygon
                and block.value is not None
                and not block.quantity.lower().startswith("initialvertical")
        )

    def convert(
        self,
        block: AbstractSpatialField,
        new_data_path: Path,
        source_path: Path | None = None,
    ) -> Spatial:
        """Convert an inifield block to a `Spatial` block.

        Args:
            block (AbstractSpatialField):
                The `[Initial]` or `[Parameter]` block of an inifield file.
            new_data_path (Path):
                The path of the data file (or polygon) as it must be written in the new external forcings file.
            source_path (Path, optional):
                Where the data file is on disk. Only read for a `uniform` block, whose `.tim` is converted
                to `.bc`. Defaults to None: the path of the block, relative to the root directory.

        Returns:
            Spatial: The equivalent `[Spatial]` block. A `uniform` (`.tim`) data file, which is deprecated,
                becomes a `bcAscii` (`.bc`) one.

        Raises:
            SpatialError: If the converted keywords do not form a valid `Spatial` block.
        """
        data: dict[str, Any] = {"quantity": block.quantity}

        for source, target in self.KEYWORD_MAP.items():
            if source in block.model_fields_set:
                data[target] = getattr(block, source)

        if self._is_inside_polygon_value(block):
            data.pop("datafiletype", None)
            data["targetmaskfile"] = DiskOnlyFileModel(new_data_path)
            data["datavalue"] = block.value
            data["interpolationmethod"] = InterpolationMethod.constant
        elif block.datafiletype == DataFileType.uniform:
            converter = SpatialConverter(mdu_parser=self._mdu_parser, root_dir=self.root_dir)
            data["datafile"] = converter.uniform_series_to_bc(
                source_path or block.datafile.filepath,
                block.quantity,
                TimeInterpolation.linear,
                new_data_path,
            )
            data["datafiletype"] = DataFileType.bcascii
            self.legacy_files = converter.legacy_files
        else:
            data["datafile"] = DiskOnlyFileModel(new_data_path)

        return SpatialConverter._create_spatial_block(data)