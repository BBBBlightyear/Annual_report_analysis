import os
import re
import regex as regx
import glob
import json
import math
import argparse
import logging
import time
from dataclasses import dataclass
from typing import Dict, List, Tuple, Optional, Set

import pandas as pd
from tqdm import tqdm
import jieba
from gensim.models import Word2Vec
import shutil
import zipfile

# 配置日志

# 创建日志目录
os.makedirs('logs', exist_ok=True)

# 主日志配置
main_logger = logging.getLogger('main')
main_logger.setLevel(logging.INFO)

# 文件处理器
main_file_handler = logging.FileHandler('logs/main.log')
main_file_handler.setLevel(logging.INFO)

# 控制台处理器
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)

# 日志格式
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
main_file_handler.setFormatter(formatter)
console_handler.setFormatter(formatter)

# 添加处理器
main_logger.addHandler(main_file_handler)
main_logger.addHandler(console_handler)

# 解压日志
unzip_logger = logging.getLogger('unzip')
unzip_logger.setLevel(logging.INFO)
unzip_file_handler = logging.FileHandler('logs/unzip.log')
unzip_file_handler.setLevel(logging.INFO)
unzip_file_handler.setFormatter(formatter)
unzip_logger.addHandler(unzip_file_handler)

# 模型日志
model_logger = logging.getLogger('model')
model_logger.setLevel(logging.INFO)
model_file_handler = logging.FileHandler('logs/model.log')
model_file_handler.setLevel(logging.INFO)
model_file_handler.setFormatter(formatter)
model_logger.addHandler(model_file_handler)

# 分析日志
analysis_logger = logging.getLogger('analysis')
analysis_logger.setLevel(logging.INFO)
analysis_file_handler = logging.FileHandler('logs/analysis.log')
analysis_file_handler.setLevel(logging.INFO)
analysis_file_handler.setFormatter(formatter)
analysis_logger.addHandler(analysis_file_handler)

# 环境日志
env_logger = logging.getLogger('env')
env_logger.setLevel(logging.INFO)
env_file_handler = logging.FileHandler('logs/env.log')
env_file_handler.setLevel(logging.INFO)
env_file_handler.setFormatter(formatter)
env_logger.addHandler(env_file_handler)

# 导出为全局变量
logger = main_logger

# ---------- 文本读取：pdf/html/txt ----------
def read_text(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".txt":
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    if ext in [".html", ".htm"]:
        from bs4 import BeautifulSoup
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            html = f.read()
        soup = BeautifulSoup(html, "lxml")
        return soup.get_text("\n")

    if ext == ".pdf":
        try:
            import fitz  # PyMuPDF
            texts = []
            with fitz.open(path,flags=fitz.FLAG_PDF_LENITENCY_LOW) as pdf:
                for page in pdf:
                    t = page.get_text() or ""
                    if t:
                        texts.append(t)
            return "\n".join(texts)
        except ImportError:
            raise ImportError(f"处理PDF文件需要PyMuPDF模块，请先安装: pip install pymupdf")
        except Exception as e:
            # 当PDF文件解析失败时，返回空字符串，允许程序继续运行
            import logging
            logging.error(f"处理PDF文件时出错: {path}, 错误: {str(e)}")
            return ""

    raise ValueError(f"Unsupported file type: {ext} ({path})")


# ---------- 文本清洗 ----------
def normalize_text(s: str) -> str:
    # 去掉常见噪声：多余空白、页眉页脚式重复、异常空格
    s = s.replace("\u3000", " ").replace("\xa0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s)

    # 去掉页码类噪声（可按你的年报特征继续加规则）
    s = re.sub(r"第\s*\d+\s*页\s*/\s*共\s*\d+\s*页", "", s)
    s = re.sub(r"Page\s*\d+\s*of\s*\d+", "", s, flags=re.IGNORECASE)

    return s


# ---------- 抽取"管理层讨论与分析"章节（启发式，覆盖大多数A股年报写法） ----------
MDNA_START_PATTERNS = [
    r"管理层讨论与分析",
    r"经营情况讨论与分析",
    r"董事会报告",  # 有些年报把MD&A并入董事会报告
]
# 常见"下一章"标题，用于截断
SECTION_END_HINTS = [
    r"公司治理",
    r"重要事项",
    r"股份变动及股东情况",
    r"财务报告",
    r"审计报告",
    r"内部控制",
    r"环境与社会责任",
    r"独立董事",
    r"监事会报告",
]


def extract_mdna(text: str) -> Tuple[str, Dict]:
    """
    返回：(mdna_text, meta)
    meta里给出命中的起止位置与命中规则，便于你抽样核查。
    """
    t = text

    # 为了更稳，做一个"弱标题化"：把明显的标题单独成行
    # 例如：把"第五节 管理层讨论与分析"这类标题前后加换行
    t2 = regx.sub(r"(\n?\s*(第\s*[一二三四五六七八九十\d]+\s*(节|章|部分)\s*).{0,30}\n?)",
                  lambda m: "\n" + m.group(0).strip() + "\n", t)

    # 找开始
    start_idx = -1
    start_pat = None
    for pat in MDNA_START_PATTERNS:
        m = re.search(pat, t2)
        if m:
            start_idx = m.start()
            start_pat = pat
            break

    if start_idx == -1:
        return "", {"found": False, "reason": "no_start_pattern"}

    # 从开始往后找结束：优先找"下一章标题提示词"，否则截到文末
    after = t2[start_idx:]
    end_idx_local = None
    end_hit = None

    # 先找明显章节标题（"第X节/章 …"）作为候选结束点
    # 找到开始后面的第2个标题（第1个通常就是本章标题）
    title_iter = list(regx.finditer(r"\n\s*第\s*[一二三四五六七八九十\d]+\s*(节|章|部分)\s*[^\n]{0,40}\n", after))
    if len(title_iter) >= 2:
        end_idx_local = title_iter[1].start()
        end_hit = "next_chapter_title"

    # 如果没找到章节标题，再用 end hints（公司治理/重要事项/财务报告等）截断
    if end_idx_local is None:
        best_pos = None
        best_hint = None
        for hint in SECTION_END_HINTS:
            m2 = re.search(hint, after)
            if m2:
                pos = m2.start()
                if best_pos is None or pos < best_pos:
                    best_pos = pos
                    best_hint = hint
        if best_pos is not None and best_pos > 50:  # 防止误命中太靠前
            end_idx_local = best_pos
            end_hit = f"end_hint:{best_hint}"

    if end_idx_local is None:
        mdna = after
        end_idx = len(t2)
        end_hit = "to_end"
    else:
        mdna = after[:end_idx_local]
        end_idx = start_idx + end_idx_local

    meta = {
        "found": True,
        "start_idx": start_idx,
        "end_idx": end_idx,
        "start_pat": start_pat,
        "end_rule": end_hit,
        "mdna_len": len(mdna),
    }
    return mdna, meta


# ---------- 分词 + 去停用词 ----------
def load_wordlist(path: str) -> List[str]:
    """
    加载词表文件
    
    Args:
        path: 文件路径
        
    Returns:
        词表列表，如果文件不存在或读取失败返回空列表
    """
    words = []
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                w = line.strip()
                if w:
                    words.append(w)
    except FileNotFoundError:
        print(f"Warning: Wordlist file not found: {path}")
    except Exception as e:
        print(f"Error reading wordlist file {path}: {e}")
    return words

def load_stocks_from_excel(excel_path: str) -> List[str]:
    """
    从Excel文件中读取公司代码
    
    Args:
        excel_path: Excel文件路径
    
    Returns:
        公司代码列表
    """
    try:
        df = pd.read_excel(excel_path)
        # 假设公司代码在第一列，或者列名为"公司代码"或"stkcd"
        if "公司代码" in df.columns:
            codes = df["公司代码"].tolist()
        elif "stkcd" in df.columns:
            codes = df["stkcd"].tolist()
        else:
            # 如果没有明确的列名，使用第一列
            codes = df.iloc[:, 0].tolist()
        
        # 清理数据：转换为字符串，去除空白，过滤空值
        cleaned_codes = []
        for code in codes:
            if pd.notna(code):
                code_str = str(code).strip()
                if code_str:
                    cleaned_codes.append(code_str)
        
        return cleaned_codes
    except Exception as e:
        print(f"Error reading Excel file {excel_path}: {e}")
        return []


def tokenize_zh(text: str, stopwords: set) -> List[str]:
    # 只保留中英文数字，但这里计数重点在中文词
    text = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]+", " ", text)
    toks = jieba.lcut(text, cut_all=False)

    out = []
    for w in toks:
        w = w.strip()
        if not w:
            continue
        if w in stopwords:
            continue
        # 过滤太短、纯数字
        if len(w) < 2:
            continue
        if w.isdigit():
            continue
        out.append(w)
    return out


# ---------- 用现有word2vec模型扩充词库 ----------
def expand_dict_with_word2vec(corpus_dir: str, seed_words: List[str], output_dict: str, stopwords: set, model_path: str, threshold: float = 0.6):
    """
    使用现有的训练好的Word2Vec模型扩充新能源种子词典
    
    Args:
        corpus_dir: 年报文件目录
        seed_words: 初始新能源种子词
        output_dict: 输出扩充后的词典路径
        stopwords: 停用词集合
        model_path: 现有训练好的Word2Vec模型路径
        threshold: 相似度阈值
    """
    start_time = time.time()
    model_logger.info(f"开始扩充词典，种子词数量: {len(seed_words)}, 阈值: {threshold}")
    
    # 加载现有的Word2Vec模型
    try:
        from gensim.models import Word2Vec
        model_load_start = time.time()
        model = Word2Vec.load(model_path)
        model_load_end = time.time()
        model_logger.info(f"Loaded existing Word2Vec model from {model_path}, 用时: {model_load_end - model_load_start:.2f}秒")
    except Exception as e:
        model_logger.error(f"Error loading Word2Vec model: {e}")
        return
    
    # 读取语料并分词
    all_tokens = set()
    exts = ["pdf", "html", "htm", "txt"]
    files = []
    for ext in exts:
        files.extend(glob.glob(os.path.join(corpus_dir, "**", f"*.{ext}"), recursive=True))
    
    model_logger.info(f"找到 {len(files)} 个语料文件")
    
    corpus_process_start = time.time()
    processed_files = 0
    error_files = 0
    
    for file_path in tqdm(files, desc="Processing corpus"):
        try:
            text = read_text(file_path)
            text = normalize_text(text)
            # 提取MD&A章节以获得更相关的语料
            mdna, _ = extract_mdna(text)
            if mdna.strip():
                text = mdna
            tokens = tokenize_zh(text, stopwords)
            all_tokens.update(tokens)
            processed_files += 1
        except Exception as e:
            model_logger.error(f"Error processing {file_path}: {e}")
            error_files += 1
    
    corpus_process_end = time.time()
    model_logger.info(f"语料处理完成，处理文件数: {processed_files}, 错误文件数: {error_files}, 唯一词数: {len(all_tokens)}, 用时: {corpus_process_end - corpus_process_start:.2f}秒")
    
    if not all_tokens:
        model_logger.warning("No valid tokens found in corpus.")
        return
    
    # 扩展词典
    expanded_words = set(seed_words)
    word_bag = set(seed_words)  # 现有词袋
    
    model_logger.info(f"Processing {len(all_tokens)} unique tokens...")
    
    similarity_start = time.time()
    added_words = 0
    
    for token in tqdm(all_tokens, desc="Calculating similarity"):
        if token in model.wv:
            # 计算该词与词袋中所有词的相似度
            max_similarity = 0.0
            for word in word_bag:
                if word in model.wv:
                    try:
                        similarity = model.wv.similarity(token, word)
                        if similarity > max_similarity:
                            max_similarity = similarity
                    except Exception as e:
                        model_logger.debug(f"Error calculating similarity between {token} and {word}: {e}")
            
            # 如果最大相似度超过阈值，添加到词袋中
            if max_similarity > threshold:
                expanded_words.add(token)
                added_words += 1
    
    similarity_end = time.time()
    model_logger.info(f"相似度计算完成，添加新词: {added_words}, 用时: {similarity_end - similarity_start:.2f}秒")
    
    # 保存扩充后的词典
    save_start = time.time()
    os.makedirs(os.path.dirname(output_dict), exist_ok=True)
    with open(output_dict, "w", encoding="utf-8") as f:
        for word in sorted(expanded_words):
            f.write(f"{word}\n")
    save_end = time.time()
    
    model_logger.info(f"Expanded dictionary saved to {output_dict}, 用时: {save_end - save_start:.2f}秒")
    model_logger.info(f"Original seed words: {len(seed_words)}")
    model_logger.info(f"Expanded dictionary size: {len(expanded_words)}")
    model_logger.info(f"Added {len(expanded_words) - len(seed_words)} new words")
    
    total_time = time.time() - start_time
    model_logger.info(f"词典扩充完成，总用时: {total_time:.2f}秒")


# ---------- 指标计算：新能源关注度 ----------
@dataclass
class ScoreResult:
    stkcd: str
    year: int
    file: str
    mdna_found: bool
    ne_count: int
    total_tokens: int
    ne_ratio: float
    meta_json: str

# ---------- 指标计算：新能源关注度 ----------
# 计算新能源关注度指标
def compute_score(tokens: List[str], ne_dict: set) -> Tuple[int, int, float]:
    total = len(tokens)
    if total == 0:
        return 0, 0, 0.0
    ne_count = sum(1 for w in tokens if w in ne_dict)
    ne_ratio = ne_count / total if total > 0 else 0.0
    return ne_count, total, ne_ratio


# ---------- 文件名解析：000001_2011.pdf -> (000001, 2011) ----------
def parse_stk_year(filename: str) -> Optional[Tuple[str, int]]:
    base = os.path.basename(filename)
    m = re.match(r"(\d{6})_(\d{4})", base)
    if not m:
        return None
    return m.group(1), int(m.group(2))


def process_one(path: str, ne_dict: set, stopwords: set, use_mdna: bool = True) -> ScoreResult:
    parsed = parse_stk_year(path)
    if parsed is None:
        # 允许跳过不符合命名规则的文件
        return ScoreResult("", -1, path, False, 0, 0, 0.0,
                           json.dumps({"found": False, "reason": "bad_filename"} , ensure_ascii=False))

    stkcd, year = parsed
    raw = read_text(path)
    raw = normalize_text(raw)

    meta = {"found": True, "note": "full_text"}
    text_for_count = raw

    if use_mdna:
        mdna, meta = extract_mdna(raw)
        if mdna.strip():
            text_for_count = mdna
        else:
            # 找不到就退回全文（你也可以改成直接缺失）
            meta = meta if isinstance(meta, dict) else {"found": False}
            meta["fallback"] = "full_text"

    tokens = tokenize_zh(text_for_count, stopwords)
    ne_count, total, ne_ratio = compute_score(tokens, ne_dict)

    return ScoreResult(
        stkcd=stkcd,
        year=year,
        file=os.path.basename(path),
        mdna_found=bool(meta.get("found", False)) if use_mdna else False,
        ne_count=ne_count,
        total_tokens=total,
        ne_ratio=ne_ratio,
        meta_json=json.dumps(meta, ensure_ascii=False)
    )

# ---------- 解压文件到文件夹 ----------
def unzip_file(zip_path, extract_to):
    """
    解压指定路径的.zip文件
    
    Args:
        zip_path: zip文件的完整路径
        extract_to: 解压到的目标目录
    
    Returns:
        bool: 解压是否成功
    """
    try:
        # 确保目标目录存在
        os.makedirs(extract_to, exist_ok=True)
        
        # 打开并解压zip文件
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(extract_to)
        
        print(f"成功解压 {zip_path} 到 {extract_to}")
        return True
    except FileNotFoundError:
        print(f"错误: 找不到文件 {zip_path}")
        return False
    except zipfile.BadZipFile:
        print(f"错误: {zip_path} 不是有效的zip文件")
        return False
    except Exception as e:
        print(f"解压过程中发生错误: {str(e)}")
        return False

def delete_folder(folder_path):
    """
    删除指定路径的文件夹及其下所有文件
    
    Args:
        folder_path: 要删除的文件夹路径
    
    Returns:
        bool: 删除是否成功
    """
    try:
        # 检查路径是否存在
        if not os.path.exists(folder_path):
            print(f"路径不存在: {folder_path}")
            return False
        
        # 检查是否是文件夹
        if not os.path.isdir(folder_path):
            print(f"指定路径不是文件夹: {folder_path}")
            return False
        
        # 使用shutil.rmtree删除文件夹及其所有内容
        shutil.rmtree(folder_path)
        print(f"成功删除文件夹及其所有内容: {folder_path}")
        return True
    except PermissionError:
        print(f"权限不足，无法删除: {folder_path}")
        return False
    except Exception as e:
        print(f"删除过程中发生错误: {str(e)}")
        return False


def extract_zip_files(reports_dir, start_year, end_year):
    """
    解压符合年份范围的zip文件到同名文件夹
    
    Args:
        reports_dir (str): 年报文件目录
        start_year (int): 开始年份
        end_year (int): 结束年份
    """
    start_time = time.time()
    unzip_logger.info(f"开始解压zip文件，年份范围: {start_year}-{end_year}")
    
    # 递归查找所有zip文件
    zip_files = glob.glob(os.path.join(reports_dir, "**", "*.zip"), recursive=True)
    unzip_logger.info(f"找到 {len(zip_files)} 个zip文件")
    
    extracted_count = 0
    skipped_count = 0
    error_count = 0
    
    for zip_path in tqdm(zip_files, desc="Extracting zip files"):
        try:
            # 从文件名中提取年份
            zip_name = os.path.basename(zip_path)
            # 匹配两种格式：年_2020份 或 2020_585份
            year_match = re.search(r'(?:年_)?(\d{4})(?:份)?', zip_name)
            if not year_match:
                unzip_logger.warning(f"跳过无法识别年份的zip文件: {zip_name}")
                skipped_count += 1
                continue
            
            year = int(year_match.group(1))
            # 检查是否在指定年份范围内
            if year < start_year or year > end_year:
                unzip_logger.info(f"跳过年份不在范围内的zip文件: {zip_name} (年份: {year})")
                skipped_count += 1
                continue
            
            # 解压到同名文件夹
            extract_dir = os.path.splitext(zip_path)[0]
            os.makedirs(extract_dir, exist_ok=True)
            
            # 解压文件
            zip_start_time = time.time()
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)
            zip_end_time = time.time()
            unzip_logger.info(f"成功解压: {zip_name} -> {extract_dir}, 用时: {zip_end_time - zip_start_time:.2f}秒")
            extracted_count += 1
        except Exception as e:
            unzip_logger.error(f"解压文件时出错: {zip_path}, 错误: {str(e)}")
            error_count += 1
    
    end_time = time.time()
    unzip_logger.info(f"zip文件解压完成，用时: {end_time - start_time:.2f}秒")
    unzip_logger.info(f"解压成功: {extracted_count}个, 跳过: {skipped_count}个, 错误: {error_count}个")

def main():
    start_time = time.time()
    
    # 记录环境信息
    import platform
    import sys
    env_logger.info(f"Python版本: {platform.python_version()}")
    env_logger.info(f"操作系统: {platform.system()} {platform.release()}")
    env_logger.info(f"当前目录: {os.getcwd()}")
    env_logger.info(f"命令行参数: {sys.argv}")
    
    logger.info("开始执行年报分析程序")
    
    ap = argparse.ArgumentParser()
    # 基本参数
    ap.add_argument("--reports_dir", default="2001~2024年年报", help="年报文件目录")
    ap.add_argument("--seed_dict", default="dicts/filtered_unique_similar_words（新能源政策词典）.txt", help="新能源词典（必需）")
    ap.add_argument("--stopwords", default="停用词/哈工大停用词.txt", help="停用词表（必需）")
    ap.add_argument("--out_csv", default="outputs/ne_attention.csv", help="输出CSV")
    ap.add_argument("--use_mdna", action="store_true", help="是否只统计 管理层讨论与分析 章节（建议开启）")
    ap.add_argument("--exts", default="pdf,html,htm,txt", help="处理的扩展名，用逗号分隔")
    ap.add_argument("--target_stocks", default="目标公司编号/公司代码.xlsx", help="目标公司代码文件路径（支持.txt和.xlsx格式）")
    
    # 词库扩充参数
    ap.add_argument("--expand_dict", action="store_true", help="是否执行词库扩充")
    ap.add_argument("--corpus_dir", default="2001~2024年年报", help="语料库目录（用于词库扩充）")
    ap.add_argument("--model_path", default="models/baike_26g_news_13g_novel_229g.model", help="现有训练好的Word2Vec模型路径")
    ap.add_argument("--similarity_threshold", type=float, default=0.6, help="相似度阈值")
    
    # 词袋选择参数
    ap.add_argument("--use_expanded_dict", action="store_true", help="评分时是否使用扩展后的词袋")
    ap.add_argument("--expanded_dict_path", default="dicts/ne_expanded.txt", help="扩展后的词袋路径")
    
    # 评分控制参数
    ap.add_argument("--no_score", action="store_true", help="是否不执行评分分析")
    
    # 年份范围参数（用于解压zip文件）
    ap.add_argument("--start_year", type=int, default=2001, help="开始年份")
    ap.add_argument("--end_year", type=int, default=2024, help="结束年份")
    ap.add_argument("--no_extract_zip", action="store_true", help="是否不解压zip文件")
    
    args = ap.parse_args()
    logger.info(f"参数配置: {args}")
    
    # 加载停用词
    logger.info(f"加载停用词表: {args.stopwords}")
    stop_words = set(load_wordlist(args.stopwords))
    logger.info(f"成功加载 {len(stop_words)} 个停用词")
    
    # 执行词库扩充
    if args.expand_dict:
        logger.info("执行词库扩充")
        seed_words = load_wordlist(args.seed_dict)
        expand_dict_with_word2vec(
            corpus_dir=args.corpus_dir,
            seed_words=seed_words,
            output_dict=args.expanded_dict_path,  # 扩充词袋保存到指定路径
            stopwords=stop_words,
            model_path=args.model_path,
            threshold=args.similarity_threshold
        )
        total_time = time.time() - start_time
        logger.info(f"词库扩充执行完成，总用时: {total_time:.2f}秒")
        return
    
    # 加载新能源词典
    if args.use_expanded_dict:
        # 使用扩展后的词袋
        logger.info(f"加载扩展后的词典: {args.expanded_dict_path}")
        ne_words = load_wordlist(args.expanded_dict_path)
        ne_dict = set(ne_words)
        logger.info(f"Using expanded dictionary from {args.expanded_dict_path}, 词数: {len(ne_words)}")
    else:
        # 使用原始种子词袋
        logger.info(f"加载原始种子词典: {args.seed_dict}")
        ne_words = load_wordlist(args.seed_dict)
        ne_dict = set(ne_words)
        logger.info(f"Using original seed dictionary from {args.seed_dict}, 词数: {len(ne_words)}")
    
    # 解压符合年份范围的zip文件
    if not args.no_extract_zip:
        extract_zip_files(args.reports_dir, args.start_year, args.end_year)
    else:
        logger.info("Zip extraction skipped as requested.")
    
    # 检查是否执行评分分析
    if args.no_score:
        logger.info("Scoring skipped as requested.")
        return
    
    # 加载目标公司代码
    target_stocks = set()
    if args.target_stocks:
        logger.info(f"加载目标公司代码: {args.target_stocks}")
        # 根据文件扩展名选择读取方法
        file_ext = os.path.splitext(args.target_stocks)[1].lower()
        if file_ext == ".xlsx" or file_ext == ".xls":
            target_stocks = set(load_stocks_from_excel(args.target_stocks))
            logger.info(f"Loaded {len(target_stocks)} target stocks from Excel file")
        else:
            target_stocks = set(load_wordlist(args.target_stocks))
            logger.info(f"Loaded {len(target_stocks)} target stocks from text file")
    
    # 准备输出目录
    os.makedirs(os.path.dirname(args.out_csv), exist_ok=True)
    logger.info(f"准备输出目录: {os.path.dirname(args.out_csv)}")
    
    # 收集文件
    exts = [e.strip().lower() for e in args.exts.split(",") if e.strip()]
    files = []
    for e in exts:
        # 递归查找所有子目录中的文件
        files.extend(glob.glob(os.path.join(args.reports_dir, "**", f"*.{e}"), recursive=True))
    
    logger.info(f"收集到 {len(files)} 个文件，扩展名: {', '.join(exts)}")
    
    # 处理文件
    rows = []
    bad = 0
    error_count = 0
    mdna_found_count = 0
    total_tokens = 0
    total_ne_count = 0
    process_start = time.time()
    
    for p in tqdm(sorted(files), desc="Processing"):
        try:
            # 解析文件名获取股票代码
            parsed = parse_stk_year(p)
            if parsed:
                stkcd, _ = parsed
                # 如果指定了目标公司代码，只处理匹配的文件
                if target_stocks and stkcd not in target_stocks:
                    continue
            
            r = process_one(p, ne_dict=ne_dict, stopwords=stop_words, use_mdna=args.use_mdna)
            if r.year == -1:
                bad += 1
                continue
            
            # 统计MD&A提取情况和词汇情况
            if r.mdna_found:
                mdna_found_count += 1
            total_tokens += r.total_tokens
            total_ne_count += r.ne_count
            
            # 记录详细分析结果
            analysis_logger.info(f"文件: {r.file}, 股票代码: {r.stkcd}, 年份: {r.year}, MD&A找到: {r.mdna_found}, 新能源词汇数: {r.ne_count}, 总词数: {r.total_tokens}, 占比: {r.ne_ratio:.4f}")
            
            rows.append(r.__dict__)
        except Exception as ex:
            # 出错也不中断，记录下来便于排查
            error_count += 1
            logger.error(f"处理文件时出错: {p}, 错误: {str(ex)}")
            rows.append({
                "stkcd": "",
                "year": -1,
                "file": os.path.basename(p),
                "mdna_found": False,
                "ne_count": 0,
                "total_tokens": 0,
                "ne_ratio": 0.0,
                "meta_json": json.dumps({"found": False, "error": str(ex)}, ensure_ascii=False)
            })
    
    process_end = time.time()
    
    # 计算统计信息
    processed_files = len(rows)
    mdna_success_rate = (mdna_found_count / processed_files * 100) if processed_files > 0 else 0
    avg_tokens_per_file = (total_tokens / processed_files) if processed_files > 0 else 0
    avg_ne_count_per_file = (total_ne_count / processed_files) if processed_files > 0 else 0
    overall_ne_ratio = (total_ne_count / total_tokens) if total_tokens > 0 else 0
    
    # 记录统计信息
    analysis_logger.info(f"===== 分析统计 =====")
    analysis_logger.info(f"处理文件数: {processed_files}")
    analysis_logger.info(f"MD&A提取成功数: {mdna_found_count}")
    analysis_logger.info(f"MD&A提取成功率: {mdna_success_rate:.2f}%")
    analysis_logger.info(f"总词数: {total_tokens}")
    analysis_logger.info(f"新能源词汇总数: {total_ne_count}")
    analysis_logger.info(f"平均每文件词数: {avg_tokens_per_file:.2f}")
    analysis_logger.info(f"平均每文件新能源词汇数: {avg_ne_count_per_file:.2f}")
    analysis_logger.info(f"整体新能源词汇占比: {overall_ne_ratio:.4f}")
    analysis_logger.info(f"===================")
    
    logger.info(f"文件处理完成，处理文件数: {processed_files}, 跳过文件数: {bad}, 错误文件数: {error_count}, 用时: {process_end - process_start:.2f}秒")
    
    # 输出结果
    df = pd.DataFrame(rows)
    df.to_csv(args.out_csv, index=False, encoding="utf-8-sig")
    
    logger.info(f"Done. Output -> {args.out_csv}, 输出记录数: {len(df)}")
    if bad:
        logger.info(f"Skipped {bad} files due to bad filename format (expected 6digits_4digits.ext).")
    if target_stocks:
        logger.info(f"Processed {len(rows)} files for target stocks.")
    
    total_time = time.time() - start_time
    logger.info(f"程序执行完成，总用时: {total_time:.2f}秒")


if __name__ == "__main__":
    main()
