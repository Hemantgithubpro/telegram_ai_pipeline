import subprocess
import time
import sys
import os

processes = []

def start_process(command, name):
    print(f"Starting {name}...")
    # Add current dir to PYTHONPATH so modules can be imported
    env = os.environ.copy()
    env['PYTHONPATH'] = os.path.dirname(os.path.abspath(__file__))
    p = subprocess.Popen(command, env=env)
    processes.append((p, name, command))
    return p

def main():
    start_process([sys.executable, "-m", "telethon_listener.listener"], "Listener")
    start_process([sys.executable, "-m", "agents.analyzer"], "Analyzer")
    start_process([sys.executable, "-m", "sender.telegram_sender"], "Sender")

    try:
        while True:
            for i, (p, name, command) in enumerate(processes):
                if p.poll() is not None:
                    print(f"Process {name} exited with code {p.returncode}. Restarting...")
                    new_p = start_process(command, name)
                    processes[i] = (new_p, name, command)
            time.sleep(5)
    except KeyboardInterrupt:
        print("Shutting down processes...")
        for p, name, _ in processes:
            p.terminate()
            p.wait()

if __name__ == "__main__":
    main()
