"""
文档切分器
将长文档切分为适合向量化的片段，并补充结构化元数据
"""
import re
from typing import List
from langchain_core.documents import Document
from langchain_text_splitters import (
    RecursiveCharacterTextSplitter,
    MarkdownHeaderTextSplitter,
)
from loguru import logger
from app.config import settings


def split_documents(
    documents: List[Document],
    chunk_size: int = None,
    chunk_overlap: int = None,
) -> List[Document]:
    """
    智能切分文档
    Args:
        documents: 原始文档列表
        chunk_size: 切分块大小
        chunk_overlap: 切分重叠大小
    Returns:
        切分后的文档列表（含结构化元数据）
    """
    chunk_size = chunk_size or settings.CHUNK_SIZE
    chunk_overlap = chunk_overlap or settings.CHUNK_OVERLAP

    logger.info(f"开始切分 {len(documents)} 个文档 (块大小: {chunk_size}, 重叠: {chunk_overlap})")

    # 使用递归字符切分器，优先按段落、句子切分
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", "。", ".", "！", "!", "？", "?", "；", ";", " ", ""],
        is_separator_regex=False,
    )

    split_docs = text_splitter.split_documents(documents)

    # 为切分后的文档补充结构化元数据
    source_chunk_counters = {}  # 按来源计数 chunk 序号
    for i, doc in enumerate(split_docs):
        source = doc.metadata.get("source", "unknown")

        # chunk 全局序号
        doc.metadata["chunk_index"] = i
        doc.metadata["total_chunks"] = len(split_docs)

        # 按来源的局部序号
        if source not in source_chunk_counters:
            source_chunk_counters[source] = 0
        source_chunk_counters[source] += 1
        doc.metadata["source_chunk_index"] = source_chunk_counters[source]

        # 尝试提取页码（PDF 加载器通常会在 metadata 中设置 page）
        if "page" in doc.metadata:
            doc.metadata["page_number"] = doc.metadata["page"] + 1  # 转为 1-based

        # 尝试从内容开头提取章节标题
        section = _extract_section_header(doc.page_content)
        if section:
            doc.metadata["section"] = section

    logger.info(f"切分完成，生成 {len(split_docs)} 个文档片段")
    return split_docs


def split_markdown(documents: List[Document]) -> List[Document]:
    """
    专门用于 Markdown 文档的切分
    按标题层级切分，保留标题结构，并将标题信息写入元数据
    """
    headers_to_split_on = [
        ("#", "Header 1"),
        ("##", "Header 2"),
        ("###", "Header 3"),
        ("####", "Header 4"),
    ]

    markdown_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=headers_to_split_on,
        strip_headers=False,
    )

    all_split_docs = []
    for doc in documents:
        split_docs = markdown_splitter.split_text(doc.page_content)
        for split_doc in split_docs:
            split_doc.metadata.update(doc.metadata)

            # 从 Markdown 头部切分器提取的 Header 元数据中构建章节路径
            headers = []
            for level in ["Header 1", "Header 2", "Header 3", "Header 4"]:
                if level in split_doc.metadata:
                    headers.append(split_doc.metadata[level])
            if headers:
                split_doc.metadata["section"] = " > ".join(headers)

            all_split_docs.extend(split_doc)

    # 补充 chunk 序号
    source_chunk_counters = {}
    for i, doc in enumerate(all_split_docs):
        doc.metadata["chunk_index"] = i
        doc.metadata["total_chunks"] = len(all_split_docs)
        source = doc.metadata.get("source", "unknown")
        if source not in source_chunk_counters:
            source_chunk_counters[source] = 0
        source_chunk_counters[source] += 1
        doc.metadata["source_chunk_index"] = source_chunk_counters[source]

    logger.info(f"Markdown 切分完成，生成 {len(all_split_docs)} 个文档片段")
    return all_split_docs


def _extract_section_header(text: str) -> str:
    """
    从文本开头尝试提取章节标题
    支持 Markdown 标题（# / ## / ###）和常见中文标题格式（一、 / 第X章 / 1. / 1.1）
    """
    lines = text.strip().split("\n")[:5]  # 只看前 5 行
    for line in lines:
        line = line.strip()
        if not line:
            continue

        # Markdown 标题
        md_match = re.match(r"^(#{1,4})\s+(.+)", line)
        if md_match:
            return md_match.group(2).strip()

        # 中文编号标题：一、二、三…
        cn_match = re.match(r"^[一二三四五六七八九十]+[、.．]\s*(.{2,40})", line)
        if cn_match:
            return line[:50]

        # 章/节标题
        chapter_match = re.match(r"^第[一二三四五六七八九十\d]+[章节]\s*(.{0,40})", line)
        if chapter_match:
            return line[:50]

        # 数字编号标题：1. / 1.1 / 1.1.1
        num_match = re.match(r"^\d+(\.\d+)*[.、．]\s*(.{2,40})", line)
        if num_match:
            return line[:50]

    return ""
