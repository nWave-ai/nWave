"""The template engine: a declared template, its values and its appendices give the bound prompt text.

Its one production caller is the nwexpress prompt module, which declares the prompt's inputs and appendices and calls
render. It imports the nwcore binding and result packages only.
"""

from nwcore.template.declare import declare
from nwcore.template.hole import Hole
from nwcore.template.hole_class import HoleClass
from nwcore.template.render import render
from nwcore.template.template_decl import TemplateDecl


__all__ = ["Hole", "HoleClass", "TemplateDecl", "declare", "render"]
