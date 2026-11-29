# macOS and audio projects

Specialized rules and procedures, moved here unchanged in meaning from the general policy and procedures (policy revision 5). They apply
beside the [policy](policy.md), and only where they fit.

## Contents
- [Audition builds and plug-in bundles](#audition-builds-and-plug-in-bundles)
- [Shared audio dependencies and assets](#shared-audio-dependencies-and-assets)
- [Restic backups of bulk data](#restic-backups-of-bulk-data)
- [APFS clones and recoverable space](#apfs-clones-and-recoverable-space)
- [macOS details](#macos-details)

## Audition builds and plug-in bundles

- The preserved folder of an audio project is `<project>/auditions/<name>/`, excluded from git through `.git/info/exclude`. Never audition, approve or
  cite a plug-in straight from a build directory.
- Copy audition, approved and document-cited bundles there. For each, record the executable's SHA-256, a whole-bundle digest, build time, codesign
  status, source commit (verified or inferred), external inputs and citing documents. Back up `auditions/` independently and verify the restore.
- A plug-in bundle is preserved only when its **whole tree** matches, not just the main binary. A copy installed by a host or an installer often differs in
  permission bits even when every byte is equal: that is not a preserved copy of the build output.
- Rebuilding never reproduces a cited plug-in binary: JUCE embeds timestamps, and unversioned assets change. Keep the bundle.
- Typical build directories under the owner's limit: `build/` (Release), `build-debug/` and one sanitizer or experiment directory; one-off
  `build-<experiment>` directories are removed once their results are written up and their cited binaries are in `auditions/`.
- Before deleting a build tree, every bundle in it that holds a binary has a whole-bundle twin in the preserved set.

## Shared audio dependencies and assets

- Shared pinned dependencies (one checkout per JUCE commit, eurorack, Rack SDK) are referenced by path and never patched in place.
- External build inputs that a committed manifest names by hash (3D assets, impulse responses, models; Blender exports named by asset manifests) are kept in
  a versioned, content-addressed store, `assets/<sha256>/<name>`, before any build that uses them is cited.

## Restic backups of bulk data

Restic is the approved mechanism for bulk local-only evidence (simulation outputs, recordings, archives of preserved
builds) on the owner's external disk. Repositories are encrypted, compressed and deduplicated.

```bash
export RESTIC_REPOSITORY=/Volumes/<disk>/restic
export RESTIC_PASSWORD_COMMAND='security find-generic-password -w -s restic-<disk>'   # password lives in the keychain or password manager
restic init                                   # once; repository format v2 compresses by default
restic backup --tag <project> <paths...>      # frozen trees: back up as they are, never compress in place first
restic snapshots --tag <project>
restic check --read-data-subset=10%           # routine; use --read-data after the first backup of a project
restic restore latest --tag <project> --target "$SCRATCH/restore" --include <one representative path>
```

Then compare the restored subset with the original, as in [restore verification](procedures.md#restore-verification).
- Do not exclude anything an integrity manifest hashes.
- Never store the password in a repository, a script or shell history.
- **Verification** of a Restic backup: `restic check --read-data` (or `--read-data-subset` for routine runs), plus a restore of a representative subset to a
  scratch folder, compared as above.

## APFS clones and recoverable space

- **Clones share blocks.** `cp -c`, `clonefile` and some copy APIs clone on APFS. Deleting one clone frees nothing
  until every clone sharing those blocks is deleted.
- **Detect clones** with `getattrlist(2)`, using `ATTR_CMNEXT_CLONEID` and the `FSOPT_ATTR_CMN_EXTENDED` option.
  - A clone inherits its source's clone id.
  - A source, or a file never cloned, has clone id equal to its own inode.
- **Group files by clone id.** A group's blocks are recoverable only if every member is deleted, and they count once.
- **`ATTR_CMNEXT_PRIVATESIZE` is not reliable on its own.** It has been seen to report 0 for old, never-cloned files.
  Calibrate it on a fresh file, a plain copy and a `cp -c` clone before trusting it.
- **Test your copy tool rather than assuming.** Check on the target machine whether `ditto` or a tool's copy step
  clones.
- **Measure reclaimed space as the tree's allocated size before and after** (`du -sk`). Container free space moves
  with every other writer on the volume; it is trustworthy only when nothing else writes during the measurement.

## macOS details

- An APFS clone on the same disk is not a backup.
- Archives: use `tar --no-mac-metadata -cf - <dirs> | zstd -10 -T0 --long=27 -o archive.tar.zst`, so that resource-fork files are not added.
- `/tmp` is `/private/tmp`: the in-use check resolves paths first, because `lsof` reports resolved paths.
- Snapshots of work in progress leave out `.DS_Store`.
