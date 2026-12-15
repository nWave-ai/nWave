"""The generic field kinds: the checks any step's field needs, as pure functions over the declared field and a raw value.

A kind returns the accepted value, or a FieldRefusal value that carries the parts of the refusal. The kinds build no
refusal text and read no environment, clock, process or file system; a caller renders the words. The package imports no
other repository package and not the workflow-mode package: a declared field satisfies KindSpec structurally.
"""
