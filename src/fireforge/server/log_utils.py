import os
import threading


def sanitize_stream_text(text):
    if text is None:
        return ""
    if isinstance(text, bytes):
        text = text.decode("utf-8", errors="replace")
    return str(text).replace("\x00", "")


def start_log_forwarder(process, log_path):
    if process.stdout is None:
        return None

    def forward_output():
        try:
            with open(log_path, "w", encoding="utf-8", errors="replace") as log_file:
                for raw_line in process.stdout:
                    line = sanitize_stream_text(raw_line)
                    if line:
                        log_file.write(line)
                        log_file.flush()
        finally:
            try:
                process.stdout.close()
            except Exception:
                pass

    thread = threading.Thread(target=forward_output, daemon=True)
    thread.start()
    return thread


def read_log_text(log_path):
    if not os.path.exists(log_path):
        return "File not found."
    
    with open(log_path, "r") as log_file:
        return sanitize_stream_text(log_file.read())
