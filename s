[1mdiff --git a/backend/app/api/v1/endpoints/scans.py b/backend/app/api/v1/endpoints/scans.py[m
[1mindex 2b171ee..5c89332 100644[m
[1m--- a/backend/app/api/v1/endpoints/scans.py[m
[1m+++ b/backend/app/api/v1/endpoints/scans.py[m
[36m@@ -58,10 +58,13 @@[m [mdef create_scan([m
     [m
     # Launch scan asynchronously using Celery[m
     try:[m
[32m+[m[32m        print(f"[DEBUG] About to queue scan {new_scan.id}", flush=True)[m
         logger.info(f"Queuing scan {new_scan.id} for {scan_data.target_url}")[m
         [m
         # Queue the task - it will be executed by Celery worker[m
[32m+[m[32m        print(f"[DEBUG] Calling execute_scan_task.delay({new_scan.id})", flush=True)[m
         task = execute_scan_task.delay(new_scan.id)[m
[32m+[m[32m        print(f"[DEBUG] Task queued! Task ID: {task.id}", flush=True)[m
         [m
         logger.info(f"Scan {new_scan.id} queued successfully. Task ID: {task.id}")[m
         [m
