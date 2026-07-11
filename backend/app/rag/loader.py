"""
文档加载器
支持 PDF、Word、TXT、Markdown、CSV 等多种格式
"""
import os
from pathlib import Path
from typing import List
from loguru import logger
from langchain_core.documents import Document


def load_document(file_path: str) -> List[Document]:
    """
    根据文件类型加载文档
    Args:
        file_path: 文件路径
    Returns:
        Document 列表
    """
    ext = Path(file_path).suffix.lower()
    filename = Path(file_path).name

    logger.info(f"加载文档: {filename} (类型: {ext})")

    loaders = {
        ".pdf": _load_pdf,
        ".docx": _load_docx,
        ".doc": _load_docx,
        ".txt": _load_text,
        ".md": _load_markdown,
        ".csv": _load_csv,
    }

    loader_func = loaders.get(ext)
    if not loader_func:
        raise ValueError(f"不支持的文件格式: {ext}")

    docs = loader_func(file_path)

    # 为每个文档添加元数据
    for doc in docs:
        doc.metadata.update({
            "source": filename,
            "file_type": ext,
            "file_path": str(file_path),
        })

    logger.info(f"文档 {filename} 加载完成，共 {len(docs)} 个片段")
    return docs


def _load_pdf(file_path: str) -> List[Document]:
    """加载 PDF 文件"""
    from langchain_community.document_loaders import PyPDFLoader
    loader = PyPDFLoader(file_path)
    return loader.load()


def _load_docx(file_path: str) -> List[Document]:
    """加载 Word 文档"""
    from langchain_community.document_loaders import Docx2txtLoader
    loader = Docx2txtLoader(file_path)
    return loader.load()


def _load_text(file_path: str) -> List[Document]:
    """加载纯文本文件"""
    from langchain_community.document_loaders import TextLoader
    loader = TextLoader(file_path, encoding="utf-8")
    return loader.load()


def _load_markdown(file_path: str) -> List[Document]:
    """加载 Markdown 文件"""
    from langchain_community.document_loaders import UnstructuredMarkdownLoader
    loader = UnstructuredMarkdownLoader(file_path)
    return loader.load()


def _load_csv(file_path: str) -> List[Document]:
    """加载 CSV 文件"""
    from langchain_community.document_loaders import CSVLoader
    loader = CSVLoader(file_path, encoding="utf-8")
    return loader.load()


def load_directory(dir_path: str, glob_pattern: str = "**/*.*") -> List[Document]:
    """
    批量加载目录下所有支持的文档
    Args:
        dir_path: 目录路径
        glob_pattern: 文件匹配模式
    Returns:
        Document 列表
    """
    all_docs = []
    for file_path in Path(dir_path).glob(glob_pattern):
        if file_path.is_file() and file_path.suffix.lower() in [".pdf", ".docx", ".doc", ".txt", ".md", ".csv"]:
            try:
                docs = load_document(str(file_path))
                all_docs.extend(docs)
            except Exception as e:
                logger.warning(f"加载文件 {file_path} 失败: {e}")
    logger.info(f"目录 {dir_path} 加载完成，共 {len(all_docs)} 个文档片段")
    return all_docs
