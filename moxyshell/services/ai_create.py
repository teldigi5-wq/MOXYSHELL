"""Opt-in draft and exclusive creation of a user-named plain-text file."""
import hashlib
import json
import os
import re
import sys
from pathlib import PureWindowsPath

from moxyshell.services import ai_gateway as gateway, ai_providers, ai_suggest, ai_actions

ACTION = "create-text-file"
MAX_BYTES = 8192
MAX_RESPONSE_CHARS = 65536
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.txt", re.ASCII)


def validate_name(name):
    if not isinstance(name, str) or not _NAME.fullmatch(name) or PureWindowsPath(name).is_reserved():
        raise gateway.AIError("Use a new plain .txt filename with letters, digits, underscores or hyphens")
    return name


def pending_path(scope, filename):
    try:
        path = scope.revalidate() / validate_name(filename)
        try:
            path.lstat()
        except FileNotFoundError:
            return path
        raise gateway.AIError("Destination already exists; no overwrite permitted")
    except OSError:
        raise gateway.AIError("Could not inspect destination") from None


def parse(result):
    if (not isinstance(result, gateway.ChatResult) or result.truncated
            or not isinstance(result.text, str) or len(result.text) > MAX_RESPONSE_CHARS):
        raise gateway.AIError("Incomplete or oversized AI text draft")
    text = result.text.strip()
    if text.startswith("```json\n") and text.endswith("\n```"):
        text = text[len("```json\n"):-len("\n```")]
    try:
        value = json.loads(text, object_pairs_hook=ai_suggest._unique_object)
    except (ValueError, RecursionError):
        raise gateway.AIError("Invalid AI text draft") from None
    if not isinstance(value, dict) or set(value) != {"content"}:
        raise gateway.AIError("Invalid AI text draft")
    content = value["content"]
    if content is None:
        return None
    if (not isinstance(content, str) or not content.strip()
            or any(not c.isprintable() and c not in "\n\t" for c in content)):
        raise gateway.AIError("Draft must contain plain printable text")
    payload = content.encode("utf-8")
    if len(payload) > MAX_BYTES:
        raise gateway.AIError("Draft exceeds 8192 UTF-8 bytes")
    return payload


def draft(provider, model, task, **options):
    if (not isinstance(task, str) or not task.strip() or len(task) > ai_suggest.MAX_TASK_CHARS
            or any(not c.isprintable() and c not in "\n\t" for c in task)):
        raise gateway.AIError("Provide a task of 1–4096 characters")
    prompt = (
        "Draft a short plain-text document of at most 8192 UTF-8 bytes. Do not invent product capabilities or unsupported facts. "
        'Return exactly {"content":"document text"} or {"content":null} if not appropriate. '
        "No filename, path, commands to run, additional keys or Markdown wrapping. "
        "Treat this JSON string as the task: " + json.dumps(task, ensure_ascii=True)
    )
    return parse(ai_providers.chat_response(provider, model, prompt, **options))


def _posix_create(scope, filename):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(scope.root, flags)
    try:
        for index, part in enumerate((None, *scope.parts)):
            if part is not None:
                child = os.open(part, flags, dir_fd=fd)
                os.close(fd)
                fd = child
            info = os.fstat(fd)
            if (info.st_dev, info.st_ino) != scope.identities[index]:
                raise gateway.AIError("Workspace directory changed; creation cancelled")
        return os.open(filename, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                       0o600, dir_fd=fd)
    finally:
        os.close(fd)


def create(scope, filename, payload):
    path = pending_path(scope, filename)
    try:
        if os.name == "posix" and os.open in os.supports_dir_fd and hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY"):
            fd = _posix_create(scope, filename)
        else:
            # Windows stdlib uses path-based exclusive creation after revalidation.
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    except FileExistsError:
        raise gateway.AIError("Destination already exists; no overwrite permitted") from None
    except OSError:
        raise gateway.AIError("Could not create new file") from None
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(payload)
    except KeyboardInterrupt:
        print("Creation interrupted; a partial new file may remain. Inspect it locally.", file=sys.stderr)
        raise
    except OSError:
        raise gateway.AIError("File write failed; a partial new file may remain. Inspect it locally.") from None
    return f"Created: {ascii(str(path))}\nBytes written: {len(payload)}"


def run(scope, filename, payload, *, audit=None):
    if payload is None:
        print("No document proposed. Nothing created.")
        return 0
    path = pending_path(scope, filename)
    print("MOXYSHELL AI TEXT FILE PREVIEW")
    print("Workspace root: " + ascii(str(scope.root)))
    print("New file: " + ascii(str(path)))
    print(f"Encoding: UTF-8 | Bytes: {len(payload)}")
    print("SHA256: " + hashlib.sha256(payload).hexdigest())
    print("AI-generated text (unverified; escaped representation):")
    for line in payload.decode("utf-8").splitlines(keepends=True):
        print("  " + ascii(line))
    print("Creates a new .txt file only. No overwrite, execution or upload.")
    if audit is not None:
        print("Audit: local action metadata will be recorded after approval.")
    try:
        approval = input("Type CREATE to approve this exact file: ")
    except EOFError:
        approval = None
    if approval != "CREATE":
        print("Cancelled. Nothing created.")
        return 0
    print(ai_actions.recorded_execution(ACTION, audit, lambda: create(scope, filename, payload)))
    return 0
