"""
Shared fixtures: a small Jekyll blog with a Montaigne profile, written in a temporary folder.

The scripts are not a package: each one puts the shared scripts/ folder on sys.path itself. The tests do the
same for every skill's scripts/ folder, so `import score` or `import kpi` finds the script under test.

No test may reach the network: the `no_network` fixture makes every socket connection fail, so a check that
would fetch a page must be run with its offline option or a fake.
"""

import socket
import sys
import textwrap
from pathlib import Path
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "scripts"))
for folder in sorted((ROOT / "skills").glob("*/scripts")):
    sys.path.insert(0, str(folder))

from montaigne_profile import Profile, load_profile  # noqa: E402

PROFILE = {
    "version": 1,
    "blog": {
        "title": "Test Blog",
        "url": "https://example.com",
        "description": "A blog for the tests.",
        "language": "en",
        "audience": "Developers.",
    },
    "author": {"name": "Jane Doe", "bio": "Writes tests.", "expertise": ["Docker"]},
    "platform": {
        "name": "jekyll",
        "permalink": "/:slug/",
        "posts_dir": "_posts",
        "drafts_dir": "_drafts",
        "images_dir": "assets/img",
        "image_attributes": "",
        "roadmap": "_data/roadmap.yml",
        "series_key": "post_series_id",
        "series_index": "",
        "modified_key": "last_modified_at",
    },
    "categories": ["DevOps", "Python"],
    "style": {"guide": ".montaigne/style.md", "closing_block": ""},
    "illustrations": {"hero": "svg", "width": 760, "hero_height": 400, "palette": "default"},
    "research": {"dir": ".montaigne/research"},
    "kpi": {"ga4_property": "", "search_console": "", "credentials": "", "dir": ".montaigne/kpi"},
    "channels": {
        "medium": {"enabled": True, "username": "jane", "mirror": False},
        "substack": {"enabled": False, "url": ""},
        "twitter": {"enabled": True, "handle": "jane"},
        "linkedin": {"enabled": True},
    },
}

DOCKER_VOLUMES = """\
---
title: "Docker volumes: keep your data when a container goes away"
date: 2024-03-10
categories: [DevOps]
tags: [docker, volumes, containers]
excerpt: "How Docker volumes keep a container's data, with bind mounts and named volumes compared side by side."
image: /assets/img/docker-volumes.svg
---

![Docker volumes](/assets/img/docker-volumes.svg)

A container loses its files when it is removed. Docker volumes keep the data outside the container, so a
database survives an upgrade. This post shows named volumes and bind mounts, and when to use each.

## Named volumes

A named volume lives in Docker's own folder. Create it with one command and mount it in the container.

```shell
docker volume create pgdata
docker run -v pgdata:/var/lib/postgresql/data postgres:16
```

## Bind mounts

A bind mount maps a folder of the host into the container. It is handy in development, when the code changes
on the host and the container must see it at once.

Read the [official guide](https://docs.docker.com/storage/volumes/) for every option.
"""

DOCKER_COMPOSE = """\
---
title: "Docker Compose volumes for a Postgres database"
date: 2024-05-02
categories: [DevOps]
tags: [docker, compose, volumes, postgres]
excerpt: "Declare Docker volumes in Compose so a Postgres database keeps its data across restarts and upgrades."
last_modified_at: 2024-06-01
---

Compose declares Docker volumes next to the services that use them. A Postgres database keeps its data in a
named volume, as explained in [Docker volumes]({% post_url 2024-03-10-docker-volumes %}).

## The volumes section

```yaml
volumes:
  pgdata:
```

Currently the latest release is Compose 2.24.0, and Postgres 16 is the default image.
"""

PYTHON_TYPES = """\
---
title: "Type hints in Python"
date: 2023-01-15
categories: [Python]
tags: [python, typing]
excerpt: "Type hints make Python code easier to read and let a checker find mistakes before the code runs at all."
---

Type hints describe what a function takes and returns. A checker such as mypy reads them and reports mistakes.

## A first example

```python
def greet(name: str) -> str:
    return "Hello " + name
```

In 2023 the typing module gained new features, and Python 3.11 made errors clearer.
"""

HIDDEN = """\
---
title: "A stub"
date: 2022-01-01
published: false
---

Not on the site.
"""

DRAFT = """\
---
title: "Backing up Docker volumes"
categories: [DevOps]
tags: [docker, volumes, backup]
excerpt: "Back up a Docker volume to a tar file and restore it on another host, with two short commands."
---

A Docker volume holds a database's data: back it up before an upgrade. Named volumes and bind mounts are
different, and the backup of a named volume needs a helper container.

## Back up a named volume

```
docker run --rm -v pgdata:/data -v $(pwd):/backup alpine tar czf /backup/pgdata.tgz /data
```
"""


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text), encoding="utf-8")
    return path


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail any test that opens a network connection."""

    def refuse(*args, **kwargs):
        raise OSError("network access in a test: use the offline option or a fake")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


@pytest.fixture
def blog(tmp_path, monkeypatch) -> Profile:
    """A blog with three published posts, one unpublished stub, a draft, a roadmap and a profile."""
    root = tmp_path / "blog"
    write(root / ".montaigne" / "profile.yml", yaml.safe_dump(PROFILE, sort_keys=False))
    write(root / "_posts" / "2024-03-10-docker-volumes.md", DOCKER_VOLUMES)
    write(root / "_posts" / "2024-05-02-docker-compose-volumes.md", DOCKER_COMPOSE)
    write(root / "_posts" / "2023-01-15-python-type-hints.md", PYTHON_TYPES)
    write(root / "_posts" / "2022-01-01-stub.md", HIDDEN)
    write(root / "_drafts" / "backup-docker-volumes.md", DRAFT)
    write(root / "assets" / "img" / "docker-volumes.svg", "<svg xmlns='http://www.w3.org/2000/svg'/>")
    write(root / "robots.txt", "User-agent: *\nAllow: /\nSitemap: https://example.com/sitemap.xml\n")
    roadmap = [
        {
            "id": "docker-volumes",
            "slug": "docker-volumes",
            "title": "Docker volumes",
            "status": "published",
            "distributed": {"medium": True, "twitter": True, "linkedin": False},
        },
        {
            "id": "docker-compose-volumes",
            "slug": "docker-compose-volumes",
            "title": "Docker Compose volumes",
            "status": "published",
            "distributed": {"medium": True, "twitter": True, "linkedin": True},
        },
        {"id": "kubernetes-volumes", "title": "Kubernetes persistent volumes", "status": "idea"},
    ]
    write(root / "_data" / "roadmap.yml", yaml.safe_dump(roadmap, sort_keys=False))
    monkeypatch.chdir(root)
    return load_profile(root)
