# 单独txt文件

import os
from .output import Output
from .tools import getDataText


class OutputTxtIndividual(Output):
    def __init__(self, argd):
        super().__init__(argd)
        # 是否输出到原目录
        self.outputSource = argd["outputDirType"] == "source"

    def openOutputFile(self):
        pass  # 覆盖父类方法

    def print(self, res):  # 输出图片结果
        if not res["code"] == 100 and self.ignoreBlank:
            return  # 忽略空白图片
        textOut = ""
        if res["code"] == 100:
            textOut += getDataText(res["data"])  # 获取拼接结果
        elif res["code"] == 101:
            pass
        else:
            textOut += f'[Error] OCR failed. Code: {res["code"]}, Msg: {res["data"]}\n【异常】OCR识别失败。\n'
        if self.outputSource:  # 输出到原始路径
            base, _ = os.path.splitext(res["path"])
        else:  # 输出到指定路径
            name, _ = os.path.splitext(res["fileName"])
            base = os.path.join(self.dir, name)
        # 独占创建，重名时保留已有文件。
        path = base + ".txt"
        index = 2
        while True:
            try:
                f = open(path, "x", encoding="utf-8")
                break
            except FileExistsError:
                path = f"{base} ({index}).txt"
                index += 1
        with f:
            f.write(textOut)
