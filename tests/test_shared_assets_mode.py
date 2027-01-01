import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

# Stub requests if not installed in minimal test env
class _FakeSession:
    def __init__(self):
        self.headers = {}

sys.modules.setdefault("requests", types.SimpleNamespace(Session=_FakeSession))
class _FakeColor:
    def __getattr__(self, _name): return ""
sys.modules.setdefault("colorama", types.SimpleNamespace(Fore=_FakeColor(), Style=_FakeColor(), init=lambda *a, **k: None))

from src.libs.markdown_asset_localizer import MarkdownAssetLocalizer


class SharedAssetsModeTests(unittest.TestCase):
    def _mock_download(self, localizer: MarkdownAssetLocalizer):
        def fake_download(url: str, filename_hint: str, referer: str) -> Path:
            target = localizer.pick_target_path(f"{filename_hint}.png")
            target.write_bytes(b"png-bytes")
            return target
        return fake_download

    def test_shared_assets_mode_keeps_md_in_place_and_rewrites_relative_paths(self):
        with tempfile.TemporaryDirectory() as td:
            book_root = Path(td) / "MyBook"
            nested_dir = book_root / "chapter1" / "section2"
            nested_dir.mkdir(parents=True)
            md_path = nested_dir / "guide.md"
            md_path.write_text(
                "Hello ![pic](https://cdn.nlark.com/yuque/0/2026/png/demo.png)\n",
                encoding="utf-8",
            )

            localizer = MarkdownAssetLocalizer(
                image_rename_mode="asc",
                image_file_prefix="image-",
                asset_storage_mode="shared_assets",
                asset_root_dir=str(book_root),
            )
            with mock.patch.object(localizer, "download_url", side_effect=self._mock_download(localizer)):
                stats = localizer.process_single_file(str(md_path))

            # Document remains in place; no per-document "guide/" folder is created
            self.assertTrue(md_path.exists())
            self.assertFalse((nested_dir / "guide").exists())
            self.assertEqual(Path(stats.output_md_path), md_path)

            # Asset is placed in <book_root>/assets/ and linked via relative path
            asset_file = book_root / "assets" / "image-1.png"
            self.assertTrue(asset_file.exists())
            content = md_path.read_text(encoding="utf-8")
            self.assertIn("![pic](../../assets/image-1.png)", content)

    def test_shared_assets_mode_avoids_overwriting_existing_assets_across_docs(self):
        with tempfile.TemporaryDirectory() as td:
            book_root = Path(td) / "MyBook"
            book_root.mkdir(parents=True)
            doc1 = book_root / "doc1.md"
            doc2 = book_root / "doc2.md"
            doc1.write_text("![a](https://cdn.nlark.com/yuque/0/2026/png/a.png)\n", encoding="utf-8")
            doc2.write_text("![b](https://cdn.nlark.com/yuque/0/2026/png/b.png)\n", encoding="utf-8")

            for doc in (doc1, doc2):
                loc = MarkdownAssetLocalizer(
                    image_rename_mode="asc",
                    image_file_prefix="image-",
                    asset_storage_mode="shared_assets",
                    asset_root_dir=str(book_root),
                )
                with mock.patch.object(loc, "download_url", side_effect=self._mock_download(loc)):
                    loc.process_single_file(str(doc))

            self.assertTrue((book_root / "assets" / "image-1.png").exists())
            self.assertTrue((book_root / "assets" / "image-1_1.png").exists())
            self.assertIn("![a](assets/image-1.png)", doc1.read_text(encoding="utf-8"))
            self.assertIn("![b](assets/image-1_1.png)", doc2.read_text(encoding="utf-8"))

    def test_default_doc_folder_mode_remains_backward_compatible(self):
        with tempfile.TemporaryDirectory() as td:
            book_root = Path(td) / "MyBook"
            book_root.mkdir(parents=True)
            md_path = book_root / "note.md"
            md_path.write_text("![a](https://cdn.nlark.com/yuque/0/2026/png/a.png)\n", encoding="utf-8")

            loc = MarkdownAssetLocalizer(image_rename_mode="asc", image_file_prefix="image-")
            with mock.patch.object(loc, "download_url", side_effect=self._mock_download(loc)):
                stats = loc.process_single_file(str(md_path))

            expected_md = book_root / "note" / "note.md"
            self.assertEqual(Path(stats.output_md_path), expected_md)
            self.assertTrue(expected_md.exists())
            self.assertTrue((book_root / "note" / "image-1.png").exists())
            self.assertIn("![a](image-1.png)", expected_md.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
