#!/usr/bin/env python3
"""
Script to run both frontend and backend servers
"""
import subprocess
import sys
import os
import time
from pathlib import Path

def run_backend():
    """Run the FastAPI backend server"""
    print("Starting FastAPI backend server...")
    try:
        subprocess.run([sys.executable, "main.py"], check=True)
    except KeyboardInterrupt:
        print("\nBackend server stopped.")
    except Exception as e:
        print(f"Error starting backend: {e}")

def run_frontend():
    """Run the Vite frontend development server"""
    print("Starting Vite frontend server...")
    frontend_dir = Path("frontend")
    if not frontend_dir.exists():
        print("Frontend directory not found. Please run 'npm create vite@latest frontend -- --template react' first.")
        return
    
    try:
        subprocess.run(["npm", "run", "dev"], cwd=frontend_dir, check=True)
    except KeyboardInterrupt:
        print("\nFrontend server stopped.")
    except FileNotFoundError:
        print("npm not found. Please install Node.js and npm first.")
    except Exception as e:
        print(f"Error starting frontend: {e}")

def main():
    print("Inbox AI - Starting servers...")
    print("Make sure you have:")
    print("1. Python dependencies installed: pip install -r requirements.txt")
    print("2. Frontend dependencies installed: cd frontend && npm install")
    print("3. Environment variables set in .env file")
    print()
    
    choice = input("Choose an option:\n1. Run backend only\n2. Run frontend only\n3. Run both (requires tmux)\nEnter choice (1-3): ")
    
    if choice == "1":
        run_backend()
    elif choice == "2":
        run_frontend()
    elif choice == "3":
        try:
            # Check if tmux is available
            subprocess.run(["tmux", "-V"], capture_output=True, check=True)
            
            # Create new tmux session
            subprocess.run(["tmux", "new-session", "-d", "-s", "inbox-ai"])
            
            # Split window and run backend
            subprocess.run(["tmux", "split-window", "-h", "-t", "inbox-ai"])
            subprocess.run(["tmux", "send-keys", "-t", "inbox-ai:0.0", f"cd {os.getcwd()} && python main.py", "Enter"])
            
            # Run frontend in the other pane
            subprocess.run(["tmux", "send-keys", "-t", "inbox-ai:0.1", f"cd {os.getcwd()}/frontend && npm run dev", "Enter"])
            
            # Attach to session
            subprocess.run(["tmux", "attach-session", "-t", "inbox-ai"])
            
        except FileNotFoundError:
            print("tmux not found. Please install tmux or run servers separately.")
        except Exception as e:
            print(f"Error starting servers: {e}")
    else:
        print("Invalid choice.")

if __name__ == "__main__":
    main()
