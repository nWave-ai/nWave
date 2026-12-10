"""The shared git port: the one place that starts git, the values it returns, and the failure text both tools print.

The package imports no nwdes, nwwork, nwexpress or nwuiexpress module. The process is started only by invoke; the
environment, the encoding and the limit are arguments of the caller, never read from the process.
"""
