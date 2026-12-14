"""What the host platform can do for files and locks: a value decided from facts that the adapters read.

The decision is pure. An adapter reads the facilities of the running host into a PlatformFacts value and asks PlatformCapability
for what they allow; no adapter decides a platform question by itself, so the choice of the strongest safe way lives in one place.
"""
