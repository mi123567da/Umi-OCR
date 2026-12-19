import csv
import logging
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


# 直接使用输出器注册表，只替代导入时需要的桌面、日志和 PDF 依赖。
DATA = Path(__file__).resolve().parents[1] / "UmiOCR-data"
with patch.object(sys, "path", [str(DATA), *sys.path]), patch.dict(
    sys.modules,
    {
        "py_src.platform": SimpleNamespace(Platform=None),
        "umi_log": SimpleNamespace(logger=logging.getLogger(__name__)),
        "fitz": SimpleNamespace(),
    },
):
    from py_src.ocr.output import Output


def result(path, text, code=100):
    return {
        "path": str(path),
        "fileName": Path(path).name,
        "code": code,
        "data": [{"text": text}] if code == 100 else text,
    }


class BatchOutputTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "导出"
        self.out.mkdir()
        self.args = {
            "outputDir": str(self.out),
            "outputDirType": "specify",
            "outputFileName": "汇总",
            "ignoreBlank": False,
        }

    def test_individual_preserves_each_result_in_shared_directory(self):
        output = Output["txtIndividual"](self.args)
        output.print(result("甲/票据.一.png", "第一张"))
        output.print(result("乙/票据.一.png", "第二张"))
        output.print(result("乙/票据.一.jpg", "第三张"))
        self.assertEqual(
            {p.name: p.read_text(encoding="utf-8") for p in self.out.iterdir()},
            {
                "票据.一.txt": "第一张",
                "票据.一 (2).txt": "第二张",
                "票据.一 (3).txt": "第三张",
            },
        )

    def test_individual_preserves_existing_files_and_reruns_in_source_directory(self):
        folder = self.root / "原图"
        folder.mkdir()
        self.args["outputDirType"] = "source"
        for name in ("图.txt", "图 (2).txt"):
            (folder / name).write_bytes(b"original")
        for text in ("A", "B"):
            Output["txtIndividual"](self.args).print(result(folder / "图.jpg", text))
        self.assertEqual(
            {p.name: p.read_bytes() for p in folder.iterdir()},
            {
                "图.txt": b"original",
                "图 (2).txt": b"original",
                "图 (3).txt": b"A",
                "图 (4).txt": b"B",
            },
        )
        self.assertFalse(list(self.out.iterdir()))

    def test_individual_retries_if_another_writer_takes_the_name(self):
        original_open = open

        def competing_open(path, *args, **kwargs):
            if Path(path).name == "图.txt":
                Path(path).write_bytes(b"first")
            return original_open(path, *args, **kwargs)

        with patch("builtins.open", competing_open):
            Output["txtIndividual"](self.args).print(result("图.png", "second"))
        self.assertEqual((self.out / "图.txt").read_bytes(), b"first")
        self.assertEqual((self.out / "图 (2).txt").read_bytes(), b"second")

    def test_individual_does_not_retry_permission_errors(self):
        with patch("builtins.open", side_effect=PermissionError) as create:
            with self.assertRaises(PermissionError):
                Output["txtIndividual"](self.args).print(result("图.jpg", "A"))
        create.assert_called_once()

    def test_csv_uses_first_lossless_encoding_for_every_row_and_column(self):
        cases = [
            (["ascii", "gbk", "utf-8"], "票据.png", "A", "page1", "gbk"),
            (["gbk", "utf-8"], "票据.png", "B", "资料📁/票据.png", "utf-8"),
            (["ascii", "gbk", "utf-8"], "a.png", '第一行,\n"第二行"', "a.png", "gbk"),
            (["shift_jis", "utf-8"], "a.png", "¥", "a.png", "utf-8"),
            (["unknown-encoding", "ascii"], "a.png", "A", "文档/a.png", "utf-8"),
        ]
        for encodings, name, text, path, expected in cases:
            with self.subTest(name=name, text=text, path=path):
                output = Output["csv"](self.args)
                output.encodings = encodings
                output.print(result("first.png", "OK"))
                row = result(path, text)
                row["fileName"] = name
                output.print(row)
                output.onEnd()
                with open(output.outputPath, encoding=expected, newline="") as f:
                    self.assertEqual(
                        list(csv.reader(f)),
                        [
                            ["Name", "OCR", "Path"],
                            ["first.png", "OK", "first.png"],
                            [name, text, path],
                        ],
                    )

    def test_ignored_blanks_and_errors_leave_only_csv_header(self):
        self.args["ignoreBlank"] = True
        for kind in ("txtIndividual", "csv"):
            output = Output[kind](self.args)
            if kind == "csv":
                output.encodings = ["unknown-encoding", "utf-8"]
            output.print(result("空.png", "", 101))
            output.print(result("错.png", "error", 500))
            output.onEnd()
        self.assertFalse(list(self.out.glob("*.txt")))
        self.assertEqual((self.out / "汇总.csv").read_bytes(), b"Name,OCR,Path\r\n")

    def test_csv_reports_write_errors(self):
        output = Output["csv"](self.args)
        output.print(result("图.png", "OK"))
        with patch("builtins.open", side_effect=PermissionError("denied")) as write:
            with self.assertRaisesRegex(Exception, "Failed to write csv file.*denied"):
                output.onEnd()
        write.assert_called_once()
