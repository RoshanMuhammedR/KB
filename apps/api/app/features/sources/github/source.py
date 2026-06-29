from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from app.core.exceptions import ProviderError, ValidationError
from app.features.sources.base.source import BaseSource
from app.features.sources.base.types import RawDocument, SourceMetadata


DOC_EXTENSIONS = {".md", ".markdown", ".txt", ".rst"}
MAX_FILES = 30
MAX_BYTES_PER_FILE = 120_000


@dataclass(frozen=True)
class GitHubRepo:
    owner: str
    repo: str


def parse_github_repo_url(url: str) -> GitHubRepo:
    parsed = urlparse(url)
    if parsed.netloc.lower() != "github.com":
        raise ValidationError("GitHub source must be a github.com repository URL")
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) < 2:
        raise ValidationError("GitHub URL must include owner and repository")
    return GitHubRepo(owner=parts[0], repo=parts[1].removesuffix(".git"))


def should_ingest_path(path: str) -> bool:
    lower = path.lower()
    if "/.github/" in lower or lower.startswith(".github/"):
        return False
    if lower.startswith("readme"):
        return True
    if lower.startswith(("docs/", "doc/", "documentation/")):
        return any(lower.endswith(ext) for ext in DOC_EXTENSIONS)
    return any(lower.endswith(ext) for ext in DOC_EXTENSIONS) and lower.count("/") == 0


class GitHubSource(BaseSource):
    async def load(self, identifier: str) -> RawDocument:
        repo = parse_github_repo_url(identifier)
        async with httpx.AsyncClient(timeout=30, headers={"User-Agent": "kb-rag-ingestor"}) as client:
            repo_response = await client.get(f"https://api.github.com/repos/{repo.owner}/{repo.repo}")
            if repo_response.status_code >= 400:
                raise ProviderError("Unable to load GitHub repository metadata")
            repo_payload = repo_response.json()
            branch = repo_payload.get("default_branch") or "main"

            tree_response = await client.get(
                f"https://api.github.com/repos/{repo.owner}/{repo.repo}/git/trees/{branch}",
                params={"recursive": "1"},
            )
            if tree_response.status_code >= 400:
                raise ProviderError("Unable to load GitHub repository tree")
            tree = tree_response.json().get("tree", [])

            paths = [
                item["path"]
                for item in tree
                if item.get("type") == "blob" and should_ingest_path(str(item.get("path", "")))
            ][:MAX_FILES]
            if not paths:
                raise ValidationError("No README or documentation files were found in this repository")

            sections = []
            loaded_paths = []
            for path in paths:
                raw_url = f"https://raw.githubusercontent.com/{repo.owner}/{repo.repo}/{branch}/{path}"
                response = await client.get(raw_url)
                if response.status_code >= 400:
                    continue
                content = response.text[:MAX_BYTES_PER_FILE]
                if content.strip():
                    loaded_paths.append(path)
                    sections.append(f"# {path}\n\n{content}")

        if not sections:
            raise ProviderError("GitHub repository files could not be downloaded")

        title = f"{repo.owner}/{repo.repo}"
        return RawDocument(
            identifier=identifier,
            title=title,
            content="\n\n---\n\n".join(sections),
            metadata={
                "owner": repo.owner,
                "repo": repo.repo,
                "branch": branch,
                "file_paths": loaded_paths,
                "source_url": identifier,
            },
        )

    def extract_text(self, raw: RawDocument) -> str:
        return raw.content

    def metadata(self, raw: RawDocument) -> SourceMetadata:
        return SourceMetadata(
            title=raw.title,
            source_type="github",
            identifier=raw.identifier,
            metadata=raw.metadata,
        )

