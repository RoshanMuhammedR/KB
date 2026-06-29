from pathlib import Path

from app.core.exceptions import ProviderError, ValidationError
from app.features.sources.base.source import BaseSource
from app.features.sources.base.types import RawDocument, SourceMetadata


class PdfSource(BaseSource):
    async def load(self, identifier: str) -> RawDocument:
        path = Path(identifier)
        if path.suffix.lower() != ".pdf":
            raise ValidationError("Only PDF files are supported by this source")

        try:
            from pypdf import PdfReader

            reader = PdfReader(str(path))
            pages = []
            for page_number, page in enumerate(reader.pages, start=1):
                text = page.extract_text() or ""
                if text.strip():
                    pages.append(f"[page {page_number}]\n{text}")
        except Exception as exc:
            raise ProviderError("Unable to parse PDF file") from exc

        content = "\n\n".join(pages).strip()
        if not content:
            raise ValidationError("No extractable text was found in this PDF")

        return RawDocument(
            identifier=str(path),
            title=path.name,
            content=content,
            metadata={"filename": path.name, "page_count": len(reader.pages)},
        )

    def extract_text(self, raw: RawDocument) -> str:
        return raw.content

    def metadata(self, raw: RawDocument) -> SourceMetadata:
        return SourceMetadata(
            title=raw.title,
            source_type="pdf",
            identifier=raw.identifier,
            metadata=raw.metadata,
        )

