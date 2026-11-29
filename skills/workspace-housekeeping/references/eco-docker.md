# Docker

Images, containers, volumes, build caches and Docker Desktop's disk image. A fact carries its source ([D1] to [D11], [below](#sources)); **[U]** is not verified, so nothing is prescribed from it. A documented default is not this
machine's setting. Creation and reuse: [lifecycle](lifecycle.md). Classes, approval and deletion: [policy](policy.md#6-deletion). **Nothing on this page authorizes a command,** and no daemon is queried for housekeeping without the owner.

## Discover

| What | Configured by | Documented default |
|---|---|---|
| Everything, Docker Engine on Linux | Not read [U] | Usually `/var/lib/docker` [D9] |
| Everything, Docker Desktop on a Mac | Settings, Resources, Advanced [D9] | One disk image; the page's example is `~/Library/Containers/com.docker.docker/Data/vms/0/data/Docker.raw` [D9] |
| Build cache limits | `daemon.json`, Desktop's Docker Engine settings, or a custom builder's configuration [D7] | Garbage collection **on**; 20 GB in Desktop's example [D7] |
| Volumes, bind mounts, services of a project | Compose files, run commands | Not read by the inventory |

- The inventory asks Docker nothing and reads no Compose file: a Docker resource is **unknown** to it. Read the project's Compose files and Dockerfiles as text: names of volumes, bind mounts, `--rm`, cache mounts.
- `docker` commands talk to a daemon that other projects use. Listing is a query, not needed for an ordinary task, and not part of static discovery.

## What it is

| Found | Usually, by evidence |
|---|---|
| Image | Re-obtainable only with its **digest** and while a registry offers it; locally built, or its inputs gone: unique |
| Stopped container | **Not disposable by being stopped:** its writable layer holds files that are lost when it is destroyed [D8] |
| Named volume | **Persistent data,** kept when containers are removed [D6] |
| Anonymous volume | Also kept, unless the container ran with `--rm` [D6]. It may hold a database nobody named: unknown |
| Bind mount | A folder of the host [D10]: classify it as what it is there, and remember that the container can have written to it |
| BuildKit cache | A cache; `RUN --mount=type=cache` is kept across builds and **shared by several** [D11] |
| A development service | Data (volumes) and an image; used by several projects, it is **another project's infrastructure** |

## Reuse and isolation

- A base image is compatible by digest, not by tag.
- Anonymous volumes are not reused or shared by themselves: each new container makes its own [D6]. Two projects on one named volume share data: give each its own name.
- A bind mount hides what the image had at that place [D10].
- Never stop, restart, upgrade or remove a service that another project uses, for one project. Ask its owner (`development-coordination`).

## Who depends on it

- A volume: every container that mounts it, stopped ones included, and people who have no container now. `docker volume prune` sees only containers.
- An image: containers made from it, other images' shared layers, offline work, builds that pull nothing.
- The build cache: every project on that builder. The disk image: everything.

## Growth

- Containers, images and volumes are generally not removed unless asked [D5]. Stopped containers keep using space [D5].
- **The build cache is collected automatically,** by ordered policies, each only if those before it did not free enough. By default, approximately: regenerable entries and cache mounts that were not used for 48 hours; what was not used for 60 days; then down
  to the size limit [D7]. **The 48 hours are a condition of the first policy, not an expiration timer:** it also has a size threshold (for the `docker` driver 13.8 % of the configured size, at least 512 MB [D7]), and other builders and configurations differ. A cache
  mount is never the only copy of anything.
- `docker system df` shows Docker's own accounting: shared, unique and virtual size, and "reclaimable" [D4]. That is logical. **On a Mac the host recovers space only when images are deleted, not when files are deleted inside running containers** [D9]; many tools show the
  disk image's maximum, not its size [D9]. Measure the file's allocated size before and after, and name the volume's other writers.

## What removes it

No dry run is documented on any of these pages.

| Command | Documented scope | Also affects |
|---|---|---|
| `docker container prune` | **All** stopped containers, with their writable layers [D3] | Other projects |
| `docker image prune` / `-a` | Dangling images / every image no container references [D3b] | Other projects' next start, offline work |
| `docker volume prune` | Unused **anonymous** volumes; `-a` **named ones too** (API 1.42; before that, not read) [D2] | Data without a running or stopped container now |
| `docker system prune` | Stopped containers, unused networks, dangling images, unused build cache, **cache mounts always included**; `-a` all unused images; `--volumes` anonymous volumes [D1]. Its description also says "both dangling and unused" images: read the prompt, not the summary | Everything of everyone |
| `docker buildx prune` | The selected builder's cache; `--all` internal images too [D3c] | Every project of that builder |
| `docker run --rm` | At exit, the container and its anonymous volumes [D6] | Data written there |
| Lowering Desktop's disk image size | **Deletes the disk image: all containers and images are lost** [D9] (volumes are stored there too as far as the page says "containers and images": [U], assume so) | Everything |
| Moving the disk image in Finder | Desktop can lose track of it [D9]; its own setting moves it | Everything |
| Desktop's reclaim container | Runs **privileged** [D9] | Not used |

Broad pruning is never proposed. A volume is proposed only by name, with its owner, after an export that was restored and checked.

## Pitfalls

| Mistake | Correction |
|---|---|
| "Reclaimable: 70 %" as recovery | Logical, shared layers, and the disk image may not shrink |
| `system prune -a --volumes` "to start clean" | Other projects' images, services and data |
| A Compose "down" with volumes | Not read [U]: treat as deleting data |
| Putting the only copy of a result in a container or cache mount | Lost with the container [D8], or collected [D7] |

## Sources

All read 2026-11-29 as Markdown of docs.docker.com, which states no version. Latest engine release then: 29.10.1, which does not establish that the pages describe it.

| Key | Page |
|---|---|
| D1 | [system prune](https://docs.docker.com/reference/cli/docker/system/prune/) |
| D2 | [volume prune](https://docs.docker.com/reference/cli/docker/volume/prune/) |
| D3, D3b, D3c | [container prune](https://docs.docker.com/reference/cli/docker/container/prune/), [image prune](https://docs.docker.com/reference/cli/docker/image/prune/), [buildx prune](https://docs.docker.com/reference/cli/docker/buildx/prune/) |
| D4 | [system df](https://docs.docker.com/reference/cli/docker/system/df/) |
| D5 | [Prune unused objects](https://docs.docker.com/engine/manage-resources/pruning/) |
| D6 | [Volumes](https://docs.docker.com/engine/storage/volumes/) |
| D7 | [Build garbage collection](https://docs.docker.com/build/cache/garbage-collection/) |
| D8 | [Storage](https://docs.docker.com/engine/storage/) |
| D9 | [Docker Desktop for Mac FAQ](https://docs.docker.com/desktop/troubleshoot-and-support/faqs/macfaqs/) |
| D10 | [Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) |
| D11 | [Optimize cache usage](https://docs.docker.com/build/cache/optimize/) |

**Not verified, so no guidance:** Compose commands; whether volumes survive a smaller disk image; Desktop on Windows and Linux; the containerd image store; registries' retention; other container engines.
