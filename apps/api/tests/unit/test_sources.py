import pytest

from app.core.exceptions import ValidationError
from app.features.sources.catalog import SOURCE_CATALOG
from app.features.sources.github.source import parse_github_repo_url, should_ingest_path
from app.features.sources.local_file.source import LocalFileSource
from app.features.sources.pdf.source import PdfSource
from app.services.document_service import DocumentService


def test_github_url_parsing_accepts_public_repo_urls() -> None:
    repo = parse_github_repo_url("https://github.com/openai/openai-python.git")

    assert repo.owner == "openai"
    assert repo.repo == "openai-python"


def test_github_url_parsing_rejects_non_github_urls() -> None:
    with pytest.raises(ValidationError):
        parse_github_repo_url("https://example.com/openai/openai-python")


def test_github_tree_filter_keeps_readme_docs_and_root_text() -> None:
    assert should_ingest_path("README.md")
    assert should_ingest_path("docs/setup.md")
    assert should_ingest_path("CONTRIBUTING.md")
    assert not should_ingest_path(".github/pull_request_template.md")
    assert not should_ingest_path("src/app.md")


async def test_local_file_source_reads_text_and_markdown(tmp_path) -> None:
    path = tmp_path / "notes.md"
    path.write_text("# Notes\n\nRAG content", encoding="utf-8")

    raw = await LocalFileSource().load(str(path))
    metadata = LocalFileSource().metadata(raw)

    assert raw.content == "# Notes\n\nRAG content"
    assert metadata.source_type == "local_file"
    assert metadata.title == "notes.md"


async def test_local_file_source_rejects_other_formats(tmp_path) -> None:
    path = tmp_path / "notes.docx"
    path.write_text("not supported", encoding="utf-8")

    with pytest.raises(ValidationError):
        await LocalFileSource().load(str(path))


async def test_pdf_source_rejects_non_pdf_files(tmp_path) -> None:
    path = tmp_path / "notes.txt"
    path.write_text("not a pdf", encoding="utf-8")

    with pytest.raises(ValidationError):
        await PdfSource().load(str(path))


def test_source_catalog_marks_only_supported_sources_active() -> None:
    active_ids = {source.id for source in SOURCE_CATALOG if source.active}
    coming_soon_ids = {source.id for source in SOURCE_CATALOG if source.coming_soon}

    assert active_ids == {"youtube", "github", "pdf", "local_file"}
    assert {"website", "notion", "google_docs", "audio"}.issubset(coming_soon_ids)


def test_document_service_detects_supported_source_types() -> None:
    service = DocumentService.__new__(DocumentService)

    assert service._detect_url_source_type("https://youtu.be/example").value == "youtube"
    assert service._detect_url_source_type("https://github.com/owner/repo").value == "github"
    assert service._detect_file_source_type("paper.pdf").value == "pdf"
    assert service._detect_file_source_type("notes.md").value == "local_file"

    with pytest.raises(ValidationError):
        service._detect_url_source_type("https://example.com/article")
    with pytest.raises(ValidationError):
        service._detect_file_source_type("audio.mp3")
