"""
Claim Extractor - Extracts key claims/assertions from content using LLM
Supports batch extraction with partial failure handling
"""

import os
import sys
import json
import re
import uuid
import time
from typing import List, Optional

# Add parent directory to path for config import
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Import shared LLM client and keywords for topic inference
from utils.llm_client import LLMClient

# Keywords for inferring topic_candidates from claim content
try:
    from config import TWITTER_KEYWORDS
except ImportError:
    TWITTER_KEYWORDS = [
        "AI agent", "agentic AI", "Claude MCP", "LangChain", "LlamaIndex",
        "autoGPT", "crewAI", "multi-agent", "tool use LLM", "OpenAI agents",
    ]


def _infer_topic_candidates(text: str) -> List[str]:
    """Infer topic candidates by matching keywords in text."""
    text_lower = text.lower()
    return [kw for kw in TWITTER_KEYWORDS if kw.lower() in text_lower]


class ClaimExtractor:
    """Extracts claims from content using LLM"""

    # Batch size for LLM extraction (docs per batch)
    # Increased to 10 for better throughput (was 2, caused 57min for 426 docs)
    BATCH_SIZE = 10

    # Generic subjects that indicate low-quality extraction — filter these out
    GENERIC_SUBJECTS = {
        "作者", "用户", "文档", "someone", "this project", "a person", "they",
        "他", "她", "它", "这个人", "该公司", "该团队"
    }

    # Twitter ID pattern: twitter-{8+ hex chars} — not a real entity name
    TWITTER_ID_PATTERN = re.compile(r"^twitter-[0-9a-f]{8,}$", re.IGNORECASE)

    def _is_generic_subject(self, subject: str) -> bool:
        """Check if subject is a generic placeholder or Twitter ID."""
        if not subject:
            return True
        if subject in self.GENERIC_SUBJECTS:
            return True
        if self.TWITTER_ID_PATTERN.match(subject):
            return True
        return False

    PROMPT_TEMPLATE = """从以下内容中提取关键声明/观点。主语必须是具体的**人物/团队/项目名**，
不能是"作者"、"用户"、"文档"、"someone"等泛指。

[ENTITY_REQUIRED] 主语约束：
- ✅ 正确：Anthropic、LangChain团队、OpenAI、MCP协议维护者
- ❌ 错误：作者、用户、某人、这个项目、一个公司

内容：
{content}

按以下JSON格式输出（只输出JSON，不要其他内容）:
{{
  "claims": [
    {{
      "subject": "主语（必须是具体的人物/团队/项目名）",
      "predicate": "谓语（做了什么/说了什么）",
      "content": "声明内容摘要",
      "sentiment": "positive|neutral|negative",
      "novelty": "new|evolving|established",
      "topics": ["相关主题标签1", "相关主题标签2"]
    }}
  ]
}}

topics字段：列出该claim所属的主题标签（不超过3个）。可以是：
- 技术名称：LangChain、Claude、MCP、RAG
- 应用场景：代码生成、自动化测试、数据提取
- 概念：多Agent系统、工具调用、推理增强
不要使用"AI"、"机器学习"等过于宽泛的标签。"""

    def __init__(self, llm_client: LLMClient = None, batch_size: int = None):
        """
        Initialize ClaimExtractor.

        Args:
            llm_client: Optional LLM client. If not provided, creates a default one.
            batch_size: Number of docs to process per LLM call (default 10)
        """
        self.llm = llm_client if llm_client is not None else LLMClient()
        self.batch_size = batch_size if batch_size is not None else self.BATCH_SIZE

    def extract(self, doc_id: str, content: str) -> List[dict]:
        """
        Extract claims from a single content.

        Args:
            doc_id: Document identifier (for tracing claims back to source)
            content: Text content to extract claims from

        Returns:
            List of claim dicts with fields:
                - claim_id: Unique claim identifier
                - doc_id: Source document ID
                - subject: Main subject (person/team/project)
                - predicate: Action or statement made
                - content: Summary of the claim
                - sentiment: positive|neutral|negative
                - novelty: new|evolving|established
                - evidence_links: Empty list (to be filled by EvidenceLinker)
        """
        prompt = self.PROMPT_TEMPLATE.format(content=content)
        response = self.llm.chat([{"role": "user", "content": prompt}], temperature=0.3)

        try:
            text = response.strip()
            # Strip markdown code fences if present
            if text.startswith("```"):
                lines = text.split("\n")
                if lines:
                    lines = lines[1:]
                if lines and lines[-1].strip() == "```":
                    lines = lines[:-1]
                text = "\n".join(lines).strip()
            data = json.loads(text)
            claims = data.get("claims", [])

            # Filter out generic/vague subjects and Twitter IDs
            valid_claims = [c for c in claims if not self._is_generic_subject(c.get("subject", ""))]
            if not valid_claims and claims:
                # All subjects were generic — return empty rather than noise
                return []
            claims = valid_claims

            # Enrich claims with IDs and empty evidence links
            # P1-3: Use LLM-provided topics if available, fall back to keyword inference
            enriched_claims = []
            for claim in claims:
                claim_text = f"{claim.get('subject', '')} {claim.get('predicate', '')} {claim.get('content', '')}"

                # P1-3: Prefer LLM-extracted free-form topics, fall back to keyword matching
                llm_topics = claim.get("topics", [])
                if llm_topics and isinstance(llm_topics, list):
                    topic_candidates = [t.strip() for t in llm_topics if t.strip()]
                else:
                    topic_candidates = _infer_topic_candidates(claim_text)

                enriched_claim = {
                    "claim_id": f"claim-{uuid.uuid4().hex[:12]}",
                    "doc_id": doc_id,
                    "subject": claim.get("subject", ""),
                    "predicate": claim.get("predicate", ""),
                    "content": claim.get("content", ""),
                    "sentiment": claim.get("sentiment", "neutral"),
                    "novelty": claim.get("novelty", "established"),
                    "evidence_links": [],  # To be filled by EvidenceLinker
                    "topic_candidates": topic_candidates,
                }
                enriched_claims.append(enriched_claim)

            return enriched_claims
        except json.JSONDecodeError as e:
            # Return empty list on parse failure - pipeline handles graceful degradation
            print(f"Claim extraction failed: {e}")
            return []

    def extract_batch(self, doc_id_contents: List[tuple]) -> List[List[dict]]:
        """
        Extract claims from multiple contents in batches.

        Args:
            doc_id_contents: List of (doc_id, raw_content) or (doc_id, raw_content, signal_score) tuples

        Returns:
            List of lists of claim dicts, one list per input (doc_id, content).
            Each claim dict includes the original doc_id.
            Empty list returned for failed extractions.
        """
        if not doc_id_contents:
            return []

        all_results = []
        total_batches = (len(doc_id_contents) + self.batch_size - 1) // self.batch_size

        # Process in batches
        for i in range(0, len(doc_id_contents), self.batch_size):
            batch_num = i // self.batch_size + 1
            batch = doc_id_contents[i:i + self.batch_size]
            batch_results = self._extract_single_batch(batch)
            all_results.extend(batch_results)
            # Rate limit mitigation: sleep between batches
            if batch_num < total_batches:
                time.sleep(3)
            if batch_num % 10 == 0 or batch_num == total_batches:
                print(f"       -> Batch {batch_num}/{total_batches}")

        return all_results

    def _extract_single_batch(self, batch: List[tuple]) -> List[List[dict]]:
        """
        Extract claims from a single batch of (doc_id, content) tuples.

        Args:
            batch: List of (doc_id, raw_content) tuples (max self.batch_size items)

        Returns:
            List of lists of claim dicts, one per doc_id.
            Each claim dict includes the original doc_id.
            Returns list of empty lists on failure.
        """
        if not batch:
            return []

        # Combine batch into single prompt
        # batch items are (doc_id, raw_content) or (doc_id, raw_content, signal_score)
        combined_content = "\n---\n".join(
            f"[文档 {i+1}]\n{doc_id[:16]}: {content[:2000]}"
            for i, (doc_id, content, *_rest) in enumerate(batch)
        )

        prompt = self._BATCH_PROMPT_TEMPLATE.format(content=combined_content)

        # Retry up to 3 times for empty/invalid responses
        for attempt in range(3):
            try:
                response = self.llm.chat([{"role": "user", "content": prompt}], temperature=0.3)
                safe_preview = response[:80].encode('ascii', errors='replace').decode('ascii')
                print(f"       -> LLM response (attempt {attempt+1}): len={len(response)}, preview={safe_preview}")
                if not response or not response.strip():
                    # Empty response - retry
                    if attempt < 2:
                        time.sleep(2 ** attempt)  # Backoff
                        continue
                    else:
                        print(f"Batch extraction failed: empty response after 3 attempts")
                        return [[] for _ in batch]

                # Strip markdown code fences if present
                text = response.strip()
                if text.startswith("```"):
                    # Remove ```json ... ``` or ``` ... ```
                    lines = text.split("\n")
                    # Skip first line (```json or ```)
                    if lines:
                        lines = lines[1:]
                    # Remove last line (```)
                    if lines and lines[-1].strip() == "```":
                        lines = lines[:-1]
                    text = "\n".join(lines).strip()

                data = json.loads(text)
                claims_per_doc = data.get("claims_per_doc", [])

                results = []
                for i, claim_list in enumerate(claims_per_doc):
                    doc_id = batch[i][0] if i < len(batch) else ""
                    signal_score = batch[i][2] if len(batch[i]) > 2 else 0.5

                    # Filter out generic/vague subjects and Twitter IDs
                    valid_claims = [c for c in claim_list if not self._is_generic_subject(c.get("subject", ""))]
                    if not valid_claims and claim_list:
                        # All subjects were generic — return empty rather than noise
                        results.append([])
                        continue
                    claim_list = valid_claims

                    enriched_claims = []
                    for claim in claim_list:
                        claim_text = f"{claim.get('subject', '')} {claim.get('predicate', '')} {claim.get('content', '')}"

                        # P1-3: Prefer LLM-extracted free-form topics, fall back to keyword matching
                        llm_topics = claim.get("topics", [])
                        if llm_topics and isinstance(llm_topics, list):
                            topic_candidates = [t.strip() for t in llm_topics if t.strip()]
                        else:
                            topic_candidates = _infer_topic_candidates(claim_text)

                        enriched_claim = {
                            "claim_id": f"claim-{uuid.uuid4().hex[:12]}",
                            "doc_id": doc_id,
                            "subject": claim.get("subject", ""),
                            "predicate": claim.get("predicate", ""),
                            "content": claim.get("content", ""),
                            "sentiment": claim.get("sentiment", "neutral"),
                            "novelty": claim.get("novelty", "established"),
                            "evidence_links": [],
                            "topic_candidates": topic_candidates,
                            "signal_score": signal_score,
                        }
                        enriched_claims.append(enriched_claim)
                    results.append(enriched_claims)

                # If results count doesn't match batch size, return empty lists for missing
                while len(results) < len(batch):
                    results.append([])

                return results[:len(batch)]

            except (json.JSONDecodeError, KeyError, TypeError, Exception) as e:
                # On batch failure, retry with backoff
                print(f"       -> Batch parse error (attempt {attempt+1}): {e}")
                if attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                else:
                    print(f"Batch extraction failed: {e}, returning empty results for batch")
                    return [[] for _ in batch]

    _BATCH_PROMPT_TEMPLATE = """从以下多个文档中分别提取关键声明/观点。主语必须是具体的**人物/团队/项目名**，
不能是"作者"、"用户"、"文档"、"someone"等泛指。

[ENTITY_REQUIRED] 主语约束：
- ✅ 正确：Anthropic、LangChain团队、OpenAI、MCP协议维护者
- ❌ 错误：作者、用户、某人、这个项目、一个公司

{content}

按以下JSON格式输出（只输出JSON，不要其他内容）:
{{
  "claims_per_doc": [
    [
      {{
        "subject": "主语（必须是具体的人物/团队/项目名）",
        "predicate": "谓语（做了什么/说了什么）",
        "content": "声明内容摘要",
        "sentiment": "positive|neutral|negative",
        "novelty": "new|evolving|established",
        "topics": ["相关主题标签1", "相关主题标签2"]
      }}
    ],
    ...
  ]
}}

topics字段：列出该claim所属的主题标签（不超过3个）。可以是：
- 技术名称：LangChain、Claude、MCP、RAG
- 应用场景：代码生成、自动化测试、数据提取
- 概念：多Agent系统、工具调用、推理增强
不要使用"AI"、"机器学习"等过于宽泛的标签。

每个文档对应claims_per_doc中的一个数组。"""
