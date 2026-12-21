"""Converter for old external forcing files to the new format."""

from __future__ import annotations

import os
import warnings
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from tqdm import tqdm

from hydrolib.core.base import DiskOnlyFileModel
from hydrolib.core.base.file_manager import PathOrStr
from hydrolib.core.base.utils import PathStyle
from hydrolib.core.dflowfm.bc.models import ForcingModel
from hydrolib.core.dflowfm.ext.models import (
    Boundary,
    ExtGeneral,
    ExtModel,
    Lateral,
    Meteo,
    SourceSink,
    Spatial,
)
from hydrolib.core.dflowfm.extold.models import ExtOldModel
from hydrolib.core.dflowfm.inifield.models import IniFieldModel
from hydrolib.core.dflowfm.mba.models import (
    MassBalanceArea,
    MassBalanceAreaGeneral,
    MassBalanceAreaModel,
)
from hydrolib.tools.extforce_convert.converters import (
    BoundaryConditionConverter,
    ConverterFactory,
    InifieldToSpatialConverter,
    MassBalanceAreaConverter,
    LateralConverter,
    SourceSinkConverter,
)
from hydrolib.tools.extforce_convert.forcing_registry import ForcingFileRegistry
from hydrolib.tools.extforce_convert.mdu_parser import MDUParser
from hydrolib.tools.extforce_convert.utils import (
    CONVERTER_DATA,
    backup_file,
    construct_filemodel_new_or_existing,
    path_relative_to_parent
)


class ExternalForcingConverter:
    """Converter for old external forcing files to the new format."""


    def __init__(
        self,
        *,
        extold_model: PathOrStr | ExtOldModel | None,
        ext_file: PathOrStr | None = None,
        structure_file: PathOrStr | None = None,
        mdu_parser: MDUParser,
        verbose: bool = False,
        path_style: PathStyle | None = None,
        debug: bool | None = False,
        mba_file: PathOrStr | None = None,
        recurse: bool = False
    ):
        r"""Initialize the converter.

        The converter will create new external forcing and mass balance area files in the same directory as the
        MDU file, if no paths were given by the user for the new models. The structure file is not converted.

        Args:
            extold_model (PathOrStr, ExtOldModel, None):
                ExtOldModel or path to the old external forcing file. if `ExtOldModel` without a filepath the
                `ExtOldModel` will be assumed to be in the, current working directory. `None` for an MDU that
                has no old external forcing file, only an inifield file to convert.
            ext_file (PathOrStr, optional):
                Path to the new external forcing file.
            structure_file (PathOrStr, optional):
                Path to the structure file. It is neither read nor written.
            mdu_parser (MDUParser):
                Parser for the MDU file.
            verbose (bool, optional, Defaults to False):
                Enable verbose output.
            path_style (Optional[PathStyle], optional):
                Specifies how absolute paths in model files are interpreted and converted (unix or windows style).
                Use this to correctly handle Unix paths on Windows or Windows paths on Unix.
                If None, the system's default style is used.
                - Example (Windows): `P:/path/to/file`
                - Example (Unix): `/p/path/to/file`
            debug (bool, Optional):
                Enable debug mode. In debug mode unsupported quantities will be skipped and not raise an error.
                Defaults to False.
            mba_file (PathOrStr, optional):
                Path to the new mass balance area file (`<*_mba.ini>`). Defaults to
                `new_mba.ini` next to the old external forcing file.

        Raises:
            FileNotFoundError: If the old external forcing file does not exist.

        Examples:
            - Create a converter from old external forcing object:
            ```python
            >>> from hydrolib.core.dflowfm.extold.models import ExtOldModel
            >>> root_dir = Path("path/to/your/root/dir")
            >>> forcing_data = {
            ...     'QUANTITY': 'windspeedfactor',
            ...     'FILENAME': rf'{root_dir}/my-poly-file.pol',
            ...     'FILETYPE': '11',
            ...     'METHOD': '4',
            ...     'OPERAND': 'O',
            ... }
            >>> forcing_model_data = {
            ... 'comment': [' Example (old-style) external forcings file'],
            ... 'forcing': [forcing_data]
            ... }
            >>> old_model = ExtOldModel(**forcing_model_data) #doctest: +SKIP
            >>> mdu_parser = MDUParser("path/to/your/model.mdu") #doctest: +SKIP
            >>> converter = ExternalForcingConverter(extold_model=old_model, mdu_parser=mdu_parser) #doctest: +SKIP

            ```
            - Create a converter from an old external forcing file:
            ```python
            >>> mdu_parser = MDUParser("path/to/your/model.mdu") #doctest: +SKIP
            >>> converter = ExternalForcingConverter(extold_model="old-external-forcing.ext", mdu_parser=mdu_parser) #doctest: +SKIP
            >>> converter.update() #doctest: +SKIP
            ```
        """
        if extold_model is None:
            # an MDU with only an inifield file: nothing to convert from the old external forcings
            extold_model = ExtOldModel()
        elif isinstance(extold_model, Path) or isinstance(extold_model, str):
            # if the extold model is given as path/str then read the file
            extold_model = self._read_old_file(extold_model, path_style=path_style)
        else:
            if not isinstance(extold_model, ExtOldModel):
                raise TypeError(
                    "extold_model must be a PathOrStr or ExtOldModel instance."
                )

        rdir = mdu_parser.mdu_path.parent

        self._extold_model = extold_model
        self._verbose = verbose
        self._root_dir = rdir
        self._path_style = path_style

        # create the new models if not provided by the user in the same directory as the old external file
        path = rdir / "new-external-forcing.ext" if ext_file is None else ext_file
        self._ext_model = construct_filemodel_new_or_existing(
            ExtModel, path, recurse=recurse
        )

        path = rdir / "new-structure.ini" if structure_file is None else structure_file
        self._structure_model = DiskOnlyFileModel(filepath=path)

        path = rdir / "new_mba.ini" if mba_file is None else mba_file
        self._mba_model = construct_filemodel_new_or_existing(
            MassBalanceAreaModel, path, recurse=False
        )

        self.temperature_salinity_data: Dict[str, int] = (
            mdu_parser.temperature_salinity_data
        )
        self._mdu_parser = mdu_parser

        # the inifield file of the MDU, if any; `update()` converts it to `[Spatial]` blocks
        self._inifield_model = self._read_inifield_file()
        # `update()` removes the inifield entry from the MDU, so a second `update()` must not convert it again
        self._inifield_converted = False
        # snapshot before `update()` appends converted old-ext blocks, see `_new_ext_tracer_quantities`
        self._pre_existing_new_ext_tracers = self._read_new_ext_tracer_quantities()

        self._legacy_files = []
        self.debug = debug
        self.un_supported_quantities = self.check_unsupported_quantities()

    def check_unsupported_quantities(self):
        """Check for unsupported quantities in the old external forcing model.

        Returns:
            list[str]: List of unsupported quantities found in the old external forcing model.
        """
        # check if the file contains unsupported quantities
        return CONVERTER_DATA.check_unsupported_quantities(
            self.extold_model, raise_error=not self.debug
        )

    @property
    def legacy_files(self) -> list[Path]:
        """List of legacy files that were created during the conversion."""
        return self._legacy_files

    @legacy_files.setter
    def legacy_files(self, value: list[Path]):
        """Set the legacy files."""
        if not isinstance(value, list):
            raise TypeError("legacy_files must be a list of Path objects.")
        self._legacy_files += value

    @property
    def verbose(self) -> bool:
        """bool: Enable verbose output."""
        return self._verbose

    @verbose.setter
    def verbose(self, value: bool):
        self._verbose = value

    @property
    def mdu_parser(self) -> MDUParser:
        return self._mdu_parser

    @property
    def root_dir(self) -> Path:
        """Root directory of the external forcing file."""
        return self._root_dir

    @property
    def path_style(self) -> PathStyle:
        """Path style for the absolute paths in the models."""
        return self._path_style

    @property
    def extold_model(self) -> ExtOldModel:
        """Old external forcing model."""
        return self._extold_model

    @property
    def ext_model(self) -> ExtModel:
        """New External forcing Model."""
        if not hasattr(self, "_ext_model"):
            raise ValueError(
                "ext_model not set, please use the `ext_model` setter to set it."
            )
        return self._ext_model

    @ext_model.setter
    def ext_model(self, path: PathOrStr):
        """New external forcing model.

        Args:
            path (PathOrStr, optional): Path to the new external forcing file.
        """
        self._ext_model = construct_filemodel_new_or_existing(ExtModel, path)
        self._pre_existing_new_ext_tracers = self._read_new_ext_tracer_quantities()

    @property
    def structure_model(self) -> DiskOnlyFileModel:
        """DiskOnlyFileModel: the structure file, which is neither read nor rewritten."""
        if not hasattr(self, "_structure_model"):
            raise ValueError(
                "structure_model is not set."
            )
        return self._structure_model

    @property
    def mba_model(self) -> MassBalanceAreaModel:
        """MassBalanceAreaModel: object with all mass balance area blocks."""
        if not hasattr(self, "_mba_model"):
            raise ValueError(
                "mba_model is not set, please use the `mba_model` setter to set it."
            )
        return self._mba_model

    @mba_model.setter
    def mba_model(self, path: PathOrStr):
        self._mba_model = construct_filemodel_new_or_existing(
            MassBalanceAreaModel, path
        )

    @staticmethod
    def _read_old_file(
        ext_old_file: PathOrStr, path_style: Optional[PathStyle] = None
    ) -> ExtOldModel:
        """Read a legacy D-Flow FM external forcings file (.ext) into an ExtOldModel object.

        Args:
            ext_old_file (PathOrStr):
                path to the external forcings file (.ext)
            path_style (Optional[PathStyle]):
                Path style for the file paths in the models. If None, the system style is used.
                Converts absolute paths based on the provided style to the system style.

            Returns:
                ExtOldModel: object with all forcing blocks.

            Raises:
                FileNotFoundError: If the old external forcing file does not exist.
        """
        if not isinstance(ext_old_file, Path):
            ext_old_file = Path(ext_old_file)

        if not ext_old_file.exists():
            raise FileNotFoundError(f"File not found: {ext_old_file}")

        ext_old_model = ExtOldModel(ext_old_file, path_style=path_style)

        return ext_old_model

    def _read_inifield_file(self) -> IniFieldModel | None:
        """Read the inifield file referenced by the MDU.

        Returns:
            IniFieldModel | None: The model, or None when the MDU references no inifield file on disk.
        """
        model = None
        if self.mdu_parser.has_inifield_file():
            path = self.mdu_parser.get_inifield_file(None)
            if path is not None and Path(path).is_file():
                model = IniFieldModel(filepath=path)
        return model

    def _type_field_map(self) -> dict[type, tuple[Any, str]]:
        return {
            Boundary: (self.ext_model, "boundary"),
            Lateral: (self.ext_model, "lateral"),
            SourceSink: (self.ext_model, "sourcesink"),
            Spatial: (self.ext_model, "spatial"),
            MassBalanceArea: (self.mba_model, "massbalancearea"),
        }

    def update(
        self,
    ) -> Tuple[ExtModel, DiskOnlyFileModel]:
        """Convert the old external forcing file to a new format files.

        Notes:
            - When the output files exist, output will be appended to them.
            - If there is a new external forcing file, the converted quantities will be appended to it, otherwise a new
            external forcing file will be created.
            - Meteo, initial-condition and parameter quantities all convert to `[Spatial]` blocks in the external
            forcing model; the converter no longer produces an initial field file.

        Returns:
            Tuple[ExtModel, DiskOnlyFileModel]:
                The updated models (already written to disk). Maybe used
                at call site to inspect the updated models.
        """
        self._log_conversion_details()
        num_quantities = len(self.extold_model.forcing)

        forcing_files = ForcingFileRegistry(self.ext_model, self._data_directory())
        # added before the old-ext blocks, as the kernel reads the inifield file before the old file
        for block in self._convert_inifield_blocks():
            self._add_block(block, forcing_files, block.quantity)

        with tqdm(
            total=num_quantities, desc="Converting forcings", unit="forcing"
        ) as progress_bar:
            for forcing in self.extold_model.forcing:
                if forcing.quantity.lower() in self.un_supported_quantities:
                    print(
                        f"The quantity {forcing.quantity} is not supported, and the debug mode is {self.debug}. "
                        "So the forcing will not be converted (stay in the old external forcing file)."
                    )
                    progress_bar.update(1)
                    continue

                # Update the description of tqdm to include the current forcing's filepath
                progress_bar.set_description(
                    f"Processing: {forcing.quantity} - {forcing.filename.filepath}"
                )

                new_quantity_block = self._convert_forcing(forcing)
                # A converter may return several blocks for one old quantity (e.g. a combined
                # quantity split into one [Spatial] block per component); normalise to a list.
                new_blocks = (
                    new_quantity_block
                    if isinstance(new_quantity_block, list)
                    else [new_quantity_block]
                )
                for block in new_blocks:
                    self._add_block(block, forcing_files, forcing.quantity)

                progress_bar.update(1)

        self._update_mdu_file()

        if self.un_supported_quantities:
            # replace the forcings by the forcings that were not converted (the unsupported quantities)
            forcing = [
                forcing
                for forcing in self.extold_model.forcing
                if forcing.quantity.lower() in self.un_supported_quantities
            ]
            self.extold_model.forcing = forcing

        return self.ext_model, self.structure_model

    def _add_block(
        self, block: Any, forcing_files: ForcingFileRegistry, quantity: str
    ) -> None:
        """Add a converted block to the model of its type.

        Args:
            block (Any): The converted block.
            forcing_files (ForcingFileRegistry): Shares the `.bc` files of the converted blocks.
            quantity (str): The quantity of the block it was converted from, for the error message.

        Raises:
            NotImplementedError: If no model holds blocks of this class.
        """
        model_field = self._type_field_map().get(type(block))

        if model_field is None:
            raise NotImplementedError(
                f"Unsupported model class {type(block)} for {quantity} in "
                f"{self.extold_model.filepath}."
            )

        forcing_files.share(block)

        model, attr = model_field
        setattr(model, attr, getattr(model, attr) + [block])

    def _resolve_forcing_path(self, forcing, ref_path: PathOrStr) -> Path:
        """Resolve the datafile path for an initial field or parameter block.

        Honours the `pathsRelativeToParent` MDU setting, resolving the forcing file
        relative to the new initial field file when required.

        Args:
            forcing: The old forcing block whose filename must be resolved.

        Returns:
            Path: The path to store in the `datafile` field of the new block.
        """
        return path_relative_to_parent(
            forcing,
            ref_path,
            self.extold_model.filepath,
            self.mdu_parser,
        )

    def _read_new_ext_tracer_quantities(self) -> list[str]:
        """Read the quantity names of the `[Boundary]` and `[Spatial]` blocks of the new ext model.

        The kernel registers the tracers of a new ext file boundaries first, then spatial fields, each in
        file order, which is the order returned here.

        Returns:
            list[str]: Quantity names of the new ext model, in kernel order. Empty when there is no
                pre-existing new ext file.
        """
        return [
            block.quantity
            for block in (*self._ext_model.boundary, *self._ext_model.spatial)
        ]

    def _new_ext_tracer_quantities(self) -> list[str]:
        """Return the tracer quantities the new ext file had **before** the conversion started.

        The source/sink converter needs these to order the TIM columns by the kernel's tracer precedence
        (inifield -> new ext -> old ext -> substance file). Only the blocks that were already in the new ext
        file count as "new ext": the kernel numbers the tracers of the old ext file after them, in old-ext
        file order.

        A snapshot is used on purpose. `update()` appends every converted block to the new ext model, and
        those blocks come from the old ext file. Re-reading the live model would therefore list the old-ext
        tracers converted so far as "new ext", ranking them above the old ext and, because the model lists
        boundaries before spatial fields, reordering them.

        Example:
            The old ext file lists `initialtracerX`, `tracerbndA`, then the sorsin, and there is no new ext
            file. The kernel numbers the tracers `X, A`. By the time the sorsin is converted, the live model
            holds a `[Spatial]` for X and a `[Boundary]` for A, which reads as `['tracerbndA',
            'initialtracerX']` (boundaries first) and would label the TIM columns `A, X`, swapping the two
            tracers' data. The snapshot is empty here, so the old ext order `X, A` is used.

        Returns:
            list[str]: Quantity names of the pre-existing new ext blocks, in kernel order.
        """
        return self._pre_existing_new_ext_tracers

    def _inifield_tracer_quantities(self) -> list[str]:
        """Collect the quantity names of the inifield blocks, for the source/sink conversion.

        Returns:
            list[str]: Quantity names of the `[Initial]` blocks, then of the `[Parameter]` blocks; empty when
                the MDU references no inifield file.
        """
        model = self._inifield_model
        blocks = [*model.initial, *model.parameter] if model else []
        return [block.quantity for block in blocks]

    def _convert_inifield_blocks(self) -> list[Spatial]:
        """Convert the `[Initial]` and `[Parameter]` blocks of the inifield file to `[Spatial]` blocks.

        `update()` adds them behind the `[Spatial]` blocks already in the new external forcings file and in
        front of the blocks converted from the old external forcings file. D-Flow FM reads the inifield file
        after the new external forcings file and before the old one (`unstruc_model.f90` adds `IniFieldFile`
        to the end of the list of new-style files).

        Returns:
            list[Spatial]: The converted blocks. Empty when the MDU has no inifield file, and on a second
                call.
        """
        blocks = []
        if self._inifield_model is not None and not self._inifield_converted:
            converter = InifieldToSpatialConverter(
                mdu_parser=self.mdu_parser, root_dir=self.root_dir
            )
            blocks = converter.convert_model(
                self._inifield_model, self.ext_model.filepath
            )
            self.legacy_files = converter.legacy_files
            self._inifield_converted = True
        return blocks

    def _convert_forcing(
        self, forcing
    ) -> Boundary | Lateral | Meteo | SourceSink | MassBalanceArea:
        """Convert a single forcing block to the appropriate new format.

        Notes:
            - The SourceSink converter needs the salinity and temperature from the FM model.
            - The BoundaryCondition converter needs the start time from the FM model.
            - The SourceSink converter also receives the tracer quantities of the inifield file, the new
            external forcings file and the **unfiltered** old external forcings file, so it can order the TIM
            columns by the kernel's precedence (inifield -> new ext -> old ext -> substance file). The old-ext
            `initialtracer*` / `initialsedfrac*` quantities are converted to `[Spatial]` blocks by
            `SpatialConverter`, but they still define a tracer and so must not be filtered out.
        """
        converter_class = ConverterFactory.create_converter(
            forcing.quantity, root_dir=self.root_dir, mdu_parser=self.mdu_parser
        )

        # only the SourceSink converter needs the quantities' list
        if isinstance(converter_class, SourceSinkConverter):
            # the full (unfiltered) old-ext list is passed on purpose, see the Notes above
            new_quantity_block = converter_class.convert(
                forcing,
                self.extold_model.quantities,
                new_ext_tracer_quantities=self._new_ext_tracer_quantities(),
                inifield_tracer_quantities=self._inifield_tracer_quantities(),
            )
        elif isinstance(converter_class, BoundaryConditionConverter):
            new_quantity_block = converter_class.convert(forcing)
        elif isinstance(converter_class, MassBalanceAreaConverter):
            new_quantity_block = converter_class.convert(forcing)
        elif isinstance(converter_class, LateralConverter):
            new_quantity_block = converter_class.convert(forcing)
        else:
            # SpatialConverter: meteo, initial-condition and parameter quantities all
            # convert to Spatial blocks written to the ext model file, so their
            # data-file paths are resolved relative to the ext model file.
            ref_path = self.ext_model.filepath
            forcing_path = self._resolve_forcing_path(forcing, ref_path)
            new_quantity_block = converter_class.convert(forcing, forcing_path)

        if hasattr(converter_class, "legacy_files"):
            self.legacy_files = converter_class.legacy_files

        return new_quantity_block

    def save(self, backup: bool = True, recursive: bool = True):
        """Save the updated models to disk.

        Args:
            backup (bool, optional):
                Create a backup of each file that will be overwritten.
            recursive (bool, optional): Defaults to True.
                Save the models recursively.
        """
        if len(self.mba_model.massbalancearea) > 0:
            self._save_mba_model(backup, recursive)

        if self.un_supported_quantities:
            backup_file(self.extold_model.filepath)
            self.extold_model.save(recurse=recursive, exclude_unset=True)

        if self.ext_model.n_forcing_blocks:
            if backup and self.ext_model.filepath.exists():
                backup_file(self.ext_model.filepath)
            if backup and recursive:
                self._backup_bc_files()

            # explicitly set the [General] block to ensure it's always written to the new external forcing file.
            # without it, the ext file will be saved without it as the exclude_unset=True
            self.ext_model.general = ExtGeneral(
                fileVersion=self.ext_model.general.fileversion,
                fileType=self.ext_model.general.filetype,
            )
            if recursive:
                # Save the `.bc` files first, in the directory their paths are read
                # from, and then write the ext file without recursing into them:
                # a recursive save would put every `.bc` next to the ext file,
                # which is only where the kernel looks when
                # `PathsRelativeToParent = 1`.
                self._save_bc_files()
            self.ext_model.save(
                recurse=False, exclude_unset=True, path_style=self.path_style
            )

        self.mdu_parser.clean()
        self.mdu_parser.save(backup=backup)

    def _save_mba_model(self, backup: bool, recursive: bool):
        if backup and self.mba_model.filepath.exists():
            backup_file(self.mba_model.filepath)

        # explicitly set the [General] block to ensure it's always written to the new mba file.
        # without it, the mba file will be saved without it as the exclude_unset=True
        self.mba_model.general = MassBalanceAreaGeneral(
            fileVersion=self.mba_model.general.fileversion,
            fileType=self.mba_model.general.filetype,
        )
        self.mba_model.save(
            recurse=recursive, exclude_unset=True, path_style=self.path_style
        )

    def _data_directory(self) -> Path:
        """Return the directory the `.bc` paths of the new ext file are read from.

        The kernel prefixes a relative `forcingFile` with the new ext file's folder
        only when `PathsRelativeToParent = 1`; otherwise it is read from the MDU
        folder. The `.bc` files must be saved, backed up and merged in that
        directory, while the path written into the ext file stays as converted.
        """
        if (
            self.mdu_parser.is_relative_to_parent
            and self.ext_model.filepath is not None
        ):
            return self.ext_model.filepath.parent
        return self.mdu_parser.mdu_path.parent

    def _resolve_bc_path(self, bc_filepath: Path) -> Path:
        """Resolve a `.bc` path as written in the new ext file, from the data directory."""
        if bc_filepath.is_absolute():
            return bc_filepath
        return self._data_directory() / bc_filepath

    def _forcing_models(self) -> list[ForcingModel]:
        """Return the distinct `ForcingModel`s referenced by the new ext model, in block order."""
        forcing_models: list[ForcingModel] = []
        seen: set[int] = set()
        for block in self.ext_model.get_forcing_files():
            for _, value in block:
                if (
                    isinstance(value, ForcingModel)
                    and value.filepath is not None
                    and id(value) not in seen
                ):
                    seen.add(id(value))
                    forcing_models.append(value)
        return forcing_models

    def _save_bc_files(self) -> None:
        """Save each distinct `.bc` model in the directory its path is read from.

        The model's `filepath` is left as written into the ext file; only the
        anchor its relative path is resolved against is pointed at the data
        directory, so the file lands there while the reference stays bare.
        """
        for forcing_model in self._forcing_models():
            if not forcing_model.filepath.is_absolute():
                forcing_model._absolute_anchor_path = self._data_directory()
            forcing_model.save(exclude_unset=True, path_style=self.path_style)

    def _backup_bc_files(self):
        """Backup the .bc files referenced by the new external forcing model."""
        for forcing_model in self._forcing_models():
            path = self._resolve_bc_path(forcing_model.filepath)
            if path.is_file():
                backup_file(path)

    def clean(self):
        """Clean the directory from the old external forcing file, the inifield file and the time file."""
        if len(self.legacy_files) > 0:
            # blocks can share a file, so it is listed once per block
            for file in dict.fromkeys(self.legacy_files):
                print(f"Removing legacy file:{file}")
                file.unlink()

        if not self.un_supported_quantities and self.extold_model.filepath is not None:
            self.extold_model.filepath.unlink()

    @classmethod
    def from_mdu(
        cls,
        mdu_file: PathOrStr,
        path_style: PathStyle | None = None,
        debug: bool = False,
        recurse: bool = False,
    ) -> ExternalForcingConverter:
        """Create the converter from the MDU file.

        The file paths (new external forcings, structures and mass balance area files) are
        always read from the MDU file itself. When the MDU references an existing file the converted
        quantities are appended to it; otherwise a default file is created next to the old external
        forcing file.

        Args:
            mdu_file (PathOrStr): Path to the D-Flow FM main input file (.mdu).
                Must be parsable into a standard FMModel.
                When this contains a valid filename for ExtFile, conversion
                will be performed.
            path_style (Optional[PathStyle], optional):
                Path style for the file paths in the models. If None, the system style is used.
                Converts absolute paths based on the provided style to the system style.
            debug (bool, Optional):
                Enable debug mode. In debug mode unsupported quantities will be skipped and not raise an error.
                Defaults to False.
            recurse (bool, optional):
                Recursively load files referenced by the existing external forcing model. Defaults to False.

        Returns:
            ExternalForcingConverter: The converter object.

        Raises:
            FileNotFoundError: If the MDU file does not exist.
            ValueError: If the MDU file has neither an old external forcing file nor an inifield file.
            DeprecationWarning: If the MDU file contains unknown keywords.
        """
        mdu_parser = MDUParser(mdu_file)

        # an MDU without an old external forcing file can still have an inifield file to convert; only when it
        # has neither is the missing old file an error (raised by `extforce_file`)
        has_old_ext_file = mdu_parser.extforce_block.extforcefile is not None
        extoldfile = None
        if has_old_ext_file or not mdu_parser.has_existing_inifield_file():
            extoldfile = (
                mdu_parser.mdu_path.parent / mdu_parser.extforce_block.extforce_file
            )

        # without an old external forcing file and without a new one in the MDU there is no name to derive the
        # new file from; the converter then falls back to its default file name
        ext_file = None
        if extoldfile is not None or mdu_parser.extforce_block.extforcefilenew:
            ext_file = mdu_parser.extforce_block.get_new_extforce_file()
        structure_file = mdu_parser.get_structure_file()
        mba_file = mdu_parser.get_mba_file()

        return cls(
            extold_model=extoldfile,
            mdu_parser=mdu_parser,
            ext_file=ext_file,
            structure_file=structure_file,
            path_style=path_style,
            debug=debug,
            mba_file=mba_file,
            recurse=recurse
        )

    def _update_mdu_file(self):
        """Update the MDU file with the new external forcings and mass balance area files.

        Notes:
            - The MDU file is updated in place.
            - The StructureFile keyword is left untouched.
        """
        remove_old_ext_file = False if self.un_supported_quantities else True

        self.mdu_parser.update_extforce_file_new(
            self.ext_model.filepath.name,
            num_quantities=self.ext_model.n_forcing_blocks,
            remove_old_ext_file=remove_old_ext_file,
        )

        if self._inifield_converted:
            self.mdu_parser.remove_inifield_file()

        if len(self.mba_model.massbalancearea) > 0:
            self.mdu_parser.update_mba_file(self.mba_model.filepath.name)
            # mbaInterval is required in [output] (Manual F.2.5). The old model carries the
            # interval as the legacy [processes] DtMassBalance keyword; fall back to the
            # [processes] DtProcesses value when DtMassBalance is absent.
            interval = self.mdu_parser.get_keyword("DtMassBalance")
            if not interval:
                interval = self.mdu_parser.get_keyword("DtProcesses")
            if interval:
                self.mdu_parser.update_mba_interval(interval)
            else:
                warnings.warn(
                    "Mass balance areas were converted and '[output] mbaFile' was set, but no "
                    "'[processes] DtMassBalance' or 'DtProcesses' value was found to derive the "
                    "required '[output] mbaInterval' (D-Flow FM 1D2D User Manual F.2.5). Set "
                    "'mbaInterval' manually in the MDU.",
                    UserWarning,
                    stacklevel=2,
                )

    def _log_conversion_details(self):
        """Log details about the conversion process if verbosity is enabled."""
        if self.verbose:
            print(f"Work dir: {os.getcwd()}")
            print("Using attribute files:")
            print("Input:")
            print(f"* {self.extold_model.filepath}")
            print("Output:")
            print(f"* {self.ext_model.filepath}")


def recursive_converter(
    root_dir: PathOrStr,
    backup: bool = True,
    suppress_errors: bool = False,
    remove_legacy: bool = False,
    debug: bool = False,
    recurse: bool = False,
):
    """Migrate all external forcings files in a directory tree to the new format.

    Args:
        root_dir: Directory to recursively find and convert .mdu files in.
        backup (bool, optional): Create a backup of each file that will be overwritten.
        suppress_errors (bool, optional): Suppress errors during conversion.
        remove_legacy (bool, optional): Remove legacy/old files (e.g. .tim) after conversion. Defaults to False.
        debug (bool, Optional):
                Enable debug mode. In debug mode unsupported quantities will be skipped and not raise an error.
                Defaults to False.
        recurse (bool, optional): Recursively load files referenced by the existing external forcing model. Defaults to False.
    """
    mdu_files = [
        path for path in Path(root_dir).rglob("*.mdu") if "_ext" not in path.name
    ]

    if not mdu_files:
        print("No .mdu files found in the specified directory.")
    else:
        print(f"Found {len(mdu_files)} .mdu files. Starting conversion...")

        for path in tqdm(mdu_files, desc="Converting files"):
            try:
                converter = ExternalForcingConverter.from_mdu(
                    path, debug=debug, recurse=recurse
                )
                _, _ = converter.update()
                converter.save(backup=backup)
                if remove_legacy:
                    converter.clean()
            except Exception as e:
                if not suppress_errors:
                    print(f"Error processing {path}: {e}")
