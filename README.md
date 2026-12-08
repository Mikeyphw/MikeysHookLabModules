# MikeysHookLabModules — independent development seed

Initial Merlin FieldKit source is exported from HookLab's merged MFK01A commit.
The host remains the admission, SDK, signature and activation authority. This
seed does not switch the distribution repository, remove any host sources,
change a signing key or qualify a stable release. The other production modules
will be transferred separately after the initial compatibility route passes.

`host-lock.json` pins the exact framework commit, tree and dependency file
hashes. The fixture driver uses the real HookLab transaction implementation
from that checkout; production DEX contains only module classes. Keep the host
checkout separate, clean, at the locked commit (default path is the sibling
`MikeysHookLab-sdk`, or set `HOOKLAB_SDK_ROOT` explicitly). The host checkout
must have the canonical origin. No Android APK or private signing key is needed
for local tests.

Run `python3 -B tools/check.py test` with Python 3 and Java 17+. The hosted CI
runs the same tests and builds unsigned DEX against SDK 37.0 / D8 36.0.0;
unsigned artifacts are not installable or release qualified. The signing and
real ART integration are subsequent migration gates, not silently skipped
acceptance. Native Devtool exposes a source-check command job through
`.devtool.toml`; bind the actual CI workflow identity once the new repository
exists. Never publish using the old repository's signing credentials here
until the reviewed distribution cutover is complete.

The original HookLab history is preserved. The seed lock records the original
module-source hashes (the Python fixture's host-root imports are redirected).
Do not treat the snapshot as permission to delete fallback implementations.
