import signal
import subprocess
import sys
import time

PROGRAMS = ("app.run_api", "app.run_worker")
CHECK_SECONDS = 0.5


def main() -> None:
    processes = start_programs()
    try:
        stopped_program = wait_for_first_exit(processes)
    except KeyboardInterrupt:
        wait_for_all_to_finish(processes)
        return
    stop_all(processes)
    exit_code = processes[stopped_program].returncode
    sys.exit(f"Backend shut down because {stopped_program} stopped (exit code {exit_code}).")


def start_programs() -> dict[str, subprocess.Popen]:
    processes = {}
    for program in PROGRAMS:
        processes[program] = subprocess.Popen([sys.executable, "-m", program])
    return processes


def wait_for_first_exit(processes: dict[str, subprocess.Popen]) -> str:
    while True:
        for program, process in processes.items():
            if process.poll() is not None:
                return program
        time.sleep(CHECK_SECONDS)


def wait_for_all_to_finish(processes: dict[str, subprocess.Popen]) -> None:
    # The terminal sends every Ctrl+C to the programs too, so this one only has to outlast them.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    print("Stopping. The worker finishes its current tasks first; Ctrl+C again to force it.")
    for process in processes.values():
        process.wait()


def stop_all(processes: dict[str, subprocess.Popen]) -> None:
    for process in processes.values():
        process.terminate()
        process.wait()


if __name__ == "__main__":
    main()
