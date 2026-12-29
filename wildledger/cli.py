"""Compare a category export to the subset of questions in a quiz export."""
from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path
import os
import sys

from . import __version__, report
from .compare import compare, requires_review
from .demo import example
from .xmlread import InputError, parse, read


class Parser(ArgumentParser):
    def error(self, message):
        raise InputError("请提供题库和测验两份 XML，或单独用 --demo。运行 --help 查看参数。")


def local_path(path: Path):
    if os.name == "nt":
        if path.drive.startswith("\\\\") or ":" in str(path)[len(path.drive):]:
            raise InputError("请选择本机常规文件。")
        reserved = getattr(os.path, "isreserved", None)
        if reserved(str(path)) if reserved else path.is_reserved():
            raise InputError("请选择本机常规文件。")


def load(a: Path, b: Path):
    local_path(a)
    local_path(b)
    try:
        if a.samefile(b):
            raise InputError("两处指向同一文件。请分别提供原题库分类导出和测验导出。")
    except OSError:
        pass  # Let read identify the side, without displaying paths.
    inputs = []
    for side, path in (("原题库", a), ("测验", b)):
        try:
            inputs.append(read(path))
        except InputError as exc:
            raise InputError(f"{side}读取失败。{exc}") from None
    return inputs


def evaluate(args):
    parser = Parser(prog="wildledger", allow_abbrev=False,
                    description="核数页 · 只读复核两份 Moodle XML 的计算题设置和已保存行。",
                    epilog="退出码 0 所比项相同，1 有差异、需复核或无对象，2 输入或输出错误。")
    parser.add_argument("bank", type=Path, nargs="?", help="参照，原题库分类 XML")
    parser.add_argument("quiz", type=Path, nargs="?", help="目标，按测验导出的 XML")
    parser.add_argument("--demo", action="store_true", help="只使用内置虚构数据")
    parser.add_argument("--format", choices=("text", "json", "html"), help="默认打印文字摘要或按输出后缀选择")
    parser.add_argument("-o", "--output", type=Path, help="新建 .html、.json 或 .txt 报告，拒绝覆盖")
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    opts = parser.parse_args(args)
    mode = opts.format or "text"
    if opts.output:
        local_path(opts.output)
        mode = {".html": "html", ".json": "json", ".txt": "text"}.get(opts.output.suffix.lower())
        if not mode or (opts.format and opts.format != mode):
            raise InputError("报告后缀应为 .html、.json 或 .txt，并与格式一致。")
    if opts.demo and not (opts.bank or opts.quiz):
        inputs = [parse(data) for data in example()]
    elif not opts.demo and opts.bank and opts.quiz:
        inputs = load(opts.bank, opts.quiz)
    else:
        parser.error("input")
    result = compare(*inputs, demo=opts.demo)
    build = {"html": report.html, "json": report.json_text, "text": report.summary}[mode]
    content = build(result)
    if opts.output:
        try:
            with opts.output.open("xb") as output:
                output.write(content.encode("utf-8"))
        except FileExistsError:
            raise InputError("报告已存在，未覆盖。请换一个新文件名。") from None
        except OSError:
            raise InputError("报告写入失败，请检查目录和磁盘空间，忽略未写完的文件。") from None
        print("已新建报告。" + ("请复核结果。" if requires_review(result) else "所比项相同。"))
    else:
        sys.stdout.write(content)
    return int(requires_review(result))


def entry():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and not stream.isatty():
            stream.reconfigure(encoding="utf-8", newline="\n")
    try:
        return evaluate(sys.argv[1:])
    except InputError as exc:
        print(f"核数页 · {exc}", file=sys.stderr)
        return 2
    except (OSError, UnicodeError):
        print("核数页 · 文件或终端不可用，请检查本地运行环境。", file=sys.stderr)
        return 2
