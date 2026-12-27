"""Fail-closed GitHub metadata admission for an explicit public repository list."""
import re


def admit_repository(metadata, owner, name):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", owner) or not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
        raise ValueError("Invalid repository identifier")
    expected = owner + "/" + name
    if metadata.get("full_name", "").lower() != expected.lower():
        raise ValueError("Repository name mismatch")
    if metadata.get("owner", {}).get("login", "").lower() != owner.lower():
        raise ValueError("Repository owner mismatch")
    if metadata.get("visibility") != "public" or metadata.get("private") is not False:
        raise ValueError("Private or unknown visibility is excluded")
    if metadata.get("fork") is not False or metadata.get("archived") is not False:
        raise ValueError("Forks and archived repositories are excluded")
    if metadata.get("disabled") is not False:
        raise ValueError("Disabled or unknown repository state")
    clone = "https://github.com/" + metadata["full_name"] + ".git"
    if metadata.get("clone_url") != clone:
        raise ValueError("Unexpected clone URL")
    branch = metadata.get("default_branch")
    if not isinstance(branch, str) or not branch or branch.startswith("-"):
        raise ValueError("Missing default branch")
    return {"full_name": metadata["full_name"], "clone_url": clone, "default_branch": branch}
