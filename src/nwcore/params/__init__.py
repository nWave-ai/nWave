"""The params projection: one declared step as its usage, its accepted names, its admission declaration and its corrected
invocation, all from one declaration.

A shadow: no production module calls it yet. It imports the nwcore mode, admission and result packages only.
"""

from nwcore.params.parameter import Parameter
from nwcore.params.parameter_form import ParameterForm
from nwcore.params.project import params
from nwcore.params.step_params import StepParams


__all__ = ["Parameter", "ParameterForm", "StepParams", "params"]
