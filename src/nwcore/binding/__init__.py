"""The template binder: the one engine that fills a template's declared placeholders."""

from nwcore.binding.bind import bind
from nwcore.binding.syntax import Syntax
from nwcore.binding.template import Template


__all__ = ["Syntax", "Template", "bind"]
