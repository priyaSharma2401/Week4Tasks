from graph_engine import app
from observability import AgentMonitor
import time

monitor = AgentMonitor()

def run_agent(user_prompt):
    start_time = time.time()
    inputs = {"query": user_prompt, "retry_count": 0, "error": "", "sql_query": "", "result": ""}
    
    print(f"\nUser Query: {user_prompt}")
    
    # Run LangGraph
    final_state = app.invoke(inputs)
    
    latency = time.time() - start_time
    
    # Log to Observability
    status = "SUCCESS" if not final_state['error'] else "FAILED"
    monitor.log_event("End-to-End Flow", status, f"Final SQL: {final_state['sql_query']}", latency)
    
    if final_state['error']:
        print(f"Error: {final_state['error']}")
    else:
        print(f"Result from DB: {final_state['result']}")

if __name__ == "__main__":
    print("--- Welcome to SQL Agent CLI ---")
    print("Type 'exit' or 'quit' to stop.")
    
    while True:
        # User se dynamic input lene ke liye
        user_query = input("\nUser Query: ")
        
        if user_query.lower() in ['exit', 'quit']:
            print("Goodbye!")
            break
            
        if not user_query.strip():
            continue
            
        # Agent ko user ki query pass karna
        run_agent(user_query)
    
    monitor.generate_report()