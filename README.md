# 年报新能源关注度分析系统


## 相关链接
通过网盘分享的文件：2001~2024年年报
链接: https://pan.baidu.com/s/1alS-fCTMExJ70KREMrXNaQ?pwd=1u4w 提取码: 1u4w 
--来自百度网盘超级会员v6的分享


通过网盘分享的文件：word2vec_models
链接: https://pan.baidu.com/s/1bfHteaDFYwkOG2zJP6K1Fw?pwd=pgz3 提取码: pgz3 
--来自百度网盘超级会员v6的分享

## 1. 系统概述

本系统是一个专门用于分析企业年报中对新能源相关内容关注度的Python工具，通过自动化处理多种格式的年报文件，提取关键章节并进行文本分析，最终量化企业对新能源领域的关注程度。

## 2. 核心功能

- **多格式文件支持**：自动处理PDF（使用PyMuPDF）、HTML、TXT格式的年报
- **智能章节提取**：自动识别并提取"管理层讨论与分析"(MD&A)章节
- **文本分析**：基于词典的新能源词汇统计与分析
- **多维度指标**：计算新能源词汇出现次数、占比
- **结构化输出**：生成CSV格式的分析结果，便于后续统计与可视化
- **词库扩充**：使用现有训练好的Word2Vec模型扩充新能源种子词典
- **公司筛选**：支持从文本文件或Excel文件中读取目标公司代码
- **详细日志记录**：将不同类型的日志分离到不同文件，便于问题排查和性能分析

## 3. 技术实现

### 3.1 主要模块

1. **文件读取模块**：根据文件类型选择合适的读取方法（PDF使用PyMuPDF）
2. **文本清洗模块**：去除噪声、规范化文本
3. **章节提取模块**：基于正则表达式和启发式规则提取MD&A章节
4. **分词与去停用词模块**：使用结巴分词进行中文分词
5. **词库扩充模块**：使用现有Word2Vec模型从语料中扩充新能源词典
6. **指标计算模块**：计算新能源关注度相关指标
7. **结果处理模块**：整合分析结果并输出
8. **日志记录模块**：将不同类型的日志分离到不同文件，便于问题排查和性能分析

### 3.2 关键流程

```
文件读取 → 文本清洗 → 章节提取(MD&A) → 分词与去停用词 → 指标计算 → 结果输出
```

## 4. 安装与配置

### 4.1 安装依赖

```bash
pip install pandas tqdm jieba gensim pymupdf beautifulsoup4 lxml regex openpyxl
```

### 4.2 项目结构

```
2026_2/
├── 年报分析.py              # 主程序
├── README.md               # 本说明文件
├── 测试报告.md              # 测试报告
├── 2001~2024年年报/         # 年报文件目录
│   ├── 2001-2024年A股年报PDF格式/
│   │   ├── 1991_1份.zip
│   │   └── ...
│   └── 2001-2024年A股年报TXT格式/
│       ├── 1991_1份.zip
│       └── ...
├── models/                  # 模型目录
│   ├── baike_26g_news_13g_novel_229g.bin
│   ├── baike_26g_news_13g_novel_229g.model
│   ├── baike_26g_news_13g_novel_229g.model.trainables.syn1.npy
│   └── baike_26g_news_13g_novel_229g.model.wv.vectors.npy
├── dicts/                   # 词典和停用词目录
│   ├── filtered_unique_similar_words（新能源政策词典）.txt
│   ├── 中文停用词（中国人民大学）.txt
│   ├── 合并去重后停用词合集.txt
│   ├── 哈工大停用词.txt
│   ├── 四川大学机器智能实验室停用词库.txt
│   └── 百度停用词.txt
├── 目标公司编号/             # 目标公司代码文件
│   ├── 公司代码+年份.xls
│   └── 公司代码.xlsx
├── logs/                    # 日志文件目录（自动创建）
│   ├── analysis.log         # 分析结果日志
│   ├── env.log              # 环境信息日志
│   ├── main.log             # 主程序运行日志
│   ├── model.log            # 模型运行日志
│   └── unzip.log            # 解压文件日志
├── outputs/                 # 输出文件目录（自动创建）
│   ├── ne_attention.csv     # 新能源关注度分析结果CSV文件
```

## 5. 使用方法

### 5.1 基本使用流程

1. **准备数据**：将年报文件放入 `2001~2024年年报` 目录
2. **扩充词库**（可选）：使用Word2Vec扩充新能源种子词典
3. **分析年报**：使用原始或扩展词典分析年报
4. **查看结果**：查看 `outputs` 目录下的CSV文件和 `logs` 目录下的日志文件

### 5.2 命令行使用

#### 5.2.1 扩充词库

```bash
python 年报分析.py --expand_dict \
    --corpus_dir "2001~2024年年报" \
    --seed_dict "dicts/filtered_unique_similar_words（新能源政策词典）.txt" \
    --stopwords "dicts/合并去重后停用词合集.txt" \
    --model_path "models/baike_26g_news_13g_novel_229g.model" \
    --similarity_threshold 0.6
```

#### 5.2.2 分析年报

```bash
# 从Excel文件读取目标公司代码（使用原始种子词袋）
python 年报分析.py \
    --reports_dir "2001~2024年年报" \
    --seed_dict "dicts/filtered_unique_similar_words（新能源政策词典）.txt" \
    --stopwords "dicts/合并去重后停用词合集.txt" \
    --use_mdna \
    --out_csv "outputs/ne_attention.csv" \
    --target_stocks "目标公司编号/公司代码.xlsx"

# 使用扩展后的词袋进行分析
python 年报分析.py \
    --reports_dir "2001~2024年年报" \
    --seed_dict "dicts/filtered_unique_similar_words（新能源政策词典）.txt" \
    --stopwords "dicts/合并去重后停用词合集.txt" \
    --use_mdna \
    --out_csv "outputs/ne_attention_expanded.csv" \
    --target_stocks "目标公司编号/公司代码.xlsx" \
    --use_expanded_dict \
    --expanded_dict_path "dicts/ne_expanded.txt"
```

### 5.3 批处理命令

为了方便用户快速执行系统功能，以下是完整的批处理命令示例：

#### 5.3.1 扩充词库批处理文件 (`expand_dict.bat`)

```bat
@echo off

rem 扩充新能源种子词典
echo 开始扩充新能源种子词典...

python 年报分析.py --expand_dict ^
    --corpus_dir "2001~2024年年报" ^
    --seed_dict "dicts/filtered_unique_similar_words（新能源政策词典）.txt" ^
    --stopwords "dicts/合并去重后停用词合集.txt" ^
    --model_path "models/baike_26g_news_13g_novel_229g.model" ^
    --similarity_threshold 0.6

echo 词库扩充完成！
pause
```

#### 5.3.2 分析年报批处理文件 (`analyze_reports.bat`)

```bat
@echo off

rem 分析年报新能源关注度
echo 开始分析年报新能源关注度...

python 年报分析.py ^
    --reports_dir "2001~2024年年报" ^
    --seed_dict "dicts/filtered_unique_similar_words（新能源政策词典）.txt" ^
    --stopwords "dicts/合并去重后停用词合集.txt" ^
    --out_csv "outputs/ne_attention.csv" ^
    --use_mdna ^
    --target_stocks "目标公司编号/公司代码.xlsx"

echo 年报分析完成！结果已保存到 outputs/ne_attention.csv
pause
```

#### 5.3.3 分析年报（使用原始词典）批处理文件 (`analyze_reports_original.bat`)

```bat
@echo off

rem 使用原始种子词典分析年报
echo 开始使用原始种子词典分析年报...

python 年报分析.py ^
    --reports_dir "2001~2024年年报" ^
    --seed_dict "dicts/filtered_unique_similar_words（新能源政策词典）.txt" ^
    --stopwords "dicts/合并去重后停用词合集.txt" ^
    --out_csv "outputs/ne_attention_original.csv" ^
    --use_mdna ^
    --target_stocks "目标公司编号/公司代码.xlsx"

echo 年报分析完成！结果已保存到 outputs/ne_attention_original.csv
pause
```

#### 5.3.4 自定义年份范围分析批处理文件 (`analyze_by_year.bat`)

```bat
@echo off

rem 自定义年份范围分析
echo 开始分析2015-2020年年报...

python 年报分析.py ^
    --reports_dir "2001~2024年年报" ^
    --seed_dict "dicts/filtered_unique_similar_words（新能源政策词典）.txt" ^
    --stopwords "dicts/合并去重后停用词合集.txt" ^
    --out_csv "outputs/ne_attention_2015-2020.csv" ^
    --use_mdna ^
    --target_stocks "目标公司编号/公司代码.xlsx" ^
    --start_year 2015 ^
    --end_year 2020

echo 年报分析完成！结果已保存到 outputs/ne_attention_2015-2020.csv
pause
```

#### 5.3.5 综合功能批处理文件 (`comprehensive_analysis.bat`)

```bat
@echo off

rem 综合分析示例：解压指定年份范围的文件，使用扩展词典进行分析

echo 开始综合分析...
echo 1. 解压2018-2024年的zip文件...
python 年报分析.py ^
    --reports_dir "2001~2024年年报" ^
    --seed_dict "dicts/filtered_unique_similar_words（新能源政策词典）.txt" ^
    --stopwords "dicts/合并去重后停用词合集.txt" ^
    --out_csv "outputs/comprehensive_analysis.csv" ^
    --use_mdna ^
    --target_stocks "目标公司编号/公司代码.xlsx" ^
    --start_year 2018 ^
    --end_year 2024 ^
    --use_expanded_dict ^
    --expanded_dict_path "dicts/ne_expanded.txt"

echo 综合分析完成！结果已保存到 outputs/comprehensive_analysis.csv
pause
```

#### 5.3.6 仅解压文件批处理文件 (`extract_zip_only.bat`)

```bat
@echo off

rem 仅解压指定年份范围的zip文件，不进行分析

echo 开始解压文件...
python 年报分析.py ^
    --reports_dir "2001~2024年年报" ^
    --no_score ^
    --start_year 2010 ^
    --end_year 2024

echo 文件解压完成！
pause
```

#### 5.3.7 批处理文件使用说明

1. **创建批处理文件**：将以上批处理命令复制到文本编辑器中，保存为对应名称的 `.bat` 文件（例如 `expand_dict.bat`）
2. **保存位置**：将保存的批处理文件放到项目根目录（与 `年报分析.py` 同一目录）
3. **运行方式**：双击运行对应功能的批处理文件
4. **参数修改**：根据需要修改批处理文件中的参数，例如：
   - 修改 `--target_stocks` 参数指定不同的公司代码文件
   - 修改 `--start_year` 和 `--end_year` 参数调整年份范围
   - 修改 `--seed_dict` 和 `--expanded_dict_path` 参数使用不同的词典
5. **查看结果**：
   - 查看 `logs/` 目录下的日志文件了解详细运行状态
   - 分析结果将保存到 `outputs/` 目录下的CSV文件中

#### 5.3.8 批处理文件功能总结

| 批处理文件 | 主要功能 | 适用场景 |
|-----------|---------|----------|
| `expand_dict.bat` | 扩充新能源种子词典 | 需要扩展词典时使用 |
| `analyze_reports.bat` | 使用扩展词典分析年报 | 常规分析时使用 |
| `analyze_reports_original.bat` | 使用原始词典分析年报 | 对比分析时使用 |
| `analyze_by_year.bat` | 分析指定年份范围的年报 | 特定年份分析时使用 |
| `comprehensive_analysis.bat` | 解压+分析综合功能 | 一站式分析时使用 |
| `extract_zip_only.bat` | 仅解压文件，不分析 | 预处理文件时使用 |

## 6. 核心参数

| 参数 | 说明 | 默认值 | 示例 |
|-----|------|--------|------|
| `--reports_dir` | 年报文件目录 | `2001~2024年年报` | `"2001~2024年年报"` |
| `--seed_dict` | 新能源词典文件路径 | `dicts/filtered_unique_similar_words（新能源政策词典）.txt` | `dicts/filtered_unique_similar_words（新能源政策词典）.txt` |
| `--stopwords` | 停用词表文件路径 | `dicts/合并去重后停用词合集.txt` | `dicts/合并去重后停用词合集.txt` |
| `--use_mdna` | 是否只统计MD&A章节 | `False` | `--use_mdna` |
| `--out_csv` | 输出CSV文件路径 | `outputs/ne_attention.csv` | `outputs/ne_attention.csv` |
| `--target_stocks` | 目标公司代码文件路径（支持.txt和.xlsx） | `目标公司编号/公司代码.xlsx` | `目标公司编号/公司代码.xlsx` |
| `--expand_dict` | 是否执行词库扩充 | `False` | `--expand_dict` |
| `--corpus_dir` | 语料库目录（用于词库扩充） | `2001~2024年年报` | `"2001~2024年年报"` |
| `--model_path` | 现有训练好的Word2Vec模型路径 | `models/baike_26g_news_13g_novel_229g.model` | `models/baike_26g_news_13g_novel_229g.model` |
| `--similarity_threshold` | 相似度阈值 | `0.6` | `0.7` |
| `--use_expanded_dict` | 评分时是否使用扩展后的词袋 | `False` | `--use_expanded_dict` |
| `--expanded_dict_path` | 扩展后的词袋路径 | `dicts/ne_expanded.txt` | `dicts/ne_expanded.txt` |
| `--no_score` | 是否不执行评分分析 | `False` | `--no_score` |
| `--start_year` | 开始年份（用于解压zip文件） | `2001` | `2010` |
| `--end_year` | 结束年份（用于解压zip文件） | `2024` | `2020` |
| `--no_extract_zip` | 是否不解压zip文件 | `False` | `--no_extract_zip` |

## 7. 输出结果

系统输出的CSV文件包含以下关键字段：

- `stkcd`：股票代码
- `year`：年报年份
- `file`：文件名
- `mdna_found`：是否成功提取MD&A章节
- `ne_count`：新能源相关词汇出现次数
- `total_tokens`：总词语数量
- `ne_ratio`：新能源词汇占比
- `meta_json`：元数据（提取章节的详细信息）

## 8. 高级功能

### 8.1 词库扩充机制

1. **加载现有Word2Vec模型**：从指定路径加载训练好的模型
2. **处理语料**：读取年报文件，提取MD&A章节，进行分词
3. **相似度计算**：计算分词与种子词典中词语的余弦相似度
4. **扩充词袋**：将相似度超过阈值的词语添加到词袋中
5. **保存扩充词典**：将扩充后的词典保存到指定路径（默认：dicts/ne_expanded.txt）

### 8.2 公司代码读取支持

#### 8.2.1 Excel文件格式

系统支持三种Excel文件格式：
1. **使用"公司代码"列名**
2. **使用"stkcd"列名**
3. **使用第一列**（无列名或任意列名）

#### 8.2.2 文本文件格式

文本文件格式为每行一个公司代码：

```
000001
000002
600036
```

### 8.3 日志记录功能

系统提供了详细的日志记录功能，将不同类型的日志分离到不同文件中，便于问题排查和性能分析。

#### 8.3.1 日志文件说明

| 日志文件 | 用途 | 内容示例 |
|---------|------|----------|
| `logs/main.log` | 主程序运行日志 | 程序启动/结束、参数配置、文件处理进度 |
| `logs/unzip.log` | 解压文件日志 | 解压进度、年份范围、文件处理状态 |
| `logs/model.log` | 模型运行日志 | 模型加载、语料处理、词库扩充过程 |
| `logs/analysis.log` | 分析结果日志 | 每个文件的分析结果、统计信息 |
| `logs/env.log` | 环境信息日志 | Python版本、操作系统、命令行参数 |

#### 8.3.2 日志内容示例

##### 分析日志 (`logs/analysis.log`)

```
2026-02-03 15:05:00 - INFO - 文件: 000001_2020.pdf, 股票代码: 000001, 年份: 2020, MD&A找到: True, 新能源词汇数: 15, 总词数: 1000, 占比: 0.0150
2026-02-03 15:05:01 - INFO - 文件: 000002_2020.pdf, 股票代码: 000002, 年份: 2020, MD&A找到: True, 新能源词汇数: 20, 总词数: 1200, 占比: 0.0167
2026-02-03 15:05:30 - INFO - ===== 分析统计 =====
2026-02-03 15:05:30 - INFO - 处理文件数: 100
2026-02-03 15:05:30 - INFO - MD&A提取成功数: 95
2026-02-03 15:05:30 - INFO - MD&A提取成功率: 95.00%
2026-02-03 15:05:30 - INFO - 总词数: 120000
2026-02-03 15:05:30 - INFO - 新能源词汇总数: 1800
2026-02-03 15:05:30 - INFO - 平均每文件词数: 1200.00
2026-02-03 15:05:30 - INFO - 平均每文件新能源词汇数: 18.00
2026-02-03 15:05:30 - INFO - 整体新能源词汇占比: 0.0150
2026-02-03 15:05:30 - INFO - ===================
```

##### 解压日志 (`logs/unzip.log`)

```
2026-02-03 14:30:00 - INFO - 开始解压zip文件，年份范围: 2001-2024
2026-02-03 14:30:01 - INFO - 找到 10 个zip文件
2026-02-03 14:30:05 - INFO - 成功解压: 年_2020份.zip -> 年_2020份, 用时: 0.5秒
2026-02-03 14:30:10 - INFO - zip文件解压完成，用时: 9.2秒
2026-02-03 14:30:10 - INFO - 解压成功: 8个, 跳过: 2个, 错误: 0个
```

#### 8.3.3 日志使用建议

1. **问题排查**：当程序出现异常时，首先查看 `logs/main.log` 和对应功能的日志文件
2. **性能分析**：通过日志中的时间记录，分析程序瓶颈所在
3. **结果验证**：通过 `logs/analysis.log` 验证分析结果的可靠性
4. **运行监控**：实时查看日志文件，了解程序运行状态

## 9. 注意事项

1. **年报文件命名**：建议使用`{股票代码}_{年份}.{扩展名}`格式，如`000001_2023.pdf`
2. **Word2Vec模型**：需要预先训练好的模型，支持gensim格式
3. **内存要求**：处理大量年报时可能需要较大内存
4. **计算时间**：词库扩充和年报分析可能需要较长时间，取决于文件数量和大小
5. **目录创建**：`logs`和`outputs`目录会自动创建，无需手动创建
6. **停用词选择**：`dicts`目录下有多个停用词表，可根据需要选择使用
7. **日志管理**：日志文件会随着程序运行不断增长，建议定期清理或归档

## 10. 应用场景

1. **投资研究**：分析上市公司对新能源领域的战略关注度
2. **行业分析**：比较不同行业对新能源的关注程度
3. **趋势追踪**：追踪企业对新能源关注度的变化趋势
4. **政策影响评估**：评估新能源政策对企业战略的影响

## 11. 系统优势

- **多格式兼容**：支持多种年报格式
- **智能提取**：自动定位MD&A章节
- **高容错性**：部分文件异常不影响整体运行
- **可扩展性**：词典和规则可灵活扩展
- **结构化输出**：便于后续分析和可视化
- **词库扩充**：利用现有Word2Vec模型自动扩充专业词典
- **Excel支持**：方便管理目标公司代码
- **详细日志**：多维度日志记录，便于问题排查和性能分析
- **环境信息**：自动记录运行环境，便于跨环境问题排查

本系统为研究企业在新能源领域的战略布局提供了一种量化分析方法，可作为投资决策和行业研究的有力工具。