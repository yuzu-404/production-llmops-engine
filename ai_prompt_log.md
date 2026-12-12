# AI generation and review
Task supplied to ChatGPT: produce downloadable terminal scripts for each step of the attached Week 10 Production LLMOps assignment. The assignment specifies a Python agent service, Redis semantic cache, nested traces, Docker Compose, UI, audit, QA and cloud deployment.
The generated Step 2 source snapshot is retained with the script bundle. Step 3 compares that source to the reviewed implementation.

## Review of the generated baseline
1. Redis searched a single fixed index after a model or runbook revision. A new deployment could serve a previous version's answers for a day. Scope the index and document prefix to the model and policy version. Increment POLICY_VERSION when editing the runbook.
2. The public API accepted arbitrary session IDs and exported them verbatim. An email used as a session identifier would appear in Phoenix. Hash it before export. The digest still supports grouping and is pseudonymous.

The distance calculation uses 1 minus distance. Cache reads and writes share a public FAQ allowlist. Spans use active context managers. The Docker runtime uses appuser and copies explicitly named files.
These observations come from source inspection. Record measured results after running QA.

```diff
--- baseline/src/cache/semantic_cache.py
+++ reviewed/src/cache/semantic_cache.py
@@ -12,8 +12,11 @@
 
 STATS = "ops:stats"
 MODEL = "sentence-transformers/all-MiniLM-L6-v2"
-INDEX = "faq_idx_v1"
-PREFIX = "faq:v1:"
+# Isolate answers when the chat model or policy version changes.
+namespace = hashlib.sha256((os.getenv("MODEL", "gpt-4o-mini") + ":" +
+                            os.getenv("POLICY_VERSION", "1")).encode()).hexdigest()[:16]
+INDEX = f"faq_idx_{namespace}"
+PREFIX = f"faq:{namespace}:"
 db = Redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"))
 threshold = float(os.getenv("CACHE_THRESHOLD", "0.95"))
 
--- baseline/src/agent/backend.py
+++ reviewed/src/agent/backend.py
@@ -15,7 +15,8 @@
     vector = score = hit = None
     with tracer.start_as_current_span("agent.run") as root:
         trace_id = format(root.get_span_context().trace_id, "032x")
-        root.set_attribute("session.id", session_id)
+        # Keep user-supplied identifiers out of exported telemetry.
+        root.set_attribute("session.id", hashlib.sha256(session_id.encode()).hexdigest())
         root.set_attribute("input.value", message if eligible else "[private]")
         with stage("Semantic Cache Lookup", rows) as span:
             if eligible:
--- baseline/src/agent/backend.py
+++ reviewed/src/agent/backend.py
@@ -1,3 +1,4 @@
+import hashlib
 import os
 import time
 
```

## Generation request and original output
The student's follow-up request was: “im little tired so just give me downloadle file i can run on the terminal for each step”. It followed the Week 10 assignment specification and the Step 1 setup discussion. The long example architect prompt in the handout was instructor-provided. The original generated Step 2 files are preserved under docs/audit/baseline when installed from the original kit. The diffs above compare those files with the Step 3 implementation.
