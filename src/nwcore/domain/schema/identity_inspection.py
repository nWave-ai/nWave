"""The path of an inspected part and the paths refused inside it, so an identity under a refused path stays unknown."""

from dataclasses import dataclass


@dataclass(frozen=True)
class IdentityInspection:
    path: str
    invalid_paths: tuple[str, ...]

    def child(self, suffix):
        return IdentityInspection(self.path + suffix, self.invalid_paths)

    def unavailable(self):
        return bool(self.invalid_paths) and any(
            path == self.path
            or path.startswith(self.path + ".")
            or path.startswith(self.path + "[")
            for path in self.invalid_paths
        )
