"""The entry checks that the public functions of the lane call before any use of an argument.

This sub-package holds checks, not lane decisions: the matrix of the lane covers the public functions of the modules
directly in nwcore.lane, and each of these checks is exercised through them. Only path_check imports pathlib.
"""
