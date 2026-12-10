"""The check kinds: pure decide functions over declared parameters and a subject, returning a Decision or a Finding.

A kind holds its parameter type and one decide function. A kind imports no outer package, reads no clock, process, file
or environment, and builds no refusal sentence: a Finding carries kind, subject and details, and a caller renders the words.
"""
