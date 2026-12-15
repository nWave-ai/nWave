"""The review decisions of a delivery: pure functions over bounded current facts, with no clock, file or process.

A tool derives the facts from its own store on each call and passes them in; the decisions return a value the tool
turns into a record or a refusal. Each module holds one decision and the values it returns.
"""
