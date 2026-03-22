"""
Knowledge base package for security threat modeling RAG.

Contains curated JSON knowledge bases:
  - owasp_top10.json            OWASP Top 10 Web Application Security Risks (2021)
  - mitre_attack_techniques.json  Relevant MITRE ATT&CK Enterprise techniques
  - cwe_top25.json               CWE Top 25 Most Dangerous Software Weaknesses
  - nist_controls.json           NIST 800-53 security control families

These files are ingested into Qdrant by RAGService.ingest_security_kb()
on first startup (or when force=True).
"""
