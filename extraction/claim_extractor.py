"""
Claim Extractor - Extracts key claims/assertions from content using LLM
Supports batch extraction with partial failure handling
"""

import os
import sys
import json
import uuid
import time
from typing import List, Optional

# Add parent directory to path for config import
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Import shared LLM client
from utils.llm_client import LLMClient


class ClaimExtractor:
    """Extracts claims from content using LLM"""

    # Batch size for LLM extraction (docs per batch)
    # Keep small (5) to avoid DeepSeek rate limits and token overages
    BATCH_SIZE = 5

    PROMPT_TEMPLATE = """从以下内容中提取关键声明/观点:

{content}

按以下JSON格式输出（只输出JSON，不要其他内容）:
{{
  "claims": [
    {{
      "subject": "主语（人物/团队/项目）",
      "predicate": "谓语（做了什么/说了什么）",
      "content": "声明内容摘要",
      "sentiment": "positive|neutral|negative",
      "novelty": "new|evolving|established"
    }}
  ]
}}"""

    def __init__(self, llm_client: LLMClient = None, batch_size: int = None):
        """
        Initialize ClaimExtractor.

        Args:
            llm_client: Optional LLM client. If not provided, creates a default one.
            batch_size: Number of docs to process per LLM call (default 15)
        """
        self.llm = llm_client if llm_client is not None else LLMClient()
        self.batch_size = batch_size if batch_size is not None else self.BATCH_SIZE

    def extract(self, content: str) -> List[dict]:
        """
        Extract claims from a single content.

        Args:
            content: Text content to extract claims from

        Returns:
            List of claim dicts with fields:
                - claim_id: Unique claim identifier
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
            data = json.loads(response)
            claims = data.get("claims", [])

            # Enrich claims with IDs and empty evidence links
            enriched_claims = []
            for claim in claims:
                enriched_claim = {
                    "claim_id": f"claim-{uuid.uuid4().hex[:12]}",
                    "subject": claim.get("subject", ""),
                    "predicate": claim.get("predicate", ""),
                    "content": claim.get("content", ""),
                    "sentiment": claim.get("sentiment", "neutral"),
                    "novelty": claim.get("novelty", "established"),
                    "evidence_links": [],  # To be filled by EvidenceLinker
                }
                enriched_claims.append(enriched_claim)

            return enriched_claims
        except json.JSONDecodeError as e:
            # Return empty list on parse failure - pipeline handles graceful degradation
            print(f"Claim extraction failed: {e}")
            return []

    def extract_batch(self, contents: List[str]) -> List[List[dict]]:
        """
        Extract claims from multiple contents in batches.

        Args:
            contents: List of text contents to extract claims from

        Returns:
            List of lists of claim dicts, one list per input content.
            Empty list returned for failed extractions.
        """
        if not contents:
            return []

        all_results = []
        total_batches = (len(contents) + self.batch_size - 1) // self.batch_size

        # Process in batches
        for i in range(0, len(contents), self.batch_size):
            batch_num = i // self.batch_size + 1
            batch = contents[i:i + self.batch_size]
            batch_results = self._extract_single_batch(batch)
            all_results.extend(batch_results)
            if batch_num % 10 == 0 or batch_num == total_batches:
                print(f"       -> Batch {batch_num}/{total_batches}")

        return all_results

    def _extract_single_batch(self, batch: List[str]) -> List[List[dict]]:
        """
        Extract claims from a single batch of contents.

        Args:
            batch: List of text contents (max self.batch_size items)

        Returns:
            List of lists of claim dicts, one per content item.
            Returns list of empty lists on failure.
        """
        if not batch:
            return []

        # Combine batch into single prompt
        combined_content = "\n---\n".join(
            f"[文档 {i+1}]\n{content[:2000]}"  # Limit each doc to 2000 chars
            for i, content in enumerate(batch)
        )

        prompt = self._BATCH_PROMPT_TEMPLATE.format(content=combined_content)

        # Retry up to 3 times for empty/invalid responses
        for attempt in range(3):
            try:
                response = self.llm.chat([{"role": "user", "content": prompt}], temperature=0.3)
                if not response or not response.strip():
                    # Empty response - retry
                    if attempt < 2:
                        time.sleep(2 ** attempt)  # Backoff
                        continue
                    else:
                        print(f"Batch extraction failed: empty response after 3 attempts")
                        return [[] for _ in batch]

                data = json.loads(response)
                claims_per_doc = data.get("claims_per_doc", [])

                results = []
                for claim_list in claims_per_doc:
                    enriched_claims = []
                    for claim in claim_list:
                        enriched_claim = {
                            "claim_id": f"claim-{uuid.uuid4().hex[:12]}",
                            "subject": claim.get("subject", ""),
                            "predicate": claim.get("predicate", ""),
                            "content": claim.get("content", ""),
                            "sentiment": claim.get("sentiment", "neutral"),
                            "novelty": claim.get("novelty", "established"),
                            "evidence_links": [],
                        }
                        enriched_claims.append(enriched_claim)
                    results.append(enriched_claims)

                # If results count doesn't match batch size, return empty lists for missing
                while len(results) < len(batch):
                    results.append([])

                return results[:len(batch)]

            except (json.JSONDecodeError, KeyError, TypeError, Exception) as e:
                # On batch failure, retry with backoff
                if attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                else:
                    print(f"Batch extraction failed: {e}, returning empty results for batch")
                    return [[] for _ in batch]

    _BATCH_PROMPT_TEMPLATE = """从以下多个文档中分别提取关键声明/观点:

{content}

按以下JSON格式输出（只输出JSON，不要其他内容）:
{{
  "claims_per_doc": [
    [
      {{
        "subject": "主语",
        "predicate": "谓语",
        "content": "声明内容",
        "sentiment": "positive|neutral|negative",
        "novelty": "new|evolving|established"
      }}
    ],
    ...
  ]
}}

每个文档对应claims_per_doc中的一个数组。"""
