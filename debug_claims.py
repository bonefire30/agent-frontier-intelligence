"""Debug: check crewAI CVE claim"""
from storage.claim_store import ClaimStore

claims = ClaimStore.search("crewAI", limit=10)
print(f"Claims about crewAI: {len(claims)}")
for c in claims:
    print(f"\nsubject: {c.get('subject')}")
    print(f"content: {c.get('content', '')[:200]}")
    print(f"doc_id: {c.get('doc_id')}")
    print(f"sentiment: {c.get('sentiment')}")

print("\n--- Claims with CVE ---")
cve_claims = ClaimStore.search("CVE", limit=10)
print(f"Claims with CVE: {len(cve_claims)}")
for c in cve_claims:
    print(f"\nsubject: {c.get('subject')}")
    print(f"content: {c.get('content', '')[:200]}")
    print(f"doc_id: {c.get('doc_id')}")
