import time

class AgentMonitor:
    def __init__(self):
        self.logs = []

    def log_event(self, step, status, details, latency=0):
        log_entry = {
            "timestamp": time.time(),
            "step": step,
            "status": status,
            "details": details,
            "latency": f"{round(latency, 2)}s"
        }
        self.logs.append(log_entry)
        print(f"[{status}] {step}: {details}")

    def generate_report(self):
        print("\n--- FINAL OBSERVABILITY REPORT ---")
        for log in self.logs:
            print(log)