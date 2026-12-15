"""The flow pack adapters: a pack folder read through the read-file port, handed to the pure reader of nwcore.domain.flow.

A composition root builds a FlowPackSource with the port it chooses and the registries it registers. Constructing the source reads
nothing; only load reads, and it reads the one entry file of the folder.
"""
