import os, sys, time
print("stub start", flush=True)
print("START_DATE=" + str(os.environ.get("START_DATE")), flush=True)
print("END_DATE=" + str(os.environ.get("END_DATE")), flush=True)
time.sleep(float(os.environ.get("STUB_SLEEP", "2")))
print("stub end", flush=True)
sys.exit(int(os.environ.get("STUB_EXIT", "0")))
