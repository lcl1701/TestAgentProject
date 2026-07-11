"""
大模型适配层
支持 OpenAI / 智谱AI / 通义千问 / DeepSeek / Ollama 多种模型提供商
"""
from langchain_openai import ChatOpenAI
from langchain_core.language_models import BaseChatModel
from langchain_community.llms import Ollama
from loguru import logger
from app.config import settings


class LLMProvider:
    """大模型提供商管理器"""

    _instances: dict = {}

    @classmethod
    def get_llm(cls, provider: str = None, temperature: float = 0.7, streaming: bool = True) -> BaseChatModel:
        """
        获取 LLM 实例
        Args:
            provider: 模型提供商 (openai/zhipu/dashscope/deepseek/ollama)
            temperature: 温度参数
            streaming: 是否启用流式输出
        Returns:
            LangChain ChatModel 实例
        """
        provider = provider or settings.DEFAULT_PROVIDER

        cache_key = f"{provider}_{temperature}_{streaming}"
        if cache_key in cls._instances:
            return cls._instances[cache_key]

        llm = cls._create_llm(provider, temperature, streaming)
        cls._instances[cache_key] = llm
        return llm

    @classmethod
    def _create_llm(cls, provider: str, temperature: float, streaming: bool) -> BaseChatModel:
        """根据提供商创建 LLM 实例"""

        if provider == "openai":
            return cls._create_openai_llm(temperature, streaming)
        elif provider == "zhipu":
            return cls._create_zhipu_llm(temperature, streaming)
        elif provider == "dashscope":
            return cls._create_dashscope_llm(temperature, streaming)
        elif provider == "deepseek":
            return cls._create_deepseek_llm(temperature, streaming)
        elif provider == "ollama":
            return cls._create_ollama_llm(temperature, streaming)
        else:
            raise ValueError(f"不支持的模型提供商: {provider}")

    @classmethod
    def _create_openai_llm(cls, temperature: float, streaming: bool) -> ChatOpenAI:
        """创建 OpenAI LLM"""
        if not settings.OPENAI_API_KEY:
            raise ValueError("未配置 OPENAI_API_KEY，请在 .env 文件中设置")
        logger.info(f"使用 OpenAI 模型: {settings.OPENAI_MODEL}")
        return ChatOpenAI(
            model=settings.OPENAI_MODEL,
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_BASE_URL,
            temperature=temperature,
            streaming=streaming,
        )

    @classmethod
    def _create_zhipu_llm(cls, temperature: float, streaming: bool) -> ChatOpenAI:
        """创建智谱AI LLM（兼容OpenAI接口）"""
        if not settings.ZHIPU_API_KEY:
            raise ValueError("未配置 ZHIPU_API_KEY，请在 .env 文件中设置")
        logger.info(f"使用智谱AI模型: {settings.ZHIPU_MODEL}")
        return ChatOpenAI(
            model=settings.ZHIPU_MODEL,
            api_key=settings.ZHIPU_API_KEY,
            base_url="https://open.bigmodel.cn/api/paas/v4/",
            temperature=temperature,
            streaming=streaming,
        )

    @classmethod
    def _create_dashscope_llm(cls, temperature: float, streaming: bool) -> ChatOpenAI:
        """创建通义千问 LLM（兼容OpenAI接口）"""
        if not settings.DASHSCOPE_API_KEY:
            raise ValueError("未配置 DASHSCOPE_API_KEY，请在 .env 文件中设置")
        logger.info(f"使用通义千问模型: {settings.DASHSCOPE_MODEL}")
        return ChatOpenAI(
            model=settings.DASHSCOPE_MODEL,
            api_key=settings.DASHSCOPE_API_KEY,
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            temperature=temperature,
            streaming=streaming,
        )

    @classmethod
    def _create_deepseek_llm(cls, temperature: float, streaming: bool) -> ChatOpenAI:
        """创建 DeepSeek LLM（兼容OpenAI接口）"""
        if not settings.DEEPSEEK_API_KEY:
            raise ValueError("未配置 DEEPSEEK_API_KEY，请在 .env 文件中设置")
        base_url = settings.DEEPSEEK_BASE_URL or "https://api.deepseek.com"
        logger.info(f"使用 DeepSeek 模型: {settings.DEEPSEEK_MODEL}")
        return ChatOpenAI(
            model=settings.DEEPSEEK_MODEL,
            api_key=settings.DEEPSEEK_API_KEY,
            base_url=base_url,
            temperature=temperature,
            streaming=streaming,
        )

    @classmethod
    def _create_ollama_llm(cls, temperature: float, streaming: bool) -> Ollama:
        """创建 Ollama 本地 LLM"""
        logger.info(f"使用 Ollama 本地模型: {settings.OLLAMA_MODEL}")
        return Ollama(
            model=settings.OLLAMA_MODEL,
            base_url=settings.OLLAMA_BASE_URL,
            temperature=temperature,
        )

    @classmethod
    def clear_cache(cls):
        """清除 LLM 实例缓存（配置变更后调用）"""
        cls._instances.clear()

    @classmethod
    def create_with_config(
        cls,
        provider: str,
        base_url: str,
        api_key: str,
        model_name: str,
        temperature: float = 0.7,
        streaming: bool = True,
    ) -> BaseChatModel:
        """
        使用显式配置创建 LLM 实例（绕过缓存，支持动态配置）
        Args:
            provider: 提供商标识
            base_url: API 地址
            api_key: API 密钥
            model_name: 模型名称
            temperature: 温度参数
            streaming: 是否启用流式输出
        Returns:
            LangChain ChatModel 实例
        """
        if provider == "ollama":
            logger.info(f"动态创建 Ollama 模型: {model_name}")
            return Ollama(
                model=model_name,
                base_url=base_url,
                temperature=temperature,
            )
        else:
            # 所有 OpenAI 兼容的提供商（OpenAI / Zhipu / DashScope / DeepSeek 等）
            if not api_key:
                raise ValueError(f"提供商 {provider} 未配置 API Key")
            logger.info(f"动态创建 {provider} 模型: {model_name}, URL: {base_url}")
            return ChatOpenAI(
                model=model_name,
                api_key=api_key,
                base_url=base_url or None,
                temperature=temperature,
                streaming=streaming,
            )


def get_embedding_model():
    """
    获取 Embedding 模型
    根据配置返回不同的 Embedding 实现
    """
    from langchain_community.embeddings import HuggingFaceEmbeddings

    provider = settings.EMBEDDING_PROVIDER

    if provider == "openai":
        from langchain_openai import OpenAIEmbeddings
        if not settings.OPENAI_API_KEY:
            raise ValueError("使用 OpenAI Embedding 需要配置 OPENAI_API_KEY")
        return OpenAIEmbeddings(
            model=settings.OPENAI_EMBEDDING_MODEL,
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_BASE_URL,
        )
    elif provider == "dashscope":
        from langchain_openai import OpenAIEmbeddings
        if not settings.DASHSCOPE_API_KEY:
            raise ValueError("使用通义 Embedding 需要配置 DASHSCOPE_API_KEY")
        return OpenAIEmbeddings(
            model=settings.DASHSCOPE_EMBEDDING_MODEL,
            api_key=settings.DASHSCOPE_API_KEY,
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        )
    else:
        # 默认使用本地 sentence-transformers 模型
        logger.info(f"使用本地 Embedding 模型: {settings.EMBEDDING_MODEL}")
        return HuggingFaceEmbeddings(
            model_name=settings.EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )
