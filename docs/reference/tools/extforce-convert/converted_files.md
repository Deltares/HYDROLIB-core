## External Forcing files: Before and after

This section shows how a typical legacy external forcings file looked before, and how the files look after running `ExternalForcingConverter`.

Notes
- Examples are illustrative. Exact fields depend on the specific quantity and converter used.
- Paths may be rewritten according to `path_style` and the MDU location.
- When unsupported quantities exist and `debug=True`, those entries remain in the legacy `.ext` file after `update()`; only supported ones are moved to the new files.

### Example project layout

Before conversion
```
project/
├─ model.mdu
├─ structures.ini
└─ old-forcings.ext
```

After conversion
```
project/
├─ model.mdu                      # updated to reference new files
├─ new-external-forcing.ext       # ExtModel: boundary/lateral/sourcesink/spatial
├─ structures.ini                 # unchanged: the converter does not read or write it
└─ new_mba.ini                    # MassBalanceAreaModel: mass balance areas (if any)
```

### Example MDU file
#### before the conversion
```ini

[General]
Program                             = D-Flow FM                  # Program
Version                             = 1.2.100.66357       		 # Version number of computational kernel
FileVersion                         = 1.09                       # File format version (do not edit this)
PathsRelativeToParent               = 0                          # Default: 0. Whether or not (1/0) to resolve file names (e.g. inside the *.ext file) relative to their direct parent, instead of to the toplevel MDU working dir.


[geometry]
NetFile                             = my-project_FM_grid_20190603_net.nc         # Unstructured grid file *_net.nc
IniFieldFile                        = inifield.ini                               # Initial values and parameter fields file
StructureFile                       = structures.ini                             # Hydraulic structure file (*.ini)
...

[physics]
...
Salinity                            = 1                                         # Include salinity, (0=no, 1=yes)
...
Temperature                         = 5                                         # Include temperature (0: no, 1: only transport, 3: excess model of D3D, 5: composite (ocean) model)
...

[time]
RefDate                             = 20160101                                  # Reference date (yyyymmdd)

[external forcing]
ExtForceFile                        = my-project-FM_bnd.ext                                              # Old format for external forcings file *.ext, link with tim/cmp-format boundary conditions specification
ExtForceFileNew                     =                                                                     # New format for external forcings file *.ext, link with bc-format boundary conditions specification
```
- The MDU file is updated to reference the new files.
- If the converter detects unsupported quantities, the `ExtForceFile` entry is left in place and the unsupported
  quantities are reported in the log.
- If all the quantities are converted the `ExtForceFile` entry is removed and the `ExtForceFileNew` entry is updated to
  point to the new file.
- If the `ExtForceFileNew`/`mbaFile` already exist, the converter will append the new entries to the existing
  file.
- If the `ExtForceFileNew`/`mbaFile` does not exist, the converter will create it, add the new
  entries, save it, and update the MDU file to reference it.
- `ExtForceFileNew` may list **several files separated by a space** (a file name containing spaces must be enclosed
  in double quotes; D-Flow FM 1D2D User Manual, the `ExtForceFileNew` keyword). When more than one file is listed,
  the converted quantities are appended to the **first** file only; the remaining files are left unchanged and a
  warning naming them is emitted. This is intentional: all migrated quantities are written into a single new external
  forcings file, and the first listed file is chosen as that target.


### Before: legacy `.ext` (old format)
A minimal legacy file with two forcings (boundary water level and global rainfall). Values (e.g., `FILETYPE`, `METHOD`) may differ in your model.

```ini
* Example (old-style) external forcings file

QUANTITY=waterlevelbnd
FILENAME=OB_001_orgsize.pli
FILETYPE=9
METHOD=3
OPERAND=O

QUANTITY=rainfall_rate
FILENAME=era_20181001.nc
VARNAME=mer
FILETYPE=11
METHOD=3
OPERAND=O
```

### After: new external forcings (`new-external-forcing.ext`)
Converted forcings are routed to the appropriate sections in the new ExtModel file. For example:

```ini
[General]
fileVersion = 1.00
fileType    = extForce

[boundary]
quantity     = waterlevelbnd
locationFile = OB_001_orgsize.pli
forcingfile  = BoundaryConditions.bc     # converter provides the correct BC file

[spatial]
quantity             = rainfall_rate
dataFile             = era_20181001.nc
dataFileType         = netcdf            # Type of dataFile.
dataVariableName     = mer               # Variable name used in dataFile associated with this forcing. See UM Section C.5.3
interpolationMethod  = linearSpaceTime   # Type of (spatial) interpolation.
operand              = override          # How this data is combined with previous data for the same quantity (if any).
extrapolationAllowed = 0                 # Optionally allow nearest neighbour extrapolation in space (0: no, 1: yes). Default off.
```

- Boundary/lateral/source-sink entries go to `new-external-forcing.ext`.
- Meteo, initial-condition and parameter quantities all become `[spatial]` blocks in `new-external-forcing.ext`. The
  converter no longer writes an initial field file (`[initial]`/`[parameter]` blocks are deprecated in favour of
  `[spatial]`).
- The `[Initial]` and `[Parameter]` blocks of an existing inifield file (`IniFieldFile` in the MDU) are converted to
  `[spatial]` blocks as well, see [the inifield file](#the-inifield-file).
- The structure file is not converted, see [Structure files](#structure-files).
- Mass balance areas go to `new_mba.ini`.
- The order of the blocks is the order of the legacy file: blocks of the same quantity combine top to bottom, so the
  converter never reorders them.

### The inifield file
The `IniFieldFile` keyword is deprecated; its blocks belong in the new external forcings file. The converter converts
them even when the MDU has no old `ExtForceFile`.

- The blocks are converted in the order they have in the inifield file (`[Initial]` and `[Parameter]` blocks
  interleaved as written) and are put **in front of** the `[spatial]` blocks that were already in the new external
  forcings file, which are in front of the blocks converted from the old external forcings file. That is the order in
  which D-Flow FM reads the sources (inifield, new ext, old ext), so blocks of the same quantity combine as before.
- The `IniFieldFile` entry is removed from the MDU file. The inifield file itself stays on disk, unless the legacy files
  are removed (`--remove-legacy-files` / `ExternalForcingConverter.clean()`); a file outside the MDU directory, or a
  symbolic link, is never removed (it may be shared with other models) and the converter warns. A file inside the
  MDU directory is removed even when another MDU in that folder also refers to it. A file with a block whose `value`
  could not be converted is not removed either (the converter warns).
- `[spatial]` blocks are written after the `[boundary]` blocks. When an inifield tracer (`initialtracer*`,
  `initialsedfrac*`) and a `[boundary]` tracer (`tracerbnd*`, `sedfracbnd*`) end up in the same file, the converter warns
  that D-Flow FM may number the tracers in another order than before.
- A data file path is kept as written; with `PathsRelativeToParent = 1` it is made relative to the new external
  forcings file.

| Inifield keyword | `[spatial]` keyword |
|---|---|
| `quantity`, `dataFile`, `dataFileType`, `interpolationMethod`, `averagingType`, `averagingRelSize`, `averagingNumMin`, `averagingPercentile`, `locationType`, `tracerFallVelocity`, `tracerDecayTime` | the same keyword |
| `operand` (`O`, `A`, `+`, `*`, `X`, `N`) | `operand` (`override`, `overrideIfMissing`, `add`, `multiply`, `maximum`, `minimum`) |
| `extrapolationMethod` | `extrapolationAllowed` |
| `dataFile` (a polygon) + `dataFileType = polygon` + `value` | `targetMaskFile` + `dataValue` + `interpolationMethod = constant` |

Only the keywords set in the inifield are written. A polygon without a `value` (the `initialvertical*` quantities)
keeps `dataFile` and `dataFileType = polygon`; if it has a `value`, that value cannot be converted and a warning is
given.

### Structure files
The converter does not read, upgrade or rewrite the structure file, and leaves the `StructureFile` keyword in the MDU
as it is. Upgrading a structure file to the current file version can require manual changes to both the structure file
and the MDU. To upgrade one anyway, load and save it with `StructureModel`, and check the result:

```python
from hydrolib.core.dflowfm.structure.models import StructureModel

structure_model = StructureModel("path/to/structures.ini")
structure_model.save()
```

### MDU references: before vs after
The converter always has an `MDUParser` (the MDU file is required), so the MDU file is updated to reference the new files.

Before (simplified)
```ini
[external forcing]
ExtForceFile = old-forcings.ext
```

After (simplified)
```ini
[external forcing]
ExtForceFileNew = new-external-forcing.ext

[geometry]
StructureFile  = structures.ini                ; unchanged

[output]
mbaFile        = new_mba.ini                    ; only if mass balance areas exist
mbaInterval    = 300.0                          ; carried over from [processes] DtMassBalance
```

### Backups and cleanup
- `save(backup=True)` creates `.bak` backups for files that will be overwritten.
- `clean()` removes any converter-reported legacy artifacts (e.g., generated `.tim` files) and, if no unsupported quantities remain, deletes the legacy `old-forcings.ext`.


### Legacy files removed by ExternalForcingConverter.clean

The `clean()` method performs two types of removals after a successful conversion:

1) Converter-reported legacy artifacts
- What: Any files recorded in `converter.legacy_files` during `update()`.
- Source: Each concrete converter (boundary conditions, sources/sinks, etc.) adds to this list when it encounters legacy input files that are no longer needed after conversion.
- Typical examples (non-exhaustive):
  - `.tim` time-series files referenced by the legacy `.ext` for boundary or source/sink quantities.
  - `.t3d` 3D profile files used for boundary conditions (e.g., 3D salinity/temperature profiles).
  - `.cmp` composition files used for astronomic/harmonic boundary forcing compositions.
- Behavior: `clean()` prints a line for each removal (e.g., `Removing legacy file:<path>`) and deletes the file from disk.
- Safety: Only files explicitly collected by converters are deleted. If a converter did not mark a file as legacy, `clean()` will not remove it.

2) The legacy external forcings file (`.ext`)
- What: The original legacy external forcings file that you started from.
- Condition: Removed only when there are no remaining unsupported quantities.
  - If unsupported quantities exist (especially when running with `debug=True`), the legacy `.ext` is retained and contains only those unsupported entries after `update()`.
- Path: Resolved from `ExtOldModel.filepath`.

How are `legacy_files` populated?
- Boundary condition conversion scans for related time-series or composition files next to the location file (e.g., `.pli`) and records found `.tim`, `.t3d`, and `.cmp` files as legacy artifacts.
- Source/sink conversion records the corresponding `.tim` file for the polyline location.
- These paths are resolved relative to the converter `root_dir` (the directory of the MDU file).

How to trigger cleanup
- Programmatic:

```python
from hydrolib.tools.extforce_convert.main_converter import ExternalForcingConverter

converter = ExternalForcingConverter.from_mdu("path/to/model.mdu")
converter.update()
converter.save()
converter.clean()
```

- Batch conversion:

```python
from hydrolib.tools.extforce_convert.main_converter import recursive_converter
recursive_converter(root_dir="path/to/projects", remove_legacy=True)  # clean() is called per MDU
```

Recommendations and cautions
- Review `converter.legacy_files` and the console output to ensure none of the files are still needed by other workflows.
- Use version control or make backups of legacy artifacts if in doubt. Note that `save(backup=True)` creates backups for overwritten files, but deletions performed by `clean()` are permanent.



## Legacy formats and value mappings

This section explains how legacy files looked and how their values are mapped into the new files produced by `ExternalForcingConverter`.

Notes
- Examples are illustrative; exact keys depend on the quantity and converter.
- Field names use the new models’ casing (`quantity`, `forcingfile`, etc.).
- Some legacy options are no longer supported; see “Unsupported/changed fields”.

### 1) Legacy `.ext` blocks → new models

A single legacy block may be routed to different destination models depending on the quantity:
- Meteo, initial-condition and parameter quantities → `[spatial]` block in `new-external-forcing.ext`.
- Combined meteo quantities (e.g. `humidity_airtemperature_cloudiness`) → one `[spatial]` block per component.
- Lateral discharge quantities (`lateraldischarge`, `lateraldischarge1d`, `lateraldischarge2d`) → `[lateral]` block in
  `new-external-forcing.ext`.
- Boundary quantities → `[boundary]` block in `new-external-forcing.ext` and a `.bc` file is generated/updated.
- Source/sink quantities → `[sourcesink]` block in `new-external-forcing.ext` and a `.bc` file is generated/updated.
- Mass balance area quantities (`waqmassbalancearea<name>`) → `[MassBalanceArea]` block in a new `_mba.ini`
  file, plus `mbaFile`/`mbaInterval` keywords in the MDU `[output]` section.

#### 1.1) Meteo block (new external forcing file)
```ini
QUANTITY=rainfall_rate
FILENAME=rainschematic.xyz
FILETYPE=7
METHOD=1
OPERAND=O
```
Mapped to `[spatial]` (new external forcings):
- `QUANTITY` → `quantity` (renamed for a few quantities; see “Quantity renames”)
- `FILENAME` → `dataFile` (path preserved; path style may be normalized)
- `FILETYPE` → `dataFileType` via mapping (see table below)
- `METHOD` → `interpolationMethod` (and possibly `averaging*` fields; see below)
- `OPERAND` → `operand`
- Legacy `VARNAME` (if present) → `dataVariableName`
- Legacy `LAYER` (if present) → `targetLayer` (`-1` → bottom, `0` → all, positive values kept)
- Any `tracer*` keys present are copied as-is
- If `SOURCEMASK` is present → not supported (conversion raises error)
- A uniform time series (`FILETYPE=1`, a `.tim` file) is converted to a `.bc` file: the block gets
  `dataFileType = bcAscii`, `dataFile` points to a `.bc` file with the same path and stem as the `.tim`, and the `.tim`
  is recorded in `converter.legacy_files`. The `.tim` must have a single data column and the MDU `RefDate` is required.
- Uniform wind magnitude and nautical direction (`QUANTITY=windxy`, `FILETYPE=2`) become a `bcAscii`
  file with a `global` forcing and `windxy:magnitude,direction` vector. The input values and MDU
  reference date are preserved, and the original file is recorded in `converter.legacy_files`.
- The time unit of a `.bc` file converted from a `.tim`, `.wnd` or `.tem` is built from the MDU `RefDate`. The MDU
  `Tzone` is appended as an offset (e.g. `+01:00`, or `+00:00` for UTC), because those files hold times in the model
  time zone and the kernel reads a time unit without an offset as UTC. This also applies to boundary, source/sink and lateral
  forcings.
- `windspeedfactor` and `solarradiationfactor` are always written with `operand = multiply`, whatever `OPERAND` says.
- Extrapolation options:
  - `EXTRAPOLATIONMETHOD`/`EXTRAPOLATION_METHOD` (int/flag) → `extrapolationAllowed` (boolean)
  - `MAXSEARCHRADIUS` → `extrapolationSearchRadius`

#### 1.2) Boundary block (new external forcing file)
```ini
QUANTITY=waterlevelbnd
FILENAME=OB_001_orgsize.pli
FILETYPE=4
METHOD=3
OPERAND=O
```
Mapped to `[boundary]` (new external forcings) plus a `.bc` file:
- `QUANTITY` → `quantity`
- `FILENAME` (polyline `.pli`) → `locationfile` (polyline is parsed to derive labels)
- Related time-series/profile/composition files are discovered next to the `.pli`:
  - `*.tim`, `*.t3d`, `*.cmp` with the same stem are located and merged/converted into a `ForcingModel`.
- `.bc` file path:
  - For boundary: same path as the `.pli` but with `.bc` extension (e.g., `OB_001_orgsize.bc`).
  - The new `[boundary]` block gets `forcingfile = <that bc file>`.
- Requires MDU `RefDate` (start time) for absolute-time conversion.
- Legacy files `*.tim`/`*.t3d`/`*.cmp` are recorded to `converter.legacy_files` (eligible for `clean()`).

#### 1.3) SourceSink block (new external forcing file)
```ini
QUANTITY=discharge_salinity_temperature_sorsin
FILENAME=my_sourcesink.poly
FILETYPE=9
METHOD=1
```
Mapped to `[sourcesink]` (new external forcings) plus a `.bc` file:
- Polyline `FILENAME` → geometry (`numcoordinates`, `xcoordinates`, `ycoordinates`); optional `area` is preserved.
- A `*.tim` file is required next to the polyline (same stem). Columns in the TIM become separate time series in the generated `.bc` file.
- `.bc` file path: relative to MDU root, derived from the TIM path with `.bc` extension.
- MDU required: `RefDate`; temperature/salinity flags determine which quantities to include.
- If `zsource`/`zsink` elevations are present in the polyline, they are preserved.

#### 1.4) Initial-condition/parameter block (polygon)
```ini
QUANTITY=initialwaterlevel
FILENAME=start_area.pol
FILETYPE=10
METHOD=6
AVERAGINGTYPE=2
OPERAND=O
VALUE=0.15
```
Mapped to a `[spatial]` block in `new-external-forcing.ext`. A polygon quantity becomes a constant value masked by
the polygon:

```ini
[spatial]
quantity            = initialwaterlevel
targetMaskFile      = start_area.pol
dataValue           = 0.15
operand             = override
interpolationMethod = constant
```

- `QUANTITY` → `quantity` (renamed if the quantity is listed in `renamed_quantities`; see below)
- `FILENAME` (polygon) → `targetMaskFile`
- `VALUE` → `dataValue`
- `OPERAND` → `operand`; `interpolationMethod` is always `constant`
- `METHOD`/`AVERAGINGTYPE` are not used for polygon quantities
- Exception: `initialvertical*` quantities keep the polygon as `dataFile` (with `dataFileType = polygon`) and always get
  `interpolationMethod = constant`
- Initial-condition and parameter quantities with a gridded data file (not a polygon) are converted like the meteo block
  above: `dataFile`, `dataFileType`, `interpolationMethod`, `averaging*`, `operand`, `extrapolationAllowed`

##### Quantity renames (legacy → new)

A few quantities are spelled differently in the new `[spatial]` blocks than in the old external
forcings file. The converter resolves them through the `renamed_quantities` table in
`hydrolib/tools/extforce_convert/data/data.yaml`; any quantity not listed there is written out unchanged.

| Old `QUANTITY` | New `quantity` | Notes                                                                                        |
|----------------|----------------|----------------------------------------------------------------------------------------------|
| `sea_ice_thickness` | `seaIceThickness` | See D-Flow FM UM Sec. 16.1                                                                   |
| `sea_ice_area_fraction` | `seaIceAreaFraction` | See D-Flow FM UM Sec. 16.1                                                                   |
| `nudge_salinity_temperature` | `nudgeSalinityTemperature` | |
| `friction_coefficient_time_dependent` | `frictionCoefficientTimeDependent` | |
| `windspeedfactor` | `windxy` | Written with `operand = multiply` |
| `solarradiationfactor` | `solarradiation` | Written with `operand = multiply` |
| `bedrock_surface_elevation` | `bedrockSurfaceElevation` | Parked — the quantity is still unsupported, so this rename is not reached by a converter run |

Old names are matched case-insensitively; the new names are written verbatim, since the kernel expects
that exact casing.

##### FILETYPE mapping (legacy → new)
- 1 → `uniform` (converted to `bcAscii` for uniform time series)
- 2 → `unimagdir` (converted to `bcAscii`, from a `.wnd` or `.tim` file)
- 4 → `arcinfo`
- 5 → `spiderweb`
- 6 → `curvigrid`
- 7 → `sample`
- 9, 10 → `polygon`
- 11 → `netcdf`
- 12 → `map` (D-Flow FM NetCDF map output; some Delft3D manual sections still refer to this as `ncFlow`)
- 3 (spatially varying wind/pressure) → not supported (raises error)
- 8 (magnitude+direction timeseries on stations) → not supported (raises error)

!!! note "`ncFlow` is accepted as a legacy alias of `map`"

    In a **new-format** `.ext` file, `dataFileType = ncFlow` is accepted on input and
    canonicalised to `dataFileType = map` on load. Reading a file that uses `ncFlow`, then
    saving it back through hydrolib-core, therefore rewrites the token to `map`. The alias is
    matched case-insensitively (`ncFlow`, `ncflow`, `NCFLOW` are all equivalent) and each match
    emits a `DeprecationWarning` steering the caller toward `map`. `ncFlow` is the wording used
    in older sections of the D-Flow FM User Manual; `map` is the wording used by the Delft3D
    kernel and by hydrolib-core (see [Deltares/HYDROLIB-core#1207][issue-1207] and
    [Deltares/Delft3D#1270][d3d-1270]).

[issue-1207]: https://github.com/Deltares/HYDROLIB-core/issues/1207
[d3d-1270]: https://github.com/Deltares/Delft3D/pull/1270

##### METHOD and averaging mapping
- `METHOD` → `interpolationmethod`.
- When `METHOD = 6` (averaging), the following additional fields are set:
  - `averagingtype` from `AVERAGINGTYPE` using mapping:
    - 1 mean, 2 nearestnb, 3 max, 4 min, 5 invdist, 6 minabs, 7 median
  - `averagingrelsize` from `RELATIVESEARCHCELLSIZE`
  - `averagingnummin` from `NUMMIN`
  - `averagingpercentile` from `PERCENTILEMINMAX`

#### 1.5) Lateral block (new external forcing file)
`lateraldischarge`, `lateraldischarge1d` and `lateraldischarge2d` are mapped to a `[lateral]` block whose
`locationType` is `all`, `1d` and `2d` respectively.

- `FILENAME` (polygon) → `locationFile`; the block `id` is taken from the polygon and `name` is the old `QUANTITY`.
- `discharge` comes from the first of these that applies:
  - a constant `VALUE` in the old block, written as is;
  - otherwise the `.tim` file(s) next to the polygon whose stem starts with the polygon stem (e.g. `lateral.tim`,
    `lateral_0001.tim`, `lateral_0002.tim`). They are merged and converted to a `.bc` file with the polygon's path and
    stem (`lateral.bc`), and `discharge` points to it. The forcing is named after the polygon stem, or
    `<stem>_0001`, `<stem>_0002`, … when there are several columns. The `.tim` files are recorded in
    `converter.legacy_files`.
  - If neither a `VALUE` nor a `.tim` is found, the conversion raises a `ValueError`.
- The MDU `RefDate` is required for every lateral conversion, not only for time series.

#### 1.6) Combined quantities (split into one block per component)
A combined quantity bundles several variables in one old `QUANTITY`, with one data column per component (configured in
`combined_quantities` in `data.yaml`), e.g. `humidity_airtemperature_cloudiness` (humidity, airtemperature,
cloudiness).

- **Uniform time series** (`.tim`/`.tem`, `FILETYPE=1`): split into one `[spatial]` block per component, all with
  `dataFileType = bcAscii` and all pointing at a single shared `.bc` file (same path and stem as the `.tim`). The `.bc` holds one `timeseries` `[Forcing]`
  block with `time` plus every component column, and each `[spatial]` block resolves its own column by quantity name.
  The number of data columns must equal the number of components. The `.tim` is recorded in `converter.legacy_files`.
- **Other file types** (curvi, spiderweb, netcdf, e.g. the `airpressure_*` families): not split. A single `[spatial]`
  block keeps the native file and the mapped `dataFileType`.

```ini
[spatial]
quantity     = humidity
dataFile     = meteo.bc
dataFileType = bcAscii
...

[spatial]
quantity     = airtemperature
dataFile     = meteo.bc
dataFileType = bcAscii
...
```

#### 1.7) Mass balance area block (separate `_mba.ini` file)
```ini
QUANTITY=waqmassbalanceareaEstruaryWest
FILENAME=EstruaryWest.pol
FILETYPE=10
METHOD=4
OPERAND=O
VALUE=1.0
```
Each `waqmassbalancearea<name>` (or `massbalancearea<name>`) block is moved out of the external forcings
file into a single mass balance area file (`<*_mba.ini>`, default `new_mba.ini`):
- The area `name` is taken from the quantity suffix (the text after the `waqmassbalancearea` prefix).
- `FILENAME` → `locationFile` (the area polygon).
- `FILETYPE`/`METHOD`/`OPERAND` are dropped, and `VALUE` is ignored for mass balance areas.

Resulting `_mba.ini`:
```ini
[General]
fileVersion = 1.00
fileType    = massBalanceAreas

[MassBalanceArea]
name         = EstruaryWest
locationFile = EstruaryWest.pol
```
The MDU `[output]` section is updated with `mbaFile` and the required `mbaInterval` keyword.

**Where the converted areas are written** depends on what the MDU's `[output] mbaFile` already
references. `mbaFile` is a space-separated list of `<*_mba.ini>` files (Manual F.2.5), so:

- **No `mbaFile`** — a new `new_mba.ini` is created next to the old external forcing file and
  `mbaFile = new_mba.ini` is added to `[output]`.
- **One existing `mbaFile`** — the converted areas are appended to that existing file (its areas are
  kept), and the keyword is left pointing at it.
- **Multiple existing `mbaFile`s** — the converted areas are appended to the **first** file in the list;
  the other files and the `mbaFile` keyword are left unchanged, and a warning is emitted. Which file
  receives the areas does not affect the model, because the kernel combines the areas of every listed
  file into one set.

**`mbaInterval`** is carried over from the legacy `[processes] DtMassBalance` value, or from
`[processes] DtProcesses` when `DtMassBalance` is absent. If neither is present the interval cannot be
derived; `mbaInterval` is left unset and a warning is emitted so it can be set manually.

> Kernel support: the `_mba.ini` file and the `mbaFile`/`mbaInterval` keywords require DIMRset ≥ 2.31.18.

#### 2) Legacy `.tim` → new `.bc` (time series)

Minimal legacy TIM example
```
* time  value
0.0  10.0
3600  12.5
7200  15.0
```
How it’s used during conversion:
- Boundary conversion:
  - All `*.tim` files located for a boundary are merged into a single time series model.
  - Each TIM file contributes one column/series; its stem becomes the label in the `.bc` file.
  - The `.bc` filepath is `<polyline>.bc`.
- Source/sink conversion:
  - A single `*.tim` is parsed; its columns become separate series.
  - Labels are set to the polyline stem; the same `.bc` model is referenced for all series inside the `[sourcesink]` block.
- Time units:
  - Absolute time reference (e.g., `minutes since <RefDate>`) is derived from the MDU `RefDate`.


##### `.bc` (time series) file

```ini
[General]
fileVersion = 1.01
fileType    = boundConds

[Forcing]
name              = any-name-1
function          = timeseries
timeInterpolation = linear
offset            = 0.0
factor            = 1.0
quantity          = time
unit              = minutes since 2015-01-01 00:00:00
quantity          = waterlevelbnd
unit              = m
0.0    1.00
100.0  1.20
200.0  1.15
```

Notes
- Each `[Forcing]` block carries one series (or vector). The first `quantity`/`unit` pair describes time with an absolute reference derived from the MDU `RefDate`.
- Subsequent `quantity`/`unit` pairs describe the physical variable (e.g., `waterlevelbnd`, `dischargebnd`), followed by rows of `<time> <value>`.

#### 3) Legacy `.t3d` → new `.bc` (3D profiles)

- If `*.t3d` files are present next to the boundary polyline, they are parsed and converted to T3D forcing entries in the `.bc` file.
- Quantity names are repeated per vertical layer; user-defined labels are constructed from the polyline label and file stems.
- The same `.bc` file is used as for the time series.
- All `*.t3d` files that were used are added to `converter.legacy_files`.

At a glance: a `.t3d` file (input) and how it looks in `.bc`

##### Input `.t3d` (3D vertical profiles over time):
```text
LAYER_TYPE=SIGMA
LAYERS=0.0 0.2 0.6 0.8 1.0
TIME = 0 seconds since 2006-01-01 00:00:00 +00:00
1.0 1.0 1.0 1.0 1.0
TIME = 180 seconds since 2006-01-01 00:00:00 +00:00
2.0 2.0 2.0 2.0 2.0
```
Resulting `.bc` (function = `t3d`) snippet:
```ini
[Forcing]
name              = L1_0001
function          = t3d
vertPositions     = 0.0 0.2 0.6 0.8 1.0
vertInterpolation = linear
vertPositionType  = percBed
timeInterpolation = linear
quantity          = time
unit              = MINUTES SINCE 2006-01-01 00:00:00 +00:00
quantity          = salinitybnd
unit              = ppt
vertPositionIndex = 1
quantity          = salinitybnd
unit              = ppt
vertPositionIndex = 2
; ... one pair per vertical position
0.0   1.0  1.0  1.0  1.0  1.0
180.0 2.0  2.0  2.0  2.0  2.0
```

#### 4) Legacy `.cmp` → new `.bc` (harmonic/astronomic compositions)

- If `*.cmp` files are found next to the boundary polyline, their harmonic/astronomic records are converted to corresponding sections in the `.bc` file.
- Labels are derived from the polyline label and file stems.
- All `*.cmp` files that were used are added to `converter.legacy_files`.

At a glance: a `.cmp` file (input) and how it looks in `.bc`

##### Input `.cmp` (harmonic/astronomic components):
```text
* COLUMN1=Period (min) or Astronomical Component name
* COLUMN2=Amplitude
* COLUMN3=Phase (deg)
745.0000000     0.1053834     0.0000000
745.0000000     1.0000000     45.1200000
```
Resulting `.bc` harmonic snippet (period/amplitude/phase):
```ini
[Forcing]
name     = L1_0001
function = harmonic
quantity = harmonic component
unit     = minutes
quantity = waterlevelbnd amplitude
unit     = m
quantity = waterlevelbnd phase
unit     = deg
745.0  0.1053834  0.0
745.0  1.0000000  45.12
```
Resulting `.bc` astronomic snippet (named component):
```ini
[Forcing]
name     = L1_0002
function = astronomic
quantity = astronomic component
unit     = -
quantity = waterlevelbnd amplitude
unit     = m
quantity = waterlevelbnd phase
unit     = deg
M2  1.234  15.0
```

Tip
- The converter picks labels (`name = ...`) from the polyline label and file stems (e.g., `L1_0001`). Units for amplitude are taken from the CMP model when available; examples above are illustrative.

#### 5) Path handling rules (relative vs absolute)

- For boundary/sourcesink `.bc` paths:
  - Boundary: `<polyline>.bc` (same directory as the `.pli`).
  - Source/sink: relative to the MDU root based on the TIM file location, with `.bc` extension.
- For `[spatial]` `dataFile`/`targetMaskFile` paths:
  - If the MDU setting `PathsRelativeToParent = 1`, MDU-relative filenames inside the legacy `.ext` are rewritten relative to the new external forcings file location to keep references consistent. Absolute paths are kept.
  - Otherwise, the original path is kept.

#### 6) Unsupported/changed fields

- `SOURCEMASK` is no longer supported for spatial (meteo/initial/parameter) blocks; conversion raises an error when encountered.
- Some legacy `FILETYPE` values are no longer supported (see mapping table above).
- Boundary and source/sink conversions require MDU context:
  - `RefDate` must be present.
  - Temperature/salinity switches must be specified for source/sink to include corresponding series.
