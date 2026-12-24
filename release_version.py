"""Plan a release from the PR merged at the tested main commit."""

import json
import os
import re
import subprocess

VERSION = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")


def next_tag(title, tags):
    match = re.fullmatch(r"(fix|feat)(?:\([\w./-]+\))?(!?):\s+\S.*", title.strip())
    if not match:
        return None
    versions = [
        tuple(map(int, m.groups())) for tag in tags if (m := VERSION.fullmatch(tag))
    ]
    major, minor, patch = max(versions, default=(0, 0, 0))
    if match[2]:
        return f"v{major + 1}.0.0"
    if match[1] == "feat":
        return f"v{major}.{minor + 1}.0"
    return f"v{major}.{minor}.{patch + 1}"


def merged_title(pulls, repo, sha):
    titles = [
        pr["title"]
        for pr in pulls
        if pr["merged_at"]
        and pr["merge_commit_sha"] == sha
        and pr["base"]["ref"] == "main"
        and pr["head"]["ref"] == "staging"
        and (pr["head"]["repo"] or {}).get("full_name") == repo
    ]
    if len(titles) > 1:
        raise RuntimeError("Mais de um PR associado ao mesmo merge")
    return titles[0] if titles else ""


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def pages(path):
    return [
        item
        for page in json.loads(run("gh", "api", "--paginate", "--slurp", path))
        for item in page
    ]


def plan(repo, sha, digest):
    if not DIGEST.fullmatch(digest) or run("git", "rev-parse", "HEAD") != sha:
        raise RuntimeError("SHA ou digest inválido")
    api = f"repos/{repo}"
    existing = [
        t
        for t in run("git", "tag", "--points-at", sha).splitlines()
        if VERSION.fullmatch(t)
    ]
    if len(existing) > 1:
        raise RuntimeError("Múltiplas versões neste commit")
    if existing:
        tag = existing[0]
        if any(
            r["tag_name"] == tag and not r["draft"] for r in pages(f"{api}/releases")
        ):
            print(f"{tag} já publicada")
            return None
        digest = run("git", "tag", "-l", tag, "--format=%(contents:subject)")
        if not DIGEST.fullmatch(digest):
            raise RuntimeError("Tag existente sem digest da imagem original")
        return tag, digest

    title = merged_title(pages(f"{api}/commits/{sha}/pulls"), repo, sha)
    tag = next_tag(title, run("git", "tag", "--list").splitlines())
    if not tag:
        print("Sem release para este título ou push sem PR de staging")
        return None
    if run("git", "rev-parse", "origin/main") != sha:
        raise RuntimeError(
            "A main avançou. Não criar uma versão para um commit antigo."
        )
    run(
        "git",
        "-c",
        "user.name=github-actions[bot]",
        "-c",
        "user.email=41898282+github-actions[bot]@users.noreply.github.com",
        "tag",
        "-a",
        tag,
        sha,
        "-m",
        digest,
    )
    run("git", "push", "origin", f"refs/tags/{tag}")
    return tag, digest


if __name__ == "__main__":
    result = plan(
        os.environ["GITHUB_REPOSITORY"],
        os.environ["GITHUB_SHA"],
        os.environ["IMAGE_DIGEST"],
    )
    if result:
        tag, digest = result
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf8") as output:
            print(f"tag={tag}\ndigest={digest}", file=output)
