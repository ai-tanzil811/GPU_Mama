"""Best-effort desktop notifications + terminal bell (never raises)."""
import os
import shutil
import subprocess
import sys
import threading

from . import APP_NAME, config

def enabled():
    if os.environ.get("GPU_MAMA_NOTIFY", "").strip().lower() in ("0", "false", "no", "off"):
        return False
    try:
        return bool(config.load_config().get("notify", True))
    except Exception:
        return True


def _esc_ps(text):
    return str(text).replace("'", "''").replace("`", "``")


def _desktop(title, message):
    title = str(title or APP_NAME)
    message = str(message or "")
    try:
        if sys.platform == "win32":
            script = (
                "$ErrorActionPreference='Stop';"
                "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null;"
                "$template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
                "$texts = $template.GetElementsByTagName('text');"
                "$texts.Item(0).AppendChild($template.CreateTextNode('%s')) > $null;"
                "$texts.Item(1).AppendChild($template.CreateTextNode('%s')) > $null;"
                "$toast = [Windows.UI.Notifications.ToastNotification]::new($template);"
                "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('%s').Show($toast);"
            ) % (_esc_ps(title), _esc_ps(message), _esc_ps(APP_NAME))
            subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", script],
                capture_output=True, timeout=8, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        elif sys.platform == "darwin":
            safe_t = title.replace('"', "'")
            safe_m = message.replace('"', "'")
            subprocess.run(
                ["osascript", "-e", 'display notification "%s" with title "%s"' % (safe_m, safe_t)],
                capture_output=True, timeout=5,
            )
        elif shutil.which("notify-send"):
            subprocess.run(["notify-send", title, message], capture_output=True, timeout=5)
    except Exception:
        pass


def notify(title, message, sound=True):
    """Show a desktop notification and ring the terminal bell. Returns False if disabled."""
    if not enabled():
        return False
    if sound:
        try:
            sys.stderr.write("\a")
            sys.stderr.flush()
        except Exception:
            pass
    try:
        threading.Thread(target=_desktop, args=(title, message), daemon=True).start()
    except Exception:
        pass
    return True
