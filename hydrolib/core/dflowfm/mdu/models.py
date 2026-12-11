"""MDU model definitions for D-Flow FM."""

from enum import IntEnum
from pathlib import Path
from typing import Annotated, Any, Dict, List, Literal, Optional, Union

from pydantic import (
    BeforeValidator,
    Field,
    ValidationInfo,
    WrapValidator,
    field_validator,
)

from hydrolib.core.base._deprecation import DeprecatedEnumMeta
from hydrolib.core.base.file_manager import ResolveRelativeMode
from hydrolib.core.base.models import (
    DiskOnlyFileModel,
    FileModel,
    set_default_disk_only_file_model,
)
from hydrolib.core.base.utils import PathToDictionaryConverter
from hydrolib.core.dflowfm.crosssection.models import CrossDefModel, CrossLocModel
from hydrolib.core.dflowfm.ext.models import ExtModel
from hydrolib.core.dflowfm.extold.models import ExtOldModel
from hydrolib.core.dflowfm.friction.models import FrictionModel
from hydrolib.core.dflowfm.ini.models import INIBasedModel, INIGeneral, INIModel
from hydrolib.core.dflowfm.ini.serializer import INISerializerConfig
from hydrolib.core.dflowfm.ini.util import (
    validate_datetime_string,
)
from hydrolib.core.dflowfm.inifield.models import IniFieldModel
from hydrolib.core.dflowfm.mba.models import MassBalanceAreaModel
from hydrolib.core.dflowfm.net.models import NetworkModel
from hydrolib.core.dflowfm.obs.models import ObservationPointModel
from hydrolib.core.dflowfm.obscrosssection.models import ObservationCrossSectionModel
from hydrolib.core.dflowfm.polyfile.models import PolyFile
from hydrolib.core.dflowfm.storagenode.models import StorageNodeModel
from hydrolib.core.dflowfm.structure.models import StructureModel
from hydrolib.core.dflowfm.xyn.models import XYNModel
from hydrolib.core.dflowfm.xyz.models import XYZModel

DEPRECATED_VARIABLE = "Deprecated variable."


def _preserve_empty_string(value, handler):
    # Empty string bypasses Path coercion, which would otherwise become Path(".").
    if value == "":
        return ""
    return handler(value)


def load_crs(value):
    """Load an observation cross section model from a file path."""
    file_suffix_model_map = {
        ".pli": PolyFile,
        ".ini": ObservationCrossSectionModel,
    }
    return load_model(value, file_suffix_model_map)


def load_mba(value):
    """Load a mass balance area model from a file path."""
    file_suffix_model_map = {
        ".ini": MassBalanceAreaModel,
    }
    return load_model(value, file_suffix_model_map)


def load_point(value):
    """Load an observation point model from a file path."""
    file_suffix_model_map = {
        ".ini": ObservationPointModel,
        ".xyn": XYNModel,
    }
    return load_model(value, file_suffix_model_map)


def load_dry(value):
    """Load a dry points model from a file path."""
    file_suffix_model_map = {
        ".xyz": XYZModel,
        ".pli": PolyFile,
    }
    return load_model(value, file_suffix_model_map)


def load_particles(value):
    """Load a particles model from a file path."""
    file_suffix_model_map = {
        ".xyz": XYZModel,
    }
    return load_model(value, file_suffix_model_map)


def load_model(value, file_suffix_model_map):
    """Load a model from a file path or return the value as is."""
    if isinstance(value, (str, Path)):
        path = Path(value)
        if file_suffix_model_map.get(path.suffix):
            return file_suffix_model_map[path.suffix](path)
    return value


class AutoStartOption(IntEnum):
    """Enum class containing the valid values for the AutoStart attribute.

    Contains valid values for the AutoStart attribute in the
    [General][hydrolib.core.dflowfm.mdu.models.General] class.
    """

    no = 0
    autostart = 1
    autostartstop = 2


class General(INIGeneral):
    """The MDU file's `[General]` section with file meta data."""

    _header: Literal["General"] = "General"
    program: str = Field("D-Flow FM", alias="program", description="Program.")
    version: str = Field("1.2.94.66079M", alias="version", description="Version number of computational kernel")
    filetype: Literal["modelDef"] = Field("modelDef", alias="fileType", description="File type. Do not edit this")
    fileversion: str = Field("1.09", alias="fileVersion", description="File version. Do not edit this.")
    autostart: Optional[AutoStartOption] = Field(AutoStartOption.no, alias="autoStart", description="Autostart simulation after loading MDU or not (0=no, 1=autostart, 2=autostartstop).")
    pathsrelativetoparent: bool = Field(False, alias="pathsRelativeToParent", description="Whether or not (1/0) to resolve file names (e.g. inside the *.ext file) relative to their direct parent, instead of to the toplevel MDU working dir")
    guiversion: Optional[str] = Field(None, alias="guiVersion", description="DeltaShell FM suite version.")


class Numerics(INIBasedModel):
    """
    The `[Numerics]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.numerics`.

    All lowercased attributes match with the [Numerics] input as described in
    [UM Sec.A.1](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.1).
    """

    _header: Literal["Numerics"] = "Numerics"
    cflmax: float = Field(0.7, alias="CFLMax", description="Maximum Courant nr.")
    epsmaxlev: float = Field(1e-8, alias="EpsMaxlev", description="Stop criterium for non linear iteration")
    epsmaxlevm: float = Field(1e-8, alias="EpsMaxlevM", description="Stop criterium for Nested Newton loop in non linear iteration")
    advectype: int = Field(33, alias="advecType", description="Adv type, 0=no, 33=Perot q(uio-u) fast, 3=Perot q(uio-u).")
    timesteptype: int = Field(2, alias="timeStepType", description="0=only transport, 1=transport + velocity update, 2=full implicit step_reduce, 3=step_jacobi, 4=explicit.")
    limtyphu: int = Field(0, alias="limTypHu", description="Limiter type for waterdepth in continuity eq., 0=no, 1=minmod,2=vanLeer,3=Koren,4=Monotone Central.")
    limtypmom: int = Field(4, alias="limTypMom", description="Limiter type for cell center advection velocity, 0=no, 1=minmod,2=vanLeer,4=Monotone Central.")
    limtypsa: int = Field(4, alias="limTypSa", description="Limiter type for salinity transport,           0=no, 1=minmod,2=vanLeer,4=Monotone Central.")
    icgsolver: int = Field(4, alias="icgSolver", description="Solver type, 4 = sobekGS + Saad-ILUD (default sequential), 6 = PETSc (default parallel), 7= CG+MILU (parallel).")
    maxdegree: int = Field(6, alias="maxDegree", description="Maximum degree in Gauss elimination.")
    fixedweirscheme: int = Field(9, alias="fixedWeirScheme", description="6 = semi-subgrid scheme, 8 = Tabellenboek, 9 = Villemonte (default).")
    fixedweircontraction: float = Field(1.0, alias="fixedWeirContraction", description="flow width = flow width*fixedWeirContraction.")
    izbndpos: int = Field(0, alias="izBndPos", description="Position of z boundary, 0=mirroring of closest cell (as in Delft3D-FLOW), 1=on net boundary.")
    tlfsmo: float = Field(0.0, alias="tlfSmo", description="Fourier smoothing time on water level boundaries [s].")
    keepstbndonoutflow: bool = Field(False, alias="keepSTBndOnOutflow", description="Keep salinity and temperature signals on boundary also at outflow, 1=yes, 0=no. Default=0: copy inside value on outflow.")
    slopedrop2d: float = Field(0.0, alias="slopeDrop2D", description="Apply droplosses only if local bottom slope > Slopedrop2D, <=0 =no droplosses.")
    drop1d: bool = Field(False, alias="drop1D", description="Limit the downstream water level in the momentum equation to the downstream invert level, BOBdown (ζ*down = max(BOBdown, ζdown)).")
    chkadvd: float = Field(0.1, alias="chkAdvd", description="Check advection terms if depth < chkadvdp.")
    teta0: float = Field(0.55, alias="teta0", description="Theta (implicitness) of time integration, 0.5 < Theta < 1.0.")
    cstbnd: bool = Field(False, alias="cstBnd", description="Delft3D-FLOW type velocity treatment near boundaries for small coastal models (1) or not (0).")
    maxitverticalforestersal: int = Field(None, alias="maxitVerticalForesterSal", description=DEPRECATED_VARIABLE)
    maxitverticalforestertem: int = Field(None, alias="maxitVerticalForesterTem", description=DEPRECATED_VARIABLE)
    maxitverticalforester: int = Field(0, alias="maxitverticalforester", description="Forester iterations for all constituents (0: no vertical filter, > 0: max nr of iterations)")
    turbulencemodel: int = Field(3, alias="turbulenceModel", description="0=no, 1 = constant, 2 = algebraic, 3 = k-epsilon, 4 = k-tau.")
    turbulenceadvection: int = Field(3, alias="turbulenceAdvection", description="Turbulence advection (0=no, 3 = horizontal explicit vertical implicit).")
    anticreep: bool = Field(False, alias="antiCreep", description="Include anti-creep calculation (0: no, 1: yes).")
    barocponbnd: bool = Field(False, alias="barocPOnBnd", description="Use baroclinic pressure correction on open boundaries (1: yes, 0: no)")
    maxwaterleveldiff: float = Field(0.0, alias="maxWaterLevelDiff", description="Upper bound [m] on water level changes, (<= 0: no bounds). Run will abort when violated.")
    maxvelocitydiff: float = Field(0.0, alias="maxVelocityDiff", description="Upper bound [m/s] on velocity changes, (<= 0: no bounds). Run will abort when violated.")
    mintimestepbreak: float = Field(0.0, alias="minTimestepBreak", description="Smallest allowed timestep (in s), checked on a sliding average of several timesteps. Run will abort when violated.")
    epshu: float = Field(0.0001, alias="epsHu", description="Threshold water depth for wetting and drying [m].")
    fixedweirrelaxationcoef: float = Field(0.6, alias="fixedWeirRelaxationCoef", description="Fixed weir relaxation coefficient for computation of energy loss.")
    implicitdiffusion2d: bool = Field(False, alias="implicitDiffusion2D", description="Implicit diffusion in 2D (0: no, 1:yes).")
    vertadvtyptem: int = Field(6, alias="vertAdvTypTem", description="Vertical advection type for temperature (0: none, 4: Theta implicit, 6: higher order explicit, no Forester filter).")
    velmagnwarn: float = Field(0.0, alias="velMagnWarn", description="Warning level unitbrackets{m/s} on velocity magnitude (<= 0: no check).")
    transportautotimestepdiff: int = Field(0, alias="transportAutoTimestepDiff", description="Auto Timestepdiff in Transport, (0 : lim diff, no lim Dt, 1: no lim diff, lim Dt, 2: no lim diff, no lim Dt, 3: implicit (only 2D)).")
    sethorizontalbobsfor1d2d: bool = Field(False, alias="setHorizontalBobsFor1D2D", description="Bobs are set to 2D bedlevel, to prevent incorrect storage in sewer system (0: no, 1:yes).")
    diagnostictransport: bool = Field(False, alias="diagnosticTransport", description="No update of transport quantities, also known as diagnostic transport (0: no, 1: yes).")
    vertadvtypsal: int = Field(6, alias="vertAdvTypSal", description="Vertical advection type for salinity (0: none, 4: Theta implicit, 6: higher order explicit, no Forester filter).")
    zerozbndinflowadvection: int = Field(0, alias="zeroZBndInflowAdvection", description="Switch for advection at open boundary (0: Neumann, 1=zero at inflow, 2=zero at inflow and outflow).")
    pure1d: int = Field(0, alias="pure1D", description="Purely 1D advection (0: original advection using velocity vector, 1: pure 1D using flow volume vol1_f, 2: pure 1D using volume vol1)")
    testdryingflooding: int = Field(0, alias="testDryingFlooding", description="Drying flooding algorithm (0: D-Flow FM, 1: Delft3DFLOW, 2: Similar to 0, and volume limitation in the transport solver based on Epshu).")
    logsolverconvergence: bool = Field(False, alias="logSolverConvergence", description="Print time step, number of solver iterations and solver residual to diagnostic output (0: no, 1: yes).")
    fixedweirscheme1d2d: int = Field(0, alias="fixedWeirScheme1D2D", description="Fixed weir scheme for 1d2d links (0: same as fixedweirscheme, 1: lateral iterative fixed weir scheme).")
    horizontalmomentumfilter: bool = Field(False, alias="horizontalMomentumFilter", description="Filter for reduction of checkerboarding; 0=No, 1=yes.")
    maxnonlineariterations: int = Field(100, alias="maxNonLinearIterations", description="Maximal iterations in non-linear iteration loop before a time step reduction is applied")
    maxvelocity: float = Field(0.0, alias="maxVelocity", description="Upper bound [m/s] on velocity (<= 0: no bounds). Run will abort when violated.")
    waterlevelwarn: float = Field(0.0, alias="waterLevelWarn", description="Warning level [m AD] on water level (<= 0: no check).")
    tspinupturblogprof: float = Field(0.0, alias="tSpinUpTurbLogProf", description="Spin up time [s] when starting with a parabolic viscosity profile in whole model domain.")
    fixedweirtopfrictcoef: Optional[float] = Field(-999, alias="fixedWeirTopFrictCoef", description="Uniform friction coefficient of the groyne part of fixed weirs [the unit depends on frictiontype].")
    fixedweir1d2d_dx: float = Field(50.0, alias="fixedWeir1D2D_dx", description="Extra delta x for lateral 1d2d fixed weirs.")
    junction1d: int = Field(0, alias="junction1D", description="Advection at 1D junctions: (0: original 1D advection using velocity vector, 1 = same as along 1D channels using Pure1D=1).")
    fixedweirtopwidth: float = Field(3.0, alias="fixedWeirTopWidth", description="Uniform width of the groyne part of fixed weirs [m].")
    vertadvtypmom: int = Field(6, alias="vertAdvTypMom", description="Vertical advection type in momentum equation; 3: Upwind implicit, 6: centerbased upwind explicit.")
    checkerboardmonitor: bool = Field(False, alias="checkerboardMonitor", description="Flag for checkerboarding output on history file (only for sigma layers yet); 0=No, 1=yes.")
    velocitywarn: float = Field(0.0, alias="velocityWarn", description="Warning level [m/s] on normal velocity(<= 0: no check).")
    adveccorrection1d2d: int = Field(0, alias="advecCorrection1D2D", description="Advection correction of 1D2D link volume (0: regular advection, 1: link volume au*dx, 2: advection on 1D2D switched off.)")
    fixedweirtalud: float = Field(4.0, alias="fixedWeirTalud", description="Uniform talud slope of fixed weirs.")
    lateral_fixedweir_umin: float = Field(0.0, alias="lateral_fixedweir_umin", description="Minimal velocity threshold for weir losses in iterative lateral 1d2d weir coupling.")
    jasfer3d: bool = Field(False, alias="jasfer3D", description="Corrections for spherical coordinates (0: no, 1: yes).")


class VolumeTables(INIBasedModel):
    """
    The `[VolumeTables]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.volumetables`.

    All lowercased attributes match with the [VolumeTables] input as described in
    [UM Sec.A.1](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.1).
    """

    _header: Literal["VolumeTables"] = "VolumeTables"
    usevolumetables: bool = Field(False, alias="useVolumeTables", description="Use 1D volume tables (0: no, 1: yes).")
    increment: float = Field(0.2, alias="increment", description="The height increment for the volume tables [m].")
    usevolumetablefile: bool = Field(False, alias="useVolumeTableFile", description="Read and write the volume table from/to file (1: yes, 0= no).")


class Physics(INIBasedModel):
    """
    The `[Physics]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.physics`.

    All lowercased attributes match with the [Physics] input as described in
    [UM Sec.A.1](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.1).
    """

    _header: Literal["Physics"] = "Physics"
    uniffrictcoef: float = Field(0.023, alias="unifFrictCoef", description="Uniform friction coefficient (0: no friction).")
    uniffricttype: int = Field(1, alias="unifFrictType", description="Uniform friction type (0: Chezy, 1: Manning, 2: White-Colebrook, 3: idem, WAQUA style).")
    uniffrictcoef1d: float = Field(0.023, alias="unifFrictCoef1D", description="Uniform friction coefficient in 1D links (0: no friction).")
    uniffrictcoeflin: float = Field(0.0, alias="unifFrictCoefLin", description="Uniform linear friction coefficient (0: no friction).")
    vicouv: float = Field(0.1, alias="vicouv", description="Uniform horizontal eddy viscosity [m2/s].")
    dicouv: float = Field(0.1, alias="dicouv", description="Uniform horizontal eddy diffusivity [m2/s].")
    vicoww: float = Field(5e-05, alias="vicoww", description="Background vertical eddy viscosity [m2/s].")
    dicoww: float = Field(5e-05, alias="dicoww", description="Background vertical eddy diffusivity [m2/s].")
    vicwminb: float = Field(0.0, alias="vicwminb", description="Minimum viscosity in production and buoyancy term [m2/s].")
    xlozmidov: float = Field(0.0, alias="xlozmidov", description="Ozmidov length scale [m], default=0.0, no contribution of internal waves to vertical diffusion.")
    smagorinsky: float = Field(0.2, alias="smagorinsky", description="Add Smagorinsky horizontal turbulence: vicu = vicu + ( (Smagorinsky*dx)**2)*S.")
    elder: float = Field(0.0, alias="elder", description="Add Elder contribution: vicu = vicu + Elder*kappa*ustar*H/6); e.g. 1.0.")
    irov: int = Field(0, alias="irov", description="Wall friction, 0=free slip, 1 = partial slip using wall_ks.")
    wall_ks: float = Field(0.0, alias="wall_ks", description="Nikuradse roughness [m] for side walls, wall_z0=wall_ks/30.")
    rhomean: float = Field(1000, alias="rhomean", description="Average water density [kg/m3].")
    idensform: int = Field(2, alias="idensform", description="Density calulation (0: uniform, 1: Eckart, 2: Unesco, 3=Unesco83, 13=3+pressure).")
    ag: float = Field(9.81, alias="ag", description="Gravitational acceleration [m/s2].")
    tidalforcing: bool = Field(False, alias="tidalForcing", description="Tidal forcing, if jsferic=1 (0: no, 1: yes).")
    itcap: Optional[float] = Field(0.0, alias="ITcap", description="Upper limit on internal tides dissipation (W/m^2)")
    doodsonstart: float = Field(55.565, alias="doodsonStart", description="Doodson start time for tidal forcing [s].")
    doodsonstop: float = Field(375.575, alias="doodsonStop", description="Doodson stop time for tidal forcing [s].")
    doodsoneps: float = Field(0.0, alias="doodsonEps", description="Doodson tolerance level for tidal forcing [s].")
    villemontecd1: float = Field(1.0, alias="villemonteCD1", description="Calibration coefficient for Villemonte. Default = 1.0.")
    villemontecd2: float = Field(10.0, alias="villemonteCD2", description="Calibration coefficient for Villemonte. Default = 10.0.")
    salinity: bool = Field(False, alias="salinity", description="Include salinity, (0: no, 1: yes).")
    initialsalinity: float = Field(0.0, alias="initialSalinity", description="Initial salinity concentration [ppt].")
    sal0abovezlev: float = Field(-999.0, alias="sal0AboveZLev", description="Salinity 0 above level [m].")
    deltasalinity: float = Field(-999.0, alias="deltaSalinity", description="uniform initial salinity [ppt].")
    backgroundsalinity: float = Field(30.0, alias="backgroundSalinity", description="Background salinity for eqn. of state if salinity not computed [psu].")
    temperature: int = Field(0, alias="temperature", description="Include temperature (0: no, 1: only transport, 3: excess model of D3D, 5: composite (ocean) model).")
    initialtemperature: float = Field(6.0, alias="initialTemperature", description="Initial temperature [◦C].")
    backgroundwatertemperature: float = Field(6.0, alias="backgroundWaterTemperature", description="Background water temperature for eqn. of state if temperature not computed [◦C].")
    secchidepth: float = Field(2.0, alias="secchiDepth", description="Water clarity parameter [m].")
    stanton: float = Field(0.0013, alias="stanton", description="Coefficient for convective heat flux ( ), if negative, then Cd wind is used.")
    dalton: float = Field(0.0013, alias="dalton", description="Coefficient for evaporative heat flux ( ), if negative, then Cd wind is used.")
    tempmax: float = Field(-999.0, alias="tempMax", description="Limit the temperature to max value [°C]")
    tempmin: float = Field(0.0, alias="tempMin", description="Limit the temperature to min value [°C]")
    salinitydependentfreezingpoint: bool = Field(
        False, alias="salinityDependentFreezingPoint"
    , description="Enable salinity-dependent freezing point (0 = no, 1 = yes). tempMin should be below 0 degrees Celsius.")
    salimax: float = Field(-999.0, alias="saliMax", description="Limit for salinity to max value [ppt]")
    salimin: float = Field(0.0, alias="saliMin", description="Limit for salinity to min value [ppt]")
    heat_eachstep: bool = Field(False, alias="heat_eachStep", description="'1=heat each timestep, 0=heat each usertimestep")
    nudgetimeuni: float = Field(3600.0, alias="nudgeTimeUni", description="Uniform nudge relaxation time [s]")
    iniwithnudge: int = Field(0, alias="iniWithNudge", description="Initialize salinity and temperature with nudge variables (0: no, 1: yes, 2: only initialize, no nudging)")
    secondaryflow: bool = Field(False, alias="secondaryFlow", description="Secondary flow (0: no, 1: yes).")
    betaspiral: float = Field(0.0, alias="betaSpiral", description="Weight factor of the spiral flow intensity on flow dispersion stresses (0d0 = disabled).")


class Sediment(INIBasedModel):
    """The `[Sediment]` section in an MDU file."""

    _header: Literal["Sediment"] = "Sediment"
    sedimentmodelnr: Optional[int] = Field(0, alias="Sedimentmodelnr", description="Sediment model nr, (0=no, 1=Krone, 2=SvR2007, 3=E-H, 4=MorphologyModule).")
    morfile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="MorFile", description="Morphology settings file (*.mor)")
    sedfile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="SedFile", description="Sediment characteristics file (*.sed)")


class Wind(INIBasedModel):
    """
    The `[Wind]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.wind`.

    All lowercased attributes match with the [Wind] input as described in
    [UM Sec.A.1](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.1).
    """

    _header: Literal["Wind"] = "Wind"
    icdtyp: int = Field(2, alias="iCdTyp", description="Wind drag coefficient type (1: Const, 2: Smith&Banke (2 pts), 3: S&B (3 pts), 4: Charnock 1955, 5: Hwang 2005, 6: Wuest 2005, 7: Hersbach 2010 (2 pts), 8: 4+viscous).")
    cdbreakpoints: List[float] = Field([0.00063, 0.00723], alias="CdBreakpoints", description="Wind drag breakpoints, e.g. 0.00063 0.00723.")
    windspeedbreakpoints: List[float] = Field(
        [0.0, 100.0], alias="windSpeedBreakpoints"
    , description="Wind speed breakpoints [m/s], e.g. 0.0 100.0.")
    rhoair: float = Field(1.2, alias="rhoAir", description="Air density [kg/m3].")
    relativewind: float = Field(0.0, alias="relativeWind", description="Wind speed [kg/m3] relative to top-layer water speed*relativewind (0d0=no relative wind, 1d0=using full top layer speed).")
    windpartialdry: bool = Field(True, alias="windPartialDry", description="Reduce windstress on water if link partially dry, only for bedlevtyp=3, 0=no, 1=yes (default).")
    pavbnd: float = Field(0.0, alias="pavBnd", description="Average air pressure on open boundaries [N/m2], only applied if value > 0.")
    pavini: float = Field(0.0, alias="pavIni", description="Initial air pressure [N/m2], only applied if value > 0.")
    computedairdensity: bool = Field(False, alias="computedAirdensity", description="Compute air density yes/no (), 1/0, default 0.")
    rhowaterinwindstress: int = Field(0, alias="rhoWaterInWindStress", description="Water density used in computation of wind stress (0: space and "
            "time constant value specified via keyword Rhomean, 1: space and "
            "time varying local (surface) density of model)")
    stresstowind: bool = Field(False, alias="stressToWind", description="Switch between Wind speed (=0) and wind stress (=1) approach for wind forcing.")

    @classmethod
    def list_delimiter(cls) -> str:
        return " "

    @field_validator(
        "cdbreakpoints",
        "windspeedbreakpoints",
        mode="before",
    )
    @classmethod
    def split_field_values(cls, v, info: ValidationInfo):
        return cls.split_string_on_delimiter(v, info)


class Waves(INIBasedModel):
    """
    The `[Waves]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.waves`.

    All lowercased attributes match with the [Waves] input as described in
    [UM Sec.A.1](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.1).
    """

    _header: Literal["Waves"] = "Waves"
    wavemodelnr: int = Field(3, alias="waveModelNr", description="Wave model nr. (0: none, 1: fetch/depth limited hurdlestive, 2: Young-Verhagen, 3: SWAN, 5: uniform, 6: SWAN-NetCDF")
    rouwav: str = Field("FR84", alias="rouWav", description="Friction model for wave induced shear stress: FR84 (default) or: MS90, HT91, GM79, DS88, BK67, CJ85, OY88, VR04.")
    gammax: float = Field(0.5, alias="gammaX", description="Maximum wave height/water depth ratio")


class Time(INIBasedModel):
    """
    The `[Time]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.time`.

    All lowercased attributes match with the [Time] input as described in
    [UM Sec.A.1](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.1).
    """

    _header: Literal["Time"] = "Time"
    refdate: int = Field(20200101, alias="refDate", description="Reference date [yyyymmdd].")  # TODO Convert to datetime
    tzone: float = Field(0.0, alias="tZone", description="Data Sources in GMT are interrogated with time in minutes since refdat-Tzone*60 [min].")
    tunit: str = Field("S", alias="tUnit", description="Time units in MDU [D, H, M or S].")  # DHMS
    dtuser: float = Field(300.0, alias="dtUser", description="User timestep in seconds [s] (interval for external forcing update & his/map output).")
    dtnodal: float = Field(21600.0, alias="dtNodal", description="Time interval [s] for updating nodal factors in astronomical boundary conditions.")
    dtmax: float = Field(30.0, alias="dtMax", description="Max timestep in seconds [s].")
    dtinit: float = Field(1.0, alias="dtInit", description="Initial timestep in seconds [s].")
    autotimestep: Optional[int] = Field(1, alias="autoTimestep", description="0 = no, 1 = 2D (hor. out), 3=3D (hor. out), 5 = 3D (hor. inout + ver. inout), smallest dt")
    autotimestepnostruct: bool = Field(False, alias="autoTimestepNoStruct", description="Exclude structure links (and neighbours) from time step limitation (0 = no, 1 = yes).")
    autotimestepnoqout: bool = Field(True, alias="autoTimestepNoQout", description="Exclude negative qin terms from time step limitation (0 = no, 1 = yes).")
    tstart: float = Field(0.0, alias="tStart", description="Start time w.r.t. RefDate [TUnit].")
    tstop: float = Field(86400.0, alias="tStop", description="Stop time w.r.t. RefDate [TUnit].")
    startdatetime: Optional[str] = Field("", alias="startDateTime", description="Computation Startdatetime (yyyymmddhhmmss), when specified, overrides tStart")
    stopdatetime: Optional[str] = Field("", alias="stopDateTime", description="Computation Stopdatetime  (yyyymmddhhmmss), when specified, overrides tStop")
    updateroughnessinterval: float = Field(86400.0, alias="updateRoughnessInterval", description="Update interval for time dependent roughness parameters [s].")
    dtfacmax: float = Field(1.1, alias="Dtfacmax", description="Max timestep increase factor in successive time steps.")

    @field_validator("startdatetime", "stopdatetime", mode="before")
    @classmethod
    def _validate_datetime(cls, value, field):
        return validate_datetime_string(value, field)


class Restart(INIBasedModel):
    """
    The `[Restart]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.restart`.

    All lowercased attributes match with the [Restart] input as described in
    [UM Sec.A.1](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.1).
    """

    _header: Literal["Restart"] = "Restart"
    restartfile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="restartFile", description="Restart file, only from netCDF-file, hence: either *_rst.nc or *_map.nc.")
    restartdatetime: Optional[str] = Field("", alias="restartDateTime", description="Restart time [YYYYMMDDHHMMSS], only relevant in case of restart from *_map.nc.")

    @field_validator("restartdatetime", mode="before")
    @classmethod
    def _validate_datetime(cls, value, field):
        return validate_datetime_string(value, field)


class ExternalForcing(INIBasedModel):
    """
    The `[External Forcing]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.external_forcing`.

    All lowercased attributes match with the [External Forcing] input as described in
    [UM Sec.A.1](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.1).
    """

    _header: Literal["External Forcing"] = "External Forcing"
    extforcefile: Optional[Union[ExtOldModel, DiskOnlyFileModel]] = Field(
        None, alias="extForceFile"
    , description="Old format for external forcings file *.ext, link with tim/cmp-format boundary conditions specification.")
    extforcefilenew: Optional[Union[ExtModel, DiskOnlyFileModel]] = Field(
        None, alias="extForceFileNew"
    , description="New format for external forcings file *.ext, link with bcformat boundary conditions specification.")
    rainfall: Optional[bool] = Field(None, alias="rainfall", description="Include rainfall, (0=no, 1=yes).")
    qext: Optional[bool] = Field(None, alias="qExt", description="Include user Qin/out, externally provided, (0=no, 1=yes).")
    evaporation: Optional[bool] = Field(None, alias="evaporation", description="Include evaporation in water balance, (0=no, 1=yes).")
    windext: Optional[int] = Field(None, alias="windExt", description="Include wind, externally provided, (0=no, 1=reserved for EC, 2=yes).")

    def is_intermediate_link(self) -> bool:
        return True

    @field_validator("extforcefile", "extforcefilenew", mode="before")
    @classmethod
    def _validate_ext_force_file(cls, value, info: ValidationInfo):
        return PathToDictionaryConverter.convert(cls, value, info)


class Hydrology(INIBasedModel):
    """
    The `[Hydrology]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.hydrology`.

    All lowercased attributes match with the [Hydrology] input as described in
    [UM Sec.A.1](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.1).
    """

    _header: Literal["Hydrology"] = "Hydrology"
    interceptionmodel: bool = Field(False, alias="interceptionModel", description="Interception model (0: none, 1: on, via layer thickness).")


class Trachytopes(INIBasedModel):
    """
    The `[Trachytopes]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.trachytopes`.

    All lowercased attributes match with the [Trachytopes] input as described in
    [UM Sec.A.1](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.1).
    """

    _header: Literal["Trachytopes"] = "Trachytopes"
    trtrou: str = Field("N", alias="trtRou", description="Flag for trachytopes (Y=on, N=off).")  # TODO bool
    trtdef: Annotated[Path | None, WrapValidator(_preserve_empty_string)] = Field(
        "", alias="trtDef"
    , description="File (*.ttd) including trachytope definitions.")
    trtl: Annotated[Path | None, WrapValidator(_preserve_empty_string)] = Field(
        "", alias="trtL"
    , description="File (*.arl) including distribution of trachytope definitions.")
    dttrt: float = Field(60.0, alias="dtTrt", description="Interval for updating of bottom roughness due to trachytopes in seconds [s].")
    trtmxr: int | None = Field(8, alias="trtMxR", description="Maximum recursion level for composite trachytope definitions")


ObsFile = Annotated[
    Union[XYNModel, ObservationPointModel, DiskOnlyFileModel],
    BeforeValidator(load_point),
]
ObsCrsFile = Annotated[
    Union[PolyFile, ObservationCrossSectionModel, DiskOnlyFileModel],
    BeforeValidator(load_crs),
]
MbaFile = Annotated[
    MassBalanceAreaModel | DiskOnlyFileModel,
    BeforeValidator(load_mba),
]
DryPointsFile = Annotated[
    Union[XYZModel, PolyFile, DiskOnlyFileModel], BeforeValidator(load_dry)
]
ParticlesFile = Annotated[
    Union[XYZModel, DiskOnlyFileModel], BeforeValidator(load_particles)
]


class Output(INIBasedModel):
    """
    The `[Output]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.output`.

    All lowercased attributes match with the [Output] input as described in
    [UM Sec.A.1](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.1).
    """

    _header: Literal["Output"] = "Output"
    wrishp_crs: bool = Field(False, alias="wrishp_crs", description="Writing cross sections to shape file (0=no, 1=yes).")
    wrishp_weir: bool = Field(False, alias="wrishp_weir", description="Writing weirs to shape file (0=no, 1=yes).")
    wrishp_gate: bool = Field(False, alias="wrishp_gate", description="Writing gates to shape file (0=no, 1=yes).")
    wrishp_fxw: bool = Field(False, alias="wrishp_fxw", description="Writing fixed weirs to shape file (0=no, 1=yes).")
    wrishp_thd: bool = Field(False, alias="wrishp_thd", description="Writing thin dams to shape file (0=no, 1=yes).")
    wrishp_obs: bool = Field(False, alias="wrishp_obs", description="Writing observation points to shape file (0=no, 1=yes).")
    wrishp_emb: bool = Field(False, alias="wrishp_emb", description="Writing embankments file (0=no, 1=yes).")
    wrishp_dryarea: bool = Field(False, alias="wrishp_dryArea", description="Writing dry areas to shape file (0=no, 1=yes).")
    wrishp_src: bool = Field(False, alias="wrishp_src", description="Writing sources and sinks to shape file (0=no, 1=yes).")
    wrishp_pump: bool = Field(False, alias="wrishp_pump", description="Writing pumps to shape file (0=no, 1=yes).")
    outputdir: Annotated[Path | None, WrapValidator(_preserve_empty_string)] = Field(
        "", alias="outputDir"
    , description="Output directory of map-, his-, rst-, dat- and timingsfiles, default: DFM_OUTPUT_<modelname>. Set to . for no dir/current dir.")
    waqoutputdir: Annotated[Path | None, WrapValidator(_preserve_empty_string)] = Field(
        "", alias="waqOutputDir"
    , description="Output directory of Water Quality files.")
    flowgeomfile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="flowGeomFile", description="*_flowgeom.nc Flow geometry file in netCDF format.")
    obsfile: list[ObsFile] | None = Field(None, alias="obsFile", description="Space separated list of files, containing information about observation points.")
    crsfile: list[ObsCrsFile] | None = Field(None, alias="crsFile", description="Space separated list of files, containing information about observation cross sections.")
    mbafile: list[MbaFile] | None = Field(None, alias="mbaFile", description="Space separated list of files, containing information about mass balance areas.")
    mbainterval: list[float] | None = Field(None, alias="mbaInterval", description="Mass balance area output interval [s]. Must be a multiple of DtUser.")
    foufile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="fouFile", description="Fourier analysis input file *.fou")
    fouupdatestep: int = Field(0, alias="fouUpdateStep", description="Fourier update step type: 0=every user time step, 1=every computational timestep, 2=same as history output.")
    hisfile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="hisFile", description="*_his.nc History file in netCDF format.")
    hisinterval: list[float] = Field([300.0], alias="hisInterval", description="History output, given as 'interval' 'start period' 'end period' [s].")
    xlsinterval: list[float] = Field([0.0], alias="xlsInterval", description="Interval between XLS history [s].")
    mapfile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="mapFile", description="*_map.nc Map file in netCDF format.")
    mapinterval: list[float] = Field([1200.0], alias="mapInterval", description="Map file output, given as 'interval' 'start period' 'end period' [s].")
    rstinterval: list[float] = Field([0.0], alias="rstInterval", description="Restart file output, given as 'interval' 'start period' 'end period' [s].")
    mapformat: int = Field(4, alias="mapFormat", description="Map file format, 1: NetCDF, 4: NetCDF-UGRID.")
    ncformat: int = Field(3, alias="ncFormat", description="Format for all NetCDF output files (3: classic, 4: NetCDF4+HDF5).")
    ncnounlimited: bool = Field(False, alias="ncNoUnlimited", description="Write full-length time-dimension instead of unlimited dimension (1: yes, 0: no). (Might require NcFormat=4.)")
    ncnoforcedflush: bool = Field(False, alias="ncNoForcedFlush", description="Do not force flushing of map-like files every output timestep (1: yes, 0: no).")
    ncwritelatlon: bool = Field(False, alias="ncWriteLatLon", description="Write extra lat-lon coordinates for all projected coordinate variables in each NetCDF file (for CF-compliancy) (1: yes, 0: no).")

    # his file
    wrihis_balance: bool = Field(True, alias="wrihis_balance", description="Write mass balance totals to his file, (1: yes, 0: no).")
    wrihis_sourcesink: bool = Field(True, alias="wrihis_sourceSink", description="Write sources-sinks statistics to his file, (1: yes, 0: no).")
    wrihis_structure_gen: bool = Field(True, alias="wrihis_structure_gen", description="Write general structure parameters to his file, (1: yes, 0: no).")
    wrihis_structure_dam: bool = Field(True, alias="wrihis_structure_dam", description="Write dam parameters to his file, (1: yes, 0: no).")
    wrihis_structure_pump: bool = Field(True, alias="wrihis_structure_pump", description="Write pump parameters to his file, (1: yes, 0: no).")
    wrihis_structure_gate: bool = Field(True, alias="wrihis_structure_gate", description="Write gate parameters to his file, (1: yes, 0: no).")
    wrihis_structure_weir: bool = Field(True, alias="wrihis_structure_weir", description="Write weir parameters to his file, (1: yes, 0: no).")
    wrihis_structure_orifice: bool = Field(True, alias="wrihis_structure_orifice", description="Write orifice parameters to his file, (1: yes, 0: no).")
    wrihis_structure_bridge: bool = Field(True, alias="wrihis_structure_bridge", description="Write bridge parameters to his file, (1: yes, 0: no).")
    wrihis_structure_culvert: bool = Field(True, alias="wrihis_structure_culvert", description="Write culvert parameters to his file, (1: yes, 0: no).")
    wrihis_structure_longculvert: bool = Field(
        True, alias="wrihis_structure_longCulvert"
    , description="Write long culvert parameters to his file, (1: yes, 0: no).")
    wrihis_structure_dambreak: bool = Field(True, alias="wrihis_structure_damBreak", description="Write dam break parameters to his file, (1: yes, 0: no).")
    wrihis_structure_uniweir: bool = Field(True, alias="wrihis_structure_uniWeir", description="Write universal weir parameters to his file, (1: yes, 0: no).")
    wrihis_structure_compound: bool = Field(True, alias="wrihis_structure_compound", description="Write compound structure parameters to his file, (1: yes, 0: no).")
    wrihis_turbulence: bool = Field(True, alias="wrihis_turbulence", description="Write k, eps and vicww to his file (1: yes, 0: no)'")
    wrihis_wind: bool = Field(True, alias="wrihis_wind", description="Write wind velocities to his file (1: yes, 0: no)'")
    wrihis_airdensity: bool = Field(False, alias="wrihis_airdensity", description="Write air density to his file (1: yes, 0: no).")
    wrihis_rain: bool = Field(True, alias="wrihis_rain", description="Write precipitation to his file (1: yes, 0: no)'")
    wrihis_infiltration: bool = Field(True, alias="wrihis_infiltration", description="Write infiltration to his file (1: yes, 0: no)'")
    wrihis_temperature: bool = Field(True, alias="wrihis_temperature", description="Write temperature to his file (1: yes, 0: no)'")
    wrihis_waves: bool = Field(True, alias="wrihis_waves", description="Write wave data to his file (1: yes, 0: no)'")
    wrihis_heat_fluxes: bool = Field(True, alias="wrihis_heat_fluxes", description="Write heat fluxes to his file (1: yes, 0: no)'")
    wrihis_salinity: bool = Field(True, alias="wrihis_salinity", description="Write salinity to his file (1: yes, 0: no)'")
    wrihis_density: bool = Field(True, alias="wrihis_density", description="Write density to his file (1: yes, 0: no)'")
    wrihis_waterlevel_s1: bool = Field(True, alias="wrihis_waterlevel_s1", description="Write water level to his file (1: yes, 0: no)'")
    wrihis_bedlevel: bool = Field(True, alias="wrihis_bedlevel", description="Write bed level to his file (1: yes, 0: no)'")
    wrihis_waterdepth: bool = Field(False, alias="wrihis_waterdepth", description="Write water depth to his file (1: yes, 0: no)'")
    wrihis_velocity_vector: bool = Field(True, alias="wrihis_velocity_vector", description="Write velocity vectors to his file (1: yes, 0: no)'")
    wrihis_upward_velocity_component: bool = Field(
        False, alias="wrihis_upward_velocity_component"
    , description="Write upward velocity to his file (1: yes, 0: no)'")
    wrihis_velocity: bool = Field(False, alias="wrihis_velocity", description="Write velocity magnitude in observation point to his file, (1: yes, 0: no).")
    wrihis_discharge: bool = Field(False, alias="wrihis_discharge", description="Write discharge magnitude in observation point to his file, (1: yes, 0: no).")
    wrihis_sediment: bool = Field(True, alias="wrihis_sediment", description="Write sediment transport to his file (1: yes, 0: no)'")
    wrihis_constituents: bool = Field(True, alias="wrihis_constituents", description="Write tracers to his file (1: yes, 0: no)'")
    wrihis_zcor: bool = Field(True, alias="wrihis_zcor", description="Write vertical coordinates to his file (1: yes, 0: no)'")
    wrihis_lateral: bool = Field(True, alias="wrihis_lateral", description="Write lateral data to his file, (1: yes, 0: no).")
    wrihis_taucurrent: bool = Field(True, alias="wrihis_taucurrent", description="Write mean bed shear stress to his file (1: yes, 0: no)'")

    # Map file
    wrimap_waterlevel_s0: bool = Field(True, alias="wrimap_waterLevel_s0", description="Write water levels at old time level to map file, (1: yes, 0: no).")
    wrimap_waterlevel_s1: bool = Field(True, alias="wrimap_waterLevel_s1", description="Write water levels at new time level to map file, (1: yes, 0: no).")
    wrimap_evaporation: bool = Field(False, alias="wrimap_evaporation", description="Write evaporation to map file, (1: yes, 0: no).")
    wrimap_waterdepth: bool = Field(True, alias="wrimap_waterdepth", description="Write water depths to map file (1: yes, 0: no).")
    wrimap_velocity_component_u0: bool = Field(
        True, alias="wrimap_velocity_component_u0"
    , description="Write velocities at old time level to map file, (1: yes, 0: no).")
    wrimap_velocity_component_u1: bool = Field(
        True, alias="wrimap_velocity_component_u1"
    , description="Write velocities at new time level to map file, (1: yes, 0: no).")
    wrimap_velocity_vector: bool = Field(True, alias="wrimap_velocity_vector", description="Write cell-center velocity vectors to map file, (1: yes, 0: no).")
    wrimap_velocity_magnitude: bool = Field(True, alias="wrimap_velocity_magnitude", description="Write cell-center velocity vector magnitude to map file (1: yes, 0: no).")
    wrimap_upward_velocity_component: bool = Field(
        False, alias="wrimap_upward_velocity_component"
    , description="Write upward velocity component to map file, (1: yes, 0: no).")
    wrimap_density_rho: bool = Field(True, alias="wrimap_density_rho", description="Write density to map file, (1: yes, 0: no).")
    wrimap_horizontal_viscosity_viu: bool = Field(
        True, alias="wrimap_horizontal_viscosity_viu"
    , description="Write horizontal viscosity to map file, (1: yes, 0: no).")
    wrimap_horizontal_diffusivity_diu: bool = Field(
        True, alias="wrimap_horizontal_diffusivity_diu"
    , description="Write horizontal diffusivity to map file, (1: yes, 0: no).")
    wrimap_flow_flux_q1: bool = Field(True, alias="wrimap_flow_flux_q1", description="Write fluxes to map file, (1: yes, 0: no).")
    wrimap_spiral_flow: bool = Field(True, alias="wrimap_spiral_flow", description="Write spiral flow to map file, (1: yes, 0: no).")
    wrimap_numlimdt: bool = Field(True, alias="wrimap_numLimdt", description="Write numlimdt to map file, (1: yes, 0: no).")
    wrimap_taucurrent: bool = Field(True, alias="wrimap_tauCurrent", description="Write bottom friction to map file, (1: yes, 0: no).")
    wrimap_chezy: bool = Field(True, alias="wrimap_chezy", description="Write chezy values to map file, (1: yes, 0: no).")
    wrimap_turbulence: bool = Field(True, alias="wrimap_turbulence", description="Write turbulence to map file, (1: yes, 0: no).")
    wrimap_rain: bool = Field(False, alias="wrimap_rain", description="Write rainfall rate to map file, (1: yes, 0: no).")
    wrimap_wind: bool = Field(True, alias="wrimap_wind", description="Write winds to map file, (1: yes, 0: no).")
    wrimap_windstress: bool = Field(False, alias="wrimap_windstress", description="Write wind stress to map file (1: yes, 0: no).")
    wrimap_airdensity: bool = Field(False, alias="wrimap_airdensity", description="Write air density to map file, (1:yes, 0:no).")
    wrimap_calibration: bool = Field(True, alias="wrimap_calibration", description="Write roughness calibration factors to map file.")
    wrimap_salinity: bool = Field(True, alias="wrimap_salinity", description="Write salinity to map file.")
    wrimap_temperature: bool = Field(True, alias="wrimap_temperature", description="Write temperature to map file.")
    writek_cdwind: bool = Field(False, alias="writek_CdWind", description="Write wind friction coefficients to tek file (1: yes, 0: no).")
    wrimap_heat_fluxes: bool = Field(False, alias="wrimap_heat_fluxes", description="Write heat fluxes to map file, (1: yes, 0: no).")
    wrimap_wet_waterdepth_threshold: float = Field(
        2e-5, alias="wrimap_wet_waterDepth_threshold"
    , description="Waterdepth threshold above which a grid point counts as 'wet'. Defaults to 0.2·Epshu. It is used for Wrimap_time_water_on_ground, Wrimap_waterdepth_on_ground and Wrimap_volume_on_ground.")
    wrimap_time_water_on_ground: bool = Field(
        False, alias="wrimap_time_water_on_ground"
    , description="Write cumulative time when water is above ground level (only for 1D nodes) to map file, (1: yes, 0: no).")
    wrimap_freeboard: bool = Field(False, alias="wrimap_freeboard", description="Write freeboard (only for 1D nodes) to map file, (1: yes, 0: no).")
    wrimap_waterdepth_on_ground: bool = Field(
        False, alias="wrimap_waterDepth_on_ground"
    , description="Write waterdepth that is above ground level to map file (only for 1D nodes) (1: yes, 0: no).")
    wrimap_volume_on_ground: bool = Field(False, alias="wrimap_volume_on_ground", description="Write volume that is above ground level to map file (only for 1D nodes) (1: yes, 0: no).")
    wrimap_total_net_inflow_1d2d: bool = Field(
        False, alias="wrimap_total_net_inflow_1d2d"
    , description="Write current total 1D2D net inflow (discharge) and cumulative total 1D2D net inflow (volume) to map file (only for 1D nodes) (1:yes, 0:no).")
    wrimap_total_net_inflow_lateral: bool = Field(
        False, alias="wrimap_total_net_inflow_lateral"
    , description="Write current total lateral net inflow (discharge) and cumulative total lateral net inflow (volume) to map file (only for 1D nodes) (1:yes, 0:no).")
    wrimap_water_level_gradient: bool = Field(
        False, alias="wrimap_water_level_gradient"
    , description="Write water level gradient to map file (only for 1D links) (1:yes, 0:no).")
    wrimap_tidal_potential: bool = Field(True, alias="wrimap_tidal_potential", description="Write tidal potential to map file (1: yes, 0: no)")
    wrimap_sal_potential: bool = Field(True, alias="wrimap_SAL_potential", description="Write self attraction and loading potential to map file (1: yes, 0: no)")
    wrimap_internal_tides_dissipation: bool = Field(
        True, alias="wrimap_internal_tides_dissipation"
    , description="Write internal tides dissipation to map file (1: yes, 0: no)")
    wrimap_flow_analysis: bool = Field(False, alias="wrimap_flow_analysis", description="Write flow analysis data to the map file (1:yes, 0:no).")
    mapoutputtimevector: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(
        default_factory=lambda: DiskOnlyFileModel(None), alias="mapOutputTimeVector"
    , description="File (.mpt) containing fixed map output times (s) w.r.t. RefDate.")
    fullgridoutput: bool = Field(False, alias="fullGridOutput", description="Full grid output mode for layer positions (0: compact, 1: full time-varying grid layer data).")
    eulervelocities: bool = Field(False, alias="eulerVelocities", description="Write Eulerian velocities, (1: yes, 0: no).")
    classmapfile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="classMapFile", description="Name of class map file.")
    waterlevelclasses: list[float] = Field([0.0], alias="waterLevelClasses", description="Series of values between which water level classes are computed.")
    waterdepthclasses: list[float] = Field([0.0], alias="waterDepthClasses", description="Series of values between which water depth classes are computed.")
    classmapinterval: list[float] = Field([0.0], alias="classMapInterval", description="Interval [s] between class map file outputs.")
    waqinterval: list[float] = Field([0.0], alias="waqInterval", description="Interval [s] between DELWAQ file outputs.")
    statsinterval: list[float] = Field([-60.0], alias="statsInterval", description="Interval [s] between screen step outputs in seconds simulation time, if negative in seconds wall clock time.")
    timingsinterval: list[float] = Field([0.0], alias="timingsInterval", description="Timings output interval TimingsInterval.")
    richardsononoutput: bool = Field(False, alias="richardsonOnOutput", description="Write Richardson number, (1: yes, 0: no).")
    wrimap_every_dt: bool = Field(False, alias="wrimap_every_dt", description="Write output to map file every computational timestep, between start and stop time from MapInterval, (1: yes, 0: no).")
    wrimap_input_roughness: bool = Field(False, alias="wrimap_input_roughness", description="Write chezy input roughness on flow links to map file, (1: yes, 0: no).")
    wrimap_flowarea_au: bool = Field(False, alias="wrimap_flowarea_au", description="Write flow areas au to map file (1: yes, 0: no).")
    wrimap_flow_flux_q1_main: bool = Field(False, alias="wrimap_flow_flux_q1_main", description="Write flow flux in main channel to map file (1: yes, 0: no).")
    wrishp_genstruc: bool = Field(False, alias="wrishp_genstruc", description="Writing general structures to shape file (0=no, 1=yes).")
    wrimap_qin: bool = Field(False, alias="wrimap_qin", description="Write sum of all influxes to map file (1: yes, 0: no).")
    wrimap_dtcell: bool = Field(False, alias="wrimap_dtcell", description="Write time step per cell based on CFL (1: yes, 0: no).")
    wrimap_velocity_vectorq: bool = Field(False, alias="wrimap_velocity_vectorq", description="Write cell-center velocity vectors (discharge-based) to map file (1: yes, 0: no).")
    wrimap_bnd: bool = Field(False, alias="wrimap_bnd", description="Write boundary points to map file (1: yes, 0: no).")
    wrishp_dambreak: bool = Field(False, alias="wrishp_dambreak", description="Writing dambreaks to shape file (0=no, 1=yes).")
    wrimap_waterdepth_hu: bool = Field(False, alias="wrimap_waterdepth_hu", description="Write water depths on u-points to map file (1: yes, 0: no).")
    ncmapdataprecision: Literal["single", "double"] = Field(
        "double", alias="ncMapDataPrecision"
    , description="Precision for NetCDF data in map files (double or single).")
    nchisdataprecision: Literal["single", "double"] = Field(
        "double", alias="ncHisDataPrecision"
    , description="Precision for NetCDF data in his files (double or single).")
    wrimap_interception: bool = Field(False, alias="wrimap_interception", description="Write interception to map file (1: yes, 0: no).")
    wrimap_volume1: bool = Field(False, alias="wrimap_volume1", description="Write volumes to map file (1: yes, 0: no).")
    wrimap_ancillary_variables: bool = Field(False, alias="wrimap_ancillary_variables", description="Write ancillary variables attributes to map file (1: yes, 0: no).")
    wrimap_chezy_on_flow_links: bool = Field(False, alias="wrimap_chezy_on_flow_links", description="Write chezy roughness on flow links to map file, (1: yes, 0: no)")
    writepart_domain: bool = Field(True, alias="writepart_domain", description="Write partition domain info. for postprocessing (0: no, 1: yes).")
    velocitydirectionclassesinterval: float = Field(
        0.0, alias="VelocityDirectionClassesInterval"
    , description="Class map's step size of class values for velocity direction.")
    velocitymagnitudeclasses: list[float] = Field(
        [0.0], alias="VelocityMagnitudeClasses"
    , description="Class map's list of class values for velocity magnitudes.")

    @field_validator(
        "waterlevelclasses",
        "waterdepthclasses",
        "crsfile",
        "obsfile",
        "mbafile",
        "hisinterval",
        "xlsinterval",
        "mapinterval",
        "rstinterval",
        "mbainterval",
        "classmapinterval",
        "waqinterval",
        "statsinterval",
        "timingsinterval",
        "velocitymagnitudeclasses",
        mode="before",
    )
    @classmethod
    def split_string_to_list(cls, value, info: ValidationInfo):
        return cls.split_string_on_delimiter(value, info)

    def is_intermediate_link(self) -> bool:
        return True


class Geometry(INIBasedModel):
    """
    The `[Geometry]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.geometry`.

    All lowercased attributes match with the [Geometry] input as described in
    [UM Sec.A.1](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.1).
    """

    _header: Literal["Geometry"] = "Geometry"
    netfile: Optional[Union[NetworkModel, DiskOnlyFileModel]] = Field(
        default_factory=NetworkModel, alias="netFile"
    , description="The net file <*_net.nc>")
    drypointsfile: Optional[List[DryPointsFile]] = Field(
        None, alias="dryPointsFile"
    , description="Dry points file <*.xyz>, third column dummy z values, or polygon file <*.pol>.")  # TODO Fix, this will always try XYZ first, alias="]")
    structurefile: Optional[List[Union[StructureModel, DiskOnlyFileModel]]] = Field(
        None, alias="structureFile", json_schema_extra={"delimiter": ";"}
    , description="File <*.ini> containing list of hydraulic structures.")
    inifieldfile: Optional[IniFieldModel] = Field(None, alias="iniFieldFile", description="Initial and parameter field file <*.ini>.")
    waterlevinifile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="waterLevIniFile", description="Initial water levels sample file <*.xyz>.")
    landboundaryfile: Optional[List[DiskOnlyFileModel]] = Field(
        None, alias="landBoundaryFile"
    , description="Only for plotting.")
    thindamfile: Optional[List[Union[PolyFile, DiskOnlyFileModel]]] = Field(
        None, alias="thinDamFile"
    , description="<*_thd.pli>, Polyline(s) for tracing thin dams.")
    fixedweirfile: Optional[List[Union[PolyFile, DiskOnlyFileModel]]] = Field(
        None, alias="fixedWeirFile"
    , description="<*_fxw.pliz>, Polyline(s) x, y, z, z = fixed weir top levels (formerly fixed weir).")
    pillarfile: Optional[List[Union[PolyFile, DiskOnlyFileModel]]] = Field(
        None, alias="pillarFile"
    , description="<*_pillar.pliz>, Polyline file containing four colums with x, y, diameter and Cd coefficient for bridge pillars.")
    usecaching: bool = Field(True, alias="useCaching", description="Use caching for geometrical/network-related items (0: no, 1: yes) (section C.19).")
    vertplizfile: Optional[Union[PolyFile, DiskOnlyFileModel]] = Field(
        None, alias="vertPlizFile"
    , description="<*_vlay.pliz>), = pliz with x, y, Z, first Z = nr of layers, second Z = laytyp.")
    frictfile: Optional[List[Union[FrictionModel, DiskOnlyFileModel]]] = Field(
        None, alias="frictFile", json_schema_extra={"delimiter": ";"}
    , description="Location of the files with roughness data for 1D.")
    crossdeffile: Optional[Union[CrossDefModel, DiskOnlyFileModel]] = Field(
        None, alias="crossDefFile"
    , description="Cross section definitions for all cross section shapes.")
    crosslocfile: Optional[Union[CrossLocModel, DiskOnlyFileModel]] = Field(
        None, alias="crossLocFile"
    , description="Location definitions of the cross sections on a 1D network.")
    storagenodefile: Optional[Union[StorageNodeModel, DiskOnlyFileModel]] = Field(
        None, alias="storageNodeFile"
    , description="File containing the specification of storage nodes and/or manholes to add extra storage to 1D models.")
    oned2dlinkfile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="1d2dLinkFile", description="File containing the custom parameterization of 1D-2D links.")
    proflocfile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="profLocFile", description="<*_proflocation.xyz>) x, y, z, z = profile refnumber.")
    profdeffile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="profDefFile", description="<*_profdefinition.def>) definition for all profile nrs.")
    profdefxyzfile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="profDefXyzFile", description="<*_profdefinition.def>) definition for all profile nrs.")
    partitionfile: Optional[Union[PolyFile, DiskOnlyFileModel]] = Field(
        None, alias="partitionFile"
    , description="<*_part.pol>, polyline(s) x, y.")
    uniformwidth1d: float = Field(2.0, alias="uniformWidth1D", description="Uniform width for channel profiles not specified by profloc")
    dxwuimin2d: float = Field(0.0, alias="dxWuiMin2D", description="Smallest fraction dx/wu , set dx > Dxwuimin2D*wu")
    waterlevini: float = Field(0.0, alias="waterLevIni", description="Initial water level.")
    bedlevuni: float = Field(-5.0, alias="bedLevUni", description="Uniform bed level [m], (only if bedlevtype>=3), used at missing z values in netfile.")
    bedslope: float = Field(0.0, alias="bedSlope", description="Bed slope inclination, sets zk = bedlevuni + x*bedslope ans sets zbndz = xbndz*bedslope.")
    bedlevtype: int = Field(3, alias="bedLevType", description="1: at cell center (tiles xz,yz,bl,bob=max(bl)), 2: at face (tiles xu,yu,blu,bob=blu), 3: at face (using mean node values), 4: at face (using min node values), 5: at face (using max node values), 6: with bl based on node values.")
    blmeanbelow: float = Field(-999.0, alias="blMeanBelow", description="if not -999d0, below this level [m] the cell centre bedlevel is the mean of surrouding netnodes.")
    blminabove: float = Field(-999.0, alias="blMinAbove", description="if not -999d0, above this level [m] the cell centre bedlevel is the min of surrouding netnodes.")
    anglat: float = Field(0.0, alias="angLat", description="Angle of latitude S-N [deg], 0=no Coriolis.")
    anglon: float = Field(0.0, alias="angLon", description="Angle of longitude E-W [deg], 0=Greenwich Mean Time.")
    conveyance2d: int = Field(-1, alias="conveyance2D", description="-1:R=HU, 0:R=H, 1:R=A/P, 2:K=analytic-1D conv, 3:K=analytic-2D conv.")
    nonlin1d: int = Field(1, alias="nonlin1D", description="Non-linear 1D volumes, applicable for models with closed cross sections. 1=treat closed sections as partially open by using a Preissmann slot, 2=Nested Newton approach, 3=Partial Nested Newton approach.")
    nonlin2d: int = Field(0, alias="nonlin2D", description="Non-linear 2D volumes, only i.c.m. ibedlevtype = 3 and Conveyance2D>=1.")
    sillheightmin: float = Field(0.0, alias="sillHeightMin", description="Fixed weir only active if both ground heights are larger than this value [m].")
    makeorthocenters: bool = Field(False, alias="makeOrthoCenters", description="(1: yes, 0: no) switch from circumcentres to orthocentres in geominit.")
    dcenterinside: float = Field(1.0, alias="dCenterInside", description="limit cell center; 1.0:in cell <-> 0.0:on c/g.")
    bamin: float = Field(1e-06, alias="baMin", description="Minimum grid cell area [m2], i.c.m. cutcells.")
    openboundarytolerance: float = Field(3.0, alias="openBoundaryTolerance", description="Search tolerance factor between boundary polyline and grid cells. [Unit: in cell size units (i.e., not meters)].")
    renumberflownodes: bool = Field(True, alias="renumberFlowNodes", description="Renumber the flow nodes (1: yes, 0: no).")
    kmx: int = Field(0, alias="kmx", description="Number of vertical layers.")
    layertype: int = Field(1, alias="layerType", description="1= sigma-layers, 2 = z-layers, 3 = use VertplizFile.")
    numtopsig: int = Field(0, alias="numTopSig", description="Number of sigma-layers on top of z-layers.")
    numtopsiguniform: bool = Field(True, alias="numTopSigUniform", description="Spatially constant number of sigma layers above z-layers in a z-sigma model (1: yes, 0: no, spatially varying)")
    sigmagrowthfactor: float = Field(1.0, alias="sigmaGrowthFactor", description="layer thickness growth factor from bed up.")
    dztop: Optional[float] = Field(-999, alias="dzTop", description="Z-layer thickness of layers above level Dztopuniabovez")
    floorlevtoplay: Optional[float] = Field(-999, alias="floorLevTopLay", description="Floor level of top layer")
    dztopuniabovez: Optional[float] = Field(-999, alias="dzTopUniAboveZ", description="Above this level layers will have uniform dzTop, below we use sigmaGrowthFactor")
    keepzlayeringatbed: int = Field(2, alias="keepZLayeringAtBed", description="0:possibly very thin layer at bed, 1:bedlayerthickness == zlayerthickness, 2=equal thickness first two layers")
    dxdoubleat1dendnodes: bool = Field(True, alias="dxDoubleAt1DEndNodes", description="Whether a 1D grid cell at the end of a network has to be extended with 0.5Δx.")
    changevelocityatstructures: bool = Field(False, alias="changeVelocityAtStructures", description="Ignore structure dimensions for the velocity at hydraulic structures, when calculating the surrounding cell centered flow velocities.")
    changestructuredimensions: bool = Field(True, alias="changeStructureDimensions", description="Change the structure dimensions in case these are inconsistent with the channel dimensions.")
    gridenclosurefile: Optional[Union[PolyFile, DiskOnlyFileModel]] = Field(
        None, alias="gridEnclosureFile"
    , description="Enclosure file <*.pol> to clip outer parts from the grid.")
    allowbndatbifurcation: bool = Field(False, alias="allowBndAtBifurcation", description="Allow 1d boundary node when connectin branch leads to bifurcation (1: yes, 0: no).")
    slotw1d: float = Field(0.001, alias="slotw1D", description="Minimum slotwidth 1D [m].")
    slotw2d: float = Field(0.001, alias="slotw2D", description="Minimum slotwidth 2D [m].")
    uniformheight1droofgutterpipes: float = Field(
        0.1, alias="uniformHeight1DRoofGutterPipes"
    , description="Uniform height for roof gutter pipes [m].")
    dxmin1d: float = Field(0.001, alias="dxmin1D", description="Minimum 1D link length [m].")
    uniformtyp1dstreetinlets: int = Field(-2, alias="uniformTyp1DStreetInlets", description="Uniform cross section type for street inlets (1: circle, 2: rectangle, -2: closed rectangle).")
    stretchtype: int = Field(-1, alias="stretchType", description="Stretching type for non-uniform layers, 1=user defined, 2=exponential, otherwise=uniform.")
    zlaybot: float = Field(-999.0, alias="zlayBot", description="if specified, first z-layer starts from zlaybot [ ], if not, it starts from the lowest bed point.")
    zlaytop: float = Field(-999.0, alias="zlayTop", description="if specified, highest z-layer ends at zlaytop [ ], if not, it ends at the initial water level.")
    uniformheight1d: float = Field(3.0, alias="uniformHeight1D", description="Uniform height for 1D profiles and 1d2d internal links [m].")
    roofsfile: Optional[Union[PolyFile, DiskOnlyFileModel]] = Field(
        None, alias="roofsFile"
    , description="Polyline file <*_roof.pliz>, containing roofgutter heights x, y, z level.")
    gulliesfile: Optional[Union[PolyFile, DiskOnlyFileModel]] = Field(
        None, alias="gulliesFile"
    , description="Polyline file <*_gul.pliz>, containing lowest bed level along talweg x, y, z level.")
    uniformwidth1dstreetinlets: float = Field(0.2, alias="uniformWidth1DStreetInlets", description="Uniform width for street inlets [m].")
    uniformheight1dstreetinlets: float = Field(0.1, alias="uniformHeight1DStreetInlets", description="Uniform height for street inlets [m]")
    uniformtyp1droofgutterpipes: int = Field(-2, alias="uniformTyp1DRoofGutterPipes", description="Uniform cross section type for type roof gutter pipes (1: circle, 2: rectangle, -2: closed rectangle).")
    uniformwidth1droofgutterpipes: float = Field(
        0.1, alias="uniformWidth1DRoofGutterPipes"
    , description="Uniform width for roof gutter pipes [m].")

    @field_validator("*", mode="before")
    @classmethod
    def parse_file_model_paths(cls, value, info: ValidationInfo):
        return PathToDictionaryConverter.convert(cls, value, info)

    @field_validator(
        "frictfile",
        "structurefile",
        "drypointsfile",
        "landboundaryfile",
        "thindamfile",
        "fixedweirfile",
        "pillarfile",
        mode="before",
    )
    @classmethod
    def split_on_delimiter(cls, value, info: ValidationInfo):
        return cls.split_string_on_delimiter(value, info)

    def is_intermediate_link(self) -> bool:
        return True


class Calibration(INIBasedModel):
    """
    The `[Calibration]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.calibration`.

    All lowercased attributes match with the [Calibration] input as described in
    [UM Sec.A.3](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.3).
    """

    _header: Literal["Calibration"] = "Calibration"
    usecalibration: bool = Field(False, alias="UseCalibration", description="Activate calibration factor friction multiplier (0: no, 1: yes).")
    definitionfile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="DefinitionFile", description="File (*.cld) containing calibration definitions.")
    areafile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="AreaFile", description="File (*.cll) containing area distribution of calibration definitions.")


class InfiltrationMethod(IntEnum):
    """Enum class containing the valid values for the Infiltrationmodel attribute.

    Contains valid values for the Infiltrationmodel attribute in the
    [GroundWater][hydrolib.core.dflowfm.mdu.models.GroundWater] class.
    """

    NoInfiltration = 0
    InterceptionLayer = 1
    ConstantInfiltrationCapacity = 2
    ModelUnsaturatedSaturated = 3
    Horton = 4


class GroundWater(INIBasedModel):
    """
    The `[Grw]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.grw`.

    All lowercased attributes match with the [Grw] input as described in
    [UM Sec.A.3](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.3).
    """

    _header: Literal["Grw"] = "Grw"

    groundwater: Optional[bool] = Field(False, alias="GroundWater", description="0=No (horizontal) groundwater flow, 1=With groundwater flow")
    infiltrationmodel: Optional[InfiltrationMethod] = Field(
        InfiltrationMethod.NoInfiltration, alias="Infiltrationmodel"
    , description="Infiltration method (0: No infiltration, 1: Interception layer, 2: Constant infiltration capacity, 3: model unsaturated/saturated (with grw), 4: Horton).")
    hinterceptionlayer: Optional[float] = Field(0.0, alias="Hinterceptionlayer", description="Intercept this amount of rain (m)")
    unifinfiltrationcapacity: Optional[float] = Field(
        0.0, alias="UnifInfiltrationCapacity"
    , description="Uniform maximum infiltration capacity [m/s].")
    conductivity: Optional[float] = Field(0.0, alias="Conductivity", description="Non-dimensionless K conductivity   saturated (m/s), Q = K*A*i (m3/s)")
    h_aquiferuni: Optional[float] = Field(20.0, alias="h_aquiferuni", description="bgrw = bl - h_aquiferuni (m), if negative, bgrw = bgrwuni.")
    bgrwuni: Optional[float] = Field(-999, alias="bgrwuni", description="uniform level of impervious layer, only used if h_aquiferuni is negative.")
    h_unsatini: Optional[float] = Field(0.2, alias="h_unsatini", description="initial level groundwater is bedlevel - h_unsatini (m), if negative, sgrw = sgrwini.")
    sgrwini: Optional[float] = Field(-999, alias="sgrwini", description="Initial groundwater level, if h_unsatini < 0.")


class _ProcessFluxIntegrationMeta(DeprecatedEnumMeta):
    deprecation_message = (
        "`ProcessFluxIntegration` is deprecated and will be removed in 2.0.0. The "
        "`[Processes] ProcessFluxIntegration` keyword is obsolete in D-Flow FM (process "
        "fluxes integration is always done by WAQ) and is no longer part of the "
        "`Processes` model."
    )


class ProcessFluxIntegration(IntEnum, metaclass=_ProcessFluxIntegrationMeta):
    """Enum class containing the valid values for the ProcessFluxIntegration attribute.

    Deprecated: the `[Processes] ProcessFluxIntegration` keyword is obsolete in D-Flow FM
    and is no longer a field of the [Processes][hydrolib.core.dflowfm.mdu.models.Processes]
    class. This enum only remains so that existing imports keep working; using it emits a
    `DeprecationWarning` and it will be removed in 2.0.0.
    """

    WAQ = 1
    DFlowFM = 2


class Processes(INIBasedModel):
    """
    The `[Processes]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.processes`.

    All lowercased attributes match with the [Processes] input as described in
    [UM Sec.A.3](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.3).
    """

    _header: Literal["Processes"] = "Processes"

    substancefile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="SubstanceFile", description="Substance file name.")
    additionalhistoryoutputfile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(
        default_factory=lambda: DiskOnlyFileModel(None),
        alias="AdditionalHistoryOutputFile",
     description="Extra history output filename.")
    statisticsfile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(default_factory=lambda: DiskOnlyFileModel(None), alias="StatisticsFile", description="Statistics definition file.")
    thetavertical: Optional[float] = Field(0.0, alias="ThetaVertical", description="Theta value for vertical transport of water quality substances [-].")
    dtprocesses: Optional[float] = Field(0.0, alias="DtProcesses", description="Waq processes time step [s]. Must be a multiple of DtUser. If DtProcesses is negative, water quality processes are calculated with every hydrodynamic time step.")
    volumedrythreshold: Optional[float] = Field(1e-3, alias="VolumeDryThreshold", description="Volume [m3] below which segments are marked as dry.")
    depthdrythreshold: Optional[float] = Field(1e-3, alias="DepthDryThreshold", description="Water depth [m] below which segments are marked as dry.")


class ParticlesThreeDType(IntEnum):
    """Enum class containing the valid values for the 3Dtype attribute.

    Contains valid values for the 3Dtype attribute in the `Particles` class.
    """

    DepthAveraged = 0
    FreeSurface = 1


class Particles(INIBasedModel):
    """
    The `[Particles]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.particles`.

    All lowercased attributes match with the [Particles] input as described in
    [UM Sec.A.3](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.3).
    """

    _header: Literal["Particles"] = "Particles"

    particlesfile: Optional[ParticlesFile] = Field(None, alias="ParticlesFile", description="Initial particle locations file (*.xyz).")
    particlesreleasefile: Annotated[
        DiskOnlyFileModel, BeforeValidator(set_default_disk_only_file_model)
    ] = Field(
        default_factory=lambda: DiskOnlyFileModel(None), alias="ParticlesReleaseFile"
    , description="Particles release file (*.tim, 4 column).")
    addtracer: Optional[bool] = Field(False, alias="AddTracer", description="Add tracer or not (0: no, 1: yes).")
    starttime: Optional[float] = Field(0.0, alias="StartTime", description="Start time (if > 0) [s]")
    timestep: Optional[float] = Field(0.0, alias="TimeStep", description="Time step (if > 0) or every computational time step [s].")
    threedtype: Optional[ParticlesThreeDType] = Field(
        ParticlesThreeDType.DepthAveraged, alias="3Dtype"
    , description="3D velocity type (0: depth averaged velocities, 1: free surface/top layer velocities).")


class VegetationModelNr(IntEnum):
    """Enum class containing the valid values for the VegetationModelNr attribute.

    Contains valid values for the VegetationModelNr attribute in the
    [Vegetation][hydrolib.core.dflowfm.mdu.models.Vegetation] class.
    """

    No = 0
    BaptistDFM = 1


class Vegetation(INIBasedModel):
    """
    The `[Veg]` section in an MDU file.

    This model is typically referenced under [FMModel][hydrolib.core.dflowfm.mdu.models.FMModel]`.veg`.

    All lowercased attributes match with the [Veg] input as described in
    [UM Sec.A.3](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#section.A.3).
    """

    _header: Literal["Veg"] = "Veg"

    vegetationmodelnr: Optional[VegetationModelNr] = Field(
        VegetationModelNr.No, alias="Vegetationmodelnr"
    , description="Vegetation model nr, (0: no, 1: Baptist DFM).")
    clveg: Optional[float] = Field(0.8, alias="Clveg", description="Stem distance factor [-].")
    cdveg: Optional[float] = Field(0.7, alias="Cdveg", description="Stem Cd coefficient [-].")
    cbveg: Optional[float] = Field(0.0, alias="Cbveg", description="Stem stiffness coefficient [-].")
    rhoveg: Optional[float] = Field(0.0, alias="Rhoveg", description="Stem Rho, if > 0, bouyant stick procedure [kg/m3].")
    stemheightstd: Optional[float] = Field(0.0, alias="Stemheightstd", description="Stem height standard deviation fraction, e.g. 0.1 [-].")
    densvegminbap: Optional[float] = Field(0.0, alias="Densvegminbap", description="Minimum vegetation density in Baptist formula. Only in 2D. [1/m2].")


class FMModel(INIModel):
    """
    The overall FM model that contains the contents of the toplevel MDU file.

    All lowercased attributes match with the supported "[section]"s as described in
    [UM Sec.A](https://content.oss.deltares.nl/delft3dfm1d2d/D-Flow_FM_User_Manual_1D2D.pdf#appendix.A).

    Each of these class attributes refers to an underlying model class for that particular section.
    """

    general: General = Field(default_factory=General)
    geometry: Geometry = Field(default_factory=Geometry)
    volumetables: VolumeTables = Field(default_factory=VolumeTables)
    numerics: Numerics = Field(default_factory=Numerics)
    physics: Physics = Field(default_factory=Physics)
    sediment: Sediment = Field(default_factory=Sediment)
    wind: Wind = Field(default_factory=Wind)
    waves: Optional[Waves] = None
    time: Time = Field(default_factory=Time)
    restart: Restart = Field(default_factory=Restart)
    external_forcing: ExternalForcing = Field(default_factory=ExternalForcing)
    hydrology: Hydrology = Field(default_factory=Hydrology)
    trachytopes: Trachytopes = Field(default_factory=Trachytopes)
    output: Output = Field(default_factory=Output)
    calibration: Optional[Calibration] = Field(None)
    grw: Optional[GroundWater] = Field(None)
    processes: Optional[Processes] = Field(None)
    particles: Optional[Particles] = Field(None)
    veg: Optional[Vegetation] = Field(None)

    serializer_config: INISerializerConfig = INISerializerConfig(
        skip_empty_properties=False
    )

    @classmethod
    def _ext(cls) -> str:
        return ".mdu"

    @classmethod
    def _filename(cls) -> str:
        return "fm"

    @FileModel._relative_mode.getter
    def _relative_mode(self) -> ResolveRelativeMode:
        # This method overrides the _relative_mode property of the FileModel:
        # The FMModel has a "special" feature which determines how relative filepaths
        # should be resolved. When the field "pathsRelativeToParent" is set to False
        # all relative paths should be resolved in respect to the parent directory of
        # the mdu file. As such we need to explicitly set the resolve mode to ToAnchor
        # when this attribute is set.

        if not hasattr(self, "general") or self.general is None:
            return ResolveRelativeMode.ToParent

        if self.general.pathsrelativetoparent:
            return ResolveRelativeMode.ToParent
        else:
            return ResolveRelativeMode.ToAnchor

    @classmethod
    def _get_relative_mode_from_data(cls, data: Dict[str, Any]) -> ResolveRelativeMode:
        """Gets the ResolveRelativeMode of this FileModel based on the provided data.

        The ResolveRelativeMode of the FMModel is determined by the
        'pathsRelativeToParent' property of the 'General' category.

        Args:
            data (Dict[str, Any]):
                The unvalidated/parsed data which is fed to the pydantic base model,
                used to determine the ResolveRelativeMode.

        Returns:
            ResolveRelativeMode: The ResolveRelativeMode of this FileModel
        """
        if not (general := data.get("general", None)):
            return ResolveRelativeMode.ToParent
        if not (relative_to_parent := general.get("pathsrelativetoparent", None)):
            return ResolveRelativeMode.ToParent

        if relative_to_parent == "0":
            return ResolveRelativeMode.ToAnchor
        else:
            return ResolveRelativeMode.ToParent
