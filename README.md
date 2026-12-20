# MikeysHookLabModules — independent development seed

Initial Merlin FieldKit source is exported from HookLab's merged MFK01A commit.
The host remains the admission, SDK, signature and activation authority. This
seed does not switch the distribution repository, remove any host sources,
change a signing key or qualify a stable release. The other production modules
will be transferred separately after the initial compatibility route passes.

SEP02B consumes the published HookLab SDK 1.0.0 (ABI 1, hook API 102).
The independently reviewed `sdk-lock.json` pins the release archive, exact
host commit/tree, and input inventory. The archive is obtained automatically
over HTTPS and verified against this committed lock, not a downloaded lock.
For offline use, set `HOOKLAB_SDK_ARCHIVE` to an existing archive; the same
verification applies. No host repository checkout or host Java source is used.
The original `host-lock.json` is retained as historical SEP01 provenance only.

Run `python3 -B tools/check.py test` with Python 3 and Java 17+. The SDK JAR is
compile-only; the JVM testkit JAR and policy metadata only support synthetic
qualification. Hosted CI runs the same real Merlin fixture and builds unsigned
DEX against SDK 37.0 / D8 36.0.0. Only module-owned classes enter the DEX; its
receipt records SDK archive and lock identities. The outputs are not installable
or release qualified. Signing, real ART and manager integration remain SEP03
acceptance gates. Native Devtool retains the existing source-check command job.

The original HookLab history is preserved. The seed lock records the original
module-source hashes (the Python fixture's host-root imports are redirected).
Do not treat the snapshot as permission to delete fallback implementations.

## ObtainX (SEP04 candidate)

The independent ObtainX pack includes the exact reviewed Neo Store 1.3.3/1304
and Droid-ify 0.7.8/780 migration sources, with additional revocation checks
for queued work and explicit preview dispatch. Both hooks remain individually
scoped. No automatic import or installation is added.

`python3 -B tools/check.py test --module obtainx` runs its local source/SDK
fixtures. Hosted CI builds and independently verifies a separate
`obtainx-unsigned-<run>-<attempt>` artifact. The artifact cannot be installed
or signed by this repository; HookLab still owns signing, ART, manager
acceptance and guarded fallback retirement. A successful candidate build is
not authorization to switch off existing built-ins.

## ChatGPT (SEP05 independent candidate)

The reviewed runtime projection and audited personal UI provider/resources
are derived from host `6353592d770f7ac2762edda45880f752f66fb577`.
The reviewed SDK lock advances to published 1.1.0; API 102 and ABI 1 are
unchanged. Historical 1.0.x archives retain their original strict member
inventory. Prior host external-source locks remain immutable.

Run `python3 -B tools/check.py test --module chatgpt`. CI compiles the
exported `ModuleUiProvider.java` interface against Android 37.0 and the
binary SDK, then builds independent runtime and UI DEX with D8 36.0.0.
The API, platform and SDK classes are compile-only and cannot be included
in either payload. The source-bound v3 unsigned receipt binds both DEX
files, resources, manifest and SDK identities. The existing host-owned
configuration editor, opt-in scope and reviewed Termux execution boundaries
are unchanged. Only real approved Modules evidence is sufficient for a host
cutover; no signing key, automatic activation, or release claim is made here.
