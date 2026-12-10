"""The receipt of a publication: its value, its document layout and codec, and the pure comparisons a later run makes.

Pure: no module here reads or writes a file. The bytes reach disk through the receipt store port, and the names a document
takes come from a ReceiptLayout the composition root supplies.
"""
