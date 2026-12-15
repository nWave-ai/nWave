"""The git path of the private folder of a checkout, the one name the delivery tool asks git for with rev-parse --git-path.

The core adapters take the name from their caller and name no tool word themselves; every caller of the checkout reads
passes this constant, so the name has one owner.
"""

from __future__ import annotations

from typing import Final


PRIVATE_GIT_PATH: Final = "nwdes"
