from pydantic import BaseModel


class SourceTypeInfo(BaseModel):
    id: str
    label: str
    kind: str
    active: bool
    description: str
    accept: str | None = None
    coming_soon: bool = False


SOURCE_CATALOG = [
    SourceTypeInfo(id="youtube", label="YouTube", kind="url", active=True, description="Video transcripts"),
    SourceTypeInfo(id="github", label="GitHub", kind="url", active=True, description="Public repo docs"),
    SourceTypeInfo(id="pdf", label="PDF", kind="file", active=True, description="PDF documents", accept=".pdf"),
    SourceTypeInfo(
        id="local_file",
        label="Text / Markdown",
        kind="file",
        active=True,
        description="Local .txt and .md files",
        accept=".txt,.md,.markdown",
    ),
    SourceTypeInfo(id="website", label="Web", kind="url", active=False, description="Articles and websites", coming_soon=True),
    SourceTypeInfo(id="notion", label="Notion", kind="url", active=False, description="Pages and databases", coming_soon=True),
    SourceTypeInfo(id="google_docs", label="Google Docs", kind="url", active=False, description="Google Docs", coming_soon=True),
    SourceTypeInfo(id="audio", label="Audio", kind="file", active=False, description="Podcasts and recordings", accept=".mp3,.wav,.m4a", coming_soon=True),
]

