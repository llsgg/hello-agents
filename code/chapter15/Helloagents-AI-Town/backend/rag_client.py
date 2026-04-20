"""HTTP client for the terraria-rag retrieval service.

只调用 terraria-rag 的 POST /query 端点，把 hits 列表返回给上层使用。
失败时降级为返回空列表，绝不抛出异常打断 NPC 对话流程。
"""

from __future__ import annotations

from typing import Dict, List, Optional

import httpx


class RAGClient:
    """轻量 RAG 客户端：超时短、失败静默、复用连接。"""

    def __init__(
        self,
        base_url: str,
        top_k: int = 5,
        timeout: float = 5.0,
        enabled: bool = True,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.top_k = top_k
        self.timeout = timeout
        self.enabled = enabled
        self._client: Optional[httpx.Client] = (
            httpx.Client(timeout=timeout) if enabled else None
        )

    def query(self, query: str, top_k: Optional[int] = None) -> List[Dict]:
        """检索 wiki 知识，返回 hits 列表（可能为空）。

        每个 hit 形如:
            {"score": float, "title": str, "section_path": str,
             "url": str, "text": str}
        """
        if not self.enabled or not self._client or not query.strip():
            return []
        try:
            r = self._client.post(
                f"{self.base_url}/query",
                json={"query": query, "top_k": top_k or self.top_k},
            )
            r.raise_for_status()
            data = r.json()
            hits = data.get("hits") or []
            return hits if isinstance(hits, list) else []
        except Exception as e:  # noqa: BLE001 — RAG 永远不应该让对话挂掉
            print(f"⚠️  RAG 检索失败 ({self.base_url}/query): {e}")
            return []

    def close(self) -> None:
        if self._client:
            self._client.close()
            self._client = None


_rag_client: Optional[RAGClient] = None


def get_rag_client() -> RAGClient:
    """获取全局 RAG 客户端单例。"""
    global _rag_client
    if _rag_client is None:
        from config import settings

        _rag_client = RAGClient(
            base_url=settings.RAG_BASE_URL,
            top_k=settings.RAG_TOP_K,
            timeout=settings.RAG_TIMEOUT,
            enabled=settings.RAG_ENABLED,
        )
        if _rag_client.enabled:
            print(f"📚 RAG 客户端已就绪 -> {_rag_client.base_url} (top_k={_rag_client.top_k})")
        else:
            print("📚 RAG 客户端已禁用 (RAG_ENABLED=false)")
    return _rag_client
