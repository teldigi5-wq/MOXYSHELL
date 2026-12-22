"""Convenient local-only managed crawler indexes; no background collection."""
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from moxyshell.services import web_crawl as crawl, web_info as web
from moxyshell.services.workspace_scope import WorkspaceScope

MAX_MANAGED_INDEXES = 128
MAX_DIRECTORY_ENTRIES = 512
_NAME = re.compile(r"moxy-[0-9]{8}T[0-9]{12}Z-[0-9a-f]{32}\.json", re.ASCII)
_EMPTY = "No managed web index; run web-crawl with a public hostname first, or supply --index"


class ManagedIndexes:
    def __init__(self, home=None):
        try:
            self.home = Path(home) if home is not None else Path.home()
        except (RuntimeError, OSError):
            raise web.WebError("Cannot find local home directory; use an explicit index path") from None

    def _scope(self, *, create):
        # Validate every managed directory component; never follow a link or
        # reparse point or create through an unverified parent.
        scope = WorkspaceScope.prepare(self.home)
        root = scope.root
        relative = []
        for name in (".moxyshell", "web-indexes"):
            parent = scope.revalidate()
            relative.append(name)
            try:
                if create:
                    (parent / name).mkdir(mode=0o700, exist_ok=True)
                else:
                    (parent / name).lstat()
            except FileNotFoundError:
                raise web.WebError(_EMPTY) from None
            except OSError:
                raise web.WebError("Could not access managed web index directory; use an explicit path") from None
            scope.revalidate()
            scope = WorkspaceScope.prepare(root, "/".join(relative))
        return scope

    def _names(self, scope):
        names = []
        try:
            with os.scandir(scope.revalidate()) as entries:
                for count, entry in enumerate(entries, 1):
                    if count > MAX_DIRECTORY_ENTRIES:
                        raise web.WebError("Managed web index directory has too many entries; use an explicit path")
                    if _NAME.fullmatch(entry.name):
                        names.append(entry.name)
        except OSError:
            raise web.WebError("Could not list managed web indexes; use an explicit path") from None
        scope.revalidate()
        return sorted(names)

    def build(self, seed, **options):
        seed = crawl._url(seed)
        scope = self._scope(create=True)
        if len(self._names(scope)) >= MAX_MANAGED_INDEXES:
            raise web.WebError("Managed index storage is full; remove unneeded indexes or use --output")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        name = f"moxy-{stamp}-{uuid4().hex}.json"
        # Use the original scoped directory through crawl and exclusive write.
        return crawl._build(seed, scope, name, **options)

    def search(self, query, *, limit=5):
        web._query(query)
        scope = self._scope(create=False)
        names = self._names(scope)
        if not names:
            raise web.WebError(_EMPTY)
        # Timestamped names give deterministic selection without trusting mtime.
        # Identical timestamps use the filename suffix; that tie does not imply chronology.
        name = names[-1]
        result = crawl._search(scope, name, query, limit=limit)
        return f"Managed index: {ascii(str(scope.directory / name))}\n{result}"

    def search_all(self, query, *, limit=5):
        terms = crawl._query_terms(query, limit)
        scope = self._scope(create=False)
        names = self._names(scope)
        if not names:
            raise web.WebError(_EMPTY)
        from moxyshell.services import web_fts
        return web_fts.search(scope, names, terms, limit=limit)
