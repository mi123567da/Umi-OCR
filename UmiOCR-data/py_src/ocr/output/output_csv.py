# 输出到csv表格文件

import csv

from umi_log import logger
from .output import Output
from .tools import getDataText


class OutputCsv(Output):
    def __init__(self, argd):
        self.encodings = [  # 保存编码优先级
            "ansi",  # Windows系统本地编码。在linux和macos下会抛出异常
            "ascii",  # 纯英
            "gbk",  # 简中
            "big5",  # 繁中
            "shift_jis",  # 日文
            "euc-kr",  # 韩文
            "utf-8",
        ]
        self.dir = argd["outputDir"]  # 输出路径（文件夹）
        self.fileName = argd["outputFileName"]  # 文件名
        self.outputPath = f"{self.dir}/{self.fileName}.csv"  # 输出路径
        self.ignoreBlank = argd["ignoreBlank"]  # 忽略空白文件
        self.writeLists = [["Name", "OCR", "Path"]]  # 输出内容列表（含表头）
        try:  # 覆盖创建临时文件
            with open(self.outputPath, "w", encoding="utf-8") as f:
                pass
        except Exception as e:
            raise Exception(f"Failed to create csv file. {e}\n创建csv文件失败。")

    def print(self, res):  # 输出图片结果
        if not res["code"] == 100 and self.ignoreBlank:
            return  # 忽略空白图片
        name = res["fileName"]
        path = res["path"]
        if res["code"] == 100:
            textOut = getDataText(res["data"])  # 获取拼接结果
        elif res["code"] == 101:
            textOut = ""
        else:
            textOut = f'[Error] OCR failed. Code: {res["code"]}, Msg: {res["data"]} .\n'
        self.writeLists.append([name, textOut, path])

    def onEnd(self):  # 结束时保存。
        # 按优先级选择能无损还原所有列的编码。
        encoding = "utf-8"
        for e in self.encodings:
            try:
                if all(
                    value.encode(e).decode(e) == value
                    for row in self.writeLists
                    for value in row
                ):
                    encoding = e
                    break
            except (LookupError, UnicodeError):
                continue
        logger.info(f"csv encoding: {encoding}")
        # 创建文件、输出
        try:
            with open(
                self.outputPath, "w", encoding=encoding, newline=""
            ) as f:  # 覆盖创建文件
                csv.writer(f).writerows(self.writeLists)
        except Exception as e:
            raise Exception(f"Failed to write csv file. {e}\n写入csv文件失败。")
