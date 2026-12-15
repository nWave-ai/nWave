"""The outcome of reading a plugin manifest: the accepted reading or the refused one, each in its own file."""

from nwexpress.domain.accepted_manifest import AcceptedManifest
from nwexpress.domain.refused_manifest import RefusedManifest


ManifestReading = AcceptedManifest | RefusedManifest
