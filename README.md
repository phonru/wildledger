# 核数页 · Wildledger 1.0.0

**[下载 wildledger-1.0.0.pyz](https://github.com/phonru/wildledger/raw/refs/heads/main/releases/wildledger-1.0.0.pyz)**　使用 Python 3.10 或更新版本运行，命令见下文。

拿到一份原题库分类导出和一份按测验导出的 Moodle XML，怎样检查后者还留有哪些通配符数据？核数页按测验中的计算题逐题列出两侧定义、保存行的编号和文字差异。报告可离线筛选、打印或另存 JSON。程序只读源文件，使用 Python 3.10+ 标准库。

[下载程序](releases/wildledger-1.0.0.pyz) · [打开虚构示例](screens/demo.html) · [窄屏截图](screens/mobile.png)

![两份 XML 里调换了顺序的通配符定义和编号明细](screens/desktop.png)

## 先看一处差异

在下载的程序旁打开终端，运行下面的命令。输出文件名必须尚不存在。

```powershell
python wildledger-1.0.0.pyz --demo -o demo.html
```

用近期 Edge 或 Chrome 打开 demo.html。示例故意保留问题，因此退出码为 1。默认选中的测验 #003 对应题库 #004。题库里的第 1 个定义在测验排第 2。编号 1 从 12 变成 12.0，报告只写“文字变化”。编号 2 仅在题库可见。再点测验 #004，两边都没保存行，报告会提醒检查参照。演示片段只用来核对结构，不是可供导入的试题。

## 复核自己的导出

1. 准备同一来源的**原题库分类** XML 和测验 XML。不要用单题导出或插件生成的副本当作唯一基准。先检查测验是否固定了旧版本。请保留原始文件和换行，不必上传它们。
2. 把下列示例文件名换成本机路径。第一份是参照，第二份决定要核对哪些题。只在大题库里出现的题不会列成缺失。程序拒绝同一文件的两个路径。
3. 在报告里按状态筛选，或输入文件中的题目节点序号。每个序号从 1 数起，包含分类节点和其他题型。按两边的文件行号打开源文核实。如果 XML 压在同一行，按题目和题内定义序号定位，再找对应的 number。
4. 可打印当前题的当前定义和当前页明细。完整复核结果用“下载完整 JSON”。报告不写文件名、题名、题号原文、题面、答案、变量名或保存值。题序、计数、记录编号和行号仍可能透露结构，转交前请确认范围。

```powershell
python wildledger-1.0.0.pyz "原始分类.xml" "测验.xml" -o 核对.html
python wildledger-1.0.0.pyz "原始分类.xml" "测验.xml" -o 结果.json
python wildledger-1.0.0.pyz "原始分类.xml" "测验.xml"
```

没有输出路径时默认打印文字摘要，可用 `--format text`、`--format html` 或 `--format json` 指定标准输出。写文件请用新文件名，后缀支持 .txt、.html 和 .json。退出码 0 表示这次确有计算题且所比项均相同。1 表示存在差异、待核实、未配对或没有可查对象。2 表示输入输出或命令错误。

## 判读边界

| 结果 | 如何处理 |
| --- | --- |
| 有差异 | 查看只在一侧的同名定义、设置、行数和编号。按 XML 解码后的文字比较，保留数值的写法。不能据此认定数据丢失。 |
| 待核实 | 原题库没有保存行、两边都空、定义或编号重复、计数存疑等。遇结构歧义时整题停止对照。 |
| 未配对 | 检查两边的识别字段和版本。重复题号、按名称回退时重名、非空题号冲突、题面文字不同等均会阻止自动配对。 |
| 所比项相同 | 只限支持的通配符定义和明细。仍须检查真实版本、目标站点的共享数据及导入结果。 |

- 支持 calculated、calculatedsimple、calculatedmulti。两边同题型、题号各自唯一、题名和题面文字相同才按号配对。题号缺失时要求同类型题名双方唯一、题面文字相同，且题号未被另一题占用。不解析题面里的 HTML，不比较公式、附件或学生数据。
- 定义名称区分大小写，逐项对照共享状态、定义类型、分布、上下界、小数位、itemcount 与 number_of_items。编号按正整数配对，顺序无关。声明数可以小于实际保存行数，报告会提醒核实。缺口给出首个缺号。JSON 的 datasets 按题库原序再接测验新增定义，rows 只列不同的编号，每项为 `[编号, 题库值所在行, 测验值所在行]`，缺一侧为 null。仅在单侧的定义以整体为单位列示。
- 每份最多 16 MiB、12,000 个题目节点、2,000 道计算题、6,000 个定义和 60,000 行，另限 280,000 个元素、48 层和 6 位编号或计数。只读常规本机 UTF-8 XML 1.0 文件，根元素为 quiz。不支持 DTD、自定义实体或命名空间。请使用维护中的 Python 和 XML 解析库。
- 依据 [Moodle 4.5 的 XML 写出结构](https://github.com/moodle/moodle/blob/MOODLE_405_STABLE/question/format/xml/format.php#L1522-L1556) 和[计算题数据读取逻辑](https://github.com/moodle/moodle/blob/MOODLE_405_STABLE/question/type/calculated/questiontype.php#L98-L141) 独立编写。没有集成 Moodle，也不修改题库。导出可能是不同版本，重新导入时也可能复用已有的共享定义。

## 验收与构建

在源码的项目目录运行。构建与单元测试只用 Python。浏览器验收另需 Node.js、Playwright 和 Edge 或 Chromium。

```powershell
python -B build.py
python -B -X utf8 -m unittest discover -s tests -v
node tests/browser.cjs
```

在 Windows、Python 3.13 和 Edge 实测 34 项 Python 测试、729 组独立构造的编号对照，命令行不同输出、同路径与硬链接拒绝、重复构建。浏览器实测 320 至 1024 像素六种宽度及桌面、键盘操作、A4 打印、两份各 2,000 题与 60,000 行、JSON 下载回读、空对象和翻页。用自制 XML 检查了报告不会带入植入的题面和数值标记。未在 Moodle 环境实测，未使用真实题库，尚未验证其他操作系统。下一步需由有权限的教学人员在隔离环境比较同一版本的两种导出路径。

## 本地开发环境

发布包已在 releases 目录。用 Python 3.10+ 执行 `python build.py` 重建。自动化浏览器测试另用 Node.js 24 和 Playwright，可使用近期 Edge 或 Playwright Chromium。测试临时输出不进入发布包。

## 许可

Copyright (c) 2026 phonru

本项目采用 [MIT + NO CLAUDE License（MITNC-1.0）](LICENSE)。这是带有 Anthropic 排除条款的源码可用许可证。使用和再分发须遵守完整许可，包括第 2 条及其独立用户例外。第三方软件和标准保留各自的权利与条款。

Source available under [MITNC-1.0](LICENSE), with an Anthropic exclusion. See the [original license text](https://github.com/the-shop/mitnc/blob/v1.0/LICENSE).
