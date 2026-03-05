"""Tests for OCRPort, OCRResult, and ImageRef in ports/ocr_port.py."""

import pytest

from pdf2md.ports.ocr_port import ImageRef, OCRPort, OCRResult


class TestImageRef:
    def test_stores_page_number(self):
        ref = ImageRef(
            page_number=3, index=1, file_path="output/doc/images/page03_img02.png"
        )
        assert ref.page_number == 3

    def test_stores_index(self):
        ref = ImageRef(
            page_number=1, index=0, file_path="output/doc/images/page01_img01.png"
        )
        assert ref.index == 0

    def test_stores_file_path(self):
        ref = ImageRef(
            page_number=2, index=0, file_path="output/doc/images/page02_img01.png"
        )
        assert ref.file_path == "output/doc/images/page02_img01.png"

    def test_file_path_includes_file_stem_subdir(self):
        # file_path must follow output/{file_stem}/images/pageXX_imgYY.png pattern
        ref = ImageRef(
            page_number=1,
            index=0,
            file_path="output/my_document/images/page01_img01.png",
        )
        assert "my_document" in ref.file_path
        assert "images" in ref.file_path

    def test_index_is_zero_based(self):
        # First image on a page has index=0
        first = ImageRef(
            page_number=1, index=0, file_path="output/doc/images/page01_img01.png"
        )
        second = ImageRef(
            page_number=1, index=1, file_path="output/doc/images/page01_img02.png"
        )
        assert first.index == 0
        assert second.index == 1


class TestOCRResult:
    def test_stores_page_number(self):
        result = OCRResult(page_number=5, markdown="# Title")
        assert result.page_number == 5

    def test_stores_markdown(self):
        result = OCRResult(page_number=1, markdown="# Hello\n\n本文")
        assert result.markdown == "# Hello\n\n本文"

    def test_markdown_can_contain_image_placeholder(self):
        result = OCRResult(page_number=1, markdown="![図](IMAGE_PLACEHOLDER_0)")
        assert "IMAGE_PLACEHOLDER_0" in result.markdown

    def test_markdown_can_be_empty_string(self):
        # Pages with no extractable text are valid
        result = OCRResult(page_number=1, markdown="")
        assert result.markdown == ""

    def test_markdown_field_is_adapter_implementation_dependent(self):
        # IMAGE_PLACEHOLDER may or may not be present; both are valid
        with_placeholder = OCRResult(
            page_number=1, markdown="![A](IMAGE_PLACEHOLDER_0)"
        )
        without_placeholder = OCRResult(page_number=1, markdown="# Text only page")
        assert "IMAGE_PLACEHOLDER" in with_placeholder.markdown
        assert "IMAGE_PLACEHOLDER" not in without_placeholder.markdown


class TestOCRPort:
    def test_cannot_instantiate_abstract_class_directly(self):
        with pytest.raises(TypeError):
            OCRPort()  # type: ignore[abstract]

    def test_subclass_without_process_page_cannot_be_instantiated(self):
        class IncompleteAdapter(OCRPort):
            pass

        with pytest.raises(TypeError):
            IncompleteAdapter()  # type: ignore[abstract]

    def test_subclass_with_process_page_can_be_instantiated(self):
        class ConcreteAdapter(OCRPort):
            def process_page(self, image_path, page_number, image_refs):
                return OCRResult(page_number=page_number, markdown="")

        adapter = ConcreteAdapter()
        assert isinstance(adapter, OCRPort)

    def test_process_page_signature_accepts_image_path_page_number_image_refs(self):
        # Validates the interface contract:
        # process_page(image_path, page_number, image_refs)
        class ConcreteAdapter(OCRPort):
            def process_page(
                self,
                image_path: str,
                page_number: int,
                image_refs: list,
            ) -> OCRResult:
                return OCRResult(page_number=page_number, markdown="")

        adapter = ConcreteAdapter()
        result = adapter.process_page(
            image_path="/tmp/page01.png",
            page_number=1,
            image_refs=[],
        )
        assert isinstance(result, OCRResult)
