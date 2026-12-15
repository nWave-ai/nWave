"""The defects of creating a lane on a volume the storage rule refuses.

Decided by nwcore's storage rule, the one every lane tool applies to its own lanes. The caller says whether the lane is
created (`creates`): a lane that already exists is not created again, so nothing is checked for it. A settings file that
cannot be used is already a defect of the observation.
"""

from nwcore.domain.arguments.checks import exact, refused_by_value
from nwcore.domain.lane.problem import problem
from nwcore.domain.lane.produced import produced
from nwcore.domain.storage.policy import StoragePolicy
from nwcore.lane.open.admission import storage_refusal
from nwcore.lane.open.refusal_kind import RefusalKind
from nwcore.lane.open.storage_facts import StorageFacts
from nwcore.result.defect import Defect


@refused_by_value
def storage_defects(observed: dict, creates: bool) -> tuple[Defect, ...]:
    values = exact(observed, dict, "storage_defects", "observed")
    if not exact(creates, bool, "storage_defects", "creates"):
        return ()
    policy = values.get("storage_policy")
    volume = values.get("storage")
    if (
        not isinstance(policy, StoragePolicy)
        or not isinstance(volume, StorageFacts)
        or not produced(values, "free_bytes")
    ):
        return ()
    refusal = storage_refusal(volume, policy, lambda: values["free_bytes"])
    if refusal is None:
        return ()
    return (_storage_defect(refusal),)


def _storage_defect(refusal) -> Defect:
    facts = dict(refusal.facts)
    if refusal.kind is RefusalKind.STORAGE_RAM_BACKED:
        return problem(
            "StorageRamBacked",
            str(facts["target"]),
            f"The folder would be on a {facts['fstype']} file system that holds no lasting bytes.",
            "Create the lane on a disk-backed volume, or change storage.forbidden_filesystems in .nwave/config.json, then rerun the lane command.",
        )
    return problem(
        "StorageSpaceLow",
        str(facts["target"]),
        f"The volume holds {facts['free_bytes']} bytes free, below the minimum of {facts['min_free_gib']} GiB.",
        "Free space on the volume, or lower storage.min_free_gib in .nwave/config.json, then rerun the lane command.",
    )
