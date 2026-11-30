# Shared and external storage

What more than one project uses, and what is not on the checkout's volume: who owns it, who depends on it, how it is accounted, and what nothing here
prevents. Classes and deletion are the [policy](policy.md)'s, discovery and reuse the [lifecycle](lifecycle.md)'s. `resource-budgeting` does the accounting; its storage reference has the
commands. **This page and a registration authorize nothing:** no cleanup, change, relocation or configuration of a shared location.

## Contents
- [Who owns it, and who depends on it](#who-owns-it-and-who-depends-on-it)
- [Four quantities](#four-quantities)
- [How a project is charged](#how-a-project-is-charged)
- [Paths that overlap](#paths-that-overlap)
- [Unknown](#unknown)
- [External locations](#external-locations)
- [Headroom](#headroom)
- [No machine-wide exclusion](#no-machine-wide-exclusion)
- [Before and after](#before-and-after)

## Who owns it, and who depends on it

A shared cache, store, toolchain or model folder belongs to the **machine's owner**, unless a project registered it as its own.

| How it is used | If it is removed |
|---|---|
| Copied, cloned or hard-linked from it | The copies survive |
| Symlinked or referenced: link-mode stores and environments, snapshots of links, an environment's interpreter | **The dependants break** |
| Index of a compiler cache | Slower |
| State: emulated services, volumes, a login | **Data is lost** |

- **Who uses it now:** `path_in_use.py`; UNKNOWN blocks. For maintenance the owner asked for, a claim on its name (`development-coordination`: `resource=NAME`, no path outside the checkout).
- **Who may need it later:** what project records and a tool's own list of clients say, **and always "others unknown"**. Idle is not unneeded.
- **No tool here cleans a shared location.** A tool's own garbage collection is disclosed in its ecosystem reference; its settings are the owner's.
- What changes build outputs, or is changed in place (environments, `node_modules`, build trees, emulator state), is isolated, not shared.

## Four quantities

Never one for another, and never added across their names.

| | Is | Is not |
|---|---|---|
| **Measured allocated storage** | Allocated bytes of a location at one moment, each inode once | Recoverable space; anybody's share |
| **Observed growth** | The change between two measurements, over a stated interval | What was written: what comes and goes between two looks cancels out |
| **Budget charge** | A number derived from observed growth by the rule below, to apply limits with | A measurement, a lower or an upper bound, a cause |
| **Causal contribution** | What an operation really added | Known: **with other writers it is unknown**, and recorded so |

## How a project is charged

The owner registers a location once per project, in its private, ignored project record. The contents then are a **baseline, charged to nobody**. After that the location is observed when an
operation that declares it begins and ends, and by `project measure`, one after another under the project's lock. Each interval between two observations is judged once:

| Between two observations | Then |
|---|---|
| It grew, and an operation of this project that declared it was at work | Charged to this project, **whoever wrote it** |
| It grew, and none was | Unattributed: shown, charged to nobody |
| It shrank (a tool's collection, the owner, another project) | Recorded. **Nothing is refunded.** Re-basing needs the owner, and keeps what was |
| Two operations of this project overlapped | Each record has all it observed, names the other, and meets its own limit with it. The project is charged **once** for the interval |
| Operations of two projects overlapped | Each project is charged for what it observed, so **the same growth can be charged twice**. No sum over projects exists |

The charge is not a bound: with other writers, and with what comes and goes between two observations, it may be larger or smaller than what the project added. It is conservative in one
sense only: growth while the project's operations were at work is not left uncharged because someone else may have caused it. A peak between two observations meets the operation's growth limit and is not charged.

**Limits.** Writing there needs a declaration (`--write`). The estimate is reserved, less what is charged under it meanwhile. The operation's growth limit applies to all it declared together (each inode once) and to each part
alone. The accumulated charge counts as retained storage, so shrinkage hides none of it, and every operation is judged at its end by the project's accounting as it is then. Headroom applies on its volume. Growth in an undeclared
shared location is seen only as falling free space.

## Paths that overlap

| Case | Rule |
|---|---|
| Registered twice, or under another name (link, case, second mount) | One entry, by resolved path, device and inode. Writing there: links resolve to it, another name of it is refused |
| Shared inside a private location | Left out of private occupancy |
| Private inside a shared location | **Refused:** one path has one accounting |
| Shared inside shared | Each without the other; writing inside declares the innermost one |
| Something else mounted in it, a folder or a file | Unknown, until it is unmounted or registered: each reading stays on the location's own mount |
| A file with hard links in both | In both figures. Both say so; they are neither added nor subtracted |
| Clones, compression, sparse files | Allocated size as the filesystem reports it; shared clone blocks may be in several figures |

## Unknown

A location that cannot be measured, is gone, was replaced, or is on a volume that is absent, wrong or unverifiable is **unknown, not empty**: no size, no refund, no new baseline, no verdict of
success, and a reservation stays until it is settled. An operation that was interrupted, or whose end could not be measured, leaves the charge **incomplete** unless another operation's interval covers it. No later
measurement fills it in. Under a retained limit an incomplete charge refuses work until the owner re-bases it. Work that does not declare it goes on, unless it lies in
a private location, whose occupancy is then unknown too.

## External locations

| Role | Examples of what it holds |
|---|---|
| `workspaces`, `builds`, `scratch` | Checkouts, build trees, temporary output |
| `dependencies` | Package stores, compiler caches |
| `research`, `models` | Retained research; models and datasets |

**The owner chooses the places.** They are in the private project record, never in a committed file; without one, the tool's own default applies, and is reported as a default.

| Risk | Rule |
|---|---|
| Not mounted: no path, or an ordinary folder that fills the system disk | Identity before anything else (`resource-budgeting`); never "it is empty" |
| Links may not work between volumes, so a tool copies instead | Estimate copies: sharing can double storage |
| A filesystem without the links, permissions, case or sizes that a tool needs | Established, not assumed; otherwise not for environments, stores, checkouts or build trees |
| Volumes that share one pool of free space | Reservations are not attributed to a volume, so nothing is counted twice here; other checkouts' are not seen |
| Unplugged during work | It stops; what is there is not claimed to be preserved. No sole copy of classes 1 to 3 on one external disk |
| "Just move it" | Environments and build trees are recreated and verified. A move between volumes is a copy and a delete, not atomic |

## Headroom

Free space is an observation of a volume that everyone shares, not a measurement of a location: it neither proves what an operation added nor what a removal recovered. Every volume that an operation writes to needs its
headroom, shared and external ones included, and it is read only on the verified volume.

## No machine-wide exclusion

Claims, project records and reservations end at a checkout. **Nothing here sees or prevents** what another checkout, another user, a daemon or an unwrapped command does to a shared location: no limit holds
over several projects together, two of them can fill one disk, and each one's own headroom minimum is all that stops it. Native limits of a tool, where it has them, are the owner's to set.

**One version.** An earlier runtime keeps these records and enforces nothing in them. Agents that cooperate on a project use the same pinned revision; mixed versions are not qualified.

## Before and after

1. **Reuse** only what the [lifecycle](lifecycle.md#compatible-incompatible-unknown) allows; unknown is isolated.
2. **Register** (`project shared`) after the owner chose the place. Nothing is searched for.
3. **Declare** it for each operation that may grow it.
4. **Report** the four quantities under their names, the unknown intervals, and "others unknown". Never a total over projects, never recovery.
5. **Removal** is the owner's, by [policy section 6](policy.md#6-deletion): dependants and the tool's documented scope stated. A passed limit, a large charge or an old file approves nothing.

A `storage_class` can be recorded with a location (`--storage-class`): one of the eight [classes](policy.md#4-storage-classes), a statement beside retention. **No class is no statement**, not a lower one. Classes 1 to 4 and 8 keep a
workspace off the list of cleanup candidates; 5, 6 and 7 put nothing on it, and neither does a retention: only a run's own established scratch is. Lowering a recorded one needs the owner.
