"""
向量存储管理
基于 ChromaDB 的多集合向量数据库管理，支持 MMR 检索、文档去重和元数据过滤
"""
import hashlib
from typing import List, Optional, Dict
from pathlib import Path
from loguru import logger
from langchain_core.documents import Document

from app.config import settings
from app.models.llm import get_embedding_model


class VectorStore:
    """ChromaDB 多集合向量存储管理器"""

    _instance = None
    _embedding = None
    _collections: Dict[str, object] = {}  # name -> Chroma instance
    _client = None  # ChromaDB 底层 client

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._embedding is None:
            self._embedding = get_embedding_model()
            self._init_chroma()

    def _init_chroma(self):
        """初始化 ChromaDB 客户端和默认集合"""
        import chromadb

        persist_dir = settings.CHROMA_PERSIST_DIR
        Path(persist_dir).mkdir(parents=True, exist_ok=True)

        # 创建持久化客户端
        self._client = chromadb.PersistentClient(path=persist_dir)

        # 初始化默认集合（向后兼容）
        self.get_or_create_collection(settings.CHROMA_COLLECTION_NAME)
        logger.info(f"ChromaDB 初始化完成，持久化目录: {persist_dir}")

    def get_or_create_collection(self, name: str):
        """获取或创建指定名称的集合"""
        if name in self._collections:
            return self._collections[name]

        from langchain_chroma import Chroma

        collection = Chroma(
            collection_name=name,
            embedding_function=self._embedding,
            persist_directory=settings.CHROMA_PERSIST_DIR,
        )
        self._collections[name] = collection
        logger.info(f"集合 '{name}' 已就绪")
        return collection

    def list_collections(self) -> List[str]:
        """列出所有集合名称"""
        if self._client:
            return [c.name for c in self._client.list_collections()]
        return list(self._collections.keys())

    def delete_collection(self, name: str) -> bool:
        """删除指定集合"""
        if not self._client:
            return False
        try:
            self._client.delete_collection(name)
            self._collections.pop(name, None)
            logger.info(f"集合 '{name}' 已删除")
            return True
        except Exception as e:
            logger.error(f"删除集合 '{name}' 失败: {e}")
            return False

    # ========== 文档去重 ==========

    @staticmethod
    def compute_file_hash(file_path: str) -> str:
        """计算文件 MD5 哈希"""
        hasher = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                hasher.update(chunk)
        return hasher.hexdigest()

    @staticmethod
    def compute_content_hash(content: str) -> str:
        """计算文本内容的 MD5 哈希"""
        return hashlib.md5(content.encode("utf-8")).hexdigest()

    def is_duplicate(self, file_hash: str, collection_name: str = None) -> bool:
        """
        检查文件是否已存在（通过元数据中的 file_hash 判断）
        Args:
            file_hash: 文件 MD5 哈希
            collection_name: 集合名称，默认使用主集合
        Returns:
            是否为重复文档
        """
        collection_name = collection_name or settings.CHROMA_COLLECTION_NAME
        collection = self.get_or_create_collection(collection_name)
        raw = collection._collection
        try:
            result = raw.get(where={"file_hash": file_hash})
            return len(result["ids"]) > 0
        except Exception:
            return False

    # ========== 文档写入 ==========

    def add_documents(
        self,
        documents: List[Document],
        collection_name: str = None,
        file_hash: str = None,
        source: str = None,
        replace: bool = False,
    ) -> List[str]:
        """
        添加文档到向量库
        Args:
            documents: 切分后的文档列表
            collection_name: 目标集合，默认主集合
            file_hash: 文件哈希（用于去重）
            source: 文档来源
            replace: 若为 True，先删除同 source 的旧文档再写入
        Returns:
            文档ID列表
        """
        collection_name = collection_name or settings.CHROMA_COLLECTION_NAME
        collection = self.get_or_create_collection(collection_name)

        # 去重：如果 replace=True 且有 source，先删除旧版本
        if replace and source:
            self.delete_by_source(source, collection_name)

        # 为所有文档补充 file_hash 元数据
        if file_hash:
            for doc in documents:
                doc.metadata["file_hash"] = file_hash

        logger.info(f"向量化并存储 {len(documents)} 个文档片段到集合 '{collection_name}'...")
        ids = collection.add_documents(documents)
        count = collection._collection.count()
        logger.info(f"存储完成，集合 '{collection_name}' 当前共 {count} 条记录")
        return ids

    # ========== 检索 ==========

    def search(
        self,
        query: str,
        top_k: int = None,
        filter_metadata: Optional[dict] = None,
        collection_name: str = None,
    ) -> List[Document]:
        """
        相似度检索
        Args:
            query: 查询文本
            top_k: 返回结果数量
            filter_metadata: 元数据过滤条件
            collection_name: 目标集合
        Returns:
            相关文档列表
        """
        collection_name = collection_name or settings.CHROMA_COLLECTION_NAME
        collection = self.get_or_create_collection(collection_name)
        top_k = top_k or settings.TOP_K

        search_kwargs = {"k": top_k}
        if filter_metadata:
            search_kwargs["filter"] = filter_metadata

        results = collection.similarity_search(query=query, **search_kwargs)
        logger.info(f"检索 '{query[:50]}...' 在 '{collection_name}' 返回 {len(results)} 条结果")
        return results

    def search_with_score(
        self,
        query: str,
        top_k: int = None,
        filter_metadata: Optional[dict] = None,
        collection_name: str = None,
        relevance_threshold: float = None,
    ) -> List[tuple]:
        """
        带分数的相似度检索，支持元数据过滤和相关度阈值
        Args:
            query: 查询文本
            top_k: 返回结果数量
            filter_metadata: 元数据过滤条件
            collection_name: 目标集合
            relevance_threshold: 最低相关度阈值（0-1），低于此值的结果被过滤
        Returns:
            [(Document, score), ...] 列表
        """
        collection_name = collection_name or settings.CHROMA_COLLECTION_NAME
        collection = self.get_or_create_collection(collection_name)
        top_k = top_k or settings.TOP_K

        search_kwargs = {"k": top_k}
        if filter_metadata:
            search_kwargs["filter"] = filter_metadata

        results = collection.similarity_search_with_relevance_scores(
            query=query, **search_kwargs
        )

        if relevance_threshold is not None:
            results = [(doc, score) for doc, score in results if score >= relevance_threshold]

        return results

    def search_mmr(
        self,
        query: str,
        top_k: int = None,
        fetch_k: int = None,
        lambda_mult: float = 0.5,
        filter_metadata: Optional[dict] = None,
        collection_name: str = None,
    ) -> List[Document]:
        """
        MMR (Maximal Marginal Relevance) 检索
        在保证相关性的同时提升结果多样性，减少冗余
        Args:
            query: 查询文本
            top_k: 最终返回结果数量
            fetch_k: 初始召回数量（MMR 从中筛选）
            lambda_mult: 多样性参数 (0=最大多样性, 1=最大相关性)
            filter_metadata: 元数据过滤条件
            collection_name: 目标集合
        Returns:
            相关文档列表
        """
        collection_name = collection_name or settings.CHROMA_COLLECTION_NAME
        collection = self.get_or_create_collection(collection_name)
        top_k = top_k or settings.TOP_K
        fetch_k = fetch_k or top_k * 3

        search_kwargs = {"k": top_k, "fetch_k": fetch_k, "lambda_mult": lambda_mult}
        if filter_metadata:
            search_kwargs["filter"] = filter_metadata

        results = collection.max_marginal_relevance_search(query=query, **search_kwargs)
        logger.info(f"MMR 检索 '{query[:50]}...' 在 '{collection_name}' 返回 {len(results)} 条结果")
        return results

    def search_cross_collection(
        self,
        query: str,
        collection_names: List[str] = None,
        top_k: int = None,
        filter_metadata: Optional[dict] = None,
    ) -> List[tuple]:
        """
        跨集合检索
        在多个集合中同时搜索，合并结果并按分数排序
        Args:
            query: 查询文本
            collection_names: 要搜索的集合列表，None 表示所有集合
            top_k: 每个集合返回的结果数量
            filter_metadata: 元数据过滤条件
        Returns:
            [(Document, score, collection_name), ...] 合并排序后的结果
        """
        if collection_names is None:
            collection_names = self.list_collections()

        all_results = []
        for name in collection_names:
            try:
                results = self.search_with_score(
                    query=query,
                    top_k=top_k or settings.TOP_K,
                    filter_metadata=filter_metadata,
                    collection_name=name,
                )
                for doc, score in results:
                    all_results.append((doc, score, name))
            except Exception as e:
                logger.warning(f"跨集合检索 '{name}' 失败: {e}")

        # 按分数降序排序
        all_results.sort(key=lambda x: x[1], reverse=True)
        return all_results

    # ========== 删除 ==========

    def delete_by_source(self, source: str, collection_name: str = None) -> None:
        """删除指定来源的文档"""
        collection_name = collection_name or settings.CHROMA_COLLECTION_NAME
        collection = self.get_or_create_collection(collection_name)
        raw = collection._collection
        ids_to_delete = raw.get(where={"source": source})["ids"]
        if ids_to_delete:
            raw.delete(ids=ids_to_delete)
            logger.info(f"已从 '{collection_name}' 删除来源 '{source}' 的 {len(ids_to_delete)} 条记录")

    def delete_by_file_hash(self, file_hash: str, collection_name: str = None) -> None:
        """删除指定文件哈希的所有文档块"""
        collection_name = collection_name or settings.CHROMA_COLLECTION_NAME
        collection = self.get_or_create_collection(collection_name)
        raw = collection._collection
        ids_to_delete = raw.get(where={"file_hash": file_hash})["ids"]
        if ids_to_delete:
            raw.delete(ids=ids_to_delete)
            logger.info(f"已从 '{collection_name}' 删除哈希 '{file_hash}' 的 {len(ids_to_delete)} 条记录")

    # ========== 统计 ==========

    def get_stats(self, collection_name: str = None) -> dict:
        """获取向量库统计信息"""
        if collection_name:
            collection = self.get_or_create_collection(collection_name)
            count = collection._collection.count()
            return {
                "collection_name": collection_name,
                "total_documents": count,
            }

        # 全局统计
        collections = {}
        total = 0
        for name in self.list_collections():
            try:
                col = self.get_or_create_collection(name)
                c = col._collection.count()
                collections[name] = c
                total += c
            except Exception:
                collections[name] = 0

        return {
            "total_documents": total,
            "collections": collections,
            "persist_directory": settings.CHROMA_PERSIST_DIR,
        }

    def get_collection_stats(self) -> List[dict]:
        """获取所有集合的统计信息"""
        stats = []
        for name in self.list_collections():
            try:
                col = self.get_or_create_collection(name)
                count = col._collection.count()
                stats.append({"name": name, "count": count})
            except Exception as e:
                stats.append({"name": name, "count": 0, "error": str(e)})
        return stats

    def clear_all(self, collection_name: str = None) -> None:
        """
        清空向量库
        Args:
            collection_name: 指定集合名称，None 则清空所有集合
        """
        if collection_name:
            collection = self.get_or_create_collection(collection_name)
            raw = collection._collection
            all_ids = raw.get()["ids"]
            if all_ids:
                raw.delete(ids=all_ids)
                logger.info(f"已清空集合 '{collection_name}'，删除 {len(all_ids)} 条记录")
        else:
            for name in self.list_collections():
                self.clear_all(collection_name=name)


# 全局实例
vector_store = VectorStore()
